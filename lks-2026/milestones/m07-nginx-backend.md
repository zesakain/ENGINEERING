# Milestone 07: Nginx Backend Web Tier (`web-01` & `web-02`)

**Track:** LKS 2026 Linear Engineering Learning Path  
**Primary OS:** Debian 12 (Bookworm)  
**Target Hosts:** `web-01.nusantara.id` (`10.0.2.11`), `web-02.nusantara.id` (`10.0.2.12`)  
**Prerequisites:** Milestones 01–06 (Base OS, IP/Routing, DNS, PKI/TLS)

---

## A. Learning Objective

By the end of this milestone, you will be able to:

1. Deploy and configure **Nginx** as a dedicated HTTP/1.1 backend origin server listening on non-privileged TCP port `8080` across two DMZ hosts (`web-01.nusantara.id` and `web-02.nusantara.id`).
2. Author isolated `server` blocks using Debian's `sites-available` / `sites-enabled` layout, serving distinct host-identifiable responses (`Hello from web-01` and `Hello from web-02`).
3. Explain Nginx's master–worker event-driven architecture (`epoll`, non-blocking sockets, `sendfile`) and why backend origins sit behind a reverse proxy/load balancer on port `8080`.
4. Verify socket binding, HTTP status codes, headers, and response payloads with `ss` and `curl`, and correlate client requests with `access.log` and `error.log` entries.
5. Diagnose and recover from common Nginx failure modes (port conflicts, syntax errors, broken symlinks, filesystem permission denials).

---

## B. Prerequisites

Before starting this milestone, confirm the following are operational from earlier milestones:

| Requirement | Verification Command | Expected State |
| :--- | :--- | :--- |
| DMZ network addressing | `ip -4 addr show` | `10.0.2.11/24` on `web-01`; `10.0.2.12/24` on `web-02` |
| Default gateway & routing | `ip route show` | Default via `10.0.2.254` (`fw.nusantara.id`) |
| Internal DNS resolution | `dig +short web-01.nusantara.id @10.0.1.10` | Returns `10.0.2.11` (and `10.0.2.12` for `web-02`) |
| Hostname identity | `hostnamectl --static` | `web-01` on `10.0.2.11`; `web-02` on `10.0.2.12` |
| Management access | `ss -tlnp \| grep :9000` | MGMT port `9000` preserved if in use; SSH reachable |

---

## C. Topology & Addressing Scope

Both backend web servers reside in the **DMZ** (`10.0.2.0/24`). Neither server is exposed directly to the WAN; instead, they accept HTTP/1.1 traffic on TCP port `8080` from the HAProxy load balancer (`web-lb.nusantara.id` at `10.0.2.10`, configured in Milestone 08) and administrative/diagnostic probes from the internal/management networks.

```mermaid
flowchart LR
    LB["web-lb.nusantara.id<br/>10.0.2.10 (DMZ)<br/>HAProxy (M08)"] -->|"HTTP :8080"| W1["web-01.nusantara.id<br/>10.0.2.11 (DMZ)<br/>Nginx :8080"]
    LB -->|"HTTP :8080"| W2["web-02.nusantara.id<br/>10.0.2.12 (DMZ)<br/>Nginx :8080"]
    DNS["dns.nusantara.id<br/>10.0.1.10 (INT)"] -.->|"A records"| LB
```

| Hostname | FQDN | Zone | IPv4 Address | Gateway | Service & Port | Document Root |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `web-01` | `web-01.nusantara.id` | DMZ | `10.0.2.11/24` | `10.0.2.254` | `nginx` (`0.0.0.0:8080`) | `/var/www/nusantara/html` |
| `web-02` | `web-02.nusantara.id` | DMZ | `10.0.2.12/24` | `10.0.2.254` | `nginx` (`0.0.0.0:8080`) | `/var/www/nusantara/html` |

---

## D. Architecture & Design Reasoning

### Why Separate Backend Origins (`web-01` & `web-02`)?
Running two independent backend instances eliminates single points of failure at the application tier and allows zero-downtime maintenance (draining one node while the other serves traffic). In Milestone 08, HAProxy distributes requests across both backends and performs active health checks against port `8080`.

### Why Port `8080` Without TLS on the Backends?
1. **TLS Termination at the Edge/LB:** Terminating TLS once at `web-lb.nusantara.id` (port `443`) centralizes X.509 certificate lifecycle management and reduces CPU overhead on backend workers.
2. **Clear Architectural Separation:** Binding origins to `8080` distinguishes internal backend traffic from standard edge HTTP (`80`) and avoids accidental direct exposure if port `80` is left disabled or firewalled.
3. **Host-Identifiable Responses:** Including `"Hello from web-01"` and `"Hello from web-02"` in the HTTP response body provides an immediate, deterministic signal when testing round-robin load balancing and failover in Milestone 08.

### Master–Worker Process Model
Nginx uses a **master process** (running as `root` to bind privileged ports if needed, read configuration, and manage worker lifecycle) and one or more **worker processes** (running as unprivileged `www-data` on Debian). Each worker is single-threaded and asynchronous, handling thousands of concurrent connections via an event loop rather than spawning a thread or process per connection.

---

## E. Protocol & Kernel Mechanics

1. **TCP Three-Way Handshake & `listen` Backlog:** When Nginx starts, the master process calls `socket()`, `setsockopt(SO_REUSEADDR)`, `bind(0.0.0.0:8080)`, and `listen(fd, 511)` (default backlog on Linux/Nginx). The Linux kernel maintains a **SYN queue** and an **accept queue** (`somaxconn`).
2. **Event Notification via `epoll`:** Worker processes inherit the listening file descriptor and register it with `epoll_create1()` / `epoll_ctl()`. When a client completes the TCP handshake, `epoll_wait()` wakes a worker, which calls `accept4()` with `SOCK_NONBLOCK`.
3. **HTTP/1.1 Request Parsing & Static File Delivery:**
   - The worker reads the HTTP request line (`GET / HTTP/1.1`) and headers (`Host`, `User-Agent`, `Connection`).
   - Using `openat()` and `fstat()`, Nginx locates `/var/www/nusantara/html/index.html`.
   - With `sendfile on;` (enabled by default in Debian's `nginx.conf`), the kernel transfers file pages directly from the page cache to the socket buffer via the `sendfile(2)` syscall—avoiding user-space `read()`/`write()` copies.
4. **Log Buffering & File Descriptors:** Workers write access entries to `/var/log/nginx/access.log` and errors to `/var/log/nginx/error.log`. During log rotation (`logrotate`), `SIGUSR1` instructs the master to reopen log file descriptors without dropping active client connections.

---

## F. Package, Service, and File Layout

On **Debian 12 (Bookworm)**, installing `nginx` provides the `nginx-core` binary and standard configuration hierarchy.

| Path / Unit | Purpose | Owner / Mode |
| :--- | :--- | :--- |
| `/usr/sbin/nginx` | Nginx binary | `root:root` `0755` |
| `/lib/systemd/system/nginx.service` | Systemd unit file (`ExecStartPre=/usr/sbin/nginx -t`) | `root:root` `0644` |
| `/etc/nginx/nginx.conf` | Main configuration (`user www-data;`, `events`, `http`) | `root:root` `0644` |
| `/etc/nginx/sites-available/` | Candidate virtual host definitions | `root:root` `0755` |
| `/etc/nginx/sites-enabled/` | Symlinks to active virtual hosts (included by `nginx.conf`) | `root:root` `0755` |
| `/etc/nginx/conf.d/` | Additional `http`-context snippets (`*.conf`) | `root:root` `0755` |
| `/var/www/nusantara/html/` | Custom document root for this milestone | `www-data:www-data` `0755` |
| `/var/log/nginx/access.log` | HTTP request log | `www-data:adm` `0640` |
| `/var/log/nginx/error.log` | Daemon & request error log | `www-data:adm` `0640` |

> **RHEL-family comparison note:** On RHEL/Rocky/AlmaLinux, Nginx does not use `sites-available/` or `sites-enabled/` by default; virtual hosts are placed directly in `/etc/nginx/conf.d/*.conf`, and the unprivileged user is `nginx` rather than `www-data`.

---

## G. Command Anatomy

Every command used in this milestone is broken down token-by-token below.

### 1. `sudo apt-get update && sudo apt-get install -y nginx curl`
- `sudo`: Execute with root privileges (`CAP_SYS_ADMIN` / `UID 0` required for `dpkg` and `/etc/` writes).
- `apt-get`: Debian APT CLI package manager.
- `update`: Refreshes `/var/lib/apt/lists/` from `/etc/apt/sources.list`.
- `&&`: Shell logical AND; runs the install only if `update` exits `0`.
- `install`: Downloads and unpacks specified packages and dependencies.
- `-y`: Automatically answers "yes" to confirmation prompts.
- `nginx curl`: Target packages (`nginx` metapackage + `curl` HTTP client).

### 2. `sudo nginx -t`
- `nginx`: Main web server binary (`/usr/sbin/nginx`).
- `-t`: **Test configuration** mode. Parses `/etc/nginx/nginx.conf` and all `include`d files, validates directive syntax, checks referenced file paths, and exits `0` (valid) or `1` (invalid) without starting or reloading the daemon.

### 3. `sudo ln -s /etc/nginx/sites-available/nusantara-backend.conf /etc/nginx/sites-enabled/`
- `ln`: Create file links.
- `-s`: Symbolic (soft) link rather than hard link.
- `/etc/nginx/sites-available/nusantara-backend.conf`: Source target file.
- `/etc/nginx/sites-enabled/`: Destination directory where `nginx.conf` globs `include /etc/nginx/sites-enabled/*;`.

### 4. `sudo systemctl reload nginx`
- `systemctl`: Systemd control utility.
- `reload`: Sends `ExecReload` (`/usr/sbin/nginx -g 'daemon on; master_process on;' -s reload`), which sends `SIGHUP` to the master process. The master validates the config, spawns new workers with the new config, and gracefully drains old workers.

### 5. `curl -i http://10.0.2.11:8080/`
- `curl`: Client URL transfer tool.
- `-i` (`--include`): Prints HTTP response status line and headers before the response body.
- `http://10.0.2.11:8080/`: Scheme (`http`), target IPv4 (`10.0.2.11`), explicit TCP port (`8080`), and URI path (`/`).

### 6. `ss -tlnp | grep 8080`
- `ss`: Socket statistics utility from `iproute2` (queries kernel netlink `sock_diag`).
- `-t`: Filter TCP sockets.
- `-l`: Show only `LISTEN` state sockets.
- `-n`: Numeric output (do not resolve ports/IPs to names).
- `-p`: Show owning process name and PID (requires `sudo` for processes owned by other users).
- `| grep 8080`: Filters output lines containing `8080`.

---

## H. Configuration Anatomy

### Virtual Host File: `/etc/nginx/sites-available/nusantara-backend.conf`

```nginx
server {
    listen 8080 default_server;
    listen [::]:8080 default_server;

    server_name web-01.nusantara.id _;

    root /var/www/nusantara/html;
    index index.html;

    access_log /var/log/nginx/nusantara-access.log combined;
    error_log  /var/log/nginx/nusantara-error.log warn;

    location / {
        try_files $uri $uri/ =404;
    }

    location /healthz {
        access_log off;
        return 200 "OK\n";
        add_header Content-Type text/plain;
    }
}
```

| Directive | Context | Data Type / Syntax | Meaning & Behavior |
| :--- | :--- | :--- | :--- |
| `server { ... }` | `http` | Block | Defines a virtual server instance. |
| `listen 8080 default_server;` | `server` | `port [flags]` | Binds IPv4 `0.0.0.0:8080`. `default_server` handles requests whose `Host` header does not match another `server_name`. |
| `listen [::]:8080 default_server;` | `server` | `ipv6:port [flags]` | Binds IPv6 `[::]:8080` (safe to omit if IPv6 is disabled, but standard on Debian 12). |
| `server_name web-01.nusantara.id _;` | `server` | Space-separated strings | Matches `Host: web-01.nusantara.id` (change to `web-02.nusantara.id` on `web-02`); `_` is a catch-all invalid hostname convention. |
| `root /var/www/nusantara/html;` | `server` | Filesystem path | Base directory prepended to URI to locate static files. |
| `index index.html;` | `server` | Filename(s) | File served when URI ends with `/`. |
| `access_log ... combined;` | `server` | `path [format]` | Logs every request using the built-in `combined` format (`$remote_addr`, `$request`, `$status`, `$body_bytes_sent`, `$http_referer`, `$http_user_agent`). |
| `error_log ... warn;` | `server` | `path [level]` | Logs errors at severity `warn` or higher (`warn`, `error`, `crit`, `alert`, `emerg`). |
| `try_files $uri $uri/ =404;` | `location` | File list + fallback | Checks if `$uri` is a file, then `$uri/` is a directory, else returns HTTP `404`. |
| `location /healthz` | `server` | Prefix match | Dedicated lightweight health endpoint returning `200 OK` without disk I/O or log noise. |

---

## I. Guided Implementation

Perform the following lessons on **both** `web-01` (`10.0.2.11`) and `web-02` (`10.0.2.12`), substituting the hostname where noted.

### Lesson 1: Install Nginx and `curl`
```bash
sudo apt-get update
sudo apt-get install -y nginx curl
```
Verify the service is active:
```bash
systemctl status nginx --no-pager
```

### Lesson 2: Create the Document Root and Distinct Backend Pages
Create `/var/www/nusantara/html` and set ownership to `www-data`:
```bash
sudo mkdir -p /var/www/nusantara/html
```
On **`web-01` (`10.0.2.11`)**:
```bash
cat <<'EOF' | sudo tee /var/www/nusantara/html/index.html
<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>web-01</title></head>
<body>
  <h1>Hello from web-01</h1>
  <p>Host: web-01.nusantara.id (10.0.2.11:8080)</p>
</body>
</html>
EOF
```
On **`web-02` (`10.0.2.12`)**:
```bash
cat <<'EOF' | sudo tee /var/www/nusantara/html/index.html
<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>web-02</title></head>
<body>
  <h1>Hello from web-02</h1>
  <p>Host: web-02.nusantara.id (10.0.2.12:8080)</p>
</body>
</html>
EOF
```
Set ownership and permissions on **both** hosts:
```bash
sudo chown -R www-data:www-data /var/www/nusantara
sudo chmod -R 0755 /var/www/nusantara
```

### Lesson 3: Configure the Port `8080` Virtual Host
Create `/etc/nginx/sites-available/nusantara-backend.conf` (replace `web-01` with `web-02` on `web-02`):
```bash
cat <<'EOF' | sudo tee /etc/nginx/sites-available/nusantara-backend.conf
server {
    listen 8080 default_server;
    listen [::]:8080 default_server;

    server_name web-01.nusantara.id _;

    root /var/www/nusantara/html;
    index index.html;

    access_log /var/log/nginx/nusantara-access.log combined;
    error_log  /var/log/nginx/nusantara-error.log warn;

    location / {
        try_files $uri $uri/ =404;
    }

    location /healthz {
        access_log off;
        return 200 "OK\n";
        add_header Content-Type text/plain;
    }
}
EOF
```

### Lesson 4: Disable Default Site, Enable Backend Site, Validate, and Reload
Remove the default port `80` symlink so the backend only listens on `8080`, enable the new site, test syntax, and reload:
```bash
sudo rm -f /etc/nginx/sites-enabled/default
sudo ln -sf /etc/nginx/sites-available/nusantara-backend.conf /etc/nginx/sites-enabled/nusantara-backend.conf
sudo nginx -t
sudo systemctl reload nginx
sudo systemctl enable nginx
```

---

## J. Verification

### 1. Socket Binding Check
Run on both `web-01` and `web-02`:
```bash
sudo ss -tlnp | grep nginx
```
Expected output:
```text
LISTEN 0      511          0.0.0.0:8080       0.0.0.0:*    users:(("nginx",pid=...,fd=6),("nginx",pid=...,fd=7))
LISTEN 0      511             [::]:8080          [::]:*    users:(("nginx",pid=...,fd=8),("nginx",pid=...,fd=9))
```
Confirm port `80` is **not** listening.

### 2. HTTP Response Verification with `curl`
Run from `web-lb` (`10.0.2.10`) or an internal host:
```bash
curl -i http://10.0.2.11:8080/
curl -i http://10.0.2.12:8080/
curl -s http://10.0.2.11:8080/healthz
```
Expected output for `10.0.2.11:8080`:
```http
HTTP/1.1 200 OK
Server: nginx/1.22.1
Date: ...
Content-Type: text/html
Content-Length: 175
Last-Modified: ...
Connection: keep-alive
Accept-Ranges: bytes

<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>web-01</title></head>
<body>
  <h1>Hello from web-01</h1>
  <p>Host: web-01.nusantara.id (10.0.2.11:8080)</p>
</body>
</html>
```
And `"Hello from web-02"` from `10.0.2.12:8080`.

### 3. `access.log` and `error.log` Analysis
Generate a `200` request and an intentional `404` request:
```bash
curl -s -o /dev/null http://10.0.2.11:8080/
curl -s -o /dev/null http://10.0.2.11:8080/does-not-exist
```
Inspect `/var/log/nginx/nusantara-access.log`:
```bash
sudo tail -n 5 /var/log/nginx/nusantara-access.log
```
Expected log lines:
```text
10.0.2.10 - - [29/Nov/2026:09:15:01 +0700] "GET / HTTP/1.1" 200 175 "-" "curl/7.88.1"
10.0.2.10 - - [29/Nov/2026:09:15:05 +0700] "GET /does-not-exist HTTP/1.1" 404 153 "-" "curl/7.88.1"
```
Inspect `/var/log/nginx/nusantara-error.log`:
```bash
sudo tail -n 5 /var/log/nginx/nusantara-error.log
```
Notice that a `404` is logged in `error.log` only if `log_not_found on;` (default) and `error_log` level is `error` or lower (e.g., `warn` captures `error` level messages like `open() "/var/www/nusantara/html/does-not-exist" failed (2: No such file or directory)`).

---

## K. Failure Injection

Practice diagnosing deliberate faults before moving to Milestone 08. Always restore the system after each drill.

### Fault 1: Missing Semicolon Syntax Error
1. **Inject:** Edit `/etc/nginx/sites-available/nusantara-backend.conf` on `web-01` and remove the trailing `;` on `index index.html;`.
2. **Observe:** Run `sudo systemctl reload nginx` (fails) and `sudo nginx -t`:
   ```text
   nginx: [emerg] unexpected "}" in /etc/nginx/sites-enabled/nusantara-backend.conf:8
   nginx: configuration file /etc/nginx/nginx.conf test failed
   ```
   Notice that the running Nginx workers **stay up** serving the old config (fail-safe reload), while `systemctl reload` returns non-zero.
3. **Recover:** Restore `;`, run `sudo nginx -t`, then `sudo systemctl reload nginx`.

### Fault 2: File Permission Denial (`403 Forbidden`)
1. **Inject:** Run `sudo chmod 0700 /var/www/nusantara/html && sudo chown root:root /var/www/nusantara/html/index.html && sudo chmod 0600 /var/www/nusantara/html/index.html`.
2. **Observe:** `curl -i http://10.0.2.11:8080/` returns `HTTP/1.1 403 Forbidden`. Check `error.log`:
   ```text
   [error] ... open() "/var/www/nusantara/html/index.html" failed (13: Permission denied)
   ```
3. **Recover:** Restore `sudo chown -R www-data:www-data /var/www/nusantara && sudo chmod 0755 /var/www/nusantara/html && sudo chmod 0644 /var/www/nusantara/html/index.html`.

### Fault 3: Port `8080` Conflict
1. **Inject:** Start a temporary listener on `8080`: `python3 -m http.server 8080 &` then `sudo systemctl restart nginx`.
2. **Observe:** `nginx` fails to start; `journalctl -u nginx -n 10` shows `bind() to 0.0.0.0:8080 failed (98: Address already in use)`.
3. **Recover:** Kill the Python process (`kill %1`), verify `ss -tlnp | grep 8080` is empty, and `sudo systemctl start nginx`.

---

## L. Troubleshooting

Follow this structured diagnostic sequence when a backend fails:

1. **Service & Process State:** `systemctl status nginx` and `ps aux | grep nginx` (confirm 1 master + N workers).
2. **Configuration Syntax:** `sudo nginx -t` (never restart blindly without `-t`).
3. **Socket Binding:** `sudo ss -tlnp | grep 8080` (confirm `0.0.0.0:8080` is owned by `nginx`).
4. **Local Loopback Test:** `curl -i http://127.0.0.1:8080/` on the host itself (isolates Nginx from network/firewall issues).
5. **DMZ Reachability Test:** `curl -i http://10.0.2.11:8080/` from `web-lb` (`10.0.2.10`).
6. **Log Inspection:** Check `/var/log/nginx/nusantara-error.log` and `journalctl -u nginx --since "10 minutes ago"`.

---

## M. Knowledge Check

1. *(Level 1)* What user owns the Nginx worker processes on Debian 12, and why is it different from the master process owner?
2. *(Level 2)* Why does `sudo nginx -t` pass even if `/var/www/nusantara/html/index.html` has `0600 root:root` permissions?
3. *(Level 3)* What happens to active client connections when you run `sudo systemctl reload nginx` versus `sudo systemctl restart nginx`?
4. *(Level 4)* If `curl http://10.0.2.11:8080/` returns `403 Forbidden`, which two logs/commands immediately pinpoint whether the cause is filesystem permissions versus a missing `index.html`?
5. *(Level 5)* Explain how `sendfile on;` reduces CPU and memory copy overhead compared to standard user-space `read()`/`write()` loops.

---

## N. Practical Challenge

Without looking at Section I:
1. Add a `/status` JSON endpoint on both `web-01` and `web-02` (using `return 200 '{"host":"web-01","status":"healthy"}\n';` with `default_type application/json;`) that does **not** write to `nusantara-access.log`.
2. Verify with `curl -i http://10.0.2.11:8080/status` and `curl -i http://10.0.2.12:8080/status` that `Content-Type: application/json` is returned and `nusantara-access.log` does not grow.

---

## O. Acceptance Criteria

- [ ] `nginx` is installed and enabled via `systemd` on both `web-01` (`10.0.2.11`) and `web-02` (`10.0.2.12`).
- [ ] `ss -tlnp` shows `nginx` listening on `0.0.0.0:8080` (and `[::]:8080`) on both hosts, with port `80` closed.
- [ ] `curl -s http://10.0.2.11:8080/` contains `Hello from web-01`.
- [ ] `curl -s http://10.0.2.12:8080/` contains `Hello from web-02`.
- [ ] `curl -s http://10.0.2.11:8080/healthz` and `http://10.0.2.12:8080/healthz` return `200 OK`.
- [ ] `sudo nginx -t` exits `0` on both hosts.
- [ ] Requests are recorded in `/var/log/nginx/nusantara-access.log`.

---

## P. Further Reading

- Nginx Official Documentation — Beginner's Guide & Core Directives: <https://nginx.org/en/docs/beginners_guide.html>
- Nginx `ngx_http_core_module` Reference (`listen`, `server_name`, `root`, `try_files`, `sendfile`): <https://nginx.org/en/docs/http/ngx_http_core_module.html>
- Linux `man-pages`: `epoll(7)`, `sendfile(2)`, `ss(8)`
- Debian Administrator's Handbook — Web Servers (Nginx): <https://debian-handbook.info/>
