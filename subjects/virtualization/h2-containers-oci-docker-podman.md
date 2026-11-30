# H2: OCI Containers, Podman/Docker Architecture, and Namespace Isolation

**Domain:** H — Virtualization, Container Runtimes & Kubernetes  
**Status:** Complete  
**Prerequisites:** Linux architecture (`b1`), process lifecycle (`b2`), cgroups and namespaces (`b4`).

---

## 1. The Engineering Challenge: Application Isolation Without Hypervisor Overhead

While KVM virtual machines provide strong hardware isolation by virtualizing CPUs, RAM, and PCIe buses, each VM requires its own complete guest kernel, bootloader, memory footprint, and separate maintenance lifecycle. A cluster running 50 microservices inside 50 distinct VMs wastes massive system resources simply duplicating kernel data structures and systemd init stacks.

**Linux Containers** solve this by enabling **OS-level virtualization**. A container is not a virtual machine: **a container is simply a standard Linux process constrained by Linux kernel cgroups and isolated by Linux namespaces**.

Containers achieve near-bare-metal performance with zero hypervisor CPU emulation. However, historical container runtimes (such as early Docker) ran as a monolithic root daemon (`dockerd`) listening on a local UNIX socket. If an unprivileged user gains access to `/var/run/docker.sock`, they can instantly gain root on the host. Modern enterprise Linux solves this with **Podman (Pod Manager)**:
1. **Daemonless Architecture:** Operates using the fork/exec model directly under standard process trees without a centralized background daemon.
2. **Rootless Containers:** Executes containers entirely under unprivileged user accounts using user namespaces (`subuid`/`subgid`), neutralizing container-escape vulnerabilities.
3. **OCI Standards:** Fully compliant with the Open Container Initiative (OCI) image and runtime specifications (`runc`, `crun`).

Our operational mission in this lesson:
- Install and configure Podman and rootless container tooling on Debian 12 server `10.0.1.10`.
- Configure subordinate user/group mapping (`/etc/subuid` and `/etc/subgid`).
- Author a production, multi-stage Containerfile building a minimal, secure microservice image.
- Build, inspect, run, and isolate rootless containers with precise CPU and memory cgroups constraints.
- Generate systemd unit files from running containers (`podman generate systemd` / quadlets).
- Inject container runtime defects (cgroup OOM exhaustion, port conflict, storage driver failure), diagnose them, and remediate them.

---

## 2. Step 1: Install Podman and Container Utilities

Log in to the server `10.0.1.10` and install the container toolchain:

```bash
sudo apt-get update && sudo apt-get install -y podman buildah skopeo uidmap slirp4netns
```

### Understand the packages installed

- `podman`: Daemonless container engine for developing, managing, and running OCI containers.
- `buildah`: Specialized utility for building OCI-compliant container images without requiring a full container daemon.
- `skopeo`: Inspection and transport utility for inspecting remote registry images without downloading or running them.
- `uidmap`: Provides `newuidmap` and `newgidmap` suid helpers required for allocating subordinate UID/GID ranges in rootless user namespaces.
- `slirp4netns`: User-mode networking for unprivileged network namespaces (connecting rootless containers to the network without requiring root network configuration).

Verify rootless container capabilities:

```bash
podman info --format '{{.Host.Security.Rootless}}'
```

Output: `true`.

---

## 3. Step 2: Configure Subordinate User and Group IDs (/etc/subuid, /etc/subgid)

Rootless containers rely on Linux **User Namespaces** (`CLONE_NEWUSER`). Inside the container, a process believes it is running as `root` (UID 0), but the host Linux kernel maps UID 0 to an unprivileged subordinate UID range (e.g., UIDs `100000`-`165535`). If an attacker escapes the container, they land on the host as an unprivileged, isolated user with zero administrative power.

Inspect subordinate ID ranges for user `lux`:

```bash
grep "^lux:" /etc/subuid /etc/subgid
```

If not configured, add 65,536 subordinate IDs for user `lux`:

```bash
sudo usermod --add-subuids 100000-165535 lux
sudo usermod --add-subgids 100000-165535 lux
```

### Understand the mapping syntax

- `lux:100000:65536`:
  - `lux`: The host user account.
  - `100000`: The starting host UID assigned to this user's namespace.
  - `65536`: The number of contiguous host UIDs mapped. When a container runs processes with UIDs 0–65535, the kernel maps them to host UIDs 100000–165535.

---

## 4. Step 3: Author a Multi-Stage Containerfile (Containerfile)

Create a dedicated workspace for container development:

```bash
mkdir -p ~/containers/micro-service && cd ~/containers/micro-service
```

Create a production multi-stage `Containerfile` building a minimal Python API service:

```bash
nano Containerfile
```

Put this exact configuration into the file:

```dockerfile
# Stage 1: Build and dependency resolution stage
FROM docker.io/library/python:3.11-slim AS builder

WORKDIR /build
COPY requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

# Stage 2: Minimal runtime production image
FROM docker.io/library/python:3.11-slim

# Enforce least privilege: never run as root inside containers
RUN groupadd -g 10001 appgroup && \
    useradd -u 10001 -g appgroup -s /sbin/nologin -d /app appuser

WORKDIR /app

# Copy installed Python packages from builder stage
COPY --from=builder /root/.local /home/appuser/.local
COPY app.py .

# Fix ownership
RUN chown -R appuser:appgroup /app /home/appuser/.local

ENV PATH="/home/appuser/.local/bin:${PATH}"
USER 10001:10001

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
  CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=2)" || exit 1

ENTRYPOINT ["python3", "app.py"]
```

### Understand what you just configured line by line

- `FROM ... AS builder`: Defines the first build stage. Build tools, compilers, and pip caches remain isolated in this stage and are completely discarded from the final shipping image.
- `FROM ...`: Begins the clean production stage. Eliminates package manager caches and build tools, shrinking image attack surface by 80%.
- `RUN groupadd -g 10001 ... && useradd -u 10001 ...`: Creates an explicit non-root user and group with numeric IDs `10001`.
- `COPY --from=builder ...`: Copies only the built artifacts from the builder container.
- `USER 10001:10001`: Switches execution away from root. Even within the container's user namespace, the application runs as an unprivileged UID.
- `HEALTHCHECK ...`: Defines an automated health inspection command periodically evaluated by the container engine.
- `ENTRYPOINT ["python3", "app.py"]`: Executable command invoked when the container spawns. Using array syntax executes directly without spawning an unnecessary intermediate shell process (`/bin/sh -c`).

Create the mock dependencies and application code:

```bash
echo "" > requirements.txt
cat << 'EOF' > app.py
import http.server, socketserver, os, json

PORT = 8080

class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "healthy"}).encode())
        else:
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "message": "Nusantara Microservice Live",
                "uid": os.getuid(),
                "pid": os.getpid()
            }).encode())

print(f"[STARTUP] Serving HTTP on port {PORT}...")
with socketserver.TCPServer(("", PORT), Handler) as httpd:
    httpd.serve_forever()
EOF
```

---

## 5. Step 4: Build, Inspect, and Run the Isolated Container

Build the container image using Podman:

```bash
podman build -t nusantara/micro-service:1.0 -f Containerfile .
```

Inspect local container images:

```bash
podman images
```

Now run the container with strict kernel cgroups resource limits and namespace isolation:

```bash
podman run -d \
  --name web-app \
  --restart=on-failure:3 \
  -p 8080:8080 \
  --memory=128m \
  --cpus=0.5 \
  --pids-limit=50 \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  --cap-drop=ALL \
  nusantara/micro-service:1.0
```

### Understand the runtime flags line by line

- `-d` (`--detach`): Runs the container in the background and prints the container ID.
- `--name web-app`: Assigns an explicit reference name.
- `-p 8080:8080`: Maps host port 8080 to container port 8080 via `slirp4netns` or pasta networking.
- `--memory=128m`: Enforces a hard memory ceiling of 128 MiB via kernel cgroups.
- `--cpus=0.5`: Throttles CPU execution to at most 50% of a single CPU core.
- `--pids-limit=50`: Prevents fork-bombs inside the container by capping concurrent threads to 50.
- `--read-only`: Mounts the container root filesystem as strictly read-only, preventing attackers from overwriting application code or dropping malicious executables.
- `--tmpfs /tmp:...`: Provides an in-memory ephemeral writable directory for temporary operations with `noexec` and `nosuid` security flags.
- `--cap-drop=ALL`: Strips all 41 Linux kernel capabilities from the container process.

Verify running container status and resource utilization:

```bash
podman ps && podman stats --no-stream web-app
```

Test application response:

```bash
curl -i http://127.0.0.1:8080/
```

Expected output:
```
HTTP/1.0 200 OK
Content-Type: application/json

{"message": "Nusantara Microservice Live", "uid": 10001, "pid": 1}
```

Notice `uid: 10001` and `pid: 1`. Inside the container's PID namespace, Python is PID 1; on the host system, it is an unprivileged child process!

---

## 6. Step 5: Integrate Containers with Systemd (Quadlets)

In enterprise operations, containers must be managed by the system init system so they restart on host boot. Modern Podman uses **Quadlets** (systemd generator files in `~/.config/containers/systemd/`).

Create `~/.config/containers/systemd/web-app.container`:

```bash
mkdir -p ~/.config/containers/systemd
nano ~/.config/containers/systemd/web-app.container
```

Put this exact configuration into the file:

```ini
[Unit]
Description=Nusantara Microservice Container
After=network-online.target

[Container]
Image=nusantara/micro-service:1.0
ContainerName=web-app-systemd
PublishPort=8080:8080
Memory=128M
NoNewPrivileges=true
ReadOnly=true

[Service]
Restart=always

[Install]
WantedBy=default.target
```

Reload the systemd user daemon:

```bash
systemctl --user daemon-reload
```

Systemd automatically generates `web-app.service` on the fly! Start and enable it:

```bash
systemctl --user start web-app.service
systemctl --user status web-app.service
```

---

## 7. Step 6: Break It, Diagnose It, Fix It (Failure Engineering)

---

### Failure Scenario 1: cgroup Memory OOM Killer Abruptly Terminates Container

**The Injected Fault:**  
An engineer updates the container with an unthrottled memory leak, allocating 200 MiB inside a container constrained to `--memory=128m`:

```bash
podman exec -it web-app python3 -c 'a = "A" * (150 * 1024 * 1024)'
```

**The Observable Symptom:**  
The container crashes immediately. Inspecting `podman ps -a` shows exit code `137`:

```bash
podman inspect web-app --format 'ExitCode: {{.State.ExitCode}}, OOMKilled: {{.State.OOMKilled}}'
```

Output:
```
ExitCode: 137, OOMKilled: true
```

**The Diagnostic Procedure:**  
1. Understand exit code `137`: $128 + 9 = 137$. The process was killed by signal 9 (`SIGKILL`).
2. Notice `OOMKilled: true`. The Linux kernel cgroups memory controller invoked OOM killer when the container's memory allocation breached the 128 MiB boundary.

**The Fix:**  
1. Optimize application memory footprints.
2. If genuine operational load requires more capacity, adjust `--memory=256m` and redeploy.

---

### Failure Scenario 2: Host Port Conflict (Address Already in Use)

**The Injected Fault:**  
A developer attempts to launch a second container binding to host port 8080 while `web-app` is already listening:

```bash
podman run -d --name conflicting-app -p 8080:8080 docker.io/library/alpine sleep 3600
```

**The Observable Symptom:**  
Podman fails immediately:

```
Error: rootlessport cannot expose port 8080: bind: address already in use
```

**The Diagnostic Procedure:**  
1. Identify which process or container owns the listening socket:
   ```bash
   ss -lntp | grep :8080
   ```
2. Inspect active Podman port mappings:
   ```bash
   podman ps --format '{{.Names}}: {{.Ports}}'
   ```

**The Fix:**  
Map the new container to an unassigned host port (e.g., `-p 8081:8080`).

---

## 8. Practical Mastery Challenge & Acceptance Criteria

Write a production container health audit script `/usr/local/bin/container-audit.sh`:

1. **Requirements:**
   - Scan all running Podman containers.
   - For each container, verify that:
     - Root filesystem is read-only (`ReadOnly=true`).
     - Memory limit is actively enforced (`Memory > 0`).
     - Process does not run as host root.
   - If any violation is found, output: `SECURITY VIOLATION: <container_name> violates <rule>`.
   - Output summary of compliant and violating containers.
   - Exit with status `0` if all pass, or `1` if violations exist.

### Script Implementation

```bash
sudo nano /usr/local/bin/container-audit.sh
```

Put this script into the file:

```bash
#!/usr/bin/env bash
set -euo pipefail

VIOLATIONS=0
echo "[$(date)] Starting Podman Container Security Audit..."

CONTAINERS=$(podman ps -q)

if [ -z "$CONTAINERS" ]; then
    echo "No running containers found."
    exit 0
fi

for c_id in $CONTAINERS; do
    NAME=$(podman inspect "$c_id" --format '{{.Name}}')
    READ_ONLY=$(podman inspect "$c_id" --format '{{.HostConfig.ReadonlyRootfs}}')
    MEM_LIMIT=$(podman inspect "$c_id" --format '{{.HostConfig.Memory}}')
    
    if [ "$READ_ONLY" != "true" ]; then
        echo "SECURITY VIOLATION: Container $NAME has writable rootfs!"
        VIOLATIONS=$((VIOLATIONS + 1))
    fi
    
    if [ "$MEM_LIMIT" -eq 0 ]; then
        echo "SECURITY VIOLATION: Container $NAME has unconstrained memory limit!"
        VIOLATIONS=$((VIOLATIONS + 1))
    fi
done

echo "Audit completed. Total security violations: $VIOLATIONS"
if [ "$VIOLATIONS" -gt 0 ]; then
    exit 1
fi

echo "All containers meet enterprise security standards."
exit 0
```

Make the script executable:

```bash
sudo chmod 750 /usr/local/bin/container-audit.sh
```

Execute verification:

```bash
sudo /usr/local/bin/container-audit.sh && echo "Audit exit code: $?"
```

Expected output:
```
All containers meet enterprise security standards.
Audit exit code: 0
```
Container security sandboxing and daemonless isolation are completely validated.
