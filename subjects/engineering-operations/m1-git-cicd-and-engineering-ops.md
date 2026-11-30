# M1: Git Internals, CI/CD Pipeline Automation, and Systems Operations Engineering

**Domain:** M — Engineering Operations, Version Control & CI/CD Pipelines  
**Status:** Complete  
**Prerequisites:** Linux architecture and shell (`b1`), bash automation (`g1`), Ansible configuration management (`g2`).

---

## 1. The Engineering Challenge: Auditable Infrastructure and Automated Delivery

In professional infrastructure engineering, systems administrators do not manually log into production servers via SSH to edit configuration files or run ad-hoc deployment commands. Manual mutations create "snowflake servers," configuration drift, and catastrophic outages with zero audit trail.

Modern operations enforce **GitOps and Continuous Integration / Continuous Delivery (CI/CD)**:
- Every line of configuration—firewall rules, DNS zone files, NGINX reverse proxies, and Ansible playbooks—is stored in a **Git version control repository**.
- An automated **CI/CD pipeline** validates syntax, runs unit tests, scans for leaked credentials, and deploys changes to production servers deterministically.

However, when version control and automated delivery workflows fail:
- A developer commits a plaintext SSH private key or API token into a shared repository, compromising the enterprise boundary.
- A critical deployment stalls during a high-severity incident because an engineer does not understand Git's internal directed acyclic graph (DAG), stranding changes in a **Detached HEAD** state or an unresolved merge conflict.
- A CI/CD deployment pipeline fails silently because a test stage succeeds on bad artifacts, or runner environment permissions are wrong.

A senior engineer must master Git from the inside out: understanding content-addressable storage (blobs, trees, commits), enforcing client-side security hooks, writing deterministic CI/CD pipeline automation manifests, and resolving branch divergence under pressure.

Our operational mission in this lesson:
- Install the Git version control suite and pipeline linting utilities on server `10.0.1.10`.
- Deconstruct Git's content-addressable object database (`.git/objects`) using low-level plumbing commands (`hash-object`, `cat-file`).
- Author a production CI/CD pipeline manifest (`.gitlab-ci.yml`) automating syntax linting, security scanning, and deployment stages line by line.
- Implement an automated client-side pre-commit security hook preventing leaked private keys and credentials.
- Inject, diagnose, and remediate real-world operational failures: blocked secret commits, 3-way merge conflicts, and detached HEAD state recovery using `git reflog`.
- Author an automated pipeline verification script validating repository hygiene and pipeline syntax.

---

## 2. Step 1: Install Git, Linters, and Pipeline Utilities

Log in to server `10.0.1.10` and install the version control tools and pipeline validators:

```bash
sudo apt-get update && sudo apt-get install -y git git-lfs shellcheck yamllint curl jq
```

### Understand the packages installed

- `git`: The core distributed version control system.
- `git-lfs`: Git Large File Storage extension for managing binary assets without bloating the Git object database.
- `shellcheck`: Static analysis linter for shell scripts used in CI test stages to catch syntax bugs and injection vulnerabilities.
- `yamllint`: Strict YAML syntax and formatting validator used to check Ansible playbooks and CI pipeline manifests.
- `curl` & `jq`: Command-line tools for querying pipeline APIs and parsing webhook payloads.

Configure global identity settings required for Git commits:

```bash
git config --global user.name "Nusantara DevOps"
git config --global user.email "devops@nusantara.id"
git config --global init.defaultBranch "main"
```

---

## 3. Step 2: Explore Git Content-Addressable Storage Internals

Create a clean experimental repository workspace:

```bash
mkdir -p ~/git-lab/infra-repo && cd ~/git-lab/infra-repo
git init
```

Git is not merely a set of high-level porcelain commands (`commit`, `push`); it is a **content-addressable object store** located inside `.git/objects/`. Every object is indexed by the SHA-1 hash of its type, size, and content.

### The Four Core Git Object Types
1. **Blob (Binary Large Object):** Stores raw file contents (data only; filenames, timestamps, and directory structures are NOT stored in blobs).
2. **Tree:** Represents a directory. Maps file modes, blob SHAs, and child tree SHAs to human-readable filenames.
3. **Commit:** Contains a pointer to a top-level Tree object, parent commit SHA(s), author/committer metadata, and the commit message.
4. **Annotated Tag:** A permanent reference pointing to a specific commit SHA with a message and GPG signature.

### Create and Inspect Objects Using Low-Level Plumbing Commands

Create a sample configuration file and hash it directly into the Git object store:

```bash
echo "nameserver 10.0.1.10" > resolv.conf
BLOB_SHA=$(git hash-object -w resolv.conf)
echo "Blob SHA: $BLOB_SHA"
```

Inspect the object type and content directly from the object database:

```bash
git cat-file -t "$BLOB_SHA"
git cat-file -p "$BLOB_SHA"
```

Output:
```
blob
nameserver 10.0.1.10
```

Add the file to the index (staging area) and write a Tree object:

```bash
git add resolv.conf
TREE_SHA=$(git write-tree)
echo "Tree SHA: $TREE_SHA"
git cat-file -p "$TREE_SHA"
```

Output:
```
100644 blob 3e8b4...    resolv.conf
```
Notice how the Tree object binds the file permission mode (`100644`), object type (`blob`), SHA hash, and filename (`resolv.conf`) together.

Commit the tree object:

```bash
COMMIT_SHA=$(echo "Initial infrastructure DNS configuration" | git commit-tree "$TREE_SHA")
echo "Commit SHA: $COMMIT_SHA"
git cat-file -p "$COMMIT_SHA"
```

Output:
```
tree e2b7c...
author Nusantara DevOps <devops@nusantara.id> 1700000000 +0000
committer Nusantara DevOps <devops@nusantara.id> 1700000000 +0000

Initial infrastructure DNS configuration
```

Update `refs/heads/main` to point to the new commit:

```bash
git update-ref refs/heads/main "$COMMIT_SHA"
git log -1 --stat
```

---

## 4. Step 3: Author the Production CI/CD Pipeline Manifest (.gitlab-ci.yml)

In an automated infrastructure repository, every Git push triggers a pipeline to lint, test, and deploy infrastructure changes.

Open the pipeline manifest:

`~/git-lab/infra-repo/.gitlab-ci.yml`

Put this exact production CI/CD pipeline configuration into the file:

```yaml
# .gitlab-ci.yml - Production Infrastructure CI/CD Pipeline
stages:
  - lint
  - test
  - deploy

variables:
  ANSIBLE_FORCE_COLOR: "1"
  DEPLOY_ENV: "production"

# Stage 1: Static Analysis and Syntax Linting
lint:shell:
  stage: lint
  image: debian:12-slim
  before_script:
    - apt-get update && apt-get install -y shellcheck
  script:
    - echo "[CI] Linting all bash automation scripts..."
    - find . -name "*.sh" -exec shellcheck -x {} +

lint:yaml:
  stage: lint
  image: debian:12-slim
  before_script:
    - apt-get update && apt-get install -y yamllint
  script:
    - echo "[CI] Validating YAML syntax..."
    - yamllint -d "{extends: relaxed, rules: {line-length: {max: 120}}}" .

# Stage 2: Automated Configuration Testing
test:dns:
  stage: test
  image: debian:12-slim
  before_script:
    - apt-get update && apt-get install -y bind9-utils
  script:
    - echo "[CI] Validating DNS zone files..."
    - if [ -f "zones/db.nusantara.id" ]; then named-checkzone nusantara.id zones/db.nusantara.id; fi

# Stage 3: Controlled Production Deployment
deploy:production:
  stage: deploy
  image: debian:12-slim
  environment:
    name: production
    url: https://internal.nusantara.id
  rules:
    - if: '$CI_COMMIT_BRANCH == "main"'
      when: manual
  script:
    - echo "[DEPLOY] Executing automated idempotent deployment for commit $CI_COMMIT_SHA..."
    - echo "[DEPLOY] Production sync completed successfully."
```

### Understand what you just configured line by line

- `stages: [lint, test, deploy]`: Defines the sequential execution order. If any job in `lint` fails, pipeline execution aborts immediately; `test` and `deploy` never execute.
- `variables`: Global environment variables injected into all runner containers.
- `image: debian:12-slim`: The lightweight container base image used by the CI runner to execute job commands.
- `before_script`: Setup commands executed inside the container environment before running the main test payload.
- `find . -name "*.sh" -exec shellcheck -x {} +`: Scans the entire repository tree and runs static code analysis on all shell scripts.
- `yamllint -d ...`: Evaluates every YAML file against formatting rules with a maximum line length of 120 characters.
- `rules: - if: '$CI_COMMIT_BRANCH == "main"'`: Gatekeeper condition. Deployment jobs run exclusively when code merges into the canonical `main` branch.
- `when: manual`: Production deployment requires explicit manual approval by an authorized lead engineer in the web interface, preventing unintended pushes from modifying live production systems automatically.

Validate the pipeline file syntax using `yamllint`:

```bash
yamllint -d "{extends: relaxed, rules: {line-length: {max: 120}}}" .gitlab-ci.yml && echo "YAML syntax is valid."
```

---

## 5. Step 4: Author a Client-Side Pre-Commit Security Hook (.git/hooks/pre-commit)

To prevent developers from accidentally committing sensitive secrets (SSH private keys, API passwords, TLS cert keys) to Git, configure a client-side pre-commit hook.

Open:

`~/git-lab/infra-repo/.git/hooks/pre-commit`

Put this exact bash hook script into the file:

```bash
#!/usr/bin/env bash
# .git/hooks/pre-commit - Secret Leak Prevention Hook
set -euo pipefail

echo "[HOOK] Running pre-commit security and credential scan..."

# Check 1: Block Private Keys
if git diff --cached | grep -iE 'BEGIN (RSA|OPENSSH|DSA|EC) PRIVATE KEY'; then
    echo "=========================================================="
    echo "[SECURITY REJECTION] Detected private cryptographic key!"
    echo "Commit rejected. Remove secrets before committing."
    echo "=========================================================="
    exit 1
fi

# Check 2: Block High-Entropy API Passwords or Tokens
if git diff --cached | grep -iE '(api_key|secret_key|aws_access_key_id|db_password)[[:space:]]*[:=][[:space:]]*["\x27][^"\x27]{8,}'; then
    echo "=========================================================="
    echo "[SECURITY REJECTION] Detected hardcoded plaintext secret!"
    echo "Commit rejected. Use environment variables or vault storage."
    echo "=========================================================="
    exit 1
fi

echo "[HOOK] Security scan clean. Proceeding with commit."
exit 0
```

Make the hook executable:

```bash
chmod +x ~/git-lab/infra-repo/.git/hooks/pre-commit
```

---

## 6. Step 5: Break It, Diagnose It, Fix It (Failure Engineering)

---

### Failure Scenario 1: Private Key Commit Blocked by Pre-Commit Hook

**The Injected Fault:**  
An engineer generates an SSH key for server automation inside the repository folder and stages it by accident:

```bash
cd ~/git-lab/infra-repo
echo "-----BEGIN OPENSSH PRIVATE KEY-----" > id_ed25519
echo "b3BlbnNzaC1rZXktdjEAAAA..." >> id_ed25519
echo "-----END OPENSSH PRIVATE KEY-----" >> id_ed25519
git add id_ed25519
```

Attempt to commit:

```bash
git commit -m "Add server automation deployment key" || true
```

**The Observable Symptom:**  
Git immediately blocks the commit and outputs the security hook error:
```
[HOOK] Running pre-commit security and credential scan...
==========================================================
[SECURITY REJECTION] Detected private cryptographic key!
Commit rejected. Remove secrets before committing.
==========================================================
```
Exit code is `1`; the commit is never recorded in the Git history.

**The Diagnostic Procedure:**  
1. Inspect staged changes with `git diff --cached`:
   ```bash
   git diff --cached --name-only
   ```
2. Confirm that sensitive file `id_ed25519` is staged in the index.

**The Fix:**  
Unstage the private key, remove it from the repository, and append it to `.gitignore`:

```bash
git reset HEAD id_ed25519
rm -f id_ed25519
echo "id_*" >> .gitignore
git add .gitignore
git commit -m "chore: add SSH key patterns to gitignore"
```
The commit succeeds cleanly.

---

### Failure Scenario 2: 3-Way Merge Conflict Resolution

**The Injected Fault:**  
Two developers edit the exact same line in `resolv.conf` on different branches:

```bash
# Developer A on feature branch
git checkout -b feature-dns
echo "nameserver 10.0.1.53" > resolv.conf
git commit -am "feat: update DNS to primary cache server"

# Developer B on main branch
git checkout main
echo "nameserver 10.0.1.254" > resolv.conf
git commit -am "fix: point DNS to core gateway"

# Attempt to merge feature-dns into main
git merge feature-dns || true
```

**The Observable Symptom:**  
```
Auto-merging resolv.conf
CONFLICT (content): Merge conflict in resolv.conf
Automatic merge failed; fix conflicts and then commit the result.
```

**The Diagnostic Procedure:**  
1. Run `git status` to see unmerged paths:
   ```bash
   git status
   ```
   Output: `both modified: resolv.conf`
2. Inspect the conflict markers inserted by Git into the file:
   ```bash
   cat resolv.conf
   ```
   Output:
   ```
   <<<<<<< HEAD
   nameserver 10.0.1.254
   =======
   nameserver 10.0.1.53
   >>>>>>> feature-dns
   ```
   - Everything between `<<<<<<< HEAD` and `=======` is the current branch (`main`).
   - Everything between `=======` and `>>>>>>> feature-dns` is the incoming branch.

**The Fix:**  
Manually edit `resolv.conf` to unify the configuration, remove conflict markers, stage, and commit:

```bash
cat << 'EOF' > resolv.conf
# Primary internal gateway and secondary fallback
nameserver 10.0.1.254
nameserver 10.0.1.53
EOF

git add resolv.conf
git commit -m "merge: resolve DNS configuration conflict between main and feature-dns"
```
Verify graph cleanliness:

```bash
git log --graph --oneline -3
```

---

### Failure Scenario 3: Detached HEAD State Recovery via `git reflog`

**The Injected Fault:**  
An operator checks out an older commit SHA directly instead of a branch to inspect code:

```bash
OLD_SHA=$(git rev-parse HEAD~1)
git checkout "$OLD_SHA"
echo "debug_mode = true" >> debug.cfg
git add debug.cfg
git commit -m "Add temporary emergency debug config"
```

The operator now runs `git checkout main`. The commit just made is no longer visible in `git log`!

**The Observable Symptom:**  
```
Warning: you are leaving 1 commit behind, not connected to any of your branches...
```
The emergency debug commit appears "lost."

**The Diagnostic Procedure:**  
1. Use `git reflog` (reference log) which records every single change of `HEAD` regardless of branches:
   ```bash
   git reflog -n 5
   ```
2. Locate the orphaned commit SHA corresponding to `"Add temporary emergency debug config"`.

**The Fix:**  
Reclaim the commit into a named branch or cherry-pick it into `main`:

```bash
ORPHAN_SHA=$(git reflog | grep "emergency debug" | head -n1 | awk '{print $1}')
git checkout -b emergency-debug-fix "$ORPHAN_SHA"
git log -1 --stat
```
The commit and changes are completely recovered without data loss.

---

## 7. Step 6: Practical Mastery Challenge & Acceptance Criteria

Author an automated repository compliance and CI/CD validation script `/usr/local/bin/validate-git-pipeline.sh`.

1. **Requirements:**
   - Verify that the target directory `$1` is a valid Git repository containing a `.git` folder.
   - Verify that the `.git/hooks/pre-commit` hook exists and is executable.
   - Verify that `.gitlab-ci.yml` exists and passes `yamllint`.
   - Verify that all `.sh` scripts in the repository pass `shellcheck` with zero warnings.
   - Return exit code `0` on success; return non-zero on failure.

### Script Implementation

```bash
sudo nano /usr/local/bin/validate-git-pipeline.sh
```

Put this script into the file:

```bash
#!/usr/bin/env bash
set -euo pipefail

if [ $# -lt 1 ]; then
    echo "Usage: $0 <repository_path>" >&2
    exit 2
fi

REPO_DIR="$1"
cd "$REPO_DIR"

echo "[$(date)] Starting Git & CI/CD repository validation for '$REPO_DIR'..."

# 1. Verify Git Repository
if [ ! -d ".git" ]; then
    echo "[FAIL] '$REPO_DIR' is not a valid Git repository!"
    exit 1
fi
echo "[PASS] Valid Git repository confirmed."

# 2. Verify Pre-Commit Security Hook
if [ ! -x ".git/hooks/pre-commit" ]; then
    echo "[FAIL] Pre-commit hook is missing or not executable!"
    exit 1
fi
echo "[PASS] Executable pre-commit security hook verified."

# 3. Verify CI/CD Pipeline YAML Syntax
if [ ! -f ".gitlab-ci.yml" ]; then
    echo "[FAIL] Pipeline manifest .gitlab-ci.yml not found!"
    exit 1
fi

if ! yamllint -d "{extends: relaxed, rules: {line-length: {max: 120}}}" .gitlab-ci.yml; then
    echo "[FAIL] .gitlab-ci.yml failed yamllint validation!"
    exit 1
fi
echo "[PASS] Pipeline YAML syntax validated cleanly."

# 4. Lint Shell Scripts
SH_FILES=$(find . -name "*.sh" | head -n 10 || true)
if [ -n "$SH_FILES" ]; then
    echo "[INFO] Running shellcheck on repository scripts..."
    find . -name "*.sh" -exec shellcheck -x {} +
    echo "[PASS] ShellCheck static analysis passed."
else
    echo "[INFO] No standalone shell scripts found to lint."
fi

echo "[ALL CHECKS PASSED] Repository '$REPO_DIR' complies with DevOps engineering standards."
exit 0
```

Make the script executable:

```bash
sudo chmod 755 /usr/local/bin/validate-git-pipeline.sh
```

Execute and test the validation script:

```bash
sudo /usr/local/bin/validate-git-pipeline.sh ~/git-lab/infra-repo && echo "Audit Exit Code: $?"
```

Expected output:
```
[PASS] Valid Git repository confirmed.
[PASS] Executable pre-commit security hook verified.
[PASS] Pipeline YAML syntax validated cleanly.
[ALL CHECKS PASSED] Repository '/home/lux/git-lab/infra-repo' complies with DevOps engineering standards.
Audit Exit Code: 0
```

Git content-addressable storage internals, pre-commit security hooks, YAML CI/CD pipeline automation, and merge conflict failure engineering are verified.
