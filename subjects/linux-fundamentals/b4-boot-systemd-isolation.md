# B4: Boot Architecture, Systemd, Resource Isolation, and Kernel Security

> **Module Status:** `Drafting` | **Domain:** B — Linux Fundamentals and Kernel Internals | **Prerequisites:** B1, B2, B3

---

## 1. Introduction and Problem Definition

A Linux server begins powered off with empty RAM and must deterministically transition from firmware initialization to a multi-service, isolated, observable operating system—often encrypted with LUKS, rooted on LVM/RAID/NVMe, and hosting dozens of mutually untrusted workloads. Historically, SysVinit booted services sequentially via fragile shell scripts, lacked dependency-based socket activation or crash supervision, wrote unstructured text logs, and had no native mechanism to bound CPU/memory consumption per service or isolate process trees without full virtual machines.

Modern Linux solves this end-to-end through:
1. **Staged Boot Chain:** UEFI → GRUB2 → Linux Kernel + `initramfs` → PID 1 (`systemd`).
2. **Declarative Service & Log Management:** `systemd` parallelizes boot via unit dependencies, socket/timer activation, and `systemd-journald` structured binary logging.
3. **Kernel Isolation & Tuning Primitives:** **Namespaces** (virtualizing visibility), **cgroups v2** (bounding CPU/memory/I/O), **`sysctl`** (runtime kernel tuning), **eBPF** (safe in-kernel programmability), and **Mandatory Access Control** (**SELinux** / **AppArmor**).

---

## 2. History and Terminology

### Historical Evolution

1. **SysVinit (1983–2010) → Upstart → `systemd` (2010):** Lennart Poettering and Kay Sievers introduced `systemd` to replace sequential shell-script init with declarative unit graphs, cgroup-based process tracking (so forked daemons cannot escape supervision), and socket activation.
2. **cgroups v1 (2007) → cgroups v2 (Linux 4.5, 2016):** cgroups v1 had separate, uncoordinated hierarchies per controller (`cpu`, `memory`, `blkio`). cgroups v2 unified them into a single hierarchy (`/sys/fs/cgroup`), enabling coordinated memory/I/O pressure stall accounting (PSI).
3. **Linux Namespaces (2002–2016):** Starting with `mnt` (`CLONE_NEWNS` in 2.4.19) through `pid`, `net`, `ipc`, `uts`, `user`, `cgroup`, and `time`, namespaces became the kernel foundation of Linux containers (Docker, Podman, Kubernetes).
4. **BPF (1992) → eBPF (Linux 3.18, 2014):** Extended Berkeley Packet Filter evolved from a packet-filtering VM into a general-purpose, verifier-checked in-kernel bytecode engine for observability, networking (XDP/Cilium), and security (seccomp/LSM).

### Canonical Vocabulary

| Term | Definition |
| :--- | :--- |
| **UEFI / ESP** | *Unified Extensible Firmware Interface* / *EFI System Partition* (`vfat` partition mounted at `/boot/efi`, holding `.efi` bootloaders). |
| **`initramfs`** | *Initial RAM Filesystem* — compressed `cpio` archive loaded by GRUB2 into RAM (`tmpfs`), containing storage/LUKS/LVM drivers needed to mount the real `/` filesystem. |
| **PID 1** | First userspace process started by the kernel (`/sbin/init` -> `/lib/systemd/systemd`); adopts orphan processes and manages system lifecycle. |
| **Unit / Target** | Declarative `systemd` resource (`.service`, `.socket`, `.timer`, `.mount`, `.target` synchronization point). |
| **cgroups v2** | *Control Groups v2* — unified kernel hierarchy enforcing resource limits (`cpu.max`, `memory.max`, `pids.max`, `io.max`) on process groups. |
| **Namespace** | Kernel isolation primitive wrapping global resources (PIDs, network stack, mounts, hostnames, UIDs) so processes see a private instance. |
| **MAC** | *Mandatory Access Control* — kernel-enforced security policy (SELinux, AppArmor) that restricts even `root` (`UID 0`) processes. |
| **eBPF** | *Extended Berkeley Packet Filter* — sandboxed, JIT-compiled kernel bytecode verified for termination and memory safety before execution. |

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

- **`ulimit` (`setrlimit(2)` / `/etc/security/limits.conf`):** Per-**process** limits inherited across `fork()` (e.g., `nofile` open FDs, `nproc` processes, `memlock`, `core`). Note: `systemd` services **ignore** `/etc/security/limits.conf`—you must set `LimitNOFILE=`, `LimitNPROC=` in the unit file!
- **cgroups v2 (`/sys/fs/cgroup`):** Per-**group** (entire service slice, including all forked workers) accounting and hard enforcement (`MemoryMax=`, `CPUQuota=`, `TasksMax=`).

### 3.4 SELinux vs. AppArmor

| Feature | SELinux (RHEL / Rocky / AlmaLinux) | AppArmor (Debian / Ubuntu) |
| :--- | :--- | :--- |
| **Labeling Model** | **Inode-based** security contexts (`user:role:type:level`, e.g., `httpd_t` accessing `httpd_sys_content_t`). | **Pathname-based** profiles (`/etc/apparmor.d/usr.sbin.nginx`). |
| **Enforcement Modes** | `Enforcing`, `Permissive`, `Disabled` (`getenforce`, `setenforce 0`). | `Enforce`, `Complain`, `Unconfined` (`aa-status`, `aa-complain`). |
| **Common Pitfall** | Moving (`mv`) a file preserves its old SELinux label; copying (`cp`) inherits destination's label (`restorecon -Rv` fixes it). | Symlinks or hard links outside profile paths; `aa-logprof` updates profiles. |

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

### 5.1 `systemd` Dependency & Activation Lifecycle
- **Ordering (`Before=`, `After=`) vs. Requirement (`Requires=`, `Wants=`, `BindsTo=`):**
  - `Wants=network-online.target` pulls in the target, **without** failing if it fails; `Requires=` fails the dependent unit if the dependency fails.
  - **Crucial rule:** `Wants=`/`Requires=` do **not** imply ordering! Without `After=`, `systemd` starts both units in parallel.
- **Socket Activation:** `systemd` binds the listening socket (e.g., `0.0.0.0:80`) at boot via `.socket`, holds incoming connections in the kernel backlog, and spawns `.service` on-demand when the first packet arrives—passing the pre-opened socket FD (`SD_LISTEN_FDS_START = 3`).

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

### 7.1 `systemctl` (Control `systemd` Manager)

1. **Binary identity**: `/usr/bin/systemctl`; package `systemd`.
2. **Purpose & problem solved**: Manages `systemd` units, targets, cgroup slices, and boot state over D-Bus (`/run/systemd/private`).
3. **Syntax grammar**: `systemctl [OPTIONS...] COMMAND [UNIT...]`
4. **Options & modifiers**:
   - `start` / `stop` / `restart` / `reload` / `status`: Runtime control.
   - `enable [--now]` / `disable`: Manage `[Install]` symlinks in `/etc/systemd/system/`.
   - `mask` / `unmask`: Symlink unit to `/dev/null` (prevents manual *and* dependency startup).
   - `daemon-reload`: Re-parse unit files after edits.
   - `edit <unit>` / `cat <unit>` / `show <unit>`: Create drop-in overrides (`override.conf`) / view merged unit / dump all properties.
   - `list-units --failed` / `list-dependencies <unit>`.
5. **Input**: Unit names (`.service` suffix optional), D-Bus responses.
6. **Output**: Human status + recent journal lines (`status`), or key=value (`show`).
7. **Side effects**: Starts/stops cgroups, creates/removes `/etc/systemd/system/` symlinks, mutates PID 1 state.
8. **Permissions**: Read-only queries (`status`, `cat`, `show`) work unprivileged; state mutations require `root` (or `polkit` authorization).
9. **Exit status**: `0` on success/active; `3` on `status`/`is-active` when inactive; `4` if unit not found.
10. **Verification**: `systemctl is-active <unit>`, `systemctl is-enabled <unit>`, `systemd-analyze verify <unit>`.
11. **Error diagnosis**: `Unit foo.service is masked` -> symlinked to `/dev/null`; `Failed with result 'exit-code'` -> check `journalctl -u foo.service`.
12. **Discovery**: `man 1 systemctl`, `man 5 systemd.unit`, `man 5 systemd.service`.
13. **Distribution/version notes**: Identical upstream tool across Debian and RHEL; `systemd-analyze security <unit>` scores unit sandboxing.

### 7.2 `journalctl` (Query `systemd-journald` Logs)

1. **Binary identity**: `/usr/bin/journalctl`; package `systemd`.
2. **Purpose & problem solved**: Queries indexed, structured binary logs from `/run/log/journal` (volatile) and `/var/log/journal` (persistent).
3. **Syntax grammar**: `journalctl [OPTIONS...] [MATCHES...]`
4. **Options & modifiers**:
   - `-u <unit>`: Filter by `_SYSTEMD_UNIT`.
   - `-b [0|-1]`: Current boot (`0`) or previous boot (`-1`, requires persistent storage).
   - `-p err` (or `0..7`): Filter by syslog priority (`emerg`..`debug`).
   - `-f`: Follow live tail.
   - `-k`: Kernel messages only (`dmesg`).
   - `--since "10 minutes ago"` / `--until "2026-01-01 12:00"`.
   - `-o json-pretty` / `-o short-iso`: Output format (`json` exposes all structured fields like `_PID`, `_UID`, `_COMM`).
5. **Input**: Binary journal files + filter matches (`_PID=1234`, `SYSLOG_IDENTIFIER=sshd`).
6. **Output**: Paginated text or JSON to `stdout`.
7. **Side effects**: Read-only (except `--vacuum-size=`, `--vacuum-time=`, `--rotate` which prune old journals).
8. **Permissions**: `root`, or members of `systemd-journal` (and `adm` on Debian/Ubuntu) can read all logs; unprivileged users see only their own UID's logs.
9. **Exit status**: `0` on success; `1` on error.
10. **Verification**: `journalctl --disk-usage`, `journalctl --verify` (checks cryptographic/CRC integrity).
11. **Error diagnosis**: `No entries` for `-b -1` -> `/var/log/journal` directory does not exist (volatile logging only).
12. **Discovery**: `man 1 journalctl`, `man 7 systemd.journal-fields`.
13. **Distribution/version notes**: Debian/Ubuntu creates `/var/log/journal` by default on modern releases; RHEL 9 also persists by default (`Storage=auto`).

### 7.3 `sysctl` (Configure Kernel Parameters at Runtime)

1. **Binary identity**: `/usr/sbin/sysctl`; package `procps` (Debian) / `procps-ng` (RHEL).
2. **Purpose & problem solved**: Reads and modifies kernel runtime tunable parameters exposed under `/proc/sys/`.
3. **Syntax grammar**: `sysctl [options] [variable[=value]] ...`
4. **Options & modifiers**:
   - `-a`: Display all readable kernel parameters.
   - `-w key=value`: Write parameter at runtime (non-persistent).
   - `-p [file]`: Load settings from file (default `/etc/sysctl.conf`).
   - `--system`: Load all `/etc/sysctl.d/*.conf`, `/run/sysctl.d/*.conf`, `/usr/lib/sysctl.d/*.conf` in standard precedence order.
5. **Input**: Dotted key names (`net.ipv4.ip_forward` -> `/proc/sys/net/ipv4/ip_forward`).
6. **Output**: `key = value` to `stdout`; `stderr` on unknown key or permission error.
7. **Side effects**: Immediately alters kernel subsystem behavior (networking, VM, FS, security).
8. **Permissions**: Reading most keys works unprivileged; writing requires `root` (`CAP_SYS_ADMIN` / `CAP_NET_ADMIN`).
9. **Exit status**: `0` on success; non-zero if key missing or write denied.
10. **Verification**: `sysctl <key>` or `cat /proc/sys/<path>`.
11. **Error diagnosis**: `sysctl: cannot stat /proc/sys/net/bridge/...: No such file or directory` -> kernel module (`br_netfilter`) is not loaded yet!
12. **Discovery**: `man 8 sysctl`, `man 5 sysctl.d`, kernel `Documentation/admin-guide/sysctl/`.
13. **Distribution/version notes**: Both Debian 12+ and RHEL 9 deprecate `/etc/sysctl.conf` in favor of `/etc/sysctl.d/99-*.conf` applied by `systemd-sysctl.service`.

---

## 8. Configuration Language

### 8.1 `systemd` Unit Files (`/etc/systemd/system/*.service`)
- **Purpose & parser:** Parsed by PID 1 (`systemd`) at boot and on `systemctl daemon-reload`.
- **Lexical & syntactic structure:** INI-style sections (`[Unit]`, `[Service]`, `[Install]`) with `Key=Value` directives; `#` or `;` comments. Assigning an empty value (`ExecStart=`) in a drop-in **clears** the previous list before appending!
- **Data types:** Booleans (`yes`/`no`), durations (`5s`, `10min`), byte sizes (`512M`, `2G`), percentages (`50%`), absolute command paths (no shell `PATH` lookup; no shell pipelines unless invoked via `/bin/sh -c`).
- **Scope & precedence:** `/etc/systemd/system/` (admin, highest) > `/run/systemd/system/` (runtime) > `/usr/lib/systemd/system/` (vendor packages). Drop-ins in `<unit>.d/*.conf` merge on top of the base unit.
- **Validation:** `systemd-analyze verify /etc/systemd/system/myapp.service`.
- **Error behavior:** Invalid directives are logged to `journald` and ignored; missing `ExecStart=` fails the unit.

### 8.2 `sysctl.d` (`/etc/sysctl.d/*.conf`) & `journald.conf` (`/etc/systemd/journald.conf`)
- **`sysctl.d`:** `key = value` pairs (`#` comments). Applied in lexical order (`99-custom.conf` overrides `10-default.conf`). Validated via `sysctl --system`.
- **`journald.conf`:** INI `[Journal]` section (`Storage=persistent`, `SystemMaxUse=1G`, `MaxRetentionSec=1month`, `Compress=yes`). Reloaded via `systemctl restart systemd-journald`.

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
| **`sysctl -p` fails on boot for `net.bridge.*`** | `br_netfilter` module loaded *after* `systemd-sysctl.service`. | Add `br_netfilter` to `/etc/modules-load.d/` so it loads before `sysctl`. |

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
