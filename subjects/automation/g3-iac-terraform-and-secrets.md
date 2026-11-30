---
title: "G3: Infrastructure as Code (Terraform / OpenTofu) and Secrets Management"
domain: "Domain G — Automation and Infrastructure as Code"
module_id: "G3"
status: "Complete"
prerequisites:
  - "G1: Bash Scripting and Text Processing"
  - "G2: Ansible and Configuration Management"
  - "Public Key Cryptography & TLS Fundamentals"
---

# G3: Infrastructure as Code (Terraform / OpenTofu) and Secrets Management

## 1. Introduction and Problem Definition

### What It Is
**Infrastructure as Code (IaC)** is the practice of provisioning, mutating, and destroying compute, network, storage, and SaaS resources using version-controlled, machine-readable declarative definitions rather than manual web consoles ("ClickOps") or imperative scripts. **OpenTofu** (Linux Foundation open-source fork of Terraform) and **Terraform** are the industry-standard declarative IaC orchestration engines, paired with cryptographic secrets management systems (**HashiCorp Vault / OpenBao**, **Mozilla SOPS**, and **`age`**).

### What Problem It Solves
1. **Imperative Script Fragility**: A Bash or Python script calling cloud APIs (`aws ec2 run-instances`) creates duplicate resources on re-run, cannot easily compute minimal diffs, and fails to clean up deleted resources when a line is removed from the script.
2. **Environment Divergence & Drift**: Staging and production environments drift apart when engineers click through cloud consoles during incidents without recording changes in Git.
3. **Orchestration vs. Configuration Management Gap**: Ansible excels at configuring *inside* an OS, but provisioning the underlying VPCs, subnets, DNS records, IAM policies, and VMs requires a stateful dependency-graph orchestrator.
4. **The "Secret Zero" & State-File Exposure Problem**: IaC and automation pipelines need credentials to run, and IaC state files often contain sensitive outputs (DB passwords, private keys) that must never be committed in plaintext.

### Orchestration vs. Configuration Management & Declarative vs. Imperative Trade-offs
| Dimension | Infrastructure Orchestration (OpenTofu / Terraform) | Configuration Management (Ansible) |
| :--- | :--- | :--- |
| **Primary Layer** | Infrastructure & Cloud/Hypervisor APIs (VPCs, VMs, LB, DNS, IAM, K8s) | Operating System internals (packages, systemd units, `/etc` configs, users) |
| **Execution Model** | **Stateful Declarative**: compares desired HCL against `.tfstate` + live APIs | **Stateless Convergent**: inspects live target host state over SSH at runtime |
| **Lifecycle** | Full CRUD + dependency-ordered destruction (`destroy`) | Primarily convergence (Create/Update); deletion requires explicit `state: absent` |
| **Best Practice** | Provision immutable base infrastructure & VMs, then hand off inventory to Ansible or `cloud-init` | Configure OS/middleware inside provisioned VMs or build golden Packer images |

**Why Imperative Scripts Fail for Infrastructure**: If you write a Bash script calling `aws ec2 run-instances` and later delete that line from the script, re-running the script does **not** delete the orphaned VM—because an imperative script has no memory of what it previously created. OpenTofu/Terraform solves this by storing a `.tfstate` mapping between your HCL code and real-world resource IDs, so removing a `resource` block computes `- destroy`.

---

## 2. History and Terminology

### Evolution
- **2014**: HashiCorp released **Terraform** (written in Go), introducing HCL and a unified provider plugin model across AWS, GCP, Azure, libvirt, and DNS.
- **2023–2024**: After HashiCorp relicensed Terraform under the Business Source License (BSL 1.1), the **OpenTofu** project was forked under the Linux Foundation (MPL-2.0), maintaining drop-in HCL and provider compatibility while adding features like client-side **state encryption**.
- **Secrets Evolution**: Plaintext `.env` files → GPG-encrypted files → **HashiCorp Vault** (2015, dynamic leases) and **SOPS + `age`** (2019+, lightweight GitOps encryption without GPG web-of-trust complexity).

### Infrastructure as Code Principles and Architecture
Modern IaC treats infrastructure provisioning as deterministic, version-controlled software development:
- **Declarative vs. Imperative Models**: Imperative automation specifies exact temporal steps ("allocate subnet A, then create route B"); declarative IaC specifies the target state graph ("ensure subnet A exists with route B attached"). The engine synthesizes the necessary mutations.
- **Provider Architecture**: Compiled Go binary plugins (such as `terraform-provider-aws` or `terraform-provider-libvirt`) communicating with the core engine over local `gRPC` sockets. Providers translate generic HCL schemas into concrete target cloud/hypervisor API calls.
- **State Engine (`terraform.tfstate`)**: A persistent JSON mapping connecting declared HCL addresses (`aws_instance.web`) to actual provider resource identifiers (`i-0abc123...`) and recorded attributes. State acts as the engine's single source of truth between runs.
- **Infrastructure Drift**: The divergence occurring when real-world cloud or hypervisor resources are modified out-of-band (via web consoles or CLI commands) without updating HCL code or running reconciliation plans.
- **Remote Backends and Distributed Locking**: Centralized storage mechanisms (S3, GCS, PostgreSQL, HTTP) coupled with distributed locking systems (such as DynamoDB or object leases) to guarantee state integrity and prevent simultaneous concurrent plan/apply corruption across teams.
- **Directed Acyclic Graph (`DAG`)**: An internal dependency graph synthesized from inter-resource attribute references (`aws_subnet.main.vpc_id = aws_vpc.main.id`). The engine uses topological sorting to provision independent resources in parallel while ensuring strict reverse-order destruction.
- **Encrypted GitOps Secrets (`SOPS` & `age`)**: Secrets management integrated into code repositories. `SOPS` encrypts sensitive *values* within YAML, JSON, or INI files while keeping top-level keys unencrypted for readable diffs, leveraging modern `age` (`X25519`) keys without GPG complexity.

---

## 3. Fundamentals

### 3.1 Declarative Reconciliation & The Three Worlds
- **Problem**: How does an IaC engine know whether to create a new VM, modify an existing VM's tags in-place, or destroy and recreate it?
- **Mental Model**: OpenTofu/Terraform is a **three-way diff engine** reconciling three distinct representations of infrastructure:
  1. **Configuration (`.tf` HCL files)**: What the engineer *wants* (desired state in Git).
  2. **State (`.tfstate` JSON)**: What the engine *remembers* it last created (mapping `local_file.app` → file path/ID).
  3. **Real World (Provider APIs)**: What *actually exists* right now.
- **Mechanism**: During `plan`, the engine performs a **Refresh** (queries Real World via Provider `Read` calls and compares with State to detect drift), then performs a **Diff** (compares Configuration against refreshed State) to produce an execution plan:
  - `+ create`: In Config, absent from State/Real World.
  - `~ update in-place`: In Config & State, mutable attribute changed (e.g., `tags`).
  - `-/+ destroy and recreate`: Immutable attribute changed (e.g., `availability_zone` or `ami`), forcing replacement.
  - `- destroy`: Present in State, removed from Config.
- **Failure Mode (Out-of-Band ClickOps)**: If an engineer manually deletes a security group rule in the AWS Console, `Refresh` updates the in-memory state to reflect the missing rule, and `Diff` plans `+ create` to restore what HCL declares. Conversely, if an engineer manually creates a *new* unmanaged VM in the console, `.tfstate` has no record of it—so OpenTofu will neither manage nor destroy it.

### 3.2 Secrets Management Models
- **Problem**: Automation needs secrets (DB passwords, API tokens) at deploy time and runtime, but storing plaintext secrets in Git or `.tfstate` leaks them.
- **Mental Model**: Separate **secrets at rest in Git** (solved by client-side envelope encryption: SOPS + `age`) from **dynamic runtime credentials** (solved by centralized lease-issuing servers: HashiCorp Vault / OpenBao).

| Tool | Architecture | Key Mechanism | Best Fit |
| :--- | :--- | :--- | :--- |
| **SOPS + `age`** | **Client-side / GitOps** (stateless) | Encrypts leaf values in YAML/JSON/ENV using a data key wrapped by `age` X25519 / KMS keys | Static app secrets in Git, Kubernetes manifests, Ansible/IaC vars |
| **HashiCorp Vault / OpenBao** | **Centralized Server** (stateful API) | **Dynamic secrets** (short-lived DB/AWS/SSH creds generated on demand with TTL & revocation) | Production runtime apps, CI/CD OIDC federation, automated rotation |

---

## 4. Architecture

### OpenTofu / Terraform Execution & Plugin Architecture

```mermaid
flowchart TB
    subgraph Core["OpenTofu / Terraform Core (Go Binary)"]
        HCL["HCL2 Parser & Evaluator"]
        DAG["DAG Builder & Parallel Walker"]
        STATE["State Manager (Local / Remote Backend + Lock)"]
    end

    subgraph Plugins["Provider Plugins (Separate OS Processes via gRPC)"]
        P1["provider-aws / provider-libvirt"]
        P2["provider-cloudflare / provider-tls"]
    end

    subgraph Remote["External Systems"]
        BACKEND["Remote State Store (S3 / Postgres) + Lock"]
        API["Cloud / Hypervisor / DNS APIs"]
    end

    HCL --> DAG
    DAG <--> STATE
    STATE <-->|"Acquire/Release Lock & Read/Write JSON"| BACKEND
    DAG <-->|"HashiCorp go-plugin (gRPC over local socket)"| P1
    DAG <-->|"go-plugin (gRPC)"| P2
    P1 <-->|"HTTPS / TLS API Calls"| API
    P2 <-->|"HTTPS / TLS API Calls"| API
```

### Plan / Apply Lifecycle
1. **`init`**: Downloads provider binaries (verified against `.terraform.lock.hcl` SHA256 hashes), initializes modules, and configures the state backend.
2. **`plan`**: Acquires state lock → refreshes state from live APIs → builds DAG → computes resource actions → outputs deterministic execution plan (optionally saved with `-out=tfplan`) → releases lock.
3. **`apply`**: Acquires lock → executes the exact saved plan (or computes + prompts `yes`) in topological DAG order with up to `-parallelism=10` concurrent goroutines → writes updated `.tfstate` after each change (and on partial failure!) → releases lock.

---

## 5. Internal Mechanisms

### 5.1 Graph Traversal and Dependency Resolution
- **Implicit Dependencies**: Referencing `aws_vpc.main.id` inside `aws_subnet.app` creates a directed edge `aws_vpc.main → aws_subnet.app`.
- **Explicit Dependencies**: `depends_on = [aws_iam_role_policy.attach]` forces ordering when no attribute reference exists.
- **Lifecycle Meta-Arguments**:
  - `create_before_destroy = true`: Provisions replacement resource *before* deleting the old one (critical for zero-downtime LBs/certificates).
  - `prevent_destroy = true`: Causes `plan`/`apply` to abort with an error if a change would destroy a stateful resource (e.g., production RDS database).
  - `ignore_changes = [tags, desired_capacity]`: Prevents IaC from reverting attributes managed externally (e.g., autoscalers).

### 5.2 Provider gRPC Protocol & Schema
Core does **not** contain cloud API logic. At runtime, Core spawns each provider binary as a child process and communicates over `go-plugin` (gRPC over Unix domain sockets or loopback). The provider exposes `GetProviderSchema`, `ValidateResourceConfig`, `ReadResource`, `PlanResourceChange`, and `ApplyResourceChange`.

### 5.3 SOPS + `age` Envelope Encryption
1. SOPS generates a random 256-bit AES-GCM **Data Encryption Key (DEK)**.
2. Each scalar value in YAML/JSON is encrypted with the DEK using AES-256-GCM (authenticated with the key path as AAD so values cannot be swapped between keys).
3. The DEK itself is encrypted (wrapped) by one or more master keys (`age` public keys, AWS KMS, GCP KMS, or Vault Transit) and stored in the `sops:` metadata block of the same file.

---

## 6. Dependencies

| Dependency | Component | Why Required |
| :--- | :--- | :--- |
| **Go Binary (`tofu` / `terraform`)** | Static ELF executable | Zero runtime dependencies (no Python/JVM needed for Core). |
| **Provider Registry & Mirror** | `registry.opentofu.org` / `registry.terraform.io` | `init` downloads provider binaries and verifies `.terraform.lock.hcl` checksums. |
| **Remote State & Lock Store** | S3 + DynamoDB / S3 native lock / PostgreSQL / Consul | Prevents split-brain concurrent `apply` corruption in team & CI/CD environments. |
| **Identity & Secrets** | OIDC Workload Identity / Vault / `age` private key | Authenticates providers without long-lived static admin keys on developer laptops. |

---

## 7. Command-Line Interface (13-Dimension Reference + 10-Part Pedagogy)

### 7.1 `tofu` / `terraform`

#### 13-Dimension Quick Reference
| Dimension | Analysis |
| :--- | :--- |
| **1. Binary identity** | `/usr/bin/tofu` (package `tofu`, OpenTofu) or `/usr/bin/terraform` (package `terraform`, HashiCorp). |
| **2. Purpose & problem solved** | Declarative infrastructure lifecycle engine: initializes providers, plans diffs, applies changes, and manages state. |
| **3. Syntax grammar** | `tofu [global-options] <subcommand> [args]` (`init`, `validate`, `plan`, `apply`, `destroy`, `fmt`, `state`, `import`, `output`). |
| **4. Options & modifiers** | `-chdir=dir` (run in directory), `plan -out=tfplan`, `plan -detailed-exitcode`, `apply -auto-approve`, `-var="k=v"`, `-var-file=prod.tfvars`, `-target=addr` (emergency targeted apply), `-lock-timeout=5m`. |
| **5. Input** | `.tf` / `.tf.json` files in working dir, `.tfvars` files, `TF_VAR_<name>` env vars, provider env vars (`AWS_PROFILE`), `stdin` for interactive `yes`. |
| **6. Output** | Human-readable ANSI diff (`+`/`~`/`-`) to `stdout`; `show -json tfplan` or `output -json` for machine-readable JSON; diagnostics to `stderr`. |
| **7. Side effects** | `init` writes `.terraform/` and `.terraform.lock.hcl`; `apply`/`destroy` mutates real infrastructure and updates `.tfstate`. |
| **8. Permissions** | Local write access to `.terraform/` and `.tfstate` (if local); cloud/API IAM permissions matching resources being managed. |
| **9. Exit status** | `0` success (or empty diff); `1` error; **`2`** (only with `plan -detailed-exitcode`) succeeded with non-empty changeset (used in CI drift detection!). |
| **10. Verification** | `tofu fmt -check -recursive && tofu validate && tofu plan -detailed-exitcode` |
| **11. Error diagnosis** | `Error acquiring the state lock` (stale lock from crashed CI job or concurrent run); `Cycle: ...` (circular dependency between two resources). |
| **12. Discovery** | `tofu -help`, `tofu <subcommand> -help`, `man tofu` (where packaged). |
| **13. Distribution notes** | Neither is in default Debian/RHEL base repos; install via official OpenTofu/HashiCorp `apt`/`dnf` repos or verified release tarballs. |

#### 10-Part Command Pedagogy: `tofu` / `terraform`
- **A. Problem & Motivation**: Running `apply` blindly risks destroying production databases due to a typo or TOCTOU drift between PR review and merge. Separating `plan -out=tfplan` from `apply tfplan` makes infrastructure mutations deterministic and auditable.
- **B. Command Identity**: `/usr/bin/tofu` (OpenTofu, MPL-2.0) or `/usr/bin/terraform` (HashiCorp, BSL 1.1)—static Go binaries.
- **C. Syntax Grammar**: `tofu [-chdir=DIR] <subcommand> [options] [plan_file]`
- **D. Token-by-Token Explanation**:
  ```bash
  tofu -chdir=envs/prod plan -var-file=prod.tfvars -lock-timeout=2m -detailed-exitcode -out=prod.tfplan
  ```
  - `-chdir=envs/prod` — Switches working directory before reading `.tf` files and `.terraform/` (global flag: must appear *before* `plan`).
  - `plan` — Subcommand that refreshes state, builds the DAG, and computes the diff without mutating real resources.
  - `-var-file=prod.tfvars` — Loads environment-specific variable overrides.
  - `-lock-timeout=2m` — Waits up to 2 minutes for another CI job's state lock instead of failing immediately.
  - `-detailed-exitcode` — Returns `0` (no changes), `1` (error), or `2` (changes pending)—essential for CI drift alerts.
  - `-out=prod.tfplan` — Serializes the exact computed plan into a binary file so `tofu apply prod.tfplan` executes *only* what was reviewed.
- **E. Engineering Decision Analysis**: Never pass `-auto-approve` without a saved `tfplan` in CI/CD; `tofu apply -auto-approve` recomputes the plan at apply time and could destroy resources that drifted after PR approval.
- **F. Input/Output Semantics**: Reads all `*.tf` files in `envs/prod` (merged lexically), `.tfstate` from backend, and provider APIs; writes human diff to `stdout` and binary plan to `prod.tfplan`.
- **G. Reproducible Execution & Observation**:
  ```bash
  tofu -chdir=envs/prod init -backend=false && tofu -chdir=envs/prod validate
  # Output: Success! The configuration is valid.
  ```
- **H. Variations & Counterexamples**:
  - *Variation*: `tofu plan -refresh-only` checks for out-of-band drift without proposing HCL-driven changes.
  - *Counterexample*: Placing `-chdir=envs/prod` *after* `plan` (`tofu plan -chdir=envs/prod`) fails with `Failed to parse command-line flags` because global options must precede the subcommand.
- **I. Verification & Troubleshooting**: Inspect saved plan as JSON with `tofu show -json prod.tfplan | jq '.resource_changes'`; enable `TF_LOG=DEBUG` for raw provider gRPC/HTTP traces.
- **J. Discovery & Transfer**: `tofu -help`, `tofu plan -help`. CLI flags and exit codes are 1:1 compatible between `tofu` and `terraform`.

### Secrets Toolchain Quick Reference (`sops`, `age`, `vault`)
- **`age-keygen -o ~/.config/sops/age/keys.txt`**: Generates an X25519 keypair (`AGE-SECRET-KEY-1...` + `age1...` public key).
- **`sops -e -i secrets.yaml`** / **`sops -d secrets.yaml`**: Encrypts in-place using `.sops.yaml` rules, or decrypts to `stdout`.
- **`vault kv get -format=json secret/data/prod/db`**: Reads KV v2 secret; **`vault read database/creds/readonly`** issues dynamic short-lived credentials.

---

## 8. Configuration Language

### 8.1 HCL2 (HashiCorp Configuration Language) at Character and Semantic Levels

| Construct | Character-Level Mechanics | Semantic Effect & Pitfalls |
| :--- | :--- | :--- |
| **`resource "type" "name" { ... }`** | Keyword `resource`, two double-quoted string labels (`"aws_vpc"`, `"main"`), opening `{`, newline-separated `key = expr` body, closing `}`. | Declares a managed infrastructure object. Its unique graph address is `type.name` (e.g., `aws_vpc.main`). Labels cannot be dynamic expressions. |
| **`{ ... }` (Block vs. Map)** | Blocks (`resource ... { ... }`) have **no `=`** before `{`. Map/object values (`tags = { Env = "prod" }`) **require `=`** before `{`. | Confusing block syntax with map-attribute syntax is a common HCL error (`Blocks of type "tags" are not expected here` when `=` is omitted). |
| **`=` (Assignment)** | Separates argument identifier from expression (`cidr_block = "10.0.0.0/16"`). | Unlike imperative languages, `=` inside HCL2 declares an attribute binding, not a sequential mutation; order of arguments or files (`*.tf`) does not matter. |
| **`var.<name>` / `local.<name>`** | Dot-notation attribute lookup into declared `variable "name" {}` or `locals { name = ... }`. | `var.` values are inputs (set via `.tfvars` or `TF_VAR_*`); `local.` values are internal computed constants. |
| **`for_each = toset([...])`** | Meta-argument taking a `set(string)` or `map(any)`, exposing `each.key` and `each.value` inside `{ ... }`. | Indexes state by map/set key (`aws_subnet.app["az1"]`) rather than integer index (`count`), so removing `"az1"` only destroys `"az1"` without recreating `"az2"`. |

- **Top-level blocks**: `terraform {}` (backend, `required_providers`), `provider "name" {}`, `resource "type" "local_name" {}`, `data "type" "local_name" {}`, `variable "name" {}`, `output "name" {}`, `locals {}`, `module "name" {}`.
- **Types**: Primitives (`string`, `number`, `bool`), Collections (`list(T)`, `map(T)`, `set(T)`), Structural (`object({...})`, `tuple([...])`), and `any`.

### 8.2 `.sops.yaml` Creation Rules (Character & Semantic Level)
```yaml
creation_rules:
  - path_regex: \.prod\.ya?ml$
    age: >-
      age1ql3z7hjy54pw3hyww5ayyfg7zqgvc7w3j2elw8zmrj2kg5sfn9aqmcac8p
  - path_regex: \.dev\.ya?ml$
    age: >-
      age1devpublickeyexample...
```
- **Character-level**: `path_regex:` uses Go/RE2 regex syntax (`\.` escapes literal dot, `ya?ml$` matches `.yaml` or `.yml`); `>-` is a YAML folded block scalar that strips the final trailing newline from the `age1...` public key.
- **Semantic**: SOPS evaluates `creation_rules` **top-to-bottom** and stops at the **first matching rule** (order most-specific rules first!).

### 8.3 Validation & Error Behavior
- `tofu fmt -check` enforces canonical indentation and spacing.
- `tofu validate` checks HCL syntax, type constraints, and provider schema validity *without* accessing remote state or APIs.
- **Fail-closed**: Any syntax, cycle, or schema error aborts `plan`/`apply` before any API mutation occurs.

---

## 9. Installation and Implementation

### Manual Binary Verification (Supply-Chain Safe)
```bash
# Example: verifying an upstream OpenTofu release tarball manually
VER="1.8.0"
curl -fsSLO "https://github.com/opentofu/opentofu/releases/download/v${VER}/tofu_${VER}_linux_amd64.tar.gz"
curl -fsSLO "https://github.com/opentofu/opentofu/releases/download/v${VER}/tofu_${VER}_SHA256SUMS"
sha256sum --ignore-missing -c "tofu_${VER}_SHA256SUMS"
sudo tar -C /usr/local/bin -xzf "tofu_${VER}_linux_amd64.tar.gz" tofu
```

### Distribution Package Repositories
| Tool | Debian / Ubuntu (`apt`) | RHEL / Rocky / Alma (`dnf`) |
| :--- | :--- | :--- |
| **OpenTofu** | Official OpenTofu `deb` repo (`/etc/apt/sources.list.d/opentofu.list`) | Official OpenTofu `rpm` repo (`/etc/yum.repos.d/opentofu.repo`) |
| **Terraform** | HashiCorp `apt.releases.hashicorp.com` repo | HashiCorp `rpm.releases.hashicorp.com` repo |
| **`age`** | `sudo apt install -y age` (Ubuntu 22.04+ / Debian 12+) | `sudo dnf install -y epel-release && sudo dnf install -y age` |
| **`sops`** | Upstream GitHub `.deb` release | Upstream GitHub `.rpm` release |

---

## 10. Verification and Validation

1. **Formatting & Static Validation**: `tofu fmt -check -recursive && tofu validate`
2. **Policy & Security Linting**:
   - `tflint` (catches provider-specific bugs, invalid instance types, unused variables).
   - `trivy config .` or `checkov -d .` (flags public S3 buckets, `0.0.0.0/0` SSH ingress, unencrypted EBS volumes).
3. **Drift Detection**: Schedule `tofu plan -detailed-exitcode` in CI; exit `0` = zero drift, exit `2` = drift detected (alert team!).
4. **State Inspection**: `tofu state list` and `tofu state show <addr>` verify tracked resources match cloud reality.

---

## 11. Troubleshooting

### 10-Step Structured Engineering Diagnostic Method
1. **Check Working Directory & Workspace**: Run `pwd` and `tofu workspace show` to ensure you are targeting the intended environment.
2. **Validate HCL & Lockfile**: Run `tofu validate` and check `.terraform.lock.hcl` for platform/provider hash mismatches.
3. **Inspect State Lock**: If `Error acquiring the state lock` occurs, verify no CI pipeline is actively running `apply` before inspecting the Lock ID.
4. **Enable Trace Logging**: Set `TF_LOG=DEBUG` (or `TRACE`) and `TF_LOG_PATH=./tf-debug.log` to inspect raw gRPC and HTTP API calls.
5. **Isolate Provider Auth**: Test cloud CLI (`aws sts get-caller-identity`) with the exact same environment variables.
6. **Check Dependency Cycles**: Read the `Cycle:` error path and break circular references using `locals` or separate security-group-rule resources.
7. **Distinguish In-Place vs. Replacement**: Inspect `plan` output for `# forces replacement` (`-/+`) before typing `yes` on stateful resources.
8. **Verify `for_each` Keys**: Ensure `for_each` keys are known at `plan` time (not derived from an uncreated resource's runtime ID).
9. **Check Drift vs. Code Change**: Run `tofu plan -refresh-only` to separate real-world out-of-band drift from HCL edits.
10. **Recover State Safely**: Never hand-edit `.tfstate` JSON directly unless unavoidable; use `tofu state mv`, `tofu state rm`, `import {}` blocks, or `tofu force-unlock <LOCK_ID>` (only after confirming no active writer!).

### Common Failure Modes
| Symptom | Root Cause | Fix |
| :--- | :--- | :--- |
| `Error acquiring the state lock` | Previous `apply` was killed (`SIGKILL`/CI timeout) leaving lock entry in DynamoDB/S3 | Confirm no job is running, then `tofu force-unlock <LOCK_ID>` |
| `Provider produced inconsistent final plan` | Provider bug or computed attribute changed unexpectedly during `apply` | Pin/upgrade provider version; use `ignore_changes` if upstream API normalizes values |
| Destroying/recreating all items in a `count` list | Removed element from the middle of a `list` using `count`, shifting all subsequent indices | Refactor `count` to `for_each` with a stable map/set key |
| `Invalid for_each argument: value depends on resource attributes that cannot be determined until apply` | Using runtime-generated IDs as `for_each` keys | Use static keys from variables/locals as `for_each` keys, and reference runtime IDs inside the resource body |

---

## 12. Security

- **State Files Contain Plaintext Secrets**: Terraform/OpenTofu state stores database passwords, TLS private keys, and tokens in **plaintext JSON** (even if marked `sensitive = true` in HCL—`sensitive` only redacts CLI output!).
  - **Mitigation 1**: Store state in an encrypted remote backend (S3 SSE-KMS, restricted IAM) with versioning enabled.
  - **Mitigation 2**: Use **OpenTofu 1.7+ Client-Side State Encryption** (`encryption {}` block with PBKDF2/KMS/OpenBao) so the backend only ever stores ciphertext.
  - **Mitigation 3**: Never pass long-lived secrets through HCL at all; have applications fetch dynamic secrets from Vault/KMS at runtime.
- **Eliminate Static Cloud Keys in CI/CD**: Use **OIDC Workload Identity Federation** (GitHub Actions / GitLab CI OIDC tokens exchanged for short-lived AWS STS / GCP / Azure tokens) instead of static `AWS_ACCESS_KEY_ID` secrets.
- **Least Privilege & Blast Radius**: Split monolithic state into smaller blast-radius stacks (`01-network/`, `02-data/`, `03-app/`) so a typo in an app module cannot accidentally destroy a VPC.
- **PR Automation Guardrails**: Never run `apply` on untrusted Pull Requests; run `fmt`/`validate`/`plan` in PRs, require peer review of the plan artifact, and run `apply` only on protected main-branch merges.

---

## 13. Advanced Engineering

- **Refactoring Without Destruction (`moved` & `import` & `removed` blocks)**:
  - `moved { from = aws_instance.old to = module.web.aws_instance.new }`: Renames or modularizes resources in state without destroying live infrastructure.
  - `import { to = aws_s3_bucket.logs id = "my-existing-bucket" }`: Brings manually created ("ClickOps") resources under IaC management declaratively.
  - `removed { from = aws_instance.legacy lifecycle { destroy = false } }`: Drops a resource from state without destroying the real object.
- **CI/CD Integration Pattern (GitOps / Atlantis / Spacelift / GitHub Actions)**:
  1. PR Opened → `tofu fmt -check` → `tofu validate` → `trivy config` → `tofu plan -out=tfplan` → post plan diff as PR comment.
  2. PR Approved & Merged → `tofu apply tfplan` (using the exact reviewed plan binary, preventing TOCTOU drift between review and apply).
- **DAG Parallelism Tuning**: Default `-parallelism=10` balances speed vs. cloud API rate limits (`429 TooManyRequests`). Increase cautiously for large independent DNS/IAM batches; decrease for rate-limited SaaS providers.

---

## 14. Practical Laboratories

### Lab G3.1: Local IaC State, `for_each`, SOPS+`age`, and Deliberate Fault Injection

1. **Learning Objective**: Build a reproducible local IaC stack (using `local` / `tls` or `docker` provider + `sops`/`age`), observe state tracking, test `moved` refactoring, and diagnose deliberate state/lock/dependency faults.
2. **Required Knowledge**: HCL2, JSON, basic `age`/`sops` encryption.
3. **Required Environment**: Linux host with `tofu` (or `terraform`), `age`, `sops`, `jq`.
4. **System Topology**: Local directory `/tmp/g3-lab/` managing local files, TLS keypairs, and encrypted SOPS secrets.
5. **Naming Plan**: `/tmp/g3-lab/main.tf`, `/tmp/g3-lab/secrets.enc.yaml`, `/tmp/g3-lab/keys.txt`.
6. **Initial Conditions**:
   ```bash
   mkdir -p /tmp/g3-lab && cd /tmp/g3-lab
   age-keygen -o keys.txt
   ```
7. **Tasks**:
   - Create `.sops.yaml` referencing the public key from `keys.txt`, and encrypt `secrets.yaml` with `sops -e secrets.yaml > secrets.enc.yaml`.
   - Write `main.tf` using `for_each = toset(["alpha", "beta"])` to generate `local_file` configs and `tls_private_key` resources, run `tofu init`, `tofu validate`, `tofu plan -out=tfplan`, and `tofu apply tfplan`.
   - Verify `.tfstate` JSON contains the `tls_private_key` private key in plaintext (demonstrating Section 12's security warning!).
8. **Expected Behavior**: `tofu apply` creates resources cleanly; a second `tofu plan -detailed-exitcode` exits `0` (no changes).
9. **Verification Commands**:
   ```bash
   tofu validate
   tofu plan -detailed-exitcode
   tofu state list
   jq '.resources[] | select(.type=="tls_private_key") | .instances[0].attributes.private_key_pem' terraform.tfstate | head -n 3
   ```
10. **Failure Scenarios (Deliberate Fault Injection)**:
    - **Fault A (Drift)**: Manually delete one generated `local_file` on disk (`rm alpha.conf`), then run `tofu plan -detailed-exitcode` and observe exit code `2` and `+ create` drift remediation.
    - **Fault B (State Lock)**: Create a dummy lock file or run two `tofu apply` processes concurrently and observe the lock error.
    - **Fault C (Cycle)**: Create two `local_file` resources whose `content` fields reference each other (`local_file.a` references `local_file.b.id` and vice versa) and observe `Error: Cycle`.
11. **Systematic Troubleshooting Guide**: Apply Section 11's workflow (`tofu plan -refresh-only` for Fault A, cycle path inspection for Fault C).
12. **Cleanup and Recovery**: `tofu destroy -auto-approve && rm -rf /tmp/g3-lab`.
13. **Further Experiments**: Add a `moved {}` block to rename `local_file.app["alpha"]` to `local_file.service["alpha"]` and verify `tofu plan` shows `moved` with `0 to add, 0 to destroy`.

---

## 15. Assessment

| Level | Competency Question / Task | Expected Standard |
| :--- | :--- | :--- |
| **Level 1 (Foundational)** | Explain the difference between declarative IaC (`tofu`) and imperative scripting (`bash`), and why `.tfstate` is required. | Explains desired-state diffing vs. step-by-step commands, and how `.tfstate` maps HCL addresses to real-world IDs and tracks deletions. |
| **Level 2 (Practitioner)** | Explain why `for_each` is preferred over `count` for lists of resources like subnets or VMs. | Explains that `count` indexes by integer position, so removing an element shifts indices and destroys/recreates subsequent resources. |
| **Level 3 (Intermediate)** | How does SOPS + `age` solve committing secrets to Git, and why is `sensitive = true` in HCL *not* enough for IaC secrets? | Explains SOPS value-level envelope encryption (preserving readable YAML keys) and that `.tfstate` still stores `sensitive` values in plaintext JSON. |
| **Level 4 (Advanced)** | Design a safe CI/CD pipeline for OpenTofu/Terraform across `dev` and `prod` without static cloud keys. | Uses OIDC workload identity, remote state with locking, separate state per environment, `plan` on PR with artifact review, and `apply` on merge. |
| **Level 5 (Expert)** | You need to split a 400-resource monolithic state into `network/` and `app/` stacks with zero downtime. Describe the exact procedure. | Uses `moved` / `tofu state mv -state-out` (or `removed` + `import` blocks), verifies `plan` shows `0 to add, 0 to change, 0 to destroy` in both stacks before merging. |

---

## 16. References

1. **OpenTofu Documentation** — https://opentofu.org/docs/
2. **Terraform Language (HCL2) & CLI Documentation** — https://developer.hashicorp.com/terraform/docs
3. **OpenTofu State Encryption** — https://opentofu.org/docs/language/state/encryption/
4. **HashiCorp Vault Documentation** — https://developer.hashicorp.com/vault/docs
5. **Mozilla / CNCF SOPS Documentation** — https://getsops.io/docs/
6. **`age` File Encryption Specification & Manual** — https://age-encryption.org/v1
7. **TFLint & Trivy IaC Scanning** — https://github.com/terraform-linters/tflint and https://trivy.dev/
