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

Both backend web servers reside in the **DMZ** (`vmbr4`, `10.0.2.0/24`). Neither server is exposed directly to the WAN (`vmbr2`); instead, they accept HTTP/1.1 traffic on TCP port `8080` from the HAProxy load balancer (`web-lb.nusantara.id` at `10.0.2.10`, configured in Milestone 08) and administrative/diagnostic probes from the internal (`vmbr3`, `10.0.1.0/24`) and management (`vmbr1`) networks.

```mermaid
flowchart LR
    LB["web-lb.nusantara.id<br/>10.0.2.10 (DMZ / vmbr4)<br/>HAProxy (M08)"] -->|"HTTP :8080"| W1["web-01.nusantara.id<br/>10.0.2.11 (DMZ / vmbr4)<br/>Nginx :8080"]
    LB -->|"HTTP :8080"| W2["web-02.nusantara.id<br/>10.0.2.12 (DMZ / vmbr4)<br/>Nginx :8080"]
    DNS["dns.nusantara.id<br/>10.0.1.10 (INT / vmbr3)"] -.->|"A records"| LB
```

| Hostname | FQDN | Zone (Bridge) | IPv4 Address | Gateway | Service & Port | Document Root |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `web-01` | `web-01.nusantara.id` | DMZ (`vmbr4`) | `10.0.2.11/24` | `10.0.2.254` | `nginx` (`0.0.0.0:8080`) | `/var/www/nusantara/html` |
| `web-02` | `web-02.nusantara.id` | DMZ (`vmbr4`) | `10.0.2.12/24` | `10.0.2.254` | `nginx` (`0.0.0.0:8080`) | `/var/www/nusantara/html` |

---

## D. Architecture & Design Reasoning

### Progressive Mental Model
1. **Level 1 — Intuitive Analogy (Restaurant Kitchen behind a Host Stand)**: `web-lb` (HAProxy) is the front-door host stand greeting guests over HTTPS (`443`), while `web-01` and `web-02` are identical back-of-house kitchens on `8080` plating static HTML fast.
2. **Level 2 — Master–Worker Event-Driven Engine**: Unlike legacy servers that spawn one OS process/thread per client, Nginx runs 1 `root` **master** (binds sockets, reads config, manages signals) and $N$ unprivileged `www-data` **workers**, each running a non-blocking single-threaded event loop capable of juggling thousands of keep-alive sockets.
3. **Level 3 — Kernel `epoll` + `sendfile(2)` Pipeline**: Workers sleep in `epoll_wait()` until a socket is readable, parse HTTP headers in user space, and call `sendfile(2)` so the Linux kernel streams `index.html` directly from page cache to the NIC ring buffer without copying bytes into Nginx memory.

### Why Separate Backend Origins (`web-01` & `web-02`)?
Running two independent backend instances eliminates single points of failure at the application tier and allows zero-downtime maintenance (draining one node while the other serves traffic). In Milestone 08, HAProxy distributes requests across both backends and performs active health checks against port `8080`.

### Why Port `8080` Without TLS on the Backends?
1. **TLS Termination at the Edge/LB:** Terminating TLS once at `web-lb.nusantara.id` (port `443`) centralizes X.509 certificate lifecycle management and reduces CPU overhead on backend workers.
2. **Clear Architectural Separation:** Binding origins to `8080` distinguishes internal backend traffic from standard edge HTTP (`80`) and avoids accidental direct exposure if port `80` is left disabled or firewalled.
3. **Host-Identifiable Responses:** Including `"Hello from web-01"` and `"Hello from web-02"` in the HTTP response body provides an immediate, deterministic signal when testing round-robin load balancing and failover in Milestone 08.

### Engineering Trade-Offs
| Decision Axis | Option A | Option B | LKS 2026 Engineering Choice |
| :--- | :--- | :--- | :--- |
| **Concurrency Model** | **Event-Driven (`nginx`)**: $O(1)$ RAM per idle keep-alive socket; excels at static files & reverse proxying. | **Thread/Process-per-Conn (Apache `prefork`)**: High memory footprint under C10K load; embeds `mod_php` directly. | **Nginx** for lightweight, predictable DMZ static/health-checked backends. |
| **Backend Encryption** | **Plaintext HTTP (`:8080`) behind LB**: Zero backend TLS CPU/cert-rotation overhead; relies on DMZ VLAN (`vmbr4`) isolation. | **End-to-End TLS (`:8443`)**: Protects against intra-DMZ sniffing, but doubles TLS handshakes and cert distribution. | **Plaintext `:8080`** inside DMZ (`vmbr4`), with TLS terminated at `web-lb` (M08). |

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

The two primary commands in this milestone (`nginx` and `curl`) are analyzed below using the **10-part Command Pedagogy (A–J)**.

### 1. `nginx`

#### A. Problem & Motivation
Editing an Nginx virtual host and immediately running `systemctl restart nginx` on a syntax typo will crash the live web server and drop every active client connection. You need a way to parse, validate, and dump the full `include`-expanded configuration tree **before** signaling the running master process to reload.

#### B. Command Identity
- **Binary**: `/usr/sbin/nginx` (package `nginx-core` / `nginx` on Debian 12 and RHEL 9).
- **Privilege**: Requires `sudo` / `root` to test privileged port bindings (`< 1024`), read TLS private keys (`0600`), write `/run/nginx.pid`, and send signals (`-s reload`) to the master process.

#### C. Syntax Grammar
```text
nginx [-t | -T] [-c filename] [-s stop|quit|reopen|reload] [-v | -V] [-g directives]
```

#### D. Token-by-Token Explanation
```bash
sudo nginx -t
```
| Token | Role | Mechanics & Details |
| :--- | :--- | :--- |
| `sudo` | Privilege escalation | Grants `UID 0` so Nginx can read restricted paths and test socket permissions. |
| `nginx` | Binary | Invokes the Nginx server executable. |
| `-t` | Test mode | Parses `/etc/nginx/nginx.conf` and all `include`d files (`sites-enabled/*`, `conf.d/*.conf`), checks directive syntax and log/PID directory writability, and exits without modifying the running daemon. |

#### E. Engineering Decision Analysis
- **`nginx -t` + `systemctl reload nginx` vs `systemctl restart nginx`**: `reload` sends `SIGHUP` to the master process, which validates the config, spawns new workers, and **gracefully drains** old workers without dropping in-flight TCP connections. `restart` kills all workers immediately.
- **`-t` vs `-T`**: `-t` only reports pass/fail; `-T` dumps the **entire resolved configuration** across all `include`d files—indispensable when debugging which `sites-enabled/` file actually took effect.

#### F. I/O Semantics
- **Output (`stderr`!)**: Note that `nginx -t` writes its status (`syntax is ok`, `test is successful`) to **`stderr`**, not `stdout`! (`nginx -T` writes config to `stdout` and status to `stderr`.)
- **Exit Codes**: `0` = valid configuration; `1` = syntax error, missing `include` target, or unwritable log/PID path.

#### G. Reproducible Execution & Observation
```bash
sudo nginx -t
# Expected stderr:
# nginx: the configuration file /etc/nginx/nginx.conf syntax is ok
# nginx: configuration file /etc/nginx/nginx.conf test is successful
```

#### H. Variations & Counterexamples
- **Dump effective config**: `sudo nginx -T | grep -E "server_name|listen"`
- **Log rotation reopen**: `sudo nginx -s reopen` (sends `SIGUSR1` so workers reopen `/var/log/nginx/*.log` after `logrotate` renames them).
- **Counterexample**: Running `nginx -t` as a non-root user fails with `[alert] could not open error log file: open() "/var/log/nginx/error.log" failed (13: Permission denied)` and `[emerg] open() "/run/nginx.pid" failed`, even when the syntax is valid!

#### I. Verification & Troubleshooting
- Always pair `sudo nginx -t && sudo systemctl reload nginx`. If `reload` fails, `journalctl -u nginx -n 20` shows the exact file and line number.

#### J. Discovery & Transfer
- `man 8 nginx`, `nginx -h`, `nginx -V` (shows compiled modules and `--conf-path`).

---

### 2. `curl`

#### A. Problem & Motivation
A listening socket in `ss -tlnp` only proves the kernel accepted `bind()`/`listen()`; it does not prove Nginx is returning `200 OK`, serving the right `Host` virtual host, or sending the expected `Content-Type` and HTML payload. You need a scriptable, non-interactive HTTP client that exposes status lines, headers, and bodies deterministically.

#### B. Command Identity
- **Binary**: `/usr/bin/curl` (package `curl`, powered by `libcurl`).
- **Privilege**: Unprivileged user-space network client.

#### C. Syntax Grammar
```text
curl [-i | -I] [-s] [-S] [-v] [-H "Header: Value"] [--resolve host:port:ip] [-o file] [-w fmt] URL
```

#### D. Token-by-Token Explanation
```bash
curl -i http://10.0.2.11:8080/
```
| Token | Role | Mechanics & Details |
| :--- | :--- | :--- |
| `curl` | Binary | Transfers data using URLs (HTTP/HTTPS/etc.). |
| `-i` (`--include`) | Include headers | Prints the HTTP status line (`HTTP/1.1 200 OK`) and response headers above the response body. |
| `http://10.0.2.11:8080/` | Target URL | Scheme (`http`), destination IP (`10.0.2.11`), explicit port (`8080`), and URI (`/`). |

#### E. Engineering Decision Analysis
- **`-i` vs `-I` vs `-v`**: `-i` issues `GET` and shows response headers + body; `-I` issues `HEAD` (no body—beware that some apps handle `HEAD` differently from `GET`!); `-v` shows the **full TLS handshake + request headers + response headers**.
- **`-sS` in scripts**: `-s` hides the progress meter; `-S` ensures errors (like `Connection refused`) still print to `stderr`.

#### F. I/O Semantics
- **Output (`stdout`)**: Response headers (with `-i`) and body.
- **Diagnostics (`stderr`)**: Progress bar (unless `-s`), verbose trace (`-v`), and connection errors.
- **Exit Codes**: `0` = transport succeeded (even on HTTP `404`/`500` unless `-f` is passed!); `7` = `Failed to connect` (port closed/firewall); `28` = timeout; `60` = TLS CA verification failed.

#### G. Reproducible Execution & Observation
```bash
curl -i http://10.0.2.11:8080/healthz
# Expected stdout:
# HTTP/1.1 200 OK
# Server: nginx/...
# Content-Type: text/plain
# ...
# OK
```

#### H. Variations & Counterexamples
- **Test virtual host `Host` header without DNS**: `curl -i -H "Host: web-01.nusantara.id" http://10.0.2.11:8080/`
- **Fail on HTTP 4xx/5xx (`-f`)**: `curl -fsS http://10.0.2.11:8080/healthz` (exits `22` on HTTP 404/500).
- **Counterexample**: Running `curl http://10.0.2.11:8080/missing` without `-f` exits **`0`** even though Nginx returned `404 Not Found`!

#### I. Verification & Troubleshooting
- Use `curl -s -o /dev/null -w "%{http_code}\n" http://10.0.2.11:8080/` in automated health checks to extract just the numeric status code.

#### J. Discovery & Transfer
- `man 1 curl`, `curl --help all`.

---

## H. Configuration Anatomy

Nginx uses a **C-like block-and-directive grammar** defined in `/etc/nginx/nginx.conf` and included virtual host files (`/etc/nginx/sites-available/*.conf`).

### 1. Character-Level Grammar
```nginx
# '#' begins a single-line comment; everything after '#' on the line is ignored.
server {                                    # '{' opens a block context
    listen 8080 default_server;             # ';' MUST terminate every simple directive!
    listen [::]:8080 default_server;        # '[::]' wraps IPv6 addresses so ':' doesn't clash with ':8080'

    server_name web-01.nusantara.id _;      # '_' is a valid catch-all invalid-hostname token

    root /var/www/nusantara/html;           # No trailing '/' on root; Nginx appends $uri directly
    index index.html;

    access_log /var/log/nginx/nusantara-access.log combined;
    error_log  /var/log/nginx/nusantara-error.log warn;

    location / {                            # '/' prefix matches all URIs
        try_files $uri $uri/ =404;          # '$' dereferences runtime variables; '=404' returns status 404
    }

    location = /healthz {                   # '=' enforces exact URI match (fastest O(1) lookup)
        access_log off;
        return 200 "OK\n";                  # Quotes preserve spaces and '\n' escape sequences
        add_header Content-Type text/plain;
    }
}                                           # '}' closes the block context
```

| Character / Token | Exact Syntactic Role | Common Trap |
| :--- | :--- | :--- |
| `{` and `}` | **Block context delimiters** (`http { ... }`, `server { ... }`, `location / { ... }`). | Unmatched `{` or `}` causes `[emerg] unexpected end of file`. |
| `;` | **Simple directive terminator**. Every non-block directive must end with `;`. | Missing `;` on line $N$ causes Nginx to report `unexpected "}"` or `invalid number of arguments` on line **$N+1$**! |
| `#` | **Comment marker** (valid anywhere outside quotes). | Putting `#` inside an unquoted string truncates the directive. |
| `$` | **Runtime variable prefix** (`$uri`, `$host`, `$remote_addr`). | Escaping `$` in `cat <<EOF` without quoting `'EOF'` causes Bash to expand `$uri` to empty string! Always use `cat <<'EOF'`. |
| `=` | **1. Exact `location = /path` modifier.** **2. Status fallback** (`=404` in `try_files`). | Confusing `location /healthz` (prefix) with `location = /healthz` (exact). |
| `"` and `'` | **String delimiters** for values containing spaces, `;`, or `\n` (`"OK\n"`). | Unquoted `return 200 OK\n;` fails argument parsing. |
| `[` and `]` | **IPv6 literal wrapper** (`[::]:8080`) so the port colon is unambiguous. | Writing `listen :::8080;` fails syntax validation. |
| Whitespace | Spaces/newlines separate tokens only; indentation has **zero** semantic meaning. | Unlike YAML/Python, indentation never defines nesting—only `{}` does. |

### 2. Semantic Level: Parser Lifecycle, Scope, Precedence & Security
1. **Parser Lifecycle**: On start/reload, the master process reads `/etc/nginx/nginx.conf`, expands `include /etc/nginx/conf.d/*.conf;` and `include /etc/nginx/sites-enabled/*;` in lexical order, and compiles `server_name` hash tables and `location` radix trees in memory.
2. **Scope & Precedence**:
   - **Context Hierarchy**: `main` (`user`, `worker_processes`) → `events` (`worker_connections`) → `http` → `server` → `location`.
   - **Inheritance Trap**: Child blocks inherit scalar directives (`root`, `access_log`) from parents, **but array directives** (`add_header`, `proxy_set_header`) are **completely replaced** if you define even one `add_header` inside a `location` block!
   - **Location Matching Order**: Exact (`=`) → Preferential Prefix (`^~`) → Regex (`~` / `~*`, first match in file wins) → Longest Prefix (`/`).
3. **Validation & Reload/Restart**:
   - Validate with `sudo nginx -t` (or `sudo nginx -T`).
   - Reload gracefully with `sudo systemctl reload nginx` (`SIGHUP`). If config is invalid, `reload` fails safely and existing workers **keep serving the old config**.
4. **Security**:
   - Workers run as unprivileged `www-data` (`user www-data;` in `nginx.conf`).
   - Removing `/etc/nginx/sites-enabled/default` ensures port `80` is not left accidentally open on backend nodes.

##### Directive-by-Directive Engineering Breakdown (`nusantara-backend.conf`)

1. **`listen 8080 default_server;` / `listen [::]:8080 default_server;`**
   - **What it controls:** Binds Nginx worker sockets to TCP port 8080 on all IPv4 (`0.0.0.0`) and IPv6 (`::`) interfaces.
   - **Operational meaning:** `default_server` designates this server block as the catch-all virtual host for any HTTP request arriving on port 8080 whose `Host` header does not match any other configured `server_name`.
   - **Architecture context:** In LKS 2026, backend nodes (`web-01`, `web-02`) listen on `8080` so that port `80` remains unused, preventing direct external HTTP bypass and enforcing reverse-proxy routing through `web-lb`.
   - **Failure effect:** If another process (or default Nginx site) is listening on port 8080, `nginx -t` passes but `systemctl start nginx` fails with `[emerg] bind() to 0.0.0.0:8080 failed (98: Address already in use)`.

2. **`server_name web-01.nusantara.id _;`**
   - **What it controls:** Defines the virtual host matching rules against the client's HTTP `Host:` request header.
   - **Matching evaluation order:** Exact string match (`web-01.nusantara.id`) $\to$ Leading wildcard (`*.nusantara.id`) $\to$ Trailing wildcard $\to$ Regular expression $\to$ `default_server`.
   - **The `_` dummy name:** The underscore is an invalid domain name according to RFC 1034, used as an intentional placeholder to guarantee this block catches arbitrary Host headers without conflicting with legitimate domains.

3. **`root /var/www/nusantara/html;`**
   - **What it controls:** The absolute base directory on the local filesystem where static assets are located.
   - **Path resolution:** Nginx computes the target file by directly appending the normalized `$uri` to `root` (e.g., request `GET /index.html` resolves to `/var/www/nusantara/html/index.html`).
   - **Syntax rule:** Trailing slashes should not be included on `root`.

4. **`index index.html;`**
   - **What it controls:** Specifies the file list checked by Nginx when a request URI ends in a slash (`/`).
   - **Internal mechanism:** If `/var/www/nusantara/html/index.html` exists, Nginx performs an internal redirect to `/index.html`. If omitted and directory listing (`autoindex`) is off, requests to `/` trigger an HTTP `403 Forbidden`.

5. **`access_log` & `error_log`**
   - **What it controls:** Destination paths and logging severities for HTTP access and daemon diagnostic logs.
   - **Operational significance:** Isolating backend logs to `/var/log/nginx/nusantara-access.log` ensures high-frequency health check requests and traffic logs don't pollute global system journals. Setting `error_log` to `warn` captures routing anomalies without disk overhead.

6. **`location / { try_files $uri $uri/ =404; }`**
   - **What it controls:** Prefix location routing and filesystem fallback behavior for all general URIs.
   - **Execution flow:**
     1. `$uri`: Checks if a file named `$uri` exists relative to `root`.
     2. `$uri/`: Checks if a directory named `$uri/` exists (and triggers `index` resolution).
     3. `=404`: If neither exists, terminates request processing immediately with HTTP `404 Not Found`.

7. **`location = /healthz { ... return 200 "OK\n"; }`**
   - **What it controls:** Dedicated endpoint for HAProxy Layer 7 health monitoring.
   - **Performance optimization:** The exact match operator `=` stops search evaluation immediately at $O(1)$ complexity. `access_log off;` prevents 2-second interval health checks from filling disk partitions.
   - **In-memory generation:** `return 200 "OK\n";` responds directly from Nginx worker memory without any filesystem I/O operations.

---

#### Meaningful Variations & Troubleshooting

- **Binding strictly to DMZ interface:** To prevent listening on MGMT `172.20.0.0/24`, configure `listen 10.0.2.11:8080;` instead of `listen 8080;`.
- **Custom error pages:** Adding `error_page 404 /404.html;` allows graceful branded error rendering.

| Misconfiguration Pattern | Failure Type | Observable Error / Diagnostic Symptom | Root Cause & Exact Fix |
| :--- | :--- | :--- | :--- |
| Default site active on port 80 | Port Conflict / Bypass | `curl http://10.0.2.11/` returns Debian welcome page. | `/etc/nginx/sites-enabled/default` still linked. Fix: `rm /etc/nginx/sites-enabled/default && nginx -t && systemctl reload nginx`. |
| Missing `;` on directive | Syntax Error | `nginx: [emerg] unexpected "}" in /etc/nginx/sites-available/...:18` | Semicolon omitted on preceding line. Fix: Add `;` at the end of every simple directive. |
| Unquoted heredoc expanding `$uri` | Variable Wipeout | `try_files   =404;` in generated conf; every request returns 404. | `cat <<EOF` expanded `$uri` to empty string. Fix: Use `cat <<'EOF'` to disable shell expansion. |
| Incorrect document root permissions | Permission Denied (403) | HTTP `403 Forbidden`, error log: `open() ... failed (13: Permission denied)` | `www-data` cannot traverse directory. Fix: `chmod 755 /var/www/nusantara/html` and `chown -R www-data:www-data /var/www/nusantara`. |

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
> [!NOTE]
> **Design Choice**: Using `cat <<'EOF'` (single-quoted `'EOF'`) prevents Bash from expanding `$uri` inside Nginx configs, and setting `chown -R www-data:www-data` + `0755` ensures workers can traverse `/var/www/nusantara/html` and read `index.html` (`0644`).

Create `/var/www/nusantara/html`:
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
> [!TIP]
> **Operational Trade-Off**: Always run `sudo nginx -t` before `sudo systemctl reload nginx`—and prefer `reload` (`SIGHUP`) over `restart` so in-flight HTTP keep-alive connections from `web-lb` are drained gracefully rather than reset.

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
