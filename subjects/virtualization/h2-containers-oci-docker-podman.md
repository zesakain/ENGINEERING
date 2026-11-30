# H2: Containers, OCI, Docker, and Podman

**Domain**: H — Virtualization and Containers  
**Module ID**: H2  
**Status**: Complete  
**Prerequisites**: Linux Process Model & Syscalls, Linux Filesystems (`overlayfs`, VFS), Linux Networking (`veth`, bridges, NAT)

---

## 1. Introduction and Problem Definition

### 1.1 Containers Are Processes, Not Lightweight VMs
A Linux container is **not** a virtual machine. It has no hypervisor, no emulated BIOS, no virtual hardware, and no guest kernel. A container is simply one or more **standard Linux processes** running directly on the host kernel, isolated from the rest of the system by kernel-enforced visibility boundaries (**namespaces**), resource quotas (**cgroups v2**), and privilege restrictions (**capabilities**, **seccomp**, **LSMs**), packaged with a portable root filesystem (**OCI image**).

Because there is only one kernel, container startup takes milliseconds (`fork` + `execve`) and memory overhead is near zero. However, sharing the host kernel means:
- You cannot run a Windows kernel container on a Linux host kernel without a VM boundary.
- A kernel vulnerability (e.g., dirty pipe, eBPF/netfilter bug) affects the shared kernel across all containers on that host.

### 1.2 The Problem Solved
Before containers, deploying applications across environments suffered from **"works on my machine"** drift: shared library mismatches (`glibc`, OpenSSL), conflicting Python/Node runtimes, and mutable host configurations. Containers solve this by bundling the application binary and its entire user-space dependency tree into an immutable, content-addressable OCI image while isolating runtime state.

### 1.3 Engineering Trade-off: Podman (Daemonless/Rootless) vs. Docker (`dockerd`)
| Dimension | Podman (`libpod` + `crun`) | Docker (`dockerd` + `containerd`) |
| :--- | :--- | :--- |
| **Process Model** | **Daemonless**: `fork`/`exec` per container (`conmon` monitor) | **Daemonful**: persistent root-owned `dockerd` + `containerd` |
| **Rootless Security** | First-class default via `user` namespaces & `pasta` | Optional (`dockerd-rootless.sh`); standard install gives `docker` group root-equivalent access |
| **Systemd Integration** | Native (`Quadlet` `.container` units managed by `systemd`) | `dockerd` manages restart policies independently of `systemd` |
| **Ecosystem & Compose** | OCI-compatible; `podman compose` or `podman kube play` | De facto CI/desktop standard; mature `docker compose` & BuildKit |

---

## 2. History and Terminology

### 2.1 Evolution
- **1979 — `chroot` (Unix V7)**: Changed a process's perceived root directory (`/`), but did not isolate PIDs, network, or IPC.
- **2000 — FreeBSD Jails / 2005 — Solaris Zones**: Early OS-level virtualization with process/network isolation.
- **2006–2008 — Linux `cgroups` & `namespaces`**: Google contributed process containers (renamed *control groups*), and IBM/OpenVZ/Eric Biederman implemented kernel namespaces (`mnt`, `uts`, `ipc`, `pid`, `net`, `user`), enabling **LXC** (Linux Containers).
- **2013 — Docker**: Popularized containers by combining LXC (later `libcontainer`/`runc`) with **layered union filesystems** (`AUFS`, later `overlayfs`), a declarative `Dockerfile`, and a centralized **registry** distribution model.
- **2015 — OCI (Open Container Initiative)**: Standardized the **Runtime Specification** (`runc`), **Image Specification**, and **Distribution Specification** so containers are vendor-neutral.
- **2018–present — Podman & `cgroups v2`**: Red Hat introduced **Podman** as a daemonless, rootless-first alternative to Docker's root-owned `dockerd` daemon, alongside `cgroups v2` (unified hierarchy) in Linux 4.5+.

### 2.2 Container Isolation and OCI Architecture
Containers are not emulated virtual machines; they are ordinary Linux processes governed by kernel isolation primitives and open packaging standards:
- **Open Container Initiative (`OCI`) Image**: An immutable, content-addressable archive consisting of ordered tar layers (representing filesystem diffs), an execution configuration JSON document, and a cryptographic SHA-256 manifest.
- **Low-Level OCI Runtime (`runc` / `crun`)**: A lightweight binary implementing the OCI Runtime Specification. It consumes an unpacked filesystem bundle (`config.json` + `rootfs/`), executes the underlying kernel syscalls (`clone`, `unshare`, `pivot_root`), configures namespaces and cgroups, and invokes `execve()` to launch the target process.
- **Container Runtime Interface (`CRI`)**: A standardized `gRPC` interface allowing container orchestrators (such as the Kubernetes `kubelet`) to manage lifecycle operations across high-level runtimes (`containerd`, `CRI-O`) without vendor lock-in.
- **Rootless Container Execution**: A security paradigm allowing unprivileged host users to launch containers without root access or a root daemon. By combining user namespaces (`CLONE_NEWUSER`) with subordinate UID/GID mappings (`/etc/subuid`, `/etc/subgid`), root inside the container maps to an unprivileged UID on the host, preventing host takeover upon container escape.

---

## 3. Fundamentals

### 3.1 Linux Namespaces (What a Process Can *See*)
Namespaces partition global kernel resources so a process inside a namespace sees its own isolated instance:

| Namespace | Flag (`clone(2)`) | Isolates | Kernel File (`/proc/<pid>/ns/`) |
| :--- | :--- | :--- | :--- |
| **Mount** | `CLONE_NEWNS` | Mount points and filesystem hierarchy (`pivot_root`) | `mnt` |
| **PID** | `CLONE_NEWPID` | Process IDs (container gets its own PID 1) | `pid` |
| **Network** | `CLONE_NEWNET` | NICs, IP addresses, routing tables, `nftables`, sockets | `net` |
| **IPC** | `CLONE_NEWIPC` | System V IPC, POSIX message queues, shared memory | `ipc` |
| **UTS** | `CLONE_NEWUTS` | Hostname and NIS domain name | `uts` |
| **User** | `CLONE_NEWUSER` | UID/GIDs and capabilities (root inside = unprivileged outside) | `user` |
| **Cgroup** | `CLONE_NEWCGROUP` | Virtualizes `/proc/self/cgroup` view | `cgroup` |
| **Time** | `CLONE_NEWTIME` | `CLOCK_MONOTONIC` / `CLOCK_BOOTTIME` offsets (Linux 5.6+) | `time` |

### 3.2 Control Groups v2 (What a Process Can *Use*)
While namespaces control visibility, **cgroups v2** (mounted at `/sys/fs/cgroup` in unified mode) enforces resource limits and accounting across a tree of processes:
- **CPU**: `cpu.max` (e.g., `50000 100000` = 50% of 1 core), `cpu.weight` (relative shares, 1–10000).
- **Memory**: `memory.high` (throttles/reclaims), `memory.max` (hard limit; triggers in-cgroup OOM killer if exceeded), `memory.swap.max`.
- **PIDs**: `pids.max` (prevents fork bombs).
- **I/O**: `io.max` (read/write BPS and IOPS limits per block device `major:minor`).

### 3.3 `overlayfs` Image Layers
- **Problem**: If 20 containers all start from `debian:12` (80 MB), copying `debian:12` 20 times wastes 1.6 GB of disk and slows startup.
- **Mental Model**: `overlayfs` is a **union filesystem** that stacks read-only image layers (`lowerdir`) underneath a single thin per-container writable layer (`upperdir`), presenting a unified directory tree (`merged`).
- **Mechanism**:
  - **`lowerdir`**: One or more read-only image layers (e.g., `base_os:runtime_deps:app_code`).
  - **`upperdir`**: Single writable layer for the running container.
  - **`workdir`**: Empty scratch directory on the same filesystem as `upperdir` for atomic operations.
  - **`merged`**: Unified mount point exposed as the container's `/`.
- **Minimal Example (Copy-up & Whiteout)**:
  1. Container reads `/etc/nginx/nginx.conf` → served directly from `lowerdir` (zero extra disk).
  2. Container appends a line to `/etc/nginx/nginx.conf` → `overlayfs` performs **copy-up**, copying the *entire* file into `upperdir` before modifying it (`lowerdir` stays immutable).
  3. Container runs `rm /usr/bin/curl` → `overlayfs` creates a **whiteout** file (character device `0/0`) in `upperdir` masking `/usr/bin/curl` in `lowerdir`.
- **Failure Mode (Image Bloat)**: Running `RUN apt-get install ...` in Layer 1 and `RUN rm -rf /var/lib/apt/lists/*` in Layer 2 does **not** shrink the OCI image—Layer 1 still holds the deleted bytes, and Layer 2 merely adds whiteouts! Always clean caches in the *same* `RUN` instruction.

---

## 4. Architecture

### 4.1 Docker vs. Podman Architecture
```mermaid
flowchart LR
    subgraph Docker["Docker (Daemonful Model)"]
        DCLI["docker CLI"] -->|REST over Unix Socket| DOCKERD["dockerd (root)"]
        DOCKERD -->|gRPC| CONTAINERD["containerd"]
        CONTAINERD -->|Spawn| SHIM["containerd-shim-runc-v2"]
        SHIM -->|Exec| RUNC1["runc (exits after start)"]
        SHIM -->|Monitors| C1["Container Process"]
    end

    subgraph Podman["Podman (Daemonless Model)"]
        PCLI["podman CLI (user or root)"] -->|Fork/Exec| CONMON["conmon (tiny C monitor)"]
        PCLI -->|Exec| CRUN["crun / runc (exits after start)"]
        CRUN -->|Spawns| C2["Container Process"]
        CONMON -.->|Holds PTY & Exit Code| C2
    end
```

### 4.2 Key Architectural Differences
- **Docker**: Relies on a persistent root-owned `dockerd` daemon (single point of failure if restarted, though `live-restore` mitigates it). All `docker` CLI commands are HTTP requests to `/var/run/docker.sock`—meaning anyone with access to `docker.sock` effectively has **root** on the host.
- **Podman**: **Daemonless** (`fork/exec` model). Each container is monitored by a lightweight `conmon` process (~2 MB RAM), integrates natively with `systemd` (`Quadlet` `.container` units), and supports **rootless** containers out of the box without a privileged daemon.

---

## 5. Internal Mechanisms

### 5.1 Container Creation Syscall Sequence
When `runc` or `crun` starts a container from an OCI bundle (`config.json` + `rootfs/`):
1. Reads `config.json` (namespaces, mounts, cgroup path, capabilities, seccomp BPF profile, `args`).
2. Writes the container PID into `/sys/fs/cgroup/<slice>/<container>/cgroup.procs` so limits apply *before* user code runs.
3. Calls `clone(CLONE_NEWPID | CLONE_NEWNS | CLONE_NEWNET | CLONE_NEWIPC | CLONE_NEWUTS | ...)` to create the isolated child.
4. Child configures `uid_map`/`gid_map` (if `CLONE_NEWUSER`), mounts `/proc`, `/sys`, `/dev`, and executes **`pivot_root(new_root, put_old)`** + `umount2(put_old, MNT_DETACH)` so the host filesystem is completely unreachable.
5. Drops bounding capabilities (`prctl(PR_CAPBSET_DROP)`), loads the **seccomp-BPF** syscall filter (`seccomp(SECCOMP_SET_MODE_FILTER)`), sets `NO_NEW_PRIVS`, and calls `execve()` on the container `ENTRYPOINT`/`CMD`.
6. `runc`/`crun` exits; `conmon` (Podman) or `containerd-shim` (Docker) remains as the parent/subreaper holding stdio pipes and recording the exit code.

### 5.2 Rootless Networking (`slirp4netns` / `pasta`)
An unprivileged user cannot create a `veth` pair in the host root network namespace or attach to `docker0`. Rootless Podman solves this by creating a `user` + `net` namespace and running **`pasta`** (Podman 5.0+) or **`slirp4netns`** in user space: it attaches a `tap` device inside the container's `net` namespace and translates L2/L3 packets into standard unprivileged `socket()`/`connect()`/`bind()` syscalls in the host namespace.

---

## 6. Dependencies

| Dependency | Component | Why Required |
| :--- | :--- | :--- |
| **Linux Kernel >= 5.x** | `overlayfs`, `cgroups v2`, `namespaces`, `seccomp` | Provides all isolation, resource control, and union filesystem primitives. |
| **OCI Runtime** | `crun` (C, default in Podman) or `runc` (Go, Docker) | Translates OCI `config.json` into kernel syscalls. |
| **`uidmap` (`newuidmap`/`newgidmap`)** | `shadow-utils` / `uidmap` package + `/etc/subuid`, `/etc/subgid` | Grants unprivileged users a subordinate UID/GID range (e.g., `100000:65536`) for rootless `user` namespaces. |
| **Rootless Network Stack** | `passt` (`pasta`) or `slirp4netns` | Provides TCP/UDP/ICMP connectivity without `CAP_NET_ADMIN` in the host namespace. |
| **CNI / Netavark** | `netavark` + `aardvark-dns` (Podman) or `dockerd` bridge | Manages rootful bridge `veth` pairs, IPAM, and container DNS resolution. |

---

## 7. Command-Line Interface (13-Dimension Reference + 10-Part Pedagogy)

### 7.1 `podman`

#### 13-Dimension Quick Reference
1. **Binary identity**: `/usr/bin/podman`, provided by the `podman` package (Go binary using `libpod`).
2. **Purpose & problem solved**: Daemonless, rootless-capable CLI for building, running, and managing OCI containers and Kubernetes-compatible Pods.
3. **Syntax grammar**: `podman [global-options] <subcommand> [options] [target]` (e.g., `podman run -d --name web -p 8080:80 nginx:alpine`).
4. **Options & modifiers**:
   - `-d` (detach), `-it` (interactive TTY), `--rm` (auto-remove on exit).
   - `--cpus`, `-m` / `--memory`, `--pids-limit`: cgroup v2 resource constraints.
   - `-v host:container[:Z]`: bind mount (`:Z` applies private SELinux label).
   - `--userns=keep-id`: maps host UID directly to same UID inside rootless container.
5. **Input**: CLI flags, `Containerfile`/`Dockerfile`, OCI images from registries, `stdin` when `-i` is set.
6. **Output**: Container IDs, tables (`podman ps`), JSON (`--format json` or `podman inspect`), container logs.
7. **Side effects**: Pulls layers to `~/.local/share/containers/storage` (rootless) or `/var/lib/containers/storage` (rootful), creates `overlayfs` mounts, cgroup scopes, and `conmon` processes.
8. **Permissions**: Runs as unprivileged user (rootless) by default; `sudo podman` for rootful (`CAP_SYS_ADMIN` / host `veth` bridges).
9. **Exit status**: `0` success; `125` Podman command error itself; `126` container command cannot be invoked; `127` container command not found; otherwise forwards the container's own exit code.
10. **Verification**: `podman ps -a`, `podman inspect <id>`, `podman stats`, `systemd-cgls`.
11. **Error diagnosis**:
    - `potentially insufficient UIDs or GIDs available in user namespace`: Check `/etc/subuid` and `/etc/subgid` and run `podman system migrate`.
    - `Permission denied` on bind mount: Check SELinux `:Z` label or `--userns=keep-id`.
12. **Discovery**: `podman --help`, `podman <cmd> --help`, `man 1 podman`, `man 1 podman-run`.
13. **Distribution/version notes**: RHEL 9 / Fedora ships Podman 4/5 with `netavark` + `crun` + `pasta`; Ubuntu 22.04/24.04 ships Podman 3/4 (`sudo apt install podman`).

#### 10-Part Command Pedagogy: `podman`
- **A. Problem & Motivation**: Running an untrusted or dependency-heavy service directly on the host pollutes `/usr/lib` and risks host compromise; running a root-owned container daemon (`dockerd`) still leaves a root privilege-escalation socket. `podman` runs isolated containers under your unprivileged UID with zero daemon.
- **B. Command Identity**: `/usr/bin/podman` (`podman` package, `libpod` + `crun`).
- **C. Syntax Grammar**: `podman run [isolation_and_cgroup_flags] <image[:tag]> [command...]`
- **D. Token-by-Token Explanation**:
  ```bash
  podman run -d --name api --read-only --cap-drop=ALL -m 256m -p 127.0.0.1:8080:8080 -v ./data:/data:Z ghcr.io/org/api:1.0
  ```
  - `run` — Pulls image if missing, creates OCI bundle + namespaces/cgroups, and starts process.
  - `-d` — Detaches from TTY; `conmon` holds stdio and logs to journald/file.
  - `--name api` — Assigns a deterministic container name (for `podman logs api`).
  - `--read-only` — Mounts the container's `overlayfs` rootfs read-only (blocks runtime binary tampering).
  - `--cap-drop=ALL` — Strips all Linux capabilities (`CAP_NET_RAW`, `CAP_CHOWN`, etc.).
  - `-m 256m` — Sets `memory.max = 268435456` in cgroups v2.
  - `-p 127.0.0.1:8080:8080` — Publishes container port 8080 **only** on host loopback (not `0.0.0.0`).
  - `-v ./data:/data:Z` — Bind-mounts `./data` and relabels it with a private MCS SELinux context (`:Z`).
  - `ghcr.io/org/api:1.0` — Fully qualified OCI image reference.
- **E. Engineering Decision Analysis**: Binding `-p 127.0.0.1:8080:8080` instead of `-p 8080:8080` prevents bypassing host firewall expectations (or exposing internal services on `eth0`) when behind a reverse proxy like `nginx`.
- **F. Input/Output Semantics**: Reads OCI image layers from local storage/registry; prints 64-char container ID to `stdout` in `-d` mode.
- **G. Reproducible Execution & Observation**:
  ```bash
  podman run --rm --read-only --cap-drop=ALL -m 64m alpine:3.20 cat /proc/self/status | grep CapEff
  # Output: CapEff: 0000000000000000
  ```
- **H. Variations & Counterexamples**:
  - *Variation*: `--userns=keep-id` maps your host UID (e.g., `1000`) to `1000` inside the container so bind-mounted files match your ownership.
  - *Counterexample*: Using `:Z` on a shared system directory like `/home/user` relabels your entire home directory to `container_file_t`, breaking SSH logins! Only use `:Z` on dedicated container data subdirectories.
- **I. Verification & Troubleshooting**: Use `podman inspect api` to verify `HostConfig.ReadonlyRootfs`, `Memory`, and `State.OOMKilled`.
- **J. Discovery & Transfer**: `man 1 podman-run`, `podman run --help`. Flag syntax is 99% identical to `docker run`.

### 7.2 `docker`

#### 13-Dimension Quick Reference
1. **Binary identity**: `/usr/bin/docker`, provided by `docker-ce-cli` (upstream) or `docker.io` (Debian/Ubuntu).
2. **Purpose & problem solved**: Client CLI communicating with `dockerd` over `/var/run/docker.sock` (or TCP/TLS) to manage containers, images, networks, and volumes.
3. **Syntax grammar**: `docker [global-options] <object> <verb> [options] [args]` (e.g., `docker container ls`, `docker image build -t app:1.0 .`).
4. **Options & modifiers**: Largely CLI-compatible with `podman`; adds `--restart=unless-stopped`, `--network`, `--mount type=bind,...`, `--security-opt`.
5. **Input**: CLI args, `Dockerfile`, build context tarball streamed to `dockerd`/`buildkit`.
6. **Output**: Formatted tables, `--format '{{json .}}'`, build logs on `stdout`/`stderr`.
7. **Side effects**: Mutates `dockerd` state in `/var/lib/docker/`, creates `docker0` bridge and `iptables`/`nftables` NAT chains.
8. **Permissions**: Requires `root` or membership in the `docker` group (which grants passwordless root-equivalent access via `/var/run/docker.sock`).
9. **Exit status**: Same OCI convention (`125` daemon/CLI error, `126` exec error, `127` not found, else container exit code).
10. **Verification**: `docker ps -a`, `docker info`, `systemctl status docker containerd`.
11. **Error diagnosis**:
    - `Cannot connect to the Docker daemon at unix:///var/run/docker.sock`: `docker.service` stopped or user not in `docker` group.
12. **Discovery**: `docker --help`, `man 1 docker-run`, `https://docs.docker.com/reference/cli/docker/`.
13. **Distribution/version notes**: RHEL 9 does not ship Docker in base repos (uses Podman); install `docker-ce` from Docker's official repo if required.

#### 10-Part Command Pedagogy: `docker`
- **A. Problem & Motivation**: Building reproducible multi-architecture OCI images and orchestrating multi-container local stacks (`docker compose`) via a centralized BuildKit/containerd engine.
- **B. Command Identity**: `/usr/bin/docker` (`docker-ce-cli` / `docker.io`).
- **C. Syntax Grammar**: `docker build [options] <context_path>` / `docker <object> <verb> [options]`
- **D. Token-by-Token Explanation**:
  ```bash
  docker build --no-cache --pull -f Containerfile -t registry.example.com/app:1.2.0 .
  ```
  - `build` — Invokes BuildKit to parse instructions and produce an OCI image.
  - `--no-cache` — Ignores cached intermediate layers (forces fresh `apt`/`apk` security updates).
  - `--pull` — Always checks the registry for a newer `FROM` base image digest before building.
  - `-f Containerfile` — Specifies an alternate filename instead of default `./Dockerfile`.
  - `-t registry.example.com/app:1.2.0` — Tags the resulting image manifest.
  - `.` — Build context directory tarred and sent to BuildKit (filtered by `.dockerignore`/`.containerignore`).
- **E. Engineering Decision Analysis**: Always pass `.` (or a minimal subdirectory) with a `.dockerignore` excluding `.git/` and `node_modules/`—otherwise `docker build .` tars gigabytes of local files into `dockerd` on every build.
- **F. Input/Output Semantics**: Streams build context to `dockerd`/`buildkitd` over Unix socket; prints step-by-step BuildKit progress to `stderr` and final image digest to `stdout`.
- **G. Reproducible Execution & Observation**:
  ```bash
  docker image inspect registry.example.com/app:1.2.0 --format '{{.Id}} {{.Architecture}}'
  ```
- **H. Variations & Counterexamples**:
  - *Variation*: `docker compose up -d --wait` starts a multi-container stack and blocks until healthchecks pass.
  - *Counterexample*: Running `docker build /` attempts to tar your entire root filesystem as the build context!
- **I. Verification & Troubleshooting**: Use `docker system df` to inspect dangling layer cache; check `journalctl -u docker` if builds hang on network pulls.
- **J. Discovery & Transfer**: `docker build --help`, `man 1 docker-build`. Transfers directly to `podman build`.

---

## 8. Configuration Language (`Containerfile` / `Dockerfile`)

### 8.1 Character-Level and Semantic Mechanics
- **Parser**: `buildah` (used by `podman build`) or `BuildKit` (used by `docker build`). Reads line-by-line top-to-bottom.

| Syntax Construct | Character-Level Mechanics | Semantic Effect & Pitfalls |
| :--- | :--- | :--- |
| **`\` (Line Continuation)** | Backslash immediately before newline (`\n`) joins lines into one `RUN` instruction. | Trailing spaces *after* `\` break continuation; comments `#` inside a `\`-continued `RUN` work in BuildKit/Buildah, but keep scripts clean. |
| **`ENTRYPOINT ["/srv"]` vs `ENTRYPOINT /srv`** | **Exec form** uses JSON double-quoted array `["/srv", "--port", "80"]`. **Shell form** omits `[...]`. | **Critical PID 1 rule**: Shell form wraps the command in `/bin/sh -c "/srv"`, making `sh` PID 1. `sh` does **not** forward `SIGTERM` to `/srv`, causing `podman stop` / Kubernetes to hang 10–30s and send `SIGKILL`! Always use **exec form** `["..."]` (double quotes only, never single quotes `'...'` in JSON). |
| **`COPY src dest` vs `ADD`** | Space-separated source(s) and destination path. | `COPY` copies local build-context files deterministically. `ADD` auto-extracts tarballs and fetches URLs—prefer `COPY` for predictability. |
| **Layer Caching** | Each `RUN`, `COPY`, `ADD` hashes its instruction text + input file checksums. | Place `COPY go.mod go.sum ./` + `RUN go mod download` *before* `COPY . .` so source edits don't invalidate dependency cache. |

### 8.2 Key Instructions and Multi-Stage Builds
```dockerfile
# Stage 1: Build environment (discarded in final image)
FROM golang:1.22-alpine AS builder
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -o /out/server ./cmd/server

# Stage 2: Minimal runtime image
FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=builder /out/server /server
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/server"]
```
- **Context exclusion**: Always create a `.containerignore` / `.dockerignore` (e.g., `.git`, `node_modules`, `.env`) to prevent leaking secrets and bloating the build context tarball.
- **Validation**: `hadolint Containerfile` (static linter for best practices and security checks).

---

## 9. Installation and Implementation

### 9.1 Podman Installation (Recommended Daemonless/Rootless)
- **Debian / Ubuntu**:
  ```bash
  sudo apt update && sudo apt install -y podman uidmap passt
  ```
- **RHEL 9 / Rocky / AlmaLinux**:
  ```bash
  sudo dnf install -y podman
  ```
- **Verify Rootless Subordinate IDs**:
  ```bash
  grep "$USER" /etc/subuid /etc/subgid
  # Expected: lux:100000:65536
  # If missing: sudo usermod --add-subuids 100000-165535 --add-subgids 100000-165535 "$USER"
  ```

### 9.2 Docker Engine Installation (Ubuntu/Debian)
```bash
# Using distro package (docker.io) or official Docker CE repository:
sudo apt update && sudo apt install -y docker.io
sudo systemctl enable --now docker
# Security note: adding a user to 'docker' grants root-equivalent privileges
sudo usermod -aG docker "$USER"
```

---

## 10. Verification

1. **Runtime & Cgroup Verification**:
   ```bash
   podman info --format '{{.Host.CgroupsVersion}} {{.Host.OCIRuntime.Name}} {{.Host.Security.Rootless}}'
   # Expected: v2 crun true
   ```
2. **Namespace & Process Inspection**:
   ```bash
   podman run -d --name verify-nginx -p 8080:80 nginx:alpine
   curl -I http://127.0.0.1:8080
   # Observe container process directly on host:
   ps -ef | grep nginx
   ls -l /proc/$(podman inspect -f '{{.State.Pid}}' verify-nginx)/ns/
   ```

---

## 11. Troubleshooting

### 11.1 10-Step Structured Diagnostic Method
1. **Identify phase**: Image pull/build failure, container start failure, runtime crash, or network/volume failure?
2. **Inspect container state & exit code**: `podman ps -a` / `docker ps -a` (Exit 137 = `SIGKILL`/OOM; Exit 139 = `SIGSEGV`; Exit 1 = app error).
3. **Check container logs**: `podman logs --tail 50 <name>`.
4. **Inspect full OCI state**: `podman inspect <name>` (check `State.OOMKilled`, `State.Error`, `Mounts`, `NetworkSettings`).
5. **Check host cgroup/OOM events**: `dmesg -T | grep -i -E 'oom|killed process'`.
6. **Verify storage & disk space**: `podman system df` / `df -h /var/lib/containers`.
7. **Verify user namespaces (rootless)**: `cat /etc/subuid /etc/subgid`, `podman unshare cat /proc/self/uid_map`.
8. **Verify SELinux/AppArmor**: `ausearch -m avc -ts recent` (check missing `:Z` on bind mounts).
9. **Test interactively**: `podman run --rm -it --entrypoint /bin/sh <image>` to bypass failing `ENTRYPOINT`.
10. **Verify networking**: `podman network inspect <net>`, `ss -tulnp` on host, `podman exec <name> ip addr`.

### 11.2 Common Failure Modes
- **Exit Code 137 (`OOMKilled: true`)**: Container exceeded `memory.max`. *Fix*: Increase `-m` limit or fix application memory leak.
- **Bind mount `Permission denied` in rootless Podman**: Host directory owned by host UID 1000, but container runs as UID 101 (`nginx`), which maps to host UID `100100` (cannot read UID 1000's files). *Fix*: Use `--userns=keep-id` or `podman unshare chown 101:101 ./data`.

---

## 12. Security

- **Never run as privileged (`--privileged`)**: Grants all Linux capabilities, disables seccomp/AppArmor/SELinux, and exposes host `/dev/*`—equivalent to root on the host.
- **Least-privilege runtime flags**:
  ```bash
  podman run -d --read-only --tmpfs /tmp:rw,noexec,nosuid \
    --cap-drop=ALL --security-opt=no-new-privileges:true \
    --pids-limit=100 -m 256m --cpus=0.5 \
    --user 65532:65532 myimage:1.0
  ```
- **Supply Chain Security**: Pin base images by immutable SHA-256 digest (`FROM alpine@sha256:...`), scan images for CVEs (`trivy image`), generate SBOMs (`syft`), and verify signatures (`cosign verify`).
- **Secrets**: Never bake secrets into `ENV`, `ARG`, or `COPY` in a `Containerfile` (they persist in image layers). Pass secrets at runtime via mounted `tmpfs` files or orchestrator Secret volumes.

---

## 13. Advanced Engineering

- **Podman Pods & Kubernetes YAML Generation**: Podman natively groups containers into a shared network/IPC namespace (`podman pod create`), and can export/import Kubernetes Pod YAML (`podman kube generate`, `podman kube play`).
- **Systemd Quadlets (Podman 4.4+)**: Declarative `.container`, `.network`, and `.volume` unit files in `/etc/containers/systemd/` or `~/.config/containers/systemd/` that `systemd` compiles into native service units at boot—eliminating fragile `podman generate systemd` scripts.
- **Image Size & Performance Optimization**: Multi-stage builds + distroless/scratch images reduce attack surface (no `sh`, `curl`, or package manager inside the container) and cut registry pull times across clusters.

---

## 14. Laboratory: Rootless Containers, Namespaces, Cgroups, and Fault Injection

1. **Learning Objective**: Inspect container kernel primitives (`ns`, `cgroups v2`, `overlayfs`) on the host and diagnose OOM and rootless UID-mapping faults.
2. **Required Knowledge**: Linux permissions, Section 3 & 7 of this module.
3. **Required Environment**: Linux host with `cgroups v2` and `podman` installed.
4. **Topology**:
   ```
   Host User (UID 1000) --[userns]--> Container Root (UID 0 = Host 1000)
                                  --> Container App (UID 100 = Host 100099)
   ```
5. **Addressing & Naming Plan**: Container `lab-app` bound to `127.0.0.1:8088:80`.
6. **Initial Conditions**: Rootless Podman configured (`/etc/subuid` populated for current user).
7. **Tasks**:
   - Start a resource-constrained container: `podman run -d --name lab-app --memory=64m --pids-limit=50 -p 127.0.0.1:8088:80 nginx:alpine`.
   - Find host PID: `HPID=$(podman inspect -f '{{.State.Pid}}' lab-app)`.
   - Inspect its namespaces and cgroup limits: `ls -l /proc/$HPID/ns/` and `cat /proc/$HPID/cgroup`.
8. **Expected Behavior**: Container serves HTTP 200 on `127.0.0.1:8088`; host `ps` shows `nginx` running under your unprivileged user.
9. **Verification Commands**:
   - `curl -sI http://127.0.0.1:8088 | head -n 1` → `HTTP/1.1 200 OK`
   - `podman unshare cat /proc/self/uid_map` → shows UID 0 mapped to host UID, plus subordinate range.
10. **Failure Scenarios (Fault Injection)**:
    - *Fault A (OOM)*: `podman run --rm -m 32m --memory-swap=32m alpine sh -c 'dd if=/dev/zero of=/dev/shm/fill bs=1M count=50'`.
    - *Fault B (UID Mapping)*: `mkdir -p ~/lab-vol && chmod 700 ~/lab-vol && podman run --rm -v ~/lab-vol:/data:Z alpine sh -c 'su -s /bin/sh nobody -c "touch /data/test"'`.
11. **Systematic Troubleshooting Guide**:
    - For Fault A: Check exit code (`echo $?` → `137`) and `dmesg` / `journalctl --user` for `Memory cgroup out of memory`.
    - For Fault B: `nobody` (UID 65534) maps to subordinate host UID `165533`, which lacks write access to `~/lab-vol` (`chmod 700`, owned by host UID 1000). Fix via `podman unshare chown` or `--userns=keep-id`.
12. **Cleanup and Recovery**:
    ```bash
    podman rm -f lab-app; rm -rf ~/lab-vol
    ```
13. **Further Experiments**: Create a Podman Quadlet `~/.config/containers/systemd/lab.container`, run `systemctl --user daemon-reload && systemctl --user start lab`, and verify auto-restart on kill.

---

## 15. Assessment

- **Level 1 (Recall)**: List the 7 primary Linux namespaces and explain what `cgroups v2` controls that namespaces do not.
- **Level 2 (Comprehension)**: Explain `overlayfs` copy-up and whiteout behavior when a container modifies and deletes a file from a lower image layer.
- **Level 3 (Application)**: Write a multi-stage `Containerfile` that compiles a static binary and copies it into a non-root `distroless` image, exposing port `8080`.
- **Level 4 (Analysis)**: A container exits immediately with status `137` despite the host having 16 GB of free RAM. Explain the exact mechanism that killed it and how to confirm it.
- **Level 5 (Architecture)**: Compare Docker (`dockerd` + `containerd`) vs. Podman (`conmon` + `crun` + `pasta`) in terms of attack surface, `systemd` integration, and rootless operation for a multi-user bastion/build server.

---

## 16. References

1. Open Container Initiative (OCI) Runtime & Image Specifications: `https://github.com/opencontainers/runtime-spec` and `https://github.com/opencontainers/image-spec`
2. Linux Kernel Documentation — Control Group v2: `https://docs.kernel.org/admin-guide/cgroup-v2.html`
3. Linux Kernel Documentation — Overlay Filesystem: `https://docs.kernel.org/filesystems/overlayfs.html`
4. Podman Official Documentation: `https://docs.podman.io/en/latest/`
5. Docker Engine Official Documentation: `https://docs.docker.com/engine/`
6. Linux Man-Pages: `namespaces(7)`, `user_namespaces(7)`, `cgroups(7)`, `seccomp(2)`, `capabilities(7)`, `podman(1)`.
