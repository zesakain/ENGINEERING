# B4: Boot Architecture, Systemd, Resource Isolation, and Kernel Security

> **Module Status:** `Published` | **Domain:** B — Linux Fundamentals and Kernel Internals | **Prerequisites:** B1, B2, B3

---

## 1. Introduction and Problem Definition

### The Mystery of the Power Button
You press the power button on an enterprise server. The fans spin with a roar, and electricity floods the motherboard traces. But the processor does not yet know how to run Linux. Physical RAM contains random electrical noise. The NVMe drive sits dark and unread. How does a blind CPU find its way from a single hardwired reset address to a multi-tenant, secure, high-throughput operating system—often encrypted with LUKS, rooted on LVM/RAID, and hosting dozens of isolated workloads?

Historically, the boot chain was brittle and sequential: legacy BIOS probed arbitrary 512-byte Master Boot Records, SysVinit executed shell scripts one by one, daemons escaped oversight by double-forking into the background, and runaway processes crashed the entire machine because the kernel had no unified way to bound resources.

Modern Linux orchestrates this transformation through three interconnected pillars:
1. **The Cryptographically Verifiable Boot Chain:** Staged handoffs from UEFI firmware through the GRUB2 bootloader and the ephemeral `initramfs` userspace to PID 1 (`systemd`).
2. **Declarative Service & Log Supervision:** Parallel unit dependency graphs, socket/timer activation, and `systemd-journald` structured binary logging.
3. **Kernel Isolation & Protection Primitives:** **Namespaces** (virtualizing visibility), **cgroups v2** (bounding CPU, memory, and I/O), **`sysctl`** (runtime kernel tuning), **eBPF** (safe in-kernel programmability), and **Mandatory Access Control** (**SELinux** / **AppArmor**).

---

## 2. History and Evolution

### The Evolution of Boot and Isolation
1. **SysVinit (1983–2010) → Upstart → `systemd` (2010):** Lennart Poettering and Kay Sievers introduced `systemd` to replace sequential shell-script init with declarative unit graphs, cgroup-based process tracking (so forked daemons cannot escape supervision), and socket activation.
2. **cgroups v1 (2007) → cgroups v2 (Linux 4.5, 2016):** cgroups v1 had separate, uncoordinated hierarchies per controller (`cpu`, `memory`, `blkio`). cgroups v2 unified them into a single hierarchy (`/sys/fs/cgroup`), enabling coordinated memory/I/O pressure stall accounting (PSI).
3. **Linux Namespaces (2002–2016):** Starting with `mnt` (`CLONE_NEWNS` in 2.4.19) through `pid`, `net`, `ipc`, `uts`, `user`, `cgroup`, and `time`, namespaces became the kernel foundation of Linux containers (Docker, Podman, Kubernetes).
4. **BPF (1992) → eBPF (Linux 3.18, 2014):** Extended Berkeley Packet Filter evolved from a packet-filtering VM into a general-purpose, verifier-checked in-kernel bytecode engine for observability, networking (XDP/Cilium), and security (seccomp/LSM).

### The Architecture of System Bootstrap
Observe how each component in the boot and containment hierarchy solves a physical limitation of the hardware:
- **UEFI Firmware and the ESP (`vfat`)**: Motherboard firmware initialized at the CPU reset vector locates the EFI System Partition (`ESP`), executing signed bootloader binaries (`.efi`) under Secure Boot validation.
- **The Initial RAM Filesystem (`initramfs`)**: A compressed `cpio` archive extracted into a temporary RAM disk (`tmpfs`). Because the real root filesystem `/` may reside behind encrypted LUKS containers, LVM logical volumes, or software RAID arrays requiring specialized kernel drivers, `initramfs` provides early userspace tools to assemble the storage stack before executing `switch_root`.
- **PID 1 (`systemd`)**: The very first userspace process spawned by the kernel. It adopts orphan processes, manages shutdown signals, and constructs the dependency tree of services, sockets, and targets.
- **Declarative Units and Targets**: Modular configuration units (`.service`, `.socket`, `.timer`, `.mount`) synchronized via milestone `.target` units rather than fragile runlevels.
- **Resource Control Hierarchy (`cgroups v2`)**: A unified tree mounted at `/sys/fs/cgroup` enforcing hard limits on processor time (`cpu.max`), memory footprint (`memory.max`), thread counts (`pids.max`), and storage bandwidth (`io.max`).
- **Kernel Namespaces**: Seven discrete isolation dimensions wrapping global kernel resources into private per-process contexts.
- **Mandatory Access Control (`MAC`)**: Kernel-enforced security policies (SELinux inode security contexts and AppArmor pathname profiles) restricting even `root` (`UID 0`) processes.
- **Extended Berkeley Packet Filter (`eBPF`)**: In-kernel sandboxed programs verified for memory safety and guaranteed termination prior to JIT compilation.

---

## 3. Fundamentals

### 3.1 The Linux Boot Process

```mermaid
flowchart LR
    A["1. UEFI Firmware\n(POST, reads NVRAM BootOrder)"] --> B["2. ESP / GRUB2\n(/boot/efi/EFI/.../grubx64.efi)"]
    B --> C["3. Kernel + initramfs\n(Loads vmlinuz & initrd into RAM)"]
    C --> D["4. initramfs Userspace\n(udevd, LUKS/LVM/RAID, mounts real /)"]
    D --> E["5. switch_root -> PID 1\n(/usr/lib/systemd/systemd)"]
    E --> F["6. systemd Targets\n(local-fs -> sysinit -> basic -> multi-user)"]
```

- **Why `initramfs` Exists:** The Linux kernel binary (`vmlinuz`) cannot include every RAID, NVMe, LUKS, and filesystem driver built-in without bloating RAM. `initramfs` is a tiny early-userspace root containing just the modules and tools (`cryptsetup`, `lvm`) needed to unlock and mount the real `/`, after which `switch_root` replaces it and executes PID 1.
- **Debian/Ubuntu vs. RHEL `initramfs` Generators:**
  - **Debian/Ubuntu:** `update-initramfs -u -k all` (from `initramfs-tools`), configured in `/etc/initramfs-tools/`.
  - **RHEL/Rocky/AlmaLinux:** `dracut -f --regenerate-all` (from `dracut`), configured in `/etc/dracut.conf.d/*.conf`.

### 3.2 Linux Namespaces (7 Core Types)

| Namespace | `clone()` Flag | Isolates | Inspection / CLI |
| :--- | :--- | :--- | :--- |
| **Mount (`mnt`)** | `CLONE_NEWNS` | Mount points & VFS view | `lsns -t mnt`, `unshare -m` |
| **PID (`pid`)** | `CLONE_NEWPID` | Process ID number space (container has its own PID 1) | `lsns -t pid`, `unshare -p --fork` |
| **Network (`net`)** | `CLONE_NEWNET` | NICs, IPs, routing tables, `nftables`, sockets | `ip netns`, `nsenter -n` |
| **IPC (`ipc`)** | `CLONE_NEWIPC` | SysV IPC, POSIX message queues | `lsns -t ipc` |
| **UTS (`uts`)** | `CLONE_NEWUTS` | Hostname and NIS domain name | `unshare -u hostname test` |
| **User (`user`)** | `CLONE_NEWUSER` | UID/GID mappings (root inside namespace = unprivileged outside) | `lsns -t user` |
| **Cgroup (`cgroup`)** | `CLONE_NEWCGROUP` | `/proc/self/cgroup` root view | `lsns -t cgroup` |

### 3.3 Resource Limits: `ulimit` vs. cgroups v2

- **`ulimit` (`setrlimit(2)` / `/etc/security/limits.conf`):** Per-**process** limits inherited across `fork()` (e.g., `nofile` open FDs, `nproc` processes, `memlock`, `core`). Note: `systemd` system services **ignore** `/etc/security/limits.conf`—you must set `LimitNOFILE=`, `LimitNPROC=` in the unit file!
- **cgroups v2 (`/sys/fs/cgroup`):** Per-**group** (entire service slice, including all forked workers) accounting and hard enforcement (`MemoryMax=`, `CPUQuota=`, `TasksMax=`).

### 3.4 SELinux vs. AppArmor (Engineering Trade-offs)

| Dimension | SELinux (RHEL / Rocky / AlmaLinux) | AppArmor (Debian / Ubuntu) |
| :--- | :--- | :--- |
| **Labeling Model** | **Inode-based** security contexts (`user:role:type:level`, e.g., `httpd_t` accessing `httpd_sys_content_t`). | **Pathname-based** profiles (`/etc/apparmor.d/usr.sbin.nginx`). |
| **Enforcement Modes** | `Enforcing`, `Permissive`, `Disabled` (`getenforce`, `setenforce 0`). | `Enforce`, `Complain`, `Unconfined` (`aa-status`, `aa-complain`). |
| **Engineering Trade-off** | **Pros:** Survives hard links, symlinks, and directory renames because policy binds to the inode. **Cons:** Moving (`mv`) a file preserves its old label (causing `403` errors until `restorecon -Rv` runs); steeper policy authoring curve. | **Pros:** Human-readable path rules; easy to learn and generate (`aa-logprof`). **Cons:** Hard links or bind-mounts outside profiled paths can bypass path-based assumptions. |

---

## 4. Architecture

```mermaid
flowchart TB
    PID1["systemd (PID 1)"]
    PID1 --> SLICE["system.slice (cgroup v2)"]
    SLICE --> SVC1["nginx.service\n(PIDs, MemoryMax, CPUQuota)"]
    SLICE --> SVC2["sshd.service"]
    PID1 --> JRN["systemd-journald\n(/dev/log, /run/systemd/journal/socket, /dev/kmsg)"]
    JRN --> DISK["/var/log/journal/<machine-id>/ (Binary Structured Logs)"]
    PID1 --> TIM["systemd-udevd / timers / sockets"]
```

---

## 5. Internal Mechanisms

### 5.1 `systemd` Dependency, Activation, and Restart Lifecycle
- **Ordering (`Before=`, `After=`) vs. Requirement (`Requires=`, `Wants=`, `BindsTo=`):**
  - `Wants=network-online.target` pulls in the target, **without** failing if it fails; `Requires=` fails the dependent unit if the dependency fails.
  - **Crucial rule:** `Wants=`/`Requires=` do **not** imply ordering! Without `After=`, `systemd` starts both units in parallel.
- **Socket Activation:** `systemd` binds the listening socket (e.g., `0.0.0.0:80`) at boot via `.socket`, holds incoming connections in the kernel backlog, and spawns `.service` on-demand when the first packet arrives—passing the pre-opened socket FD (`SD_LISTEN_FDS_START = 3`).
- **Engineering Trade-off (`Restart=always` vs. `Restart=on-failure`):**
  - `Restart=on-failure` restarts the daemon on non-zero exit codes, uncaught signals (`SIGKILL`/`SIGSEGV`), or watchdog timeouts—while respecting clean `exit 0` and manual `systemctl stop`.
  - `Restart=always` restarts even on `exit 0`. Use `always` only for stateless supervisors that must never exit; otherwise, pair with `StartLimitIntervalSec=` / `StartLimitBurst=` to prevent tight CPU-burning crash loops.

### 5.2 eBPF Verification & Execution
1. Userspace loader compiles C → eBPF bytecode and calls `bpf(BPF_PROG_LOAD, ...)`.
2. The **in-kernel eBPF Verifier** walks all control-flow paths via abstract interpretation to prove: no unbounded loops, no out-of-bounds pointer arithmetic, no uninitialized reads, and valid helper calls.
3. The **JIT Compiler** translates verified eBPF bytecode into native x86_64/ARM64 machine instructions attached to hooks (`kprobes`, `tracepoints`, `XDP`, `tc`, `LSM`).

---

## 6. Dependencies

1. **Kernel Configs:** `CONFIG_CGROUPS=y`, `CONFIG_NAMESPACES=y`, `CONFIG_BPF_SYSCALL=y`, `CONFIG_DEVTMPFS=y`.
2. **Packages:** `systemd`, `systemd-sysv` (Debian), `grub2`/`grub-efi-amd64`, `dracut` (RHEL) or `initramfs-tools` (Debian), `policycoreutils` (RHEL SELinux) or `apparmor-utils` (Debian/Ubuntu).

---

## 7. Command-Line Interface

### 7.0 13-Dimension Quick-Reference Summary

| Dimension | `systemctl` | `journalctl` | `sysctl` |
| :--- | :--- | :--- | :--- |
| **1. Binary Identity** | `/usr/bin/systemctl`; pkg `systemd` | `/usr/bin/journalctl`; pkg `systemd` | `/usr/sbin/sysctl`; `procps`/`procps-ng` |
| **2. Purpose** | Manage `systemd` units, targets, & cgroups | Query indexed binary logs from `journald` | Read/write kernel runtime tunables (`/proc/sys`) |
| **3. Syntax** | `systemctl [OPTIONS...] COMMAND [UNIT...]` | `journalctl [OPTIONS...] [MATCHES...]` | `sysctl [options] [key[=value]] ...` |
| **4. Key Options** | `start`, `stop`, `enable --now`, `mask`, `edit`, `cat` | `-u`, `-b [0\|-1]`, `-p err`, `-f`, `-k`, `-o json` | `-a`, `-w key=val`, `-p [file]`, `--system` |
| **5. Input** | Unit names (`.service` optional), D-Bus | Binary journals + matches (`_PID=`, `_UID=`) | Dotted keys (`net.ipv4.ip_forward`) |
| **6. Output** | Human status + journal tail, or `key=value` | Paginated text or JSON to `stdout` | `key = value` to `stdout`; `stderr` on error |
| **7. Side Effects** | Starts/stops cgroups, creates/removes symlinks | Read-only (except `--vacuum-*`, `--rotate`) | Immediately alters kernel subsystem behavior |
| **8. Permissions** | Queries: any user; mutations: `root`/`polkit` | `root` or `systemd-journal`/`adm` for all logs | Reads: any user; writes: `root` (`CAP_SYS_ADMIN`) |
| **9. Exit Codes** | `0` active/OK; `3` inactive; `4` not found | `0` OK; `1` error | `0` OK; non-zero if key missing/denied |
| **10. Verification** | `is-active`, `is-enabled`, `systemd-analyze verify` | `journalctl --disk-usage`, `--verify` | `sysctl <key>`, `cat /proc/sys/<path>` |
| **11. Error Diagnosis** | `masked` = `/dev/null` symlink; `203/EXEC` | `No entries` for `-b -1` = volatile storage | `No such file` = kernel module not loaded yet |
| **12. Discovery** | `man 1 systemctl`, `man 5 systemd.unit` | `man 1 journalctl`, `man 7 systemd.journal-fields` | `man 8 sysctl`, `man 5 sysctl.d` |
| **13. Distro Notes** | Identical upstream tool on Debian and RHEL | Debian/RHEL 9 persist `/var/log/journal` | `/etc/sysctl.conf` deprecated for `/etc/sysctl.d/` |

---

### 7.1 Primary Command Pedagogy: `systemctl`

#### A. Problem & Motivation
Managing background daemons manually with PID files and SysV shell scripts leads to orphaned worker processes, race conditions on boot, and inconsistent overrides when package upgrades overwrite vendor scripts. `systemctl` controls PID 1 (`systemd`) over D-Bus (`/run/systemd/private`) to manage unit lifecycles, cgroup slices, and non-destructive drop-in overrides.

#### B. Command Identity
- **Binary:** `/usr/bin/systemctl`; package `systemd`.

#### C. Syntax Grammar
```text
systemctl [OPTIONS...] COMMAND [UNIT...]
```

#### D. Token-by-Token Explanation of a Real Command
```bash
sudo systemctl enable --now sea-worker.service
```
- `sudo`: Elevates to `root` to mutate PID 1 state and create `/etc/systemd/system/` symlinks.
- `systemctl`: Invokes `/usr/bin/systemctl`.
- `enable`: Reads the unit's `[Install]` section (`WantedBy=multi-user.target`) and creates a symlink in `/etc/systemd/system/multi-user.target.wants/sea-worker.service` so it starts on future boots.
- `--now`: Immediately starts the unit in the current session (combines `enable` + `start` into one atomic operator action).
- `sea-worker.service`: Target unit name (`.service` suffix is optional for service units, required for `.socket`/`.timer`).

#### E. Engineering Decision Analysis
- **`systemctl edit` vs. editing `/usr/lib/systemd/system/`:** Never edit vendor unit files in `/usr/lib/systemd/system/`—package updates silently overwrite them. Use `sudo systemctl edit <unit>` to create a drop-in `/etc/systemd/system/<unit>.d/override.conf` that survives upgrades.
- **`disable` vs. `mask`:** `disable` only removes `[Install]` boot symlinks; another unit's `Wants=`/`Requires=` can still start it. `mask` symlinks the unit to `/dev/null`, blocking *all* manual and dependency startups.

#### F. Input/Output Semantics
- **Input:** Unit names and D-Bus messages from `systemd`.
- **Output:** `status` prints cgroup PIDs, memory/CPU usage, and recent `journald` lines; `show` prints machine-parseable `Key=Value` properties.

#### G. Reproducible Execution & Observation
```bash
$ systemctl is-enabled sea-worker.service
enabled
$ systemctl is-active sea-worker.service
active
```

#### H. Variations & Counterexamples
- **Inspect merged effective unit:** `systemctl cat sea-worker.service`.
- **Find failed units:** `systemctl --failed`.
- **Counterexample (forgetting `daemon-reload`):** Editing a `.service` file on disk without running `sudo systemctl daemon-reload` causes `systemctl restart` to keep running the *old* in-memory unit definition (`Warning: The unit file... changed on disk`).

#### I. Verification & Troubleshooting
- Validate unit syntax before starting: `sudo systemd-analyze verify /etc/systemd/system/sea-worker.service`.
- `status=203/EXEC`: Binary in `ExecStart=` is missing, lacks `+x`, has a bad shebang, or is blocked by SELinux/AppArmor.

#### J. Discovery & Transfer
- `man 1 systemctl`, `man 5 systemd.unit`, `man 5 systemd.service`, `man 5 systemd.exec`.

---

### 7.2 Primary Command Pedagogy: `journalctl`

#### A. Problem & Motivation
Traditional `/var/log/messages` text logs lose structured metadata (exact PID, UID, cgroup unit, boot ID) and require fragile `grep`/`awk` pipelines across rotated `.gz` files. `journalctl` queries `systemd-journald`'s indexed binary logs by unit, boot, priority, and kernel fields in milliseconds.

#### B. Command Identity
- **Binary:** `/usr/bin/journalctl`; package `systemd`.

#### C. Syntax Grammar
```text
journalctl [OPTIONS...] [MATCHES...]
```

#### D. Token-by-Token Explanation of a Real Command
```bash
journalctl -u sshd.service -b -1 -p err -o json-pretty
```
- `journalctl`: Invokes `/usr/bin/journalctl`.
- `-u sshd.service`: Filters for `_SYSTEMD_UNIT=sshd.service` (includes kernel/cgroup logs attributed to that unit).
- `-b -1`: Restricts output to the **previous boot** (`0` = current boot, `-1` = previous boot; requires persistent `/var/log/journal/`).
- `-p err`: Filters by syslog priority `err` (`3`) and higher (`emerg` `0`, `alert` `1`, `crit` `2`, `err` `3`).
- `-o json-pretty`: Formats each log entry as pretty-printed JSON, exposing hidden fields like `_PID`, `_UID`, `_COMM`, and `_BOOT_ID`.

#### E. Engineering Decision Analysis
- **When to use `journalctl` vs `/var/log/*`:** Use `journalctl` for unit-scoped troubleshooting, boot-scoped forensics (`-b -1`), and kernel ring buffer correlation (`-k`). Export to `rsyslog` or a SIEM/log shipper when centralized off-host retention is required.

#### F. Input/Output Semantics
- **Input:** Indexed binary files in `/run/log/journal/` (volatile) and `/var/log/journal/` (persistent).
- **Output:** Paginated text or JSON to `stdout` (add `--no-pager` in scripts).

#### G. Reproducible Execution & Observation
```bash
$ journalctl -u systemd-journald -n 2 --no-pager -o short-iso
2026-11-29T09:00:01+0700 host systemd-journald[512]: Runtime Journal (/run/log/journal/...) is 8.0M, max 128.0M.
```

#### H. Variations & Counterexamples
- **Live tail:** `journalctl -u nginx -f`.
- **Kernel messages only (replaces `dmesg`):** `journalctl -k -b 0`.
- **Counterexample (`-b -1` returns `No entries`):** `/var/log/journal` does not exist (logs were stored only in `/run/log/journal` `tmpfs` and lost on reboot). Create `/var/log/journal` or set `Storage=persistent` in `journald.conf`.

#### I. Verification & Troubleshooting
- Check disk usage and integrity: `journalctl --disk-usage` and `sudo journalctl --verify`.
- Prune oversized logs safely: `sudo journalctl --vacuum-size=500M`.

#### J. Discovery & Transfer
- `man 1 journalctl`, `man 7 systemd.journal-fields`, `man 5 journald.conf`.

---

### 7.3 Primary Command Pedagogy: `sysctl`

#### A. Problem & Motivation
Administrators frequently need to tune kernel networking, virtual memory, and security behavior (e.g., enabling IP forwarding for a router/container host or restricting kernel pointer leaks) without recompiling the kernel or rebooting. `sysctl` reads and writes `/proc/sys/` tunables at runtime and applies persistent `/etc/sysctl.d/*.conf` profiles.

#### B. Command Identity
- **Binary:** `/usr/sbin/sysctl`; package `procps` (Debian/Ubuntu) or `procps-ng` (RHEL-family).

#### C. Syntax Grammar
```text
sysctl [options] [variable[=value]] ...
```

#### D. Token-by-Token Explanation of a Real Command
```bash
sudo sysctl --system
```
- `sudo`: Elevates to `root` (`CAP_SYS_ADMIN`/`CAP_NET_ADMIN` required to write `/proc/sys/`).
- `sysctl`: Invokes `/usr/sbin/sysctl`.
- `--system`: Loads and applies all `.conf` files across `/etc/sysctl.d/*.conf`, `/run/sysctl.d/*.conf`, `/usr/local/lib/sysctl.d/*.conf`, `/usr/lib/sysctl.d/*.conf`, and `/etc/sysctl.conf` in standard lexical precedence order (matching `systemd-sysctl.service` at boot).

#### E. Engineering Decision Analysis
- **`sysctl -w` vs `/etc/sysctl.d/99-*.conf` + `--system`:** `sysctl -w key=val` takes effect immediately but **vanishes on reboot**. Always test with `-w`, then persist in `/etc/sysctl.d/99-custom.conf` and apply with `sysctl --system` so boot behavior is verified immediately.

#### F. Input/Output Semantics
- **Input:** Dotted key names (`net.ipv4.ip_forward` maps directly to `/proc/sys/net/ipv4/ip_forward`).
- **Output:** `key = value` to `stdout`; `stderr` on unknown key or permission error.

#### G. Reproducible Execution & Observation
```bash
$ sysctl vm.swappiness
vm.swappiness = 60
$ sudo sysctl -w vm.swappiness=10
vm.swappiness = 10
```

#### H. Variations & Counterexamples
- **Search all keys:** `sysctl -a | grep rp_filter`.
- **Counterexample (`No such file or directory` for `net.bridge.bridge-nf-call-iptables`):** The `br_netfilter` kernel module is not loaded yet, so `/proc/sys/net/bridge/` does not exist. Load it first via `/etc/modules-load.d/br_netfilter.conf`.

#### I. Verification & Troubleshooting
- Verify a setting directly in `procfs`: `cat /proc/sys/vm/swappiness`.
- Ignore missing keys in scripts if optional: `sysctl -e`.

#### J. Discovery & Transfer
- `man 8 sysctl`, `man 5 sysctl.d`, kernel `Documentation/admin-guide/sysctl/`.

---

## 8. Configuration Language

### 8.1 `systemd` Unit Files (`/etc/systemd/system/*.service`)

**Character-Level & Semantic-Level Grammar:**
INI-style `[Section]` headers (`[Unit]`, `[Service]`, `[Install]`) containing `Key=Value` directives; `#` or `;` at the start of a line denotes a comment.

```ini
[Unit]
Description=SEA Worker Instance %i
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
ExecStart=
ExecStart=/usr/bin/python3 -m http.server 8080 --bind 127.0.0.1
Restart=on-failure
MemoryMax=128M

[Install]
WantedBy=multi-user.target
```

- **Data Types & Quoting:** Booleans (`yes`/`no`/`true`/`false`), durations (`5s`, `10min`), byte sizes (`128M`, `2G`), percentages (`50%`). `ExecStart=` requires an **absolute path** (no `$PATH` lookup, no shell pipes `|` unless invoked via `/bin/sh -c '...'`).
- **Empty-Value List Reset (`ExecStart=`):** Directives that accept lists (`ExecStart=`, `CapabilityBoundingSet=`, `ReadWritePaths=`) **append** across drop-ins. Assigning an empty value (`ExecStart=`) on its own line in a drop-in `/etc/systemd/system/foo.service.d/override.conf` **clears** the vendor `ExecStart=` before setting the new command!
- **Specifiers (`%`):**
  - `%i`: Escaped instance name in template units (`sea-worker@8080.service` → `8080`).
  - `%I`: Unescaped instance name.
  - `%n`: Full unit name (`sea-worker@8080.service`).
  - `%u`: Configured `User=` name.
- **Scope & Precedence:** `/etc/systemd/system/` (admin, highest) > `/run/systemd/system/` (runtime) > `/usr/lib/systemd/system/` (vendor packages). Drop-ins in `<unit>.d/*.conf` merge in lexical order on top of the base unit.
- **Validation & Error Behavior:** `sudo systemd-analyze verify /etc/systemd/system/myapp.service`. Invalid directives are logged to `journald` and ignored; missing `ExecStart=` fails the unit.

### 8.2 `sysctl.d` (`/etc/sysctl.d/*.conf`) & `journald.conf`

- **`sysctl.d`:** Line-oriented `key = value` (whitespace around `=` optional; `#` or `;` comments). Dotted keys map `/` to `.` under `/proc/sys/`. Files across `/etc/sysctl.d/`, `/run/sysctl.d/`, and `/usr/lib/sysctl.d/` are merged in **lexical filename order** (`99-custom.conf` overrides `10-default.conf`). Validated via `sudo sysctl --system`.
- **`journald.conf` (`/etc/systemd/journald.conf`):** INI `[Journal]` section (`Storage=persistent`, `SystemMaxUse=1G`, `MaxRetentionSec=1month`, `Compress=yes`). Reloaded via `sudo systemctl restart systemd-journald`.

---

## 9. Installation and Implementation

```bash
# 1. Create a hardened systemd service unit with cgroup v2 limits & sandboxing
sudo tee /etc/systemd/system/sea-worker.service >/dev/null <<'EOF'
[Unit]
Description=SEA Isolated Worker Service
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
DynamicUser=yes
ExecStart=/usr/bin/python3 -m http.server 8080 --bind 127.0.0.1
Restart=on-failure
RestartSec=3s

# cgroups v2 Resource Limits
MemoryMax=128M
CPUQuota=50%
TasksMax=32

# Namespace & Capability Hardening
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes
CapabilityBoundingSet=

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now sea-worker.service

# 2. Persistent sysctl tuning
sudo tee /etc/sysctl.d/99-sea-tuning.conf >/dev/null <<'EOF'
net.ipv4.ip_forward = 0
vm.swappiness = 10
EOF
sudo sysctl --system
```

---

## 10. Verification and Validation

```bash
# 1. Validate unit syntax and security posture
sudo systemd-analyze verify /etc/systemd/system/sea-worker.service
systemd-analyze security sea-worker.service | tail -n 5

# 2. Verify cgroup v2 hierarchy & active limits
systemctl status sea-worker.service
cat /sys/fs/cgroup/system.slice/sea-worker.service/memory.max

# 3. Verify journald logs and sysctl state
journalctl -u sea-worker.service -n 10 --no-pager
sysctl vm.swappiness
```

---

## 11. Troubleshooting

### 10-Step Diagnostic Workflow
1. Check overall boot/system health: `systemctl is-system-running` and `systemctl --failed`.
2. Inspect failing unit status: `systemctl status <unit> -l --no-pager`.
3. Read structured logs for the unit: `journalctl -u <unit> -b -p err..info`.
4. Verify unit file merged configuration (including drop-ins): `systemctl cat <unit>`.
5. Validate unit syntax: `systemd-analyze verify <unit>`.
6. Check boot timing & bottlenecks: `systemd-analyze blame` and `systemd-analyze critical-chain`.
7. Check cgroup OOM kills: `journalctl -k | grep -i -E 'oom|killed process'` or `cat /sys/fs/cgroup/system.slice/<unit>/memory.events`.
8. Check MAC denials:
   - **RHEL (SELinux):** `ausearch -m avc -ts recent` or `grep AVC /var/log/audit/audit.log`.
   - **Debian/Ubuntu (AppArmor):** `aa-status` and `journalctl -k | grep apparmor`.
9. Check `sysctl` values: `sysctl -a | grep <key>`.
10. Boot recovery: If `fstab` or `initramfs` fails, boot into `systemd.unit=rescue.target` or `rd.break` (RHEL) / `init=/bin/bash` (GRUB) to repair.

### Common Failure Modes

| Failure Mode | Root Cause | Resolution |
| :--- | :--- | :--- |
| **`systemd` service fails with `203/EXEC`** | `ExecStart=` binary missing, not executable, bad shebang, or blocked by SELinux/AppArmor. | Verify path, `+x`, and `restorecon` / `aa-status`. |
| **Service killed with `OOMKilled` (`Result=oom-kill`)** | Exceeded `MemoryMax=` in cgroup v2 or host RAM exhausted. | Inspect `memory.events` (`oom_kill`), raise `MemoryMax=` or fix app memory leak. |
| **Custom `nginx` docroot `/srv/web` returns `403 Forbidden` on RHEL** | SELinux context is `var_t` instead of `httpd_sys_content_t`. | `semanage fcontext -a -t httpd_sys_content_t "/srv/web(/.*)?" && restorecon -Rv /srv/web`. |
| **`sysctl --system` fails on boot for `net.bridge.*`** | `br_netfilter` module loaded *after* `systemd-sysctl.service`. | Add `br_netfilter` to `/etc/modules-load.d/` so it loads before `sysctl`. |

---

## 12. Security

- **`systemd` Unit Sandboxing:** Always enable `NoNewPrivileges=yes`, `ProtectSystem=strict`, `ProtectHome=yes`, `PrivateTmp=yes`, `ProtectKernelTunables=yes`, `ProtectKernelModules=yes`, and empty `CapabilityBoundingSet=` for non-privileged services.
- **Never Disable SELinux/AppArmor Permanently:** Setting `SELINUX=disabled` removes kernel MAC protection and forces a full filesystem relabel if re-enabled. Use `setenforce 0` (Permissive) temporarily *only* to capture AVC denials and fix the policy/context.
- **`sysctl` Kernel Hardening:** Enable `kernel.kptr_restrict=2`, `kernel.dmesg_restrict=1`, `net.ipv4.conf.all.rp_filter=1`, and `fs.suid_dumpable=0`.

---

## 13. Advanced Engineering

- **eBPF Observability (`bpftrace` / BCC):** Production engineers attach eBPF probes to kernel tracepoints (`syscalls:sys_enter_openat`, `tcp:tcp_retransmit_skb`) with near-zero overhead (<1% CPU) without loading unsafe third-party `.ko` kernel modules.
- **Pressure Stall Information (PSI):** cgroups v2 exposes `/sys/fs/cgroup/.../cpu.pressure`, `memory.pressure`, and `io.pressure`, enabling `systemd-oomd` to proactively kill runaway cgroups *before* the entire host freezes from thrashing.

---

## 14. Practical Laboratories

### Lab B4.1: Namespaces, cgroups v2 Limits, `systemd` Drop-Ins, and Fault Injection

1. **Learning objective:** Manually create isolated Linux namespaces with `unshare`, enforce a cgroup v2 memory limit via `systemd-run`, and diagnose a deliberately broken unit + `sysctl` fault.
2. **Required knowledge:** Sections 3, 5, 7, 8, and 11.
3. **Required environment:** Linux VM (kernel 5.x/6.x with cgroups v2 unified hierarchy) and `systemd`.
4. **System topology:** Single-host `systemd` + cgroups v2 + `unshare` namespace.
5. **Naming plan:** `sea-worker.service` (from Section 9) and transient unit `sea-memtest`.
6. **Initial conditions:** Root/sudo access.
7. **Tasks:**
   - **Task A (Manual Namespace Isolation):** Run `sudo unshare --pid --fork --mount-proc --uts bash` -> inside the shell, run `hostname isolated-box && ps aux`. Observe PID 1 is `bash` and hostname is changed without affecting the host. Exit.
   - **Task B (cgroups v2 Memory Limit):** Run `sudo systemd-run --unit=sea-memtest -p MemoryMax=32M python3 -c "a = 'x' * (64 * 1024 * 1024)"` and inspect `systemctl status sea-memtest` and `journalctl -u sea-memtest`.
   - **Task C (Systemd Drop-in):** Run `sudo systemctl edit sea-worker.service` (or create `/etc/systemd/system/sea-worker.service.d/override.conf`) to set `MemoryMax=256M`, then `systemctl daemon-reload && systemctl show sea-worker.service -p MemoryMax`.
8. **Expected behavior:** Task A isolates PIDs and hostname. Task B triggers cgroup v2 OOM killer (`oom-kill`). Task C updates `MemoryMax` to `268435456` without editing the vendor/base unit file.
9. **Verification commands & expected outputs:**
   - `systemctl show sea-worker.service -p MemoryMax` -> `MemoryMax=268435456`.
   - `journalctl -u sea-memtest -n 10` -> shows `oom-kill` / `Main process exited`.
10. **Failure scenarios (Fault Injection):**
    - Fault 1: In `sea-worker.service`, change `ExecStart=` to `/usr/bin/nonexistent`, run `systemctl daemon-reload && systemctl restart sea-worker.service` -> diagnose `status=203/EXEC` via `systemctl status` and `journalctl -u sea-worker`.
    - Fault 2: Mask `sea-worker.service` (`sudo systemctl mask sea-worker`), attempt `sudo systemctl start sea-worker` -> observe `Unit sea-worker.service is masked`.
11. **Systematic troubleshooting guide:** Follow Section 11 steps 2–5 (`systemctl status`, `journalctl -u`, `systemctl cat`, `systemd-analyze verify`).
12. **Cleanup and recovery:** `sudo systemctl unmask sea-worker.service && sudo systemctl disable --now sea-worker.service`, `sudo rm -rf /etc/systemd/system/sea-worker.service* /etc/sysctl.d/99-sea-tuning.conf`, `sudo systemctl daemon-reload && sudo sysctl --system`.
13. **Further experiments:** Run `systemd-analyze plot > boot.svg` or `systemd-analyze critical-chain` to profile host boot latency.

---

## 15. Assessment

| Level | Competency Question / Task | Expected Answer / Verification Criteria |
| :--- | :--- | :--- |
| **Level 1 (Recall)** | What is the role of `initramfs` during the Linux boot sequence? | Provides early-userspace drivers (NVMe, RAID, LVM, LUKS) and scripts needed to locate and mount the real `/` filesystem before `switch_root` to PID 1. |
| **Level 2 (Comprehension)** | Why do `Wants=` and `Requires=` in a `systemd` unit file not guarantee startup order, and which directives control ordering? | `Wants=`/`Requires=` define *requirement* dependencies only; `Before=` and `After=` control *ordering*. Without them, `systemd` starts units in parallel. |
| **Level 3 (Application)** | Write the `journalctl` command to display only `err`-level or higher logs from `sshd.service` since the previous boot in JSON format. | `journalctl -u sshd.service -b -1 -p err -o json-pretty` |
| **Level 4 (Analysis)** | An engineer sets `nofile 65536` in `/etc/security/limits.conf`, yet `nginx.service` still fails with `Too many open files` at `1024`. Why? | `/etc/security/limits.conf` is enforced by `pam_limits.so` only for PAM login sessions, not `systemd` system services. Set `LimitNOFILE=65536` in a `systemd` drop-in. |
| **Level 5 (Synthesis)** | Design a production isolation and observability blueprint for a multi-service Linux host running untrusted worker daemons. | Use `systemd` units with `DynamicUser=yes`, `ProtectSystem=strict`, `PrivateTmp=yes`, empty `CapabilityBoundingSet=`, cgroups v2 `MemoryMax=`/`CPUQuota=`/`TasksMax=`, SELinux/AppArmor enforcing, persistent `journald` with size caps, and eBPF tracepoint monitoring. |

---

## 16. References

1. **Linux `man-pages`**: `systemd(1)`, `systemctl(1)`, `journalctl(1)`, `systemd.unit(5)`, `systemd.service(5)`, `systemd.exec(5)`, `sysctl(8)`, `sysctl.d(5)`, `cgroups(7)`, `namespaces(7)`, `unshare(1)`, `bpf(2)`
2. **Linux Kernel Documentation**: *Control Group v2* (`Documentation/admin-guide/cgroup-v2.rst`) — https://docs.kernel.org/admin-guide/cgroup-v2.html
3. **systemd Upstream Documentation**: https://systemd.io/
4. **eBPF Official Documentation**: https://ebpf.io/what-is-ebpf/
5. **Red Hat Enterprise Linux 9 Documentation**: *Using SELinux* & *Managing Systemd Services*
6. **Ubuntu / Debian Documentation**: *AppArmor* (`man 7 apparmor`) & `initramfs-tools(8)`
