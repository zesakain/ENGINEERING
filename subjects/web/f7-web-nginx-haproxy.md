# F7: Web Infrastructure, HTTP Protocols, Nginx, and HAProxy

> **Domain**: F — Identity, Mail, and Web Infrastructure  
> **Module**: F7  
> **Status**: Complete  
> **Prerequisites**: A1 (Linux Architecture & Kernel), B1 (TCP/IP & Routing), B2 (DNS & Name Resolution), D1 (TLS/PKI & Cryptography)

---

## 1. Introduction and Problem Definition

### 1.1 What Is Web Infrastructure?
Modern web infrastructure is the edge and transport layer—comprising HTTP protocol stacks, reverse proxies, static asset servers, and Layer 4/Layer 7 load balancers—that sits between untrusted Internet clients and backend application runtimes (PHP-FPM, Gunicorn, Node.js, Go, JVM).

### 1.2 The Problem Solved
Exposing an application runtime directly to the public Internet fails under real-world traffic and threat models for four reasons:
1. **Concurrency & the C10K Problem**: Process- or thread-per-connection application servers exhaust RAM and kernel scheduler budgets when thousands of mobile clients hold slow or idle connections open. Event-driven proxies (**Nginx**, **HAProxy**) absorb slow clients inside single-process `epoll(7)` event loops and feed backend pools over fast, persistent local connections.
2. **TLS Termination & Certificate Lifecycle**: Centralizing TLS 1.2/1.3 handshakes, ALPN (`h2`/`http/1.1`), OCSP stapling, and ACME certificate renewal at the edge eliminates duplicated key material and offloads asymmetric crypto from app servers.
3. **High Availability & Horizontal Scaling**: A single app server—or a single load balancer—is a single point of failure. Load balancers distribute requests across healthy backends using active health checks and pair with **VRRP (Keepalived)** to eliminate single points of failure at the edge tier.
4. **Security & Traffic Shaping**: Reverse proxies enforce rate limits, normalize HTTP framing (preventing request smuggling), strip spoofed headers, and block abusive clients before requests ever reach application code.

---

## 2. History and Terminology

### 2.1 Evolution
- **1991–1999**: HTTP/0.9 → HTTP/1.0 (RFC 1945) → **HTTP/1.1** (RFC 2616, later RFC 7230–7235, now **RFC 9110 / 9112**). Introduced the mandatory `Host` header (enabling name-based virtual hosting), persistent `Keep-Alive` connections, and chunked transfer encoding.
- **2004**: Igor Sysoev released **Nginx** to solve the **C10K** (10,000+ concurrent connections) problem that process/thread-based Apache `prefork`/`worker` struggled with.
- **2000–Present**: Willy Tarreau created **HAProxy** for ultra-low-latency L4/L7 load balancing, stick tables, and hitless zero-downtime reloads.
- **2015**: **HTTP/2** (RFC 7540 → **RFC 9113**) replaced plaintext ASCII framing with binary multiplexed streams over a single TCP connection and **HPACK** header compression.
- **2022**: **HTTP/3** (**RFC 9114**) replaced TCP with **QUIC** (**RFC 9000**) over UDP/443, eliminating TCP-level head-of-line blocking.

### 2.2 Edge and Proxy Architecture
Edge infrastructure operates at the boundary where untrusted external network traffic transitions into internal, orchestrated application clusters:
- **Reverse Proxy**: A server-side intermediary that terminates external client connections, shields internal network topology, normalizes HTTP framing, and forwards validated requests to internal upstream backends.
- **Layer 4 vs. Layer 7 Load Balancing**: **L4** load balancing operates strictly at the transport boundary (TCP/UDP), forwarding packets based on IP addresses and ports without terminating TLS or parsing HTTP payloads. **L7** load balancing terminates TCP and TLS, decrypts the request stream, inspects HTTP headers, cookies, and URIs, and makes fine-grained routing decisions before proxying upstream.
- **Server Name Indication (`SNI`)**: A TLS extension (`RFC 6066`) where the client includes the requested target hostname inside the unencrypted `ClientHello` message. This allows a single IP:443 socket to select the appropriate X.509 certificate before the TLS handshake completes.
- **Application-Layer Protocol Negotiation (`ALPN`)**: A TLS extension (`RFC 7301`) that enables the client and server to negotiate the application protocol (such as `h2` for HTTP/2 or `http/1.1`) during the TLS handshake without incurring extra network round trips.
- **Head-of-Line (`HoL`) Blocking**: A throughput stall where one delayed packet or blocked request holds up subsequent independent transactions sharing the same FIFO queue or single TCP stream.
- **Virtual Router Redundancy Protocol (`VRRP`)**: An election protocol (`RFC 5798`) implemented by daemons like `keepalived`, allowing active and backup load balancer nodes to share a floating Virtual IP (`VIP`) with millisecond failover.

---

## 3. Fundamentals

### 3.1 HTTP/1.1 vs. HTTP/2 vs. HTTP/3
| Feature | HTTP/1.1 (RFC 9112) | HTTP/2 (RFC 9113) | HTTP/3 (RFC 9114) |
| :--- | :--- | :--- | :--- |
| Transport | TCP (port 80/443) | TCP + TLS (port 443, ALPN `h2`) | **QUIC over UDP** (port 443, `Alt-Svc`) |
| Wire Format | Plaintext ASCII lines | Binary frames & multiplexed streams | QUIC encrypted frames & independent streams |
| Header Compression | None (repeated verbose headers) | **HPACK** | **QPACK** |
| HoL Blocking | Application + TCP HoL (1 req at a time per conn) | Application HoL solved; **TCP HoL remains** (1 lost TCP packet stalls all streams) | **Both solved** (packet loss stalls only the affected stream) |
| Connection Setup | TCP (1 RTT) + TLS (1–2 RTT) | TCP + TLS 1.3 (2 RTT) | QUIC + TLS 1.3 integrated (**1 RTT / 0-RTT**) |

### 3.2 HTTP Methods, Status Codes, Headers, and Cookies
- **Methods (RFC 9110)**:
  - **Safe & Idempotent**: `GET`, `HEAD`, `OPTIONS`, `TRACE` (must not mutate server state).
  - **Idempotent (not safe)**: `PUT`, `DELETE` (repeating the request produces the same final state).
  - **Non-idempotent**: `POST`, `PATCH`, `CONNECT`.
- **Key Status Codes**:
  - `200 OK`, `201 Created`, `204 No Content`, `206 Partial Content`.
  - `301 Moved Permanently` (cacheable; clients may rewrite `POST`→`GET`), `302 Found`, `304 Not Modified`, `307 Temporary Redirect` / `308 Permanent Redirect` (strictly preserve HTTP method).
  - `400 Bad Request`, `401 Unauthorized` (missing/invalid auth), `403 Forbidden` (authenticated but denied), `404 Not Found`, `413 Content Too Large`, `429 Too Many Requests`.
  - `500 Internal Server Error`, `502 Bad Gateway` (upstream closed socket or returned invalid response), `503 Service Unavailable` (no healthy backends), `504 Gateway Timeout` (upstream did not respond before timeout).
- **Critical Proxy & Security Headers**:
  - `Host`: Mandatory in HTTP/1.1; selects virtual host.
  - `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Real-IP`, `Forwarded` (RFC 7239): Preserve client IP and original scheme (`https`) behind proxies.
  - `Cache-Control`, `ETag`, `Vary`: Control intermediate and browser caching.
  - `Strict-Transport-Security` (HSTS, RFC 6797), `Content-Security-Policy`, `X-Content-Type-Options: nosniff`.
- **Cookies & Sessions (RFC 6265)**:
  - `Set-Cookie: sid=...; Path=/; HttpOnly; Secure; SameSite=Lax`: `HttpOnly` blocks JavaScript `document.cookie` access (XSS mitigation); `Secure` restricts transmission to HTTPS; `SameSite=Lax|Strict` mitigates CSRF.
  - **Session Architecture**: Prefer storing sessions in a shared **Redis** cluster or stateless signed tokens so any backend can serve any request; reserve HAProxy stick tables for legacy stateful applications.

---

## 4. Architecture

### 4.1 High-Availability Web Edge Architecture
```mermaid
flowchart TB
    Clients["Clients<br/>(HTTP/1.1, HTTP/2, HTTP/3)"]
    VIP["Floating VIP (Keepalived VRRP)<br/>10.10.20.100"]
    HAP1["HAProxy Active<br/>(TLS Term + LB + Stick Tables)"]
    HAP2["HAProxy Backup<br/>(Standby VRRP)"]
    NGX1["Nginx Web/App Tier 1<br/>(Static + Cache + FastCGI)"]
    NGX2["Nginx Web/App Tier 2<br/>(Static + Cache + FastCGI)"]
    FPM["PHP-FPM / App Runtimes"]

    Clients -->|"443/TCP & 443/UDP"| VIP
    VIP --- HAP1
    VIP -.- HAP2
    HAP1 -->|"HTTP/1.1 + X-Forwarded-For"| NGX1
    HAP1 -->|"HTTP/1.1 + X-Forwarded-For"| NGX2
    NGX1 -->|"FastCGI / Unix Socket"| FPM
    NGX2 -->|"FastCGI / Unix Socket"| FPM
```

### 4.2 Nginx Process Architecture
- **Master Process** (`root`): Reads `nginx.conf`, binds privileged ports (`80`, `443`), manages worker lifecycles, and handles zero-downtime config reloads (`HUP`) and binary upgrades (`USR2`/`WINCH`).
- **Worker Processes** (`www-data` or `nginx`): Single-threaded, non-blocking, asynchronous event loops using `epoll(7)` on Linux. Each worker handles thousands of concurrent connections (`worker_connections`) without spawning threads per request.
- **Cache Manager / Loader**: Helper processes managing disk cache eviction (`proxy_cache_path`).

### 4.3 HAProxy Process Architecture
- **Master-Worker Multi-Threaded Event-Driven Model** (HAProxy 2.x/3.x): Spawns a worker process with `nbthread` threads (auto-tuned to CPU cores), each running an `epoll` loop with shared stick tables.
- **Zero-Downtime Reloads**: `systemd` reload passes listening file descriptors across the master-worker boundary (`expose-fd listeners` / `-x`) so zero `SYN` packets are dropped during config reloads.

---

## 5. Internal Mechanisms

### 5.1 Kernel Interactions & Performance Primitives
- **`epoll(7)`**: $O(1)$ I/O readiness notification avoids $O(N)$ `select`/`poll` file-descriptor scanning.
- **`sendfile(2)`**: Zero-copy kernel transfer from page cache directly to the socket buffer—bypassing user-space `read()`/`write()` copies for static files.
- **`tcp_nopush` (`TCP_CORK`) & `tcp_nodelay`**: Coalesces HTTP response headers with the first data frame, then disables Nagle's algorithm for low-latency streaming.
- **`SO_REUSEPORT`**: Allows multiple worker sockets/threads to bind the same IP:port so the Linux kernel distributes incoming `accept()` calls without lock contention.

### 5.2 Nginx `location` Matching Precedence
Given a normalized URI (e.g., `/app/index.php`), Nginx evaluates `location` blocks in **four strict phases**—not top-to-bottom file order:
1. **`location = /exact`**: Exact string match → **stops immediately** and uses this block.
2. **`location ^~ /prefix`**: Longest matching prefix with `^~` → **stops regex search** and uses this block.
3. **`location ~ regex` / `location ~* regex`**: Case-sensitive (`~`) / insensitive (`~*`) regexes evaluated **in configuration file order** → **first matching regex wins**.
4. **`location /prefix`**: Longest standard prefix match (remembered from step 2, used only if no regex matched).

### 5.3 HAProxy Health Checks, LB Algorithms, and Stick Tables
- **LB Algorithms**: `roundrobin` (dynamic weights), `leastconn` (best for long-lived/variable requests), `source` (IP hash), `uri` (cache affinity).
- **Active Health Checks**: `option httpchk GET /healthz` with `inter 3s fall 3 rise 2` automatically removes failing backends from rotation after 3 consecutive failures (9s) and restores them after 2 consecutive passes.
- **Stick Tables**: In-memory fixed-size hash tables (`stick-table type ip size 100k expire 30s store http_req_rate(10s)`) powering both session persistence and L7 rate-limiting/DDoS mitigation across threads.

---

## 6. Dependencies

| Dependency | Purpose | Failure Impact |
| :--- | :--- | :--- |
| **Linux Kernel (`epoll`, `sendfile`, `ip_nonlocal_bind`)** | Event I/O, zero-copy static serving, VRRP VIP binding | Degraded throughput or Keepalived VIP bind failure |
| **OpenSSL (1.1.1 / 3.x)** | TLS 1.2/1.3, ALPN, QUIC crypto | HTTPS / HTTP/3 listeners fail to start |
| **Upstream Runtimes (PHP-FPM, Gunicorn, Node)** | Dynamic content execution | `502 Bad Gateway` / `504 Gateway Timeout` |
| **Keepalived** | VRRP active/backup VIP management | Single point of failure at load balancer |
| **DNS & NTP** | Upstream service discovery, OCSP/TLS validity | Stale upstream IPs or TLS cert errors |

---

## 7. Command-Line Interface

### 7.1 `nginx`

#### Quick Reference (13-Dimension Summary)
1. **Binary identity**: `/usr/sbin/nginx`; package `nginx` (`nginx-core`/`nginx-full` on Debian).
2. **Purpose**: Starts, validates, reloads, and inspects the Nginx HTTP/reverse-proxy daemon.
3. **Syntax grammar**: `nginx [-t | -T | -s signal | -c file | -V]`
4. **Key options**: `-t` (test syntax/perms), `-T` (test + dump full effective config), `-s <stop|quit|reload|reopen>`, `-V` (version + compiled modules).
5. **Input**: `/etc/nginx/nginx.conf` (and `include`d snippets).
6. **Output**: `stdout`/`stderr` validation results; `-T` prints full effective config.
7. **Side effects**: `-t`/`-T` are read-only; `-s reload` spawns new workers and gracefully drains old workers.
8. **Permissions**: `root` required to bind ports `< 1024` and run `-t` when reading `0600` TLS keys.
9. **Exit status**: `0` = valid/success; `1` = syntax, permission, or bind failure.
10. **Verification**: `nginx -t && systemctl reload nginx`, `curl -I https://...`.
11. **Error diagnosis**: `bind() failed (98: Address already in use)` → port conflict; `unknown directive` → missing module or missing `;`.
12. **Discovery**: `man 8 nginx`, `nginx -h`, `nginx -V`.
13. **Distribution notes**: Debian uses `/etc/nginx/sites-available/` + `sites-enabled/` and user `www-data`; RHEL uses `/etc/nginx/conf.d/` and user `nginx`.

#### Full Command Pedagogy (A–J)

**A. Problem & Motivation**  
Reloading Nginx with a broken `nginx.conf` or an unreadable TLS key can fail silently if you don't test first, or leave you guessing which `include`d snippet actually owns a `server_name`. `nginx -t` and `nginx -T` run Nginx's real configuration parser before touching live workers.

**B. Command Identity**  
`/usr/sbin/nginx` (package `nginx`).

**C. Syntax Grammar**
```text
nginx [-t | -T | -V | -s stop|quit|reload|reopen | -c conf_file]
```

**D. Token-by-Token Explanation**
```bash
sudo nginx -T | grep -E '(# configuration file|server_name|location )'
```
- `sudo`: Required so `nginx` can read `0600` TLS private keys during validation.
- `nginx -T`: Tests configuration syntax **and** dumps the entire flattened configuration (every `include`d file) to `stdout` with `# configuration file /path:...` headers.
- `grep -E ...`: Audits every active `server_name` and `location` across all included files in one pass.

**E. Engineering Decision Analysis**
- **`systemctl reload nginx` vs. `nginx -s quit` vs. `systemctl restart nginx`**: Never `restart` Nginx in production—it drops all active TCP/HTTP connections. Always run `sudo nginx -t && sudo systemctl reload nginx` (sends `SIGHUP` to master, which starts new workers and gracefully drains old ones).

**F. Input/Output Semantics**
- `-t` writes `syntax is ok` and `test is successful` to `stderr` and exits `0`, or exits `1` with the exact file and line number of the error.

**G. Reproducible Execution & Observation**
```bash
$ sudo nginx -t
nginx: the configuration file /etc/nginx/nginx.conf syntax is ok
nginx: configuration file /etc/nginx/nginx.conf test is successful
```

**H. Variations & Counterexamples**
- **Check compiled-in modules (e.g., HTTP/3, realip)**: `nginx -V 2>&1 | tr ' ' '\n' | grep -E 'v3|realip|ssl'`.
- **Counterexample**: Running `nginx -t` as an unprivileged user fails on `open() "/etc/letsencrypt/.../privkey.pem" failed (13: Permission denied)` even though the syntax is valid.

**I. Verification & Troubleshooting**
- If `nginx -t` passes but `reload` doesn't apply your change, check `nginx -T` to see if an earlier `server` block or `sites-enabled` symlink is shadowing your `server_name`.

**J. Discovery & Transfer**
`man 8 nginx`, `nginx -V`.

---

### 7.2 `haproxy`

#### Quick Reference (13-Dimension Summary)
1. **Binary identity**: `/usr/sbin/haproxy`; package `haproxy`.
2. **Purpose**: Runs the HAProxy L4/L7 load balancer and validates `haproxy.cfg`.
3. **Syntax grammar**: `haproxy [-f cfgfile] [-c] [-V] [-vv] [-W]`
4. **Key options**: `-c -f /etc/haproxy/haproxy.cfg` (validate), `-V` (verbose), `-vv` (build/OpenSSL info), `-W` (master-worker mode).
5. **Input**: `/etc/haproxy/haproxy.cfg` (or `-f /etc/haproxy/conf.d`).
6. **Output**: `stdout`/`stderr` `[WARNING]` and `[ALERT]` diagnostics.
7. **Side effects**: `-c` is strictly read-only.
8. **Permissions**: `root` required for privileged ports and TLS PEM bundles; drops to `user haproxy` in `global`.
9. **Exit status**: `0` = valid; `1` = `[ALERT]` fatal error.
10. **Verification**: `haproxy -c -f /etc/haproxy/haproxy.cfg`, Runtime API (`echo "show stat" | socat stdio /run/haproxy/admin.sock`).
11. **Error diagnosis**: `could not resolve address` → DNS failure at startup; `cannot bind socket` → VRRP VIP not local (`ip_nonlocal_bind = 1`).
12. **Discovery**: `man 1 haproxy`, `/usr/share/doc/haproxy/`.
13. **Distribution notes**: Both use `/etc/haproxy/haproxy.cfg`; RHEL SELinux often requires `setsebool -P haproxy_connect_any 1` for non-standard backend ports.

#### Full Command Pedagogy (A–J)

**A. Problem & Motivation**  
HAProxy enforces strict semantic validation (unknown backend names, invalid ACL keywords, missing timeouts, unreadable PEM bundles). Testing with `haproxy -c` catches `[ALERT]` errors before `systemd` attempts a reload.

**B. Command Identity**  
`/usr/sbin/haproxy` (package `haproxy`).

**C. Syntax Grammar**
```text
haproxy -c [-V] -f /etc/haproxy/haproxy.cfg
```

**D. Token-by-Token Explanation**
```bash
sudo haproxy -c -V -f /etc/haproxy/haproxy.cfg
```
- `sudo`: Needed to read TLS PEM files in `/etc/haproxy/certs/`.
- `-c`: Check-only mode (parses config and exits without binding sockets or forking).
- `-V`: Verbose mode (prints `Configuration file is valid` on success).
- `-f /etc/haproxy/haproxy.cfg`: Target configuration file (can be passed multiple times or point to a directory).

**E. Engineering Decision Analysis: TLS Termination at HAProxy vs. TLS Passthrough to Backend**
| Model | How It Works | Pros | Cons | When to Choose |
| :--- | :--- | :--- | :--- | :--- |
| **TLS Termination at HAProxy** (`mode http`, `bind :443 ssl crt ...`) | HAProxy terminates TLS, inspects/routes HTTP (L7), injects `X-Forwarded-For`, and forwards HTTP (or re-encrypted HTTPS) to backends | Enables L7 routing, rate limiting, stick tables, WAF/header sanitization, HTTP/2 ALPN, and centralized cert management | HAProxy sees plaintext in memory; requires trusting internal LAN (or re-encrypting to backends) | **Default for 95% of web architectures** |
| **TLS Passthrough** (`mode tcp`, `tcp-request inspect-delay`, `req.ssl_sni`) | HAProxy forwards encrypted TCP bytes untouched based on SNI to backends | True end-to-end encryption (zero plaintext on LB); backend handles client mTLS certs directly | **No L7 inspection**, no `X-Forwarded-For` (unless `send-proxy` PROXY protocol is enabled), no HTTP rate limiting | Strict compliance (mTLS/PCI) where backends must terminate TLS |

**F. Input/Output Semantics**
- `[WARNING]` lines are non-fatal (exit `0`); `[ALERT]` lines are fatal (exit `1`).

**G. Reproducible Execution & Observation**
```bash
$ sudo haproxy -c -V -f /etc/haproxy/haproxy.cfg
Configuration file is valid
```

**H. Variations & Counterexamples**
- **Check OpenSSL & QUIC support**: `haproxy -vv | grep -E 'HAProxy version|OpenSSL|USE_QUIC'`.
- **Counterexample**: Missing `timeout connect`/`timeout client`/`timeout server` in `defaults` triggers `[WARNING]` and can cause hung idle sockets to exhaust `maxconn`.

**I. Verification & Troubleshooting**
- Query live backend health via Runtime API: `echo "show stat" | sudo socat stdio /run/haproxy/admin.sock | cut -d, -f1,2,18`.

**J. Discovery & Transfer**
`man 1 haproxy`, `man 5 haproxy` (or online `docs.haproxy.org`).

---

### 7.3 `curl`

#### Quick Reference (13-Dimension Summary)
1. **Binary identity**: `/usr/bin/curl`; package `curl`.
2. **Purpose**: CLI HTTP/1.1, HTTP/2, HTTP/3, and TLS transfer/diagnostic client.
3. **Syntax grammar**: `curl [options] <URL>`
4. **Key options**: `-I` (HEAD), `-i` (include headers), `-v` (verbose TLS/HTTP trace), `-H "Key: Val"` (header), `-k` (skip TLS verify), `--resolve host:port:ip`, `--http2`, `--http3`, `-sS` (silent + show errors).
5. **Input**: CLI flags, `-d`/`--data`, `-T` (upload), `~/.curlrc`.
6. **Output**: Response body on `stdout`; `-v` protocol trace on `stderr`.
7. **Side effects**: Depends on HTTP method (`GET` read-only; `POST`/`PUT`/`DELETE` mutate).
8. **Permissions**: Unprivileged user.
9. **Exit status**: `0` = transfer succeeded (even on HTTP `404`/`500` unless `-f`/`--fail` is set!); `6` = DNS, `7` = TCP connect refused, `28` = timeout, `60` = TLS cert error.
10. **Verification**: `curl -fsS -o /dev/null -w "%{http_code} %{time_total}\n" https://...`.
11. **Error diagnosis**: Exit `60` = untrusted/expired TLS cert; HTTP `502`/`503`/`504` = proxy/upstream failure.
12. **Discovery**: `man 1 curl`, `curl --help all`.
13. **Distribution notes**: Identical across Debian and RHEL; HTTP/3 (`--http3`) requires curl built with `nghttp3`/`quiche`/OpenSSL 3.5+.

#### Full Command Pedagogy (A–J)

**A. Problem & Motivation**  
Browsers cache redirects, DNS, and HSTS aggressively, hiding what the server actually sent on the wire. `curl` gives you an uncached, scriptable, byte-accurate view of DNS resolution, TCP connect, TLS/SNI/ALPN negotiation, HTTP request/response headers, and timing.

**B. Command Identity**  
`/usr/bin/curl` (package `curl`, backed by `libcurl`).

**C. Syntax Grammar**
```text
curl [protocol/tls-opts] [header/method-opts] [output-opts] <URL>
```

**D. Token-by-Token Explanation**
```bash
curl -v --http2 --resolve app.example.org:443:10.10.20.100 -I https://app.example.org/healthz
```
- `curl`: Invokes the HTTP client.
- `-v`: Verbose mode—prints TCP connect, TLS handshake (`ALPN`, `subject`, `issuer`), outgoing `>` headers, and incoming `<` headers to `stderr`.
- `--http2`: Requests HTTP/2 via ALPN (`h2`).
- `--resolve app.example.org:443:10.10.20.100`: Overrides DNS locally so `curl` connects to `10.10.20.100` while still sending `SNI=app.example.org` and `Host: app.example.org` (essential for testing a VIP before public DNS cutover!).
- `-I`: Sends an HTTP `HEAD` request and prints response headers.
- `https://app.example.org/healthz`: Target URL.

**E. Engineering Decision Analysis**
- **`--resolve host:port:ip` vs. `curl -H "Host: ..." https://10.10.20.100`**: Using `-H "Host: ..."` against a raw IP sends the IP in TLS `SNI`, causing TLS certificate SAN mismatches! Always use `--resolve` so both TLS `SNI` and HTTP `Host:` match the production hostname.

**F. Input/Output Semantics**
- **Gotcha**: By default, `curl` exits `0` on HTTP `404` or `500` because the HTTP transfer itself succeeded. Add `-f` (`--fail`) in health-check scripts so `4xx`/`5xx` returns exit code `22`.

**G. Reproducible Execution & Observation**
```bash
$ curl -sS -o /dev/null -w "code=%{http_code} proto=%{http_version} ttfb=%{time_starttransfer}s\n" https://app.example.org/healthz
code=200 proto=2 ttfb=0.004120s
```

**H. Variations & Counterexamples**
- **Test rate-limiting (429)**: `for i in {1..120}; do curl -s -o /dev/null -w "%{http_code}\n" https://app.example.org/healthz; done | sort | uniq -c`.
- **Counterexample**: Using `-I` (`HEAD`) against an API endpoint that only accepts `GET` or `POST` can return `405 Method Not Allowed` even when `GET` works.

**I. Verification & Troubleshooting**
- Exit `60` (`SSL certificate problem`) → check `-v` output for `subject:` / `expire date:` / `CAfile:`.

**J. Discovery & Transfer**
`man 1 curl`, `curl --version`.

---

## 8. Configuration Language

### 8.1 `nginx.conf` at Character Level and Semantic Level

#### Character-Level Lexical Rules
- **Context Blocks `{ ... }`**: Brace-delimited scopes (`events { ... }`, `http { ... }`, `server { ... }`, `location / { ... }`).
- **Simple Directives (`;`)**: Every simple directive **must** end with a semicolon `;` (e.g., `worker_processes auto;`). Forgetting `;` causes Nginx to parse the next line as an argument to the current directive, producing confusing `unexpected "}"` errors!
- **Comments (`#`)**: `#` to end of line.
- **Variables (`$`)**: `$remote_addr`, `$binary_remote_addr`, `$uri`, `$document_root`, `$fastcgi_script_name`.

#### Semantic-Level Rules: Contexts, Inheritance, and `location` Precedence
- **Context Hierarchy**:
  - `main`: `user`, `worker_processes`, `error_log`, `pid`.
  - `events`: `worker_connections`, `use epoll;`.
  - `http`: Global HTTP settings, `upstream` pools, `limit_req_zone`, `proxy_cache_path`.
  - `server`: Virtual host (`listen`, `server_name`, `ssl_certificate`).
  - `location`: URI-scoped routing (`root`, `alias`, `try_files`, `proxy_pass`, `fastcgi_pass`).
- **Array-Directive Inheritance Gotcha**: Directives like `add_header` and `proxy_set_header` inherit from outer blocks **only if zero directives of that same name exist in the inner block**. Defining a single `add_header Cache-Control ...;` inside a `location` **silently wipes out** all `add_header` security headers (HSTS, CSP) declared in `server` or `http`!
- **`location` Precedence Trace**:
  Suppose a `server` block has:
  ```nginx
  location = /app        { ... }   # (1) Exact
  location ^~ /static/   { ... }   # (2) Prefix stop-regex
  location ~ \.php$      { ... }   # (3) Regex (case-sensitive)
  location /app          { ... }   # (4) Standard prefix
  ```
  - Request `/app` → matches `(1) = /app` immediately.
  - Request `/static/logo.php` → matches `(2) ^~ /static/`, **stopping** before `(3) ~ \.php$` (critical security defense: prevents uploaded files in `/static/` from executing as PHP!).
  - Request `/app/index.php` → `(1)` fails; `(4) /app` is remembered as longest prefix; `(3) ~ \.php$` matches → **`(3)` wins**.
- **Validation & Reload**: `nginx -t` validates syntax/permissions; `systemctl reload nginx` is fail-closed (invalid config keeps old workers serving).

### 8.2 `haproxy.cfg` at Character Level and Semantic Level

#### Character-Level Lexical Rules
- **Flat Section Headers**: `global`, `defaults [name]`, `frontend <name>`, `backend <name>`, `listen <name>`. Unlike Nginx, HAProxy uses **no `{ }` braces** for sections—a new section keyword ends the previous section. Indentation is purely visual convention.
- **Comments (`#`)**: `#` to end of line.
- **Inline Anonymous ACLs (`{ ... }`)**: Curly braces *are* used inline for anonymous ACL expressions: `unless { ssl_fc }` or `if { sc_http_req_rate(0) gt 100 }`.

#### Semantic-Level Rules: Section Inheritance & `http-request` / `http-response`
- **Section Inheritance (`defaults`)**:
  - `global`: Process-wide parameters (`maxconn`, `nbthread`, `stats socket`, `ssl-default-bind-options`)—never inherited.
  - `defaults`: Every directive in `defaults` (`mode http`, `timeout connect 5s`, `timeout client 30s`, `timeout server 30s`, `option httplog`, `option forwardfor`) is **automatically inherited** by every `frontend`, `backend`, and `listen` defined *after* it, until overridden locally or replaced by a subsequent `defaults` section.
- **`http-request` / `http-response` Evaluation**:
  - Rules inside `frontend` (and then `backend`) are evaluated **top-to-bottom in strict file order**.
  - Terminating actions (`redirect`, `deny`, `return`) stop evaluation immediately; non-terminating actions (`set-header`, `del-header`, `track-sc0`) mutate state and continue to the next rule.
  - **Best practice for header security**: Put `http-request del-header X-Forwarded-For` before `option forwardfor` (or `http-request set-header X-Forwarded-For %[src]`) so clients cannot spoof their IP.
- **Validation**: `haproxy -c -f /etc/haproxy/haproxy.cfg` (fail-closed).

---

## 9. Installation and Implementation

### 9.1 Debian/Ubuntu vs. RHEL-Family Comparison
| Aspect | Debian / Ubuntu | RHEL 8/9 / Rocky / Alma |
| :--- | :--- | :--- |
| Nginx User | `www-data` | `nginx` |
| Nginx Config Layout | `/etc/nginx/sites-available/` + `sites-enabled/` | `/etc/nginx/conf.d/*.conf` |
| HAProxy Admin Socket | `/run/haproxy/admin.sock` | `/var/lib/haproxy/stats` |
| MAC Framework | AppArmor (optional) | SELinux (`httpd_can_network_connect`, `haproxy_connect_any`) |

### 9.2 HAProxy + Keepalived + Nginx Reference Implementation

**1. Sysctl for Keepalived VIP binding (`/etc/sysctl.d/99-haproxy-vip.conf`)**:
Allow HAProxy on the standby node to `bind()` to the floating VIP before Keepalived assigns it:
```ini
net.ipv4.ip_nonlocal_bind = 1
```

**2. Keepalived (`/etc/keepalived/keepalived.conf`)**:
```text
vrrp_script chk_haproxy {
    script "/usr/bin/killall -0 haproxy"
    interval 2
    weight 20
}
vrrp_instance VI_WEB {
    state MASTER
    interface eth0
    virtual_router_id 51
    priority 101
    advert_int 1
    authentication { auth_type PASS; auth_pass S3cr3tVIP }
    virtual_ipaddress { 10.10.20.100/24 }
    track_script { chk_haproxy }
}
```

**3. HAProxy (`/etc/haproxy/haproxy.cfg` excerpt)**:
```haproxy
global
    log /dev/log local0
    user haproxy
    group haproxy
    daemon
    stats socket /run/haproxy/admin.sock mode 660 level admin expose-fd listeners
    ssl-default-bind-options ssl-min-ver TLSv1.2 no-tls-tickets

defaults
    mode http
    log global
    option httplog
    option forwardfor
    timeout connect 5s
    timeout client  30s
    timeout server  30s

frontend https_in
    bind 10.10.20.100:443 ssl crt /etc/haproxy/certs/site.pem alpn h2,http/1.1
    bind 10.10.20.100:80
    http-request redirect scheme https unless { ssl_fc }
    stick-table type ip size 100k expire 30s store http_req_rate(10s)
    http-request track-sc0 src
    http-request deny deny_status 429 if { sc_http_req_rate(0) gt 100 }
    default_backend nginx_web

backend nginx_web
    balance roundrobin
    option httpchk GET /healthz
    http-check expect status 200
    server web1 10.10.20.21:8080 check inter 3s fall 3 rise 2
    server web2 10.10.20.22:8080 check inter 3s fall 3 rise 2
```

**4. Nginx Upstream Web/App Server (`/etc/nginx/conf.d/app.conf`)**:
```nginx
limit_req_zone $binary_remote_addr zone=api_limit:10m rate=10r/s;
proxy_cache_path /var/cache/nginx levels=1:2 keys_zone=app_cache:10m max_size=1g inactive=60m;

server {
    listen 8080;
    server_name app.example.org;
    root /var/www/app/public;

    set_real_ip_from 10.10.20.0/24;
    real_ip_header X-Forwarded-For;

    location = /healthz {
        access_log off;
        return 200 "ok\n";
    }

    location /static/ {
        expires 30d;
        add_header Cache-Control "public, immutable";
        try_files $uri =404;
    }

    location ~ \.php$ {
        limit_req zone=api_limit burst=20 nodelay;
        try_files $uri =404;
        include fastcgi_params;
        fastcgi_param SCRIPT_FILENAME $document_root$fastcgi_script_name;
        fastcgi_pass unix:/run/php/php-fpm.sock;
    }

    location / {
        try_files $uri $uri/ /index.php?$query_string;
    }
}
```

---

## 10. Verification and Validation

1. **Config Validation**:
   ```bash
   sudo haproxy -c -f /etc/haproxy/haproxy.cfg
   sudo nginx -t
   ```
2. **VRRP VIP Ownership**:
   ```bash
   ip -br addr show dev eth0   # Confirm 10.10.20.100/24 is on MASTER
   ```
3. **TLS, ALPN (`h2`), and Routing Probe**:
   ```bash
   curl -v --http2 -I https://app.example.org/healthz
   ```
4. **HAProxy Runtime State**:
   ```bash
   echo "show stat" | sudo socat stdio /run/haproxy/admin.sock | cut -d, -f1,2,18
   ```
5. **Rate Limiting & Failover Test**:
   Stop `nginx` on `web1` and verify HAProxy marks `web1` `DOWN` within 9 seconds (`3s * 3`) while `curl` continues returning `200 OK` from `web2`.

---

## 11. Troubleshooting

### 11.1 10-Step Structured Diagnostic Method
1. **Isolate hop**: Client → VIP/HAProxy → Nginx → FastCGI/Upstream.
2. **Check VIP & Keepalived**: `ip addr`, `journalctl -u keepalived`.
3. **Check sockets**: `ss -tlnp | grep -E '80|443|8080'`.
4. **Validate configs**: `haproxy -c -f ...`, `nginx -t`.
5. **Inspect HAProxy backend state**: `echo "show stat" | socat stdio /run/haproxy/admin.sock`.
6. **Inspect logs**: `/var/log/haproxy.log`, `/var/log/nginx/error.log`.
7. **Test TLS/SNI**: `openssl s_client -connect 10.10.20.100:443 -servername app.example.org -alpn h2`.
8. **Bypass LB**: `curl -i http://10.10.20.21:8080/healthz` directly against Nginx.
9. **Check FastCGI/upstream socket**: Permissions on `/run/php/php-fpm.sock` (`www-data` vs `nginx`).
10. **Check SELinux/Firewall**: `ausearch -m avc`, `nft list ruleset`.

### 11.2 Common Failure Modes
| Symptom | Root Cause | Resolution |
| :--- | :--- | :--- |
| `502 Bad Gateway` (Nginx) | PHP-FPM stopped, socket permission mismatch, or upstream crashed | Check `php-fpm` status and socket owner/mode |
| `504 Gateway Timeout` | Upstream slow beyond `proxy_read_timeout` / `timeout server` | Optimize slow query or raise `timeout server` / `fastcgi_read_timeout` |
| `503 Service Unavailable` (HAProxy) | All backend servers failed health checks | Check `show stat` and test `/healthz` directly |
| `413 Content Too Large` | Request body exceeds Nginx `client_max_body_size` (default `1m`) | Raise `client_max_body_size` in `server`/`location` |
| Client IP logged as HAProxy IP | Missing `set_real_ip_from` / `real_ip_header X-Forwarded-For` | Configure `ngx_http_realip_module` |

---

## 12. Security

1. **TLS Hardening**: Enforce TLS 1.2/1.3, strong AEAD ciphers, HSTS (`max-age=31536000; includeSubDomains`), and `server_tokens off;` (Nginx) to hide version banners.
2. **Request Smuggling & Header Spoofing**: HAProxy and Nginx normalize `Content-Length` / `Transfer-Encoding`; strip untrusted `X-Forwarded-*` headers at the edge before setting authoritative values.
3. **Rate Limiting & Slowloris Mitigation**: Use HAProxy stick tables + Nginx `limit_req_zone` and tight `client_body_timeout`/`client_header_timeout`.
4. **Least Privilege**: Run workers unprivileged (`haproxy`, `www-data`/`nginx`), store TLS private keys `0600 root:root` (read by master before privilege drop).

---

## 13. Advanced Engineering

- **HTTP/3 (QUIC) Deployment**: Nginx 1.25+ (`listen 443 quic reuseport; add_header Alt-Svc 'h3=":443"; ma=86400';`) and HAProxy 2.6+ (`bind :443 quic ssl crt ...`) require UDP/443 open in firewalls and `SO_REUSEPORT` for multi-worker QUIC packet routing.
- **Zero-Downtime Reloads & Connection Draining**: Use HAProxy `graceful` / `hard-stop-after` and Nginx `worker_shutdown_timeout` so long-lived WebSockets/gRPC streams drain cleanly during deployments.
- **Caching & Compression**: Serve pre-compressed `.gz`/`.br` assets (`gzip_static on; brotli_static on;`) and use `proxy_cache_use_stale updating error timeout;` in Nginx to survive brief upstream outages.

---

## 14. Practical Laboratories

### Lab F7.1: HAProxy + Keepalived + Nginx + PHP-FPM with Fault Injection
1. **Learning Objective**: Deploy an HA L7 web edge with VRRP failover, TLS termination, rate limiting, and Nginx+PHP-FPM backends, then diagnose injected failures.
2. **Required Knowledge**: F7 Sections 1–13, B1 (TCP/IP), D1 (TLS).
3. **Required Environment**: 4 Linux VMs/containers (`lb1`, `lb2`, `web1`, `web2`).
4. **Topology**:
   ```text
   [Client] --> [VIP 10.10.20.100 (lb1 MASTER / lb2 BACKUP)] --> [web1 / web2 (Nginx :8080 + PHP-FPM)]
   ```
5. **Addressing & Naming**: `10.10.20.11` (`lb1`), `10.10.20.12` (`lb2`), `10.10.20.100` (VIP), `10.10.20.21` (`web1`), `10.10.20.22` (`web2`).
6. **Initial Conditions**: Fresh Linux nodes, TLS cert/key PEM bundle on `lb1`/`lb2`.
7. **Tasks**:
   - Configure `ip_nonlocal_bind = 1`, Keepalived, and HAProxy on `lb1` (priority 101) and `lb2` (priority 100).
   - Configure Nginx (`8080`) + PHP-FPM + `/healthz` on `web1` and `web2`.
   - Verify HTTP→HTTPS redirect, HTTP/2 ALPN, and round-robin distribution.
8. **Expected Behavior**: Requests to `https://10.10.20.100` alternate between `web1` and `web2`; stopping `lb1` moves VIP to `lb2` within 3 seconds.
9. **Verification Commands**:
   - `curl -sk --http2 https://10.10.20.100/healthz`
   - `echo "show stat" | sudo socat stdio /run/haproxy/admin.sock`
10. **Failure Scenarios (Fault Injection)**:
    - **Fault A**: Remove `net.ipv4.ip_nonlocal_bind = 1` on `lb2` and restart HAProxy. Observe socket bind failure.
    - **Fault B**: Change `/healthz` on `web1` to return `500`. Observe HAProxy marking `web1` `DOWN` (`503` if both fail).
    - **Fault C**: `chmod 000 /run/php/php-fpm.sock` on `web2`. Observe Nginx `502 Bad Gateway` on PHP requests.
11. **Systematic Troubleshooting**: Apply Section 11.1 steps 1–10 to isolate each fault.
12. **Cleanup & Recovery**: Restore `ip_nonlocal_bind`, restore `/healthz` `200`, fix PHP-FPM socket permissions.
13. **Further Experiments**: Enable HTTP/3 (`quic`) on HAProxy/Nginx and verify `Alt-Svc: h3=":443"` via `curl --http3`.

---

## 15. Assessment

| Level | Competency | Assessment Prompt |
| :--- | :--- | :--- |
| **Level 1 (Recall)** | Protocols | Contrast HTTP/1.1, HTTP/2, and HTTP/3 with respect to transport protocol, multiplexing, and head-of-line blocking. |
| **Level 2 (Comprehension)** | Nginx internals | Given four `location` blocks (`= /app`, `^~ /app`, `~ \.php$`, `/`), trace which block Nginx selects for `/app/index.php` and `/app`. |
| **Level 3 (Application)** | Configuration | Write an HAProxy `frontend`/`backend` pair that terminates TLS with `h2,http/1.1` ALPN, denies clients exceeding 50 req/10s with `429`, and health-checks `/healthz`. |
| **Level 4 (Analysis)** | Troubleshooting | Clients receive `502 Bad Gateway` from Nginx behind HAProxy. Detail how to determine whether the failure is between Client↔HAProxy, HAProxy↔Nginx, or Nginx↔PHP-FPM. |
| **Level 5 (Architecture)** | System design | Design a zero-downtime, multi-node web edge using Keepalived VRRP, HAProxy, and Nginx, explaining socket handoff, real-IP preservation, and session state management. |

---

## 16. References

- **RFC 9110**: *HTTP Semantics*
- **RFC 9112**: *HTTP/1.1*
- **RFC 9113**: *HTTP/2*
- **RFC 9114**: *HTTP/3*
- **RFC 9000**: *QUIC: A UDP-Based Multiplexed and Secure Transport*
- **RFC 6265**: *HTTP State Management Mechanism (Cookies)*
- **RFC 7239**: *Forwarded HTTP Extension*
- **RFC 6797**: *HTTP Strict Transport Security (HSTS)*
- **RFC 5798**: *Virtual Router Redundancy Protocol (VRRP) Version 3*
- **Nginx Official Documentation**: https://nginx.org/en/docs/
- **HAProxy Configuration Manual**: https://docs.haproxy.org/
- **Linux Man-Pages**: `nginx(8)`, `haproxy(1)`, `keepalived.conf(5)`, `epoll(7)`, `sendfile(2)`
