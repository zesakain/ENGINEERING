# Lab 01: Linux Internals and systemd

## 1. Objective

Inspect Linux process lifecycles, file descriptors, and kernel capabilities through `/proc` and `strace`; build a custom `systemd` service unit with socket activation, a timer unit, and resource/capability sandboxing; query structured logs with `journalctl`; and diagnose a deliberate unit configuration failure.

---

## 2. Required Knowledge

- Linux process model (`fork`, `execve`, PIDs, PPIDs, signals, exit codes)
- Virtual filesystems (`/proc`, `/sys`, `/run`)
- POSIX permissions and Linux Capabilities (`CAP_NET_BIND_SERVICE`, `CAP_SYS_ADMIN`)
- `systemd` unit types (`.service`, `.socket`, `.timer`) and `journald`

---

## 3. Prerequisites

- Completed [Lab Environment Setup](../environment/lab-environment-setup.md)
- A Debian 12, Ubuntu 24.04, or Rocky Linux 9 VM (or host with `systemd` PID 1)
- Root / `sudo` privileges
- Packages installed: `strace`, `python3`, `iproute2`, `libcap2-bin` (Debian/Ubuntu) or `libcap` (RHEL)

```bash
# Debian/Ubuntu
sudo apt-get update && sudo apt-get install -y strace python3 libcap2-bin iproute2

# RHEL/Rocky
sudo dnf install -y strace python3 libcap iproute
```

---

## 4. Environment

- **Platform**: Single KVM/libvirt VM (`lab-01-linux`, 2 vCPU, 2 GB RAM)
- **OS**: Debian 12 (Bookworm) or Rocky Linux 9
- **Init System**: `systemd` (PID 1)

---

## 5. Network and System Topology

```mermaid
flowchart LR
    Client["Local Client (curl / nc)"] -->|TCP :8091| Socket["systemd: sea-echo.socket\n(PID 1 holds listening FD 3)"]
    Socket -->|Spawns on demand| Service["sea-echo.service\n(/usr/local/bin/sea-echo.py)"]
    Service -->|stdout/stderr| Journald["systemd-journald\n(/run/log/journal)"]
    Timer["sea-heartbeat.timer\n(OnCalendar=*:0/1)"] -->|Triggers| Heartbeat["sea-heartbeat.service"]
    Heartbeat -->|Logs| Journald
    Service --- Proc["/proc/<PID>/{fd,status,cgroup,maps}"]
```

---

## 6. IP Addressing and Naming Plan

| Component | Identifier / Endpoint | Purpose |
| :--- | :--- | :--- |
| Loopback Interface | `127.0.0.1:8091` | Socket-activated TCP service endpoint |
| Service Account | `sea-svc` (system user, no login shell) | Least-privilege execution identity |
| Echo Service Unit | `/etc/systemd/system/sea-echo.service` | Socket-activated Python TCP server |
| Echo Socket Unit | `/etc/systemd/system/sea-echo.socket` | Listens on `127.0.0.1:8091` before service starts |
| Heartbeat Timer/Service | `/etc/systemd/system/sea-heartbeat.{timer,service}` | Periodic health log emitter |

---

## 7. Initial System State

1. Clean VM booted with `systemd` as PID 1.
2. No custom `sea-*` units exist in `/etc/systemd/system/`.
3. Port `127.0.0.1:8091` is unbound (`ss -tlnp | grep 8091` returns empty).
4. Take a pre-lab snapshot:
   ```bash
   virsh -c qemu:///system snapshot-create-as lab-01-linux clean-baseline
   ```

---

## 8. Implementation Tasks

### Task 1: Inspect Process Internals via `/proc` and `strace`

1. Trace system calls of a simple command (`ls /etc/systemd/system`) and summarize syscall counts:
   ```bash
   strace -c ls /etc/systemd/system
   ```
2. Trace file-open and network syscalls of `ip addr`:
   ```bash
   strace -e trace=openat,socket,sendto,recvmsg ip addr show lo
   ```
3. Inspect PID 1 (`systemd`) capabilities and cgroup placement via `/proc/1/status`:
   ```bash
   grep -E '^(Name|Pid|PPid|Uid|Gid|CapInh|CapPrm|CapEff|CapBnd):' /proc/1/status
   capsh --decode="$(awk '/^CapEff:/ {print $2}' /proc/1/status)"
   cat /proc/1/cgroup
   ```

### Task 2: Create a Least-Privilege Service Account and Application Script

```bash
sudo useradd --system --no-create-home --shell /usr/sbin/nologin sea-svc
```

Create `/usr/local/bin/sea-echo.py` that accepts socket-passed file descriptor 3 (`LISTEN_FDS=1`, standard `systemd` socket-activation protocol) and responds with HTTP/1.1 `200 OK`:

```bash
cat <<'EOF' | sudo tee /usr/local/bin/sea-echo.py >/dev/null
#!/usr/bin/env python3
import os
import socket
import sys

def main():
    listen_fds = int(os.environ.get("LISTEN_FDS", "0"))
    if listen_fds < 1:
        sys.stderr.write("ERROR: Expected LISTEN_FDS >= 1 from systemd socket activation\n")
        sys.exit(1)

    # systemd passes the first listening socket on file descriptor 3
    srv = socket.fromfd(3, socket.AF_INET, socket.SOCK_STREAM)
    srv.settimeout(30.0)
    print("sea-echo: listening on inherited FD 3", flush=True)

    while True:
        try:
            conn, addr = srv.accept()
        except TimeoutError:
            print("sea-echo: idle timeout reached, exiting cleanly", flush=True)
            break
        with conn:
            _ = conn.recv(1024)
            body = f"sea-echo pid={os.getpid()} uid={os.getuid()}\n"
            resp = (
                "HTTP/1.1 200 OK\r\n"
                f"Content-Length: {len(body)}\r\n"
                "Connection: close\r\n\r\n"
                f"{body}"
            )
            conn.sendall(resp.encode("utf-8"))

if __name__ == "__main__":
    main()
EOF
sudo chmod 0755 /usr/local/bin/sea-echo.py
```

### Task 3: Create Socket-Activated and Sandboxed `systemd` Units

Create `/etc/systemd/system/sea-echo.socket`:

```ini
[Unit]
Description=SEA Echo Socket Activation Listener

[Socket]
ListenStream=127.0.0.1:8091
Accept=no
ReusePort=true

[Install]
WantedBy=sockets.target
```

Create `/etc/systemd/system/sea-echo.service`:

```ini
[Unit]
Description=SEA Echo Socket-Activated Service
Requires=sea-echo.socket
After=sea-echo.socket

[Service]
Type=simple
ExecStart=/usr/local/bin/sea-echo.py
User=sea-svc
Group=sea-svc

# Resource & Security Hardening
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ProtectHome=yes
CapabilityBoundingSet=
AmbientCapabilities=
MemoryMax=64M
CPUQuota=20%

[Install]
WantedBy=multi-user.target
```

Enable and start **only the socket** (not the service):

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now sea-echo.socket
```

### Task 4: Create a `systemd` Timer and Oneshot Service

Create `/etc/systemd/system/sea-heartbeat.service`:

```ini
[Unit]
Description=SEA Periodic Heartbeat Logger

[Service]
Type=oneshot
User=sea-svc
ExecStart=/bin/sh -c 'echo "sea-heartbeat ok at $(date -Is)"'
```

Create `/etc/systemd/system/sea-heartbeat.timer`:

```ini
[Unit]
Description=Run SEA Heartbeat every minute

[Timer]
OnCalendar=*:0/1
Persistent=true
AccuracySec=5s

[Install]
WantedBy=timers.target
```

Enable and start the timer:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now sea-heartbeat.timer
```

---

## 9. Expected Behavior

1. Immediately after enabling `sea-echo.socket`, `sea-echo.service` is **inactive (dead)**, while `127.0.0.1:8091` is held open by PID 1 (`systemd`).
2. Sending an HTTP request to `127.0.0.1:8091` causes `systemd` to fork/exec `sea-echo.service` on demand, passing FD 3, and the client receives `HTTP/1.1 200 OK` with the non-root UID of `sea-svc`.
3. After 30 seconds of idle time, `sea-echo.service` exits cleanly with status `0`, while `sea-echo.socket` continues listening.
4. `sea-heartbeat.timer` triggers `sea-heartbeat.service` every minute, recording entries in `journald`.

---

## 10. Verification Procedure

```bash
# 1. Confirm socket is active and service is inactive before first request
systemctl status sea-echo.socket --no-pager
systemctl is-active sea-echo.service || true

# 2. Verify PID 1 holds port 8091
sudo ss -tlnp | grep 8091

# 3. Trigger socket activation
curl -i http://127.0.0.1:8091/

# 4. Inspect running service, cgroup, and zero capabilities
systemctl status sea-echo.service --no-pager
PID=$(systemctl show -p MainPID --value sea-echo.service)
grep -E '^(Uid|CapEff):' "/proc/${PID}/status"
ls -l "/proc/${PID}/fd"

# 5. Verify timer and journald logs
systemctl list-timers sea-heartbeat.timer --no-pager
sudo journalctl -u sea-echo.service -u sea-heartbeat.service -n 20 --no-pager
```

---

## 11. Deliberate Failure Scenarios

### Failure Scenario A: Capability & Sandboxing Violation

Inject a fault where `sea-echo.service` attempts to bind a privileged port or write to `/etc`:

1. Edit `/etc/systemd/system/sea-echo.service` and temporarily change `ExecStart` to:
   ```ini
   ExecStart=/bin/sh -c 'touch /etc/sea-forbidden-test && /usr/local/bin/sea-echo.py'
   ```
2. Reload and restart:
   ```bash
   sudo systemctl daemon-reload
   sudo systemctl restart sea-echo.service
   ```
3. Observe failure (`Read-only file system` because `ProtectSystem=strict` mounts `/etc` read-only in the unit's mount namespace).

### Failure Scenario B: Broken Socket-Activation Dependency

1. Stop `sea-echo.socket` (`sudo systemctl stop sea-echo.socket`), then try to start `sea-echo.service` directly (`sudo systemctl start sea-echo.service`) after removing `Requires=sea-echo.socket`, or inspect `LISTEN_FDS` failure when started without socket activation.
2. Observe `status=1/FAILURE` and `ERROR: Expected LISTEN_FDS >= 1` in `journalctl -u sea-echo.service`.

---

## 12. Troubleshooting

Follow the systematic diagnostic sequence:

1. **Unit state & exit code**: `systemctl status <unit> --no-pager -l`
2. **Unit file syntax & drop-ins**: `systemd-analyze verify /etc/systemd/system/sea-echo.service`
3. **Effective merged properties**: `systemctl show sea-echo.service | grep -E 'ExecStart|User|ProtectSystem|Capability'`
4. **Structured logs**: `sudo journalctl -u sea-echo.service -b --no-pager`
5. **Syscall-level failure**: Run the exact command under `sudo -u sea-svc strace -f ...` to isolate `EACCES` vs `EROFS` vs `EADDRINUSE`.

Restore the working unit after testing Failure Scenarios A and B:

```bash
sudo sed -i 's|ExecStart=.*|ExecStart=/usr/local/bin/sea-echo.py|' /etc/systemd/system/sea-echo.service
sudo systemctl daemon-reload
sudo systemctl restart sea-echo.socket
```

---

## 13. Cleanup and Reset

```bash
sudo systemctl disable --now sea-echo.socket sea-echo.service sea-heartbeat.timer
sudo rm -f /etc/systemd/system/sea-echo.{socket,service} /etc/systemd/system/sea-heartbeat.{timer,service}
sudo systemctl daemon-reload
sudo rm -f /usr/local/bin/sea-echo.py
sudo userdel sea-svc
```

---

## 14. Extension Challenges

1. **DynamicUser**: Replace the static `sea-svc` account with `DynamicUser=yes` and `StateDirectory=sea-echo` in `sea-echo.service`, and inspect the ephemeral UID allocated in `/proc/<PID>/status`.
2. **File-Capable Binary**: Copy `/usr/bin/python3` or write a small C/Go binary, grant `CAP_NET_BIND_SERVICE` via `AmbientCapabilities=CAP_NET_BIND_SERVICE` and `CapabilityBoundingSet=CAP_NET_BIND_SERVICE`, and bind directly to port `80` as non-root `sea-svc` without socket activation.
3. **Boot Critical Path**: Run `systemd-analyze blame` and `systemd-analyze critical-chain` to identify the slowest unit in your VM boot path.
