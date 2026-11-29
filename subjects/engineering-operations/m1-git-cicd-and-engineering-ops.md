# M1: Version Control, CI/CD, and Engineering Operations

> **Domain**: M — Version Control, CI/CD, and Engineering Operations  
> **Status**: `Drafting`  
> **Competency Target**: Levels 1–5 (Git internals, collaborative workflows, CI/CD pipelines, IPAM, ADRs, topology documentation, runbooks, incident response)  
> **Prerequisites**: Linux filesystem & permissions, SSH fundamentals, YAML/JSON/INI syntax, basic TCP/IP & CIDR subnetting

---

## 1. Introduction and Problem Definition

### 1.1 What This Subject Is
This module covers three tightly coupled pillars of modern systems engineering:
1. **Distributed Version Control (Git)**: Content-addressable storage of source code, infrastructure-as-code (IaC), and operational documentation, enabling deterministic history, branching, cryptographic verification, and collaborative review.
2. **Continuous Integration and Continuous Delivery/Deployment (CI/CD)**: Automated pipelines that build, lint, test, scan, package, and deploy changes from version control to production environments with repeatable provenance.
3. **Engineering Operations**: The operational discipline that keeps infrastructure legible, auditable, and recoverable—encompassing **IP Address Management (IPAM)**, **Architecture Decision Records (ADRs)**, **network topology diagrams**, **operational runbooks**, **change management**, and **blameless postmortems**.

### 1.2 The Problems They Solve
Without disciplined version control, CI/CD, and operational documentation, infrastructure degrades into **snowflake servers** and **tribal knowledge**:
- **Configuration drift & lost history**: Manual edits on production hosts (`/etc/nginx/nginx.conf.bak2`) leave no audit trail of *who* changed *what*, *when*, or *why*, making rollback guesswork.
- **Integration hell & "works on my machine"**: Unverified changes merged directly into production break builds, introduce regressions, or leak credentials.
- **Address collisions & undocumented topologies**: Ad-hoc IP allocation in spreadsheets causes overlapping CIDR blocks, duplicate gateway IPs, and outages during network expansion.
- **Architectural amnesia**: Future engineers reverse-engineer *why* BGP or PostgreSQL was configured a certain way because the trade-offs were never recorded.
- **Repeat incidents**: Blaming operators ("human error") rather than fixing systemic gaps in tooling, runbooks, and guardrails guarantees the same outage recurs.

### 1.3 Alternatives and Why Git + Docs-as-Code Won
| Era / Paradigm | Example Tools | Limitations Solved by Modern Approach |
| :--- | :--- | :--- |
| **Local / Delta VCS** | RCS, SCCS | Single-machine file locking; no network collaboration. |
| **Centralized VCS** | CVS, Subversion (SVN), Perforce | Single point of failure on central server; branching/merging is expensive; offline commits impossible. |
| **Distributed VCS (DVCS)** | **Git**, Mercurial, Bazaar | Every clone is a full repository; O(1) local branching; cryptographic integrity via content-addressable DAGs. |
| **Manual / Scripted Ops** | `scp` + ad-hoc Bash, wiki pages | Wikis rot out of sync with reality; manual deployments lack atomic rollback or provenance. |
| **GitOps & Docs-as-Code** | Git + GitHub Actions / GitLab CI + Flux/ArgoCD + Mermaid/ADRs | Infrastructure state, CI pipelines, IPAM data, and architecture docs live in the same reviewed, versioned workflow. |

---

## 2. History and Terminology

### 2.1 Evolution and Design Decisions
- **Git (2005)**: Created by Linus Torvalds in 10 days after the Linux kernel project lost free access to BitKeeper. Key design constraints: distributed operation, cryptographic integrity against silent corruption/tampering, non-linear branching/merging at scale, and speed on local disk. Instead of storing file-by-file deltas like SVN, Git stores **snapshots** of the entire repository tree as immutable objects.
- **CI/CD (2000s–2020s)**: Evolved from CruiseControl and Jenkins (imperative, GUI-configured build servers) to **Pipeline-as-Code** (`.gitlab-ci.yml`, `.github/workflows/*.yml`), ephemeral container-based runners, OIDC workload identity, and **GitOps** (coined by Weaveworks in 2017).
- **Engineering Operations**: Borrowed **ADRs** (popularized by Michael Nygard in 2011), **Blameless Postmortems** (adapted from aviation/healthcare human-factors engineering and Google SRE), and **NetBox/YAML IPAM** to replace static spreadsheets and stale Visio diagrams.

### 2.2 Canonical Vocabulary
| Term | Definition |
| :--- | :--- |
| **Object Store** | Git's content-addressable key-value database under `.git/objects/`, keyed by SHA-1 (or SHA-256) digest. |
| **Blob** | Immutable Git object storing raw file contents without filename or permissions. |
| **Tree** | Git object mapping filenames, file modes, and child blob/tree OIDs (analogous to a directory). |
| **Commit** | Git object pointing to a root tree OID, zero or more parent commit OIDs, author/committer metadata, and message. |
| **OID** | Object Identifier—the 40-hex-char SHA-1 (or 64-hex-char SHA-256) hash of a Git object. |
| **Ref** | A human-readable pointer (e.g., `refs/heads/main`) containing a 40/64-char OID. |
| **HEAD** | Symbolic reference (usually `ref: refs/heads/main`) identifying the currently checked-out branch or commit. |
| **Index (Staging Area)** | Binary cache file (`.git/index`) holding the proposed next root tree state and `stat()` metadata. |
| **DAG** | Directed Acyclic Graph formed by commits pointing backward to their parent commits. |
| **CI (Continuous Integration)** | Automated building, linting, testing, and security scanning on every commit/PR. |
| **CD (Continuous Delivery / Deployment)** | Automated packaging and promotion of verified artifacts to staging/production environments. |
| **GitOps** | Operational model where Git is the single source of truth and a reconciliation agent converges live state to match Git. |
| **IPAM** | IP Address Management—authoritative tracking of IP prefixes, subnets, VLANs, VRFs, and assignments. |
| **ADR** | Architecture Decision Record—short, immutable document capturing a significant technical decision, its context, and consequences. |
| **Runbook** | Step-by-step operational procedure for routine maintenance, failover, or incident mitigation. |
| **Blameless Postmortem** | Structured incident review focused on systemic causes and safeguards rather than individual fault. |

---

## 3. Fundamentals

### 3.1 Content-Addressable Storage & Cryptographic Hashing
Git is fundamentally a **content-addressable filesystem** layered with a VCS UI. Every object is serialized with a header:

```text
<type> <size_in_bytes>\0<raw_content>
```

For example, a file containing `hello\n` (6 bytes) becomes:
```text
blob 6\0hello\n
```
Git computes the cryptographic hash (SHA-1 by default, 160-bit / 40 hex chars; or SHA-256 when initialized with `--object-format=sha256`, 256-bit / 64 hex chars), compresses the payload with `zlib` (`deflate`), and writes it to `.git/objects/<first-2-hex>/<remaining-hex>`.

Because the OID depends on the exact byte sequence (including parent OIDs in commits):
- **Deduplication**: Identical files across branches or commits share a single blob object.
- **Tamper Evidence**: Modifying any historical file, timestamp, or parent pointer invalidates the commit OID and every descendant commit OID in the DAG.
- **SHA-1 Collision Resistance**: Following the 2017 SHAttered attack, Git hardened SHA-1 with `sha1dc` (collision detection) and introduced full SHA-256 support (`extensions.objectFormat = sha256`).

### 3.2 The Commit Graph (DAG) and Branching Math
Commits form a **Directed Acyclic Graph (DAG)** where edges point from child to parent:
- **Root commit**: 0 parents.
- **Normal commit**: 1 parent.
- **Merge commit**: 2 or more parents (octopus merge if >2).

A **branch** in Git is not a copy of files—it is a mutable 41-byte text file containing a commit OID. Moving a branch (`git commit`, `git reset`) simply updates that pointer.

#### Fast-Forward vs. 3-Way Merge vs. Rebase
```mermaid
flowchart LR
    subgraph "Fast-Forward Merge"
        A1((C1)) --> A2((C2)) --> A3((C3))
        style A3 fill:#d4edda,stroke:#28a745
    end
```
```mermaid
flowchart LR
    subgraph "3-Way Merge (Diverged)"
        B1((C1: Base)) --> B2((C2: main))
        B1 --> B3((C3: feat))
        B2 --> B4((C4: Merge))
        B3 --> B4
    end
```

- **Fast-Forward (`--ff`)**: Possible when `main` is a direct ancestor of `feature`. Git simply advances the `main` pointer to `C3` without creating a merge commit.
- **3-Way Merge (`--no-ff` or diverged)**: Git finds the **Lowest Common Ancestor (LCA)** `C1` (the *merge base*) and computes a 3-way diff between `C1` (base), `C2` (ours), and `C3` (theirs), producing a new merge commit `C4` with two parents (`C2` and `C3`).
- **Rebase**: Replays commits from `feature` (`C3`) onto the tip of `main` (`C2`) by generating new commit objects (`C3'`) with new OIDs and `C2` as parent. **Golden Rule**: Never rebase commits that have already been pushed to a shared branch others base work on, because rewriting OIDs forces divergent history.

### 3.3 CI/CD Pipeline Model
A CI/CD pipeline is a **stateless, deterministic DAG of jobs** triggered by VCS events (`push`, `pull_request`, `tag`, `schedule`):

```text
[Commit / PR] -> [Build & Unit Test] -> [Lint & SAST/SCA] -> [Package & Sign (OCI/SBOM)] -> [Deploy Staging] -> [Gate / Canary -> Prod]
```

Key principles:
- **Shift-Left Verification**: Catch syntax, lint, secret leaks, and unit test failures in seconds before human review.
- **Build Once, Deploy Many**: Compile/package an immutable artifact (e.g., OCI image referenced by `@sha256:...` digest) once, then promote that exact digest across staging and production.
- **Idempotency & Ephemerality**: Runners start from a clean state so builds never depend on leftover workspace files.

### 3.4 Engineering Operations Foundations
- **IPAM**: Treats IP space as finite, hierarchical resources (`Aggregate -> Supernet/Prefix -> Subnet -> IP Address`), scoped by **VRF** (Virtual Routing and Forwarding) to allow RFC 1918 reuse across isolated tenants/environments without collision.
- **Docs-as-Code**: Operational artifacts (ADRs, topology diagrams, runbooks) live in Git, undergo PR review, and are validated by CI linters (Markdown, YAML, Mermaid syntax).

---

## 4. Architecture

### 4.1 Git Repository Layout (`.git/`)
```text
.git/
├── HEAD                  # Symbolic ref: "ref: refs/heads/main" (or raw OID if detached)
├── config                # Repository-local configuration (INI format)
├── description           # Used by gitweb
├── index                 # Binary staging area (DIRC)
├── hooks/                # Client/server-side hook scripts (pre-commit, pre-receive, etc.)
├── info/
│   ├── exclude           # Local-only gitignore patterns
│   └── refs              # Dumb HTTP protocol ref cache
├── logs/                 # Reflogs (local history of where HEAD and branches pointed)
│   ├── HEAD
│   └── refs/heads/main
├── objects/
│   ├── info/             # Alternates, commit-graph, packs list
│   ├── pack/             # Compressed packfiles (.pack) and indexes (.idx)
│   └── [00-ff]/          # Loose objects (2-char prefix directory + 38-char filename)
└── refs/
    ├── heads/            # Local branches
    ├── remotes/          # Remote-tracking branches (e.g., origin/main)
    └── tags/             # Lightweight and annotated tag pointers
```

### 4.2 Git Four-Object Data Model
```mermaid
flowchart TD
    TAG["Tag Object (v1.0.0)\nobject: C2\ntagger: Alice\nPGP/SSH sig"] --> C2
    HEAD["HEAD -> refs/heads/main"] --> C2
    C2["Commit C2\ntree: T2\nparent: C1\nauthor: Bob"] --> C1["Commit C1\ntree: T1\nparent: (none)"]
    C2 --> T2["Tree T2\n100644 blob B2 README.md\n040000 tree T3 src/"]
    T2 --> B2["Blob B2\n'# Project...'"]
    T2 --> T3["Tree T3\n100644 blob B3 main.py"]
    T3 --> B3["Blob B3\n'print(1)'"]
```

### 4.3 CI/CD & GitOps Control Plane Architecture
```mermaid
flowchart LR
    Dev["Engineer (SSH/GPG Signed Commit)"] -->|git push| Git["Git Forge (GitHub/GitLab/Gitea)"]
    Git -->|Webhook / Event| Runner["CI Runner (Ephemeral Container/VM)"]
    Runner -->|OIDC Token Exchange| Cloud["Cloud / Vault / Registry"]
    Runner -->|Push Signed OCI + SBOM| Reg["Artifact Registry"]
    GitOps["GitOps Controller (Flux/ArgoCD)"] -->|Poll/Watch Config Repo| Git
    GitOps -->|Reconcile Desired State| Cluster["Production Infrastructure / K8s"]
```

- **Push-based CD**: CI runner authenticates to target servers (via SSH or OIDC) and pushes changes. Simple, but CI runner holds broad deployment credentials.
- **Pull-based GitOps**: An in-cluster controller (ArgoCD, Flux) pulls signed manifests from Git and reconciles drift continuously. Production credentials never leave the target environment.

### 4.4 Monorepo vs. Polyrepo Architecture
| Dimension | Monorepo | Polyrepo |
| :--- | :--- | :--- |
| **Atomic Cross-Service Changes** | Single commit updates API schema + all consumers. | Requires coordinated multi-repo PRs and versioned releases. |
| **Access Control** | Coarse at repo level; relies on `CODEOWNERS` and path rules. | Native per-repository ACLs and branch protections. |
| **CI/CD Complexity** | Requires path-filtered triggers, affected-target graph, and remote caching. | Simple per-repo pipelines; harder end-to-end integration testing. |
| **Git Scaling** | Needs sparse-checkout, partial clones (`--filter=blob:none`), commit-graph. | Small repos; fast `git status` and clones by default. |

---

## 5. Internal Mechanisms

### 5.1 Loose Objects, zlib Compression, and Packfiles
When you run `git add file.txt`, Git hashes `blob <len>\0<bytes>`, compresses it via `zlib` (`Z_BEST_SPEED` or configured `core.compression`), and writes it atomically using a temporary file + `rename(2)` syscall into `.git/objects/XX/YYYY...`.

Storing thousands of full snapshots as loose objects wastes disk space. Periodically (`git gc` or `git repack -a -d`), Git packs objects into **packfiles** (`.git/objects/pack/pack-<hash>.pack` + `.idx`):
- Objects are sorted by type, filename, and size so similar versions sit adjacent.
- **Delta compression**: Rather than storing two 100 KB blobs, Git stores the newest version in full and older versions as binary deltas (`OFS_DELTA` or `REF_DELTA` instructions: `COPY` + `INSERT`).
- **Pack Index (`.idx`)**: Maps sorted OIDs to byte offsets inside `.pack` using a 256-entry fanout table for O(log N) binary search, avoiding linear scans.
- **Reachability Bitmaps (`.bitmap`)**: Precomputed bitsets accelerating `git clone` and `git fetch` object enumeration on busy servers.

### 5.2 The Index (`.git/index`) and `stat()` Cache
The index is a binary file beginning with the 4-byte magic signature `DIRC` (Directory Cache), version number (2, 3, or 4), and entry count. Each entry records:
- `ctime`, `mtime`, `dev`, `ino`, `mode`, `uid`, `gid`, `file size` (from `lstat(2)`)
- Object OID (20 or 32 bytes)
- Flags + relative path

When you run `git status`, Git calls `lstat(2)` on working tree files and compares `mtime`/`size`/`ino` against the index. If unchanged, Git **skips** reading and hashing the file—making `git status` fast even on large repositories.

### 5.3 Refs, `HEAD`, `packed-refs`, and Reflogs
- **`HEAD`**: Normally contains `ref: refs/heads/main\n`. When you checkout a raw commit OID or tag (`git checkout v1.0.0`), `HEAD` contains the 40/64-hex OID directly (**detached HEAD**). New commits update `HEAD` directly, not any branch, risking garbage collection once you switch away.
- **`packed-refs`**: Repositories with thousands of tags/branches consolidate loose ref files into `.git/packed-refs` to avoid thousands of `open(2)`/`read(2)` syscalls. Loose refs in `.git/refs/` always override `packed-refs`.
- **Reflogs (`.git/logs/`)**: Local-only append-only logs recording every movement of `HEAD` and branch refs (e.g., `reset`, `rebase`, `checkout`). Reflogs are the primary safety net for recovering "lost" commits before `git gc` prunes unreachable objects (default expiration: 90 days for reachable, 30 days for unreachable via `gc.reflogExpireUnreachable`).

### 5.4 Network Transport Protocols (Smart HTTP & SSH)
Git uses two-phase pack negotiation:
1. **Discovery**: Client queries server refs (`git-upload-pack` for fetch/clone, `git-receive-pack` for push).
2. **Negotiation & Pack Transfer**: Client sends `want <oid>` and `have <oid>` lines so the server computes the minimal set of missing objects, generates a thin packfile on the fly, and streams it over `stdout`/HTTP body with sideband multiplexing (channel 1: pack data, channel 2: progress `stderr`, channel 3: fatal error).

### 5.5 CI/CD Execution Lifecycle & OIDC Federation
1. **Trigger & Checkout**: Runner clones repo (often shallow `--depth=1` or partial) at exact commit SHA.
2. **Container Isolation**: Each job runs in a fresh OCI container or microVM (e.g., Firecracker) with workspace mounted.
3. **OIDC Token Exchange**: Instead of storing long-lived AWS/GCP/Vault keys in CI secrets, the CI control plane signs a short-lived JWT (`sub`, `repository`, `ref`, `environment`) using its OIDC issuer key. The runner exchanges this JWT with Cloud STS/Vault for temporary scoped credentials.

---

## 6. Dependencies

| Component | Required OS / External Dependencies | Why Required |
| :--- | :--- | :--- |
| **`git` CLI** | `zlib`, `libcurl` (HTTPS), `openssl`/`gnutls`, `expat` (WebDAV), `pcre2` (regex), `openssh-client` | Object compression, HTTPS transport, TLS/crypto, regex grep, SSH transport (`ssh` subprocess). |
| **Commit/Tag Signing** | `gnupg` (`gpg`) or `openssh-client` (`ssh-keygen` ≥ 8.2) | Cryptographic signature creation and verification against trust store / `allowedSignersFile`. |
| **Git Server (SSH)** | `openssh-server`, dedicated `git` user, `git-shell` | Restricted login shell allowing only `git-upload-pack`, `git-receive-pack`, `git-upload-archive`. |
| **CI/CD Runner** | Container runtime (`docker` / `podman` / `containerd`), outbound HTTPS (443) to forge & registries, DNS | Isolated job execution, pulling build images, reporting job logs and artifacts. |
| **Docs-as-Code / IPAM** | Python/Node/Go linters (`yamllint`, `markdownlint`, `mermaid-cli` or `mkdocs`), NetBox/PostgreSQL (if dynamic IPAM) | Automated syntax validation of configs, topologies, ADRs, and prefix uniqueness checks. |

---

## 7. Command-Line Interface: `git` (13-Dimension Analysis)

### 7.1 Binary Identity
- **Executable**: `/usr/bin/git`
- **Package**: `git` (Debian/Ubuntu), `git-core` / `git` (RHEL/Rocky/Fedora)
- **Suite**: Git porcelain & plumbing command suite (e.g., `git-commit`, `git-cat-file`, `git-rev-parse`).

### 7.2 Purpose & Problem Solved
Provides both high-level **porcelain** workflows (branching, merging, rebasing, pushing) and low-level **plumbing** primitives (direct object/tree/index/ref manipulation) for distributed version control.

### 7.3 Syntax Grammar
```text
git [-C <path>] [-c <name>=<value>] [--git-dir=<path>] [--work-tree=<path>] <command> [<args>]
```
- Global flags precede `<command>` (e.g., `git -C /srv/repo status`).
- Subcommand-specific flags follow `<command>`; `--` separates options/refs from filesystem paths (e.g., `git checkout main -- file.txt`).

### 7.4 Key Options & Modifiers
- **Global**: `-C <dir>` (run as if started in `<dir>`), `-c key=val` (override config for single invocation), `--no-pager` (`-P`).
- **Inspection**: `git log --oneline --graph --decorate --all`, `git status -sb` (short + branch), `git diff --staged`, `git show <oid>`.
- **Plumbing**: `git cat-file -p <oid>` (pretty-print object), `git hash-object -w <file>` (write blob), `git rev-parse HEAD` (resolve ref to OID), `git ls-files -s` (inspect index).
- **History & Recovery**: `git reflog`, `git rebase -i <base>`, `git cherry-pick <oid>`, `git reset --soft|--mixed|--hard <target>`.

### 7.5 Input
- Positional refspecs, OIDs, paths, and patch streams via `stdin` (e.g., `git apply`, `git hash-object --stdin`).
- Environment variables: `GIT_DIR`, `GIT_WORK_TREE`, `GIT_AUTHOR_NAME`, `GIT_SSH_COMMAND`, `GIT_TRACE=1`, `GIT_TRACE_PACKET=1`.
- Configuration hierarchy: `/etc/gitconfig`, `~/.gitconfig` (or `$XDG_CONFIG_HOME/git/config`), `.git/config`.

### 7.6 Output
- `stdout`: Human-readable diffs, logs, or machine-parseable plumbing output (`--porcelain=v2`, `-z` NUL-delimited for safe scripting).
- `stderr`: Progress meters, remote server sideband messages (`remote: ...`), warnings, and fatal errors.

### 7.7 Side Effects
- Mutates `.git/objects/`, `.git/index`, `.git/refs/`, `.git/HEAD`, `.git/logs/`, and working tree files.
- `git push` mutates remote repository refs and triggers server-side hooks/CI pipelines.

### 7.8 Permissions
- Runs as unprivileged user; requires filesystem read/write on working tree and `.git/`.
- Refuse-to-run safeguard: `safe.directory` check blocks operating on repositories owned by a different UID (common when using `sudo` or shared `/srv/` mounts).

### 7.9 Exit Status
| Code | Meaning |
| :--- | :--- |
| `0` | Success (note: `git diff --exit-code` returns `0` if no differences). |
| `1` | Normal non-fatal condition in certain commands (e.g., `git diff --exit-code` found diffs, `git merge` hit conflicts, `git grep` found no match). |
| `128` | Fatal error (not a git repository, invalid ref, network/auth failure, lockfile exists, `safe.directory` violation). |
| `129` | Command-line syntax/usage error. |

### 7.10 Verification
- `git fsck --full`: Validates cryptographic hashes and DAG reachability of all objects.
- `git rev-parse --verify <ref>`: Confirms ref resolves to a valid object.
- `git log --show-signature -1`: Verifies GPG/SSH commit signature.

### 7.11 Error Diagnosis
| Error Message | Root Cause & Resolution |
| :--- | :--- |
| `fatal: not a git repository (or any of the parent directories): .git` | CWD is outside a repo or `GIT_DIR` is unset. |
| `fatal: detected dubious ownership in repository at '...'` | UID mismatch with `.git/` owner; fix ownership (`chown`) or explicitly trust with `git config --global --add safe.directory <path>`. |
| `error: failed to push some refs to '...' (non-fast-forward)` | Remote branch has commits not in local branch; `git fetch` and `git rebase` or `git merge` before pushing. |
| `fatal: Unable to create '.../.git/index.lock': File exists.` | Concurrent git process running or crashed process left stale lock; verify no `git` PID is active, then remove `index.lock`. |

### 7.12 Discovery
- `git help <cmd>` or `man git-<cmd>` (e.g., `man git-rebase`, `man gitcore-tutorial`, `man gitrepository-layout`).
- `git <cmd> -h` (concise synopsis), `apropos git`.

### 7.13 Distribution / Version Notes
- **Debian/Ubuntu**: `git` package installs full suite; `safe.directory` enforcement backported to security updates; default branch may still warn unless `init.defaultBranch` is set.
- **RHEL/Rocky 8/9**: `git` or `git-core` (minimal, excludes `git-svn`/`gitk`). Older RHEL 8 Git (2.31/2.39) lacks newer features like SSH signing (requires Git ≥ 2.34) or `merge.conflictStyle = zdiff3` (Git ≥ 2.35).

---

## 8. Configuration Language

### 8.1 `.gitconfig` (Git Configuration Format)
- **Purpose & Parser**: Parsed on every `git` invocation by Git's internal `config.c` INI-style parser.
- **Lexical & Syntactic Structure**:
  - Sections: `[section]` or `[section "subsection"]` (section names are case-insensitive; subsection names are case-sensitive).
  - Key-value pairs: `key = value` (keys are case-insensitive; whitespace around `=` ignored).
  - Comments: `#` or `;` to end of line.
  - Quoting: Double quotes `"..."` preserve leading/trailing spaces and support escapes (`\"`, `\\`, `\n`).
- **Data Types**: Strings, Booleans (`true`/`false`, `yes`/`no`, `1`/`0`, or valueless key = `true`), Integers with optional SI suffixes (`k`, `m`, `g` for 1024-based sizes, e.g., `pack.windowMemory = 256m`), Paths (`~/` expanded).
- **Scope & Precedence** (lowest to highest):
  1. System: `/etc/gitconfig` (`--system`)
  2. Global: `~/.gitconfig` or `$XDG_CONFIG_HOME/git/config` (`--global`)
  3. Local: `.git/config` (`--local`)
  4. Worktree: `.git/config.worktree` (`--worktree`, if `extensions.worktreeConfig = true`)
  5. Environment / CLI: `GIT_CONFIG_PARAMETERS` / `git -c key=val`
  *(Last value wins for single-valued keys; multi-valued keys like `remote.origin.fetch` or `safe.directory` accumulate.)*
- **Conditional Includes**:
  ```ini
  [includeIf "gitdir:~/work/"]
      path = ~/.gitconfig-work
  ```
- **Validation & Error Behavior**: `git config --list --show-origin --show-scope` inspects effective values. Syntax errors in any config file cause **fail-closed** abort with exit code `128` (`fatal: bad config line N in file ...`).

### 8.2 GitHub Actions Workflow YAML (`.github/workflows/*.yml`)
- **Purpose & Parser**: Parsed by the GitHub Actions workflow engine (YAML 1.2 subset + `${{ ... }}` expression evaluator) on webhook event receipt.
- **Lexical & Syntactic Structure**: Indentation-sensitive (2 spaces standard, tabs forbidden), mappings (`key: value`), sequences (`- item`), comments (`#`).
- **Data Types & Primitives**:
  - Strings, booleans, numbers, arrays, objects.
  - **Expressions**: `${{ github.ref == 'refs/heads/main' }}`, `${{ secrets.DEPLOY_KEY }}`, `${{ needs.build.outputs.digest }}`.
- **Scope & Inheritance**:
  - Top-level `env:` and `permissions:` apply to all jobs unless overridden at `jobs.<id>.env` or `jobs.<id>.steps[n].env`.
  - `defaults.run.shell` and `working-directory` inherit downward.
- **Validation Tools**: `actionlint` (static YAML + expression + shellcheck linter), `yamllint`, `act` (local runner).
- **Error Behavior**: Invalid YAML or unparseable expressions **fail-closed** immediately at workflow dispatch before any runner is allocated.

```yaml
name: CI Pipeline
on:
  pull_request:
    branches: [main]
  push:
    branches: [main]

permissions:
  contents: read
  id-token: write   # Required for OIDC federation

jobs:
  validate:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v4
      - name: Lint YAML & Markdown
        run: |
          yamllint -s .
          actionlint
```

---

## 9. Installation and Implementation

### 9.1 Package Installation (Debian/Ubuntu vs. RHEL-Family)
**Debian / Ubuntu**:
```bash
sudo apt update
sudo apt install -y git gnupg openssh-client yamllint
```
**RHEL / Rocky / AlmaLinux**:
```bash
sudo dnf install -y git-core gnupg2 openssh-clients yamllint
```

### 9.2 Manual Bare Git Server Setup over SSH (No Forge Required)
Understanding how a Git server works under the hood removes the "black box" of GitHub/GitLab:
1. Create a dedicated system user with `git-shell` so SSH users cannot open an interactive shell:
   ```bash
   sudo useradd -r -m -d /srv/git -s "$(command -v git-shell)" git
   sudo install -d -m 0700 -o git -g git /srv/git/.ssh
   sudo touch /srv/git/.ssh/authorized_keys
   sudo chmod 0600 /srv/git/.ssh/authorized_keys
   sudo chown git:git /srv/git/.ssh/authorized_keys
   ```
2. Restrict SSH keys in `/srv/git/.ssh/authorized_keys` to disable port forwarding/PTY:
   ```text
   no-port-forwarding,no-X11-forwarding,no-agent-forwarding,no-pty ssh-ed25519 AAAA... alice@workstation
   ```
3. Initialize a bare repository (no working tree, shared group permissions if needed):
   ```bash
   sudo -u git git init --bare --initial-branch=main /srv/git/infra-ops.git
   ```
4. Enforce server-side policy via `.git/hooks/pre-receive` (executable `0755`, owned by `git:git`) to reject force-pushes to `main` or unsigned commits.

### 9.3 Standard Engineering Operations Repository Layout
```text
infra-ops/
├── .github/workflows/ci.yml      # Automated lint, IPAM validation, ADR check
├── docs/
│   ├── adr/
│   │   ├── 0000-adr-template.md
│   │   └── 0001-use-wireguard-site-to-site.md
│   ├── topology/
│   │   └── core-network.mmd      # Mermaid source rendered in CI/MkDocs
│   ├── runbooks/
│   │   └── rb-001-bgp-failover.md
│   └── postmortems/
│       └── 2026-11-15-dns-outage.md
└── ipam/
    └── prefixes.yaml             # Authoritative CIDR allocations
```

---

## 10. Verification and Validation

| Target | Verification Command | Expected Passing Output |
| :--- | :--- | :--- |
| **Git Object Integrity** | `git fsck --full --strict` | Exit `0`, no `missing`, `corrupt`, or `dangling` errors of concern. |
| **Commit Signature (SSH/GPG)** | `git log --show-signature -1` | `Good "git" signature for <email> with ED25519 key SHA256:...` |
| **Effective Config & Precedence** | `git config --list --show-origin` | Shows exact file and value for `user.name`, `gpg.format`, `pull.rebase`. |
| **GitHub Actions Syntax** | `actionlint` | Exit `0`, zero stdout errors. |
| **IPAM Prefix Overlap Check** | `python3 scripts/validate_ipam.py ipam/prefixes.yaml` | Exit `0`, `Checked N prefixes across M VRFs: 0 overlaps`. |
| **Bare Repo SSH Access** | `ssh -T git@git.internal` | `fatal: Interactive git shell is not enabled.` (proves `git-shell` restriction works). |

---

## 11. Troubleshooting

### 11.1 10-Step Structured Engineering Diagnostic Method
1. **Define the Symptom**: Distinguish local working-tree state vs. index vs. local refs vs. remote/CI state.
2. **Preserve Evidence**: Before running destructive commands (`reset --hard`, `gc`), inspect `git status` and `git reflog` or tar `.git/`.
3. **Check Identity & Environment**: Verify `pwd`, `id`, `env | grep GIT_`, and `git rev-parse --show-toplevel`.
4. **Inspect Refs & `HEAD`**: `cat .git/HEAD` and `git show-ref`.
5. **Inspect Index & Working Tree**: `git status --porcelain=v2`, `git ls-files -u` (unmerged conflict stages).
6. **Verify Object Store**: `git fsck --full`.
7. **Trace Transport / Auth**: `GIT_TRACE=1 GIT_TRACE_PACKET=1 GIT_SSH_COMMAND="ssh -vvv" git fetch`.
8. **Inspect CI Runner Context**: Check runner OS, exact commit SHA checked out, OIDC claims, and `env` masking.
9. **Isolate Root Cause**: Reproduce minimally (e.g., `git diff` against merge base `git merge-base HEAD origin/main`).
10. **Remediate & Verify**: Apply minimal fix, confirm with `git fsck` / CI re-run, and document if systemic.

### 11.2 Common Failure Modes & Root-Cause Resolution

#### Failure Mode 1: Detached `HEAD` with "Lost" Commits
- **Symptom**: `HEAD detached at a1b2c3d`; after `git checkout main`, recent commits seem gone.
- **Root Cause**: Commits were created while `HEAD` pointed to a raw OID rather than a branch ref.
- **Resolution**:
  ```bash
  git reflog -n 10                 # Locate the OID of the last commit made in detached state
  git branch recover-work <oid>    # Anchor it to a branch ref
  git checkout recover-work
  ```

#### Failure Mode 2: Rebase / Merge Conflicts
- **Symptom**: `CONFLICT (content): Merge conflict in ipam/prefixes.yaml`.
- **Root Cause**: Both branches modified overlapping lines since the merge base.
- **Diagnostic & Resolution**:
  1. Enable `zdiff3` conflict style (`git config --global merge.conflictStyle zdiff3`) so you see `<<<<<<<` (ours), `|||||||` (common base), `=======`, `>>>>>>>` (theirs).
  2. Inspect unmerged stages: `git ls-files -u` (stage 1 = base, stage 2 = ours, stage 3 = theirs).
  3. Edit file, remove markers, validate syntax (`yamllint`), then `git add <file>` and `git rebase --continue` (or `git commit` for merge).

#### Failure Mode 3: Corrupted Ref or Stale Lockfile
- **Symptom**: `error: cannot lock ref 'refs/heads/main': unable to resolve reference` or `index.lock: File exists`.
- **Root Cause**: Power loss or killed process truncated a ref file (0 bytes) or left a lockfile.
- **Resolution**:
  - Verify no active `git` process (`ps aux | grep git`).
  - If a ref file is 0 bytes, check `.git/logs/refs/heads/main` for the last known valid OID, verify it with `git cat-file -t <oid>`, and restore via `git update-ref refs/heads/main <oid>`.

#### Failure Mode 4: CI/CD Pipeline OIDC / Runner Failure
- **Symptom**: `Error: Not authorized to perform sts:AssumeRoleWithWebIdentity` in CI.
- **Root Cause**: Cloud IAM trust policy `sub` condition expects `repo:org/app:ref:refs/heads/main`, but job ran on a `pull_request` (`refs/pull/42/merge`) or `environment: production` (`environment:production`).
- **Resolution**: Inspect decoded JWT claims in debug output and align the IAM trust policy `sub` / `aud` conditions with least privilege.

---

## 12. Security

- **Cryptographic Commit & Tag Signing**: Unsigned commits allow anyone with push access (or a compromised CI token) to spoof `Author: Linus Torvalds`. Enforce SSH (`gpg.format = ssh`, `user.signingkey = ~/.ssh/id_ed25519.pub`) or GPG signing with `commit.gpgsign = true` and `tag.gpgsign = true`, paired with branch protection requiring verified signatures.
- **Branch Protection & Least Privilege**: Disallow force-pushes and direct pushes to `main`. Require PR reviews from `CODEOWNERS` and passing status checks.
- **Secrets Management**: Never commit credentials, `.env` files, or private keys. Run pre-commit/CI secret scanners (`gitleaks`, `trufflehog`). If a secret is committed, **revoke and rotate it immediately**—rewriting Git history with `git filter-repo` does not un-expose a secret already fetched by clones or caches.
- **CI/CD Supply Chain Hardening (SLSA)**:
  - Pin third-party actions by **full commit SHA** (`actions/checkout@b4ffde65...`), never mutable tags (`@v4`), to prevent upstream tag-hijacking attacks.
  - Set top-level `permissions: read-all` or `permissions: {}` and grant only minimum job-level permissions (`id-token: write`).
  - Isolate self-hosted runners: **never** run untrusted fork PRs on persistent self-hosted runners that hold network access to internal infrastructure.
- **Git `safe.directory` (CVE-2022-24765)**: Prevents malicious `.git/config` files in shared directories from executing arbitrary `core.fsmonitor` or `core.sshCommand` binaries when another user runs `git status`.

---

## 13. Advanced Engineering

### 13.1 Monorepo Scaling: Partial Clones, Sparse Checkout & Commit Graph
For multi-gigabyte repositories:
- **Blobless Clone**: `git clone --filter=blob:none <url>` downloads all commits and trees (full history/blame/log works) and fetches blobs on demand.
- **Sparse Checkout**: `git sparse-checkout init --cone && git sparse-checkout set ipam/ docs/` materializes only required directories in the working tree.
- **Commit Graph & Maintenance**: `git maintenance start` schedules background `commit-graph`, `prefetch`, and `incremental-repack` tasks, keeping `git log --graph` sub-second.

### 13.2 Precision Forensics: `git bisect` and `git worktree`
- **`git bisect`**: Binary search over the commit DAG (`O(log N)`) to pinpoint the exact commit that introduced a regression. Can be fully automated: `git bisect run ./test-regression.sh`.
- **`git worktree add ../hotfix main`**: Checks out a second branch into a separate directory sharing the same `.git/objects/`, avoiding `git stash` thrashing during urgent incidents.

### 13.3 Engineering Operations at Scale
- **Architecture Decision Records (ADRs)**: Stored in `docs/adr/NNNN-title.md`. Statuses: `Proposed` → `Accepted` → `Deprecated` / `Superseded by ADR-XXXX`. Accepted ADRs are **immutable**; new decisions create a new ADR rather than rewriting history.
- **Change Management**: Categorize changes by blast radius (Standard/Low-risk auto-approved via CI; Normal peer-reviewed PR; Emergency expedited with post-incident PR reconciliation).
- **Blameless Postmortems**: Triggered automatically for SEV1/SEV2 incidents or SLO error-budget burns. Structure:
  1. Summary & Impact (duration, affected users/SLOs)
  2. Timeline (UTC timestamps from logs, alerts, Git commits)
  3. Root & Contributing Factors (technical, process, observability)
  4. What Went Well / What Went Poorly
  5. Action Items (concrete engineering tasks with Jira/Git issue IDs, owners, and due dates—never "be more careful").

---

## 14. Practical Laboratories

### Lab 1: Git Internals, Object Recovery, and Rebase Conflict Resolution

1. **Learning Objective**: Construct Git objects manually with plumbing commands, diagnose and recover from a detached `HEAD` and corrupted ref, and resolve a 3-way rebase conflict using `zdiff3`.
2. **Required Knowledge**: Linux shell, basic Git commits/branches.
3. **Required Environment**: Local Linux host or container with `git` ≥ 2.35, `zlib`/Python 3.
4. **Topology**: Local sandbox directory `/tmp/sea-git-lab` (repo `upstream.git` bare + `work/` clone).
5. **Addressing & Naming Plan**: Branches `main`, `feat/ipam-update`; tag `v1.0.0`.
6. **Initial Conditions**:
   ```bash
   rm -rf /tmp/sea-git-lab && mkdir -p /tmp/sea-git-lab
   git init --bare --initial-branch=main /tmp/sea-git-lab/upstream.git
   git clone /tmp/sea-git-lab/upstream.git /tmp/sea-git-lab/work
   cd /tmp/sea-git-lab/work
   git config user.name "SEA Engineer"
   git config user.email "eng@sea.local"
   git config merge.conflictStyle zdiff3
   ```
7. **Tasks**:
   - **Task A (Plumbing)**: Create a file `hello.txt` with `printf "hello\n" > hello.txt`. Hash and write it via `git hash-object -w hello.txt`, inspect it with `git cat-file -t` and `git cat-file -p`, then verify the raw zlib header in Python (`zlib.decompress(...)`). Stage and commit it, then push to `origin main`.
   - **Task B (Conflict & Rebase)**: Create `feat/ipam-update`, modify `hello.txt` to `"hello v2-feat\n"`, commit. Switch to `main`, modify `hello.txt` to `"hello v2-main\n"`, commit. Switch to `feat/ipam-update` and run `git rebase main`. Resolve the conflict keeping both lines, `git add hello.txt`, `git rebase --continue`.
   - **Task C (Fault Injection & Recovery)**: Inject Fault 1 & Fault 2 below and recover without data loss.
8. **Expected Behavior**: Linear history on `feat/ipam-update` atop `main`; recovered branch points to the exact orphaned commit OID.
9. **Verification Commands & Expected Outputs**:
   - `git log --oneline --graph --all` shows linear commit chain.
   - `git fsck --full` exits `0` with no errors.
10. **Failure Scenarios (Deliberate Fault Injection)**:
    - **Fault 1 (Detached HEAD Loss)**: Run `git checkout HEAD~1`, create a new commit `"critical hotfix"`, then run `git checkout main`. The commit is now unreachable from any branch.
    - **Fault 2 (Zeroed Ref)**: Truncate `.git/refs/heads/feat/ipam-update` (`: > .git/refs/heads/feat/ipam-update`). `git status` / `git log` fails on that ref.
11. **Systematic Troubleshooting Guide**:
    - For Fault 1: Run `git reflog`, identify the `"critical hotfix"` OID, create `git branch hotfix <oid>`, verify with `git log hotfix`.
    - For Fault 2: Inspect `.git/logs/refs/heads/feat/ipam-update` to find the last valid OID, verify object existence via `git cat-file -t <oid>`, restore via `git update-ref refs/heads/feat/ipam-update <oid>`.
12. **Cleanup and Recovery**: `rm -rf /tmp/sea-git-lab`.
13. **Further Experiments**: Initialize a SHA-256 repository (`git init --object-format=sha256`) and compare `.git/objects/` directory structure and OID lengths.

### Lab 2: Docs-as-Code Validation Pipeline (IPAM, ADR, and Mermaid Topology)

1. **Learning Objective**: Build a Git-backed Engineering Operations repository with automated IPAM overlap validation, ADR formatting, and CI workflow linting.
2. **Required Knowledge**: YAML, Python basics, CIDR subnetting, Markdown.
3. **Required Environment**: Linux host with `git`, `python3`, `yamllint` (optional: `actionlint`).
4. **Topology**: Single local Git repo `/tmp/sea-ops-lab` with `pre-commit` hook simulating CI checks.
5. **Addressing & Naming Plan**: `VRF: prod` (`10.10.0.0/16` split into `10.10.1.0/24` web, `10.10.2.0/24` db).
6. **Initial Conditions**: Initialize `/tmp/sea-ops-lab`, create `ipam/prefixes.yaml`, `docs/adr/0001-vlan-segmentation.md`, and `docs/topology/net.mmd`.
7. **Tasks**:
   - Write a Python validator `scripts/validate_ipam.py` using stdlib `ipaddress.ip_network()` that groups prefixes by `vrf` and fails (exit `1`) if any two prefixes in the same VRF overlap (`a.overlaps(b)`).
   - Install it as `.git/hooks/pre-commit` (`chmod +x`).
   - Commit valid IPAM, ADR, and Mermaid topology.
8. **Expected Behavior**: Valid commits succeed; overlapping CIDR allocations are blocked before entering history.
9. **Verification Commands & Expected Outputs**: `python3 scripts/validate_ipam.py ipam/prefixes.yaml` exits `0`.
10. **Failure Scenarios (Deliberate Fault Injection)**:
    - Add `10.10.1.128/25` under `VRF: prod` in `ipam/prefixes.yaml` and attempt `git commit`.
11. **Systematic Troubleshooting Guide**: Observe pre-commit rejection (`Overlap detected: 10.10.1.0/24 and 10.10.1.128/25 in VRF prod`), allocate non-overlapping `10.10.3.0/24`, re-stage and commit.
12. **Cleanup and Recovery**: `rm -rf /tmp/sea-ops-lab`.
13. **Further Experiments**: Add a GitHub Actions workflow `.github/workflows/ops-ci.yml` with `permissions: read-all` and validate it with `actionlint`.

---

## 15. Assessment (Competency Levels 1–5)

| Level | Assessment Task & Modality | Passing Standard |
| :--- | :--- | :--- |
| **1 — Fundamental** | **Oral/Written Defense**: Explain the difference between a Git `blob`, `tree`, and `commit`, and why a branch is only a 41-byte pointer. Define IPAM, ADR, and blameless postmortem. | Accurate explanation without notes; correctly traces how changing 1 byte in a file changes the commit OID. |
| **2 — Operational** | **CLI & Man-Page Discovery**: Using only `man git-config` and `man git-log`, configure `zdiff3` conflict style locally and format a log showing commit signatures and graph. | Commands work cleanly; learner locates flags from local `man` pages rather than guessing. |
| **3 — Professional** | **Practical & Config Audit**: Set up SSH commit signing (`gpg.format = ssh`), resolve a 3-way rebase conflict, and audit a `.github/workflows/ci.yml` for overly broad `permissions` or unpinned actions. | Verified signed commit (`git log --show-signature`), clean linear history, all CI security flaws identified. |
| **4 — Advanced** | **Fault-Injection Troubleshooting**: Given a repository with a detached `HEAD` orphaned commit, a corrupted `.git/refs/heads/*` file, and a failing OIDC CI job, recover all data and fix the pipeline. | Zero data loss, `git fsck --full` passes, root cause of OIDC `sub` mismatch explained. |
| **5 — Independent** | **Architecture & Ops Project**: Design a multi-environment GitOps + Docs-as-Code repository (monorepo vs. polyrepo ADR, VRF-aware IPAM schema, Mermaid topology, SEV1 runbook, and blameless postmortem template) and defend trade-offs. | Cohesive, self-consistent architecture with automated CI validation and defensible security/scaling trade-offs. |

---

## 16. References

- **Git Official Documentation & Man-Pages**:
  - `git(1)`, `gitcore-tutorial(7)`, `gitrepository-layout(5)`, `git-config(1)`, `gitformat-pack(5)`, `gitformat-index(5)` — [https://git-scm.com/docs](https://git-scm.com/docs)
  - Chacon, S., & Straub, B. *Pro Git* (2nd ed.), Chapter 10: *Git Internals* — [https://git-scm.com/book/en/v2/Git-Internals-Git-Objects](https://git-scm.com/book/en/v2/Git-Internals-Git-Objects)
- **Standards & RFCs**:
  - RFC 6234: *US Secure Hash Algorithms (SHA and SHA-based HMAC and HKDF)* (SHA-1 and SHA-256 definitions)
  - RFC 4880: *OpenPGP Message Format* (GPG commit/tag signing)
  - RFC 4251 & RFC 8709: *The Secure Shell (SSH) Protocol Architecture* & *Ed25519 and Ed448 Public Key Algorithms for SSH*
  - RFC 4632: *Classless Inter-domain Routing (CIDR)* (IPAM prefix allocation foundation)
- **CI/CD, GitOps & Supply Chain Security**:
  - GitHub Actions Documentation (Workflows, Expressions, OIDC) — [https://docs.github.com/en/actions](https://docs.github.com/en/actions)
  - GitLab CI/CD Documentation — [https://docs.gitlab.com/ee/ci/](https://docs.gitlab.com/ee/ci/)
  - OpenGitOps Principles — [https://opengitops.dev/](https://opengitops.dev/)
  - SLSA (Supply-chain Levels for Software Artifacts) Specification — [https://slsa.dev/](https://slsa.dev/)
- **Engineering Operations**:
  - Architecture Decision Records (ADR / MADR) — [https://adr.github.io/](https://adr.github.io/)
  - Beyer, B., et al. *Site Reliability Engineering* (Google), Chapter 15: *Postmortem Culture: Learning from Failure* — [https://sre.google/sre-book/postmortem-culture/](https://sre.google/sre-book/postmortem-culture/)
