# F7: Web Infrastructure, HTTP Protocols, Nginx, and HAProxy

> **Domain**: F — Identity, Mail, and Web Infrastructure  
> **Module**: F7  
> **Status**: Complete  
> **Prerequisites**: A1 (Linux Architecture & Kernel), B1 (TCP/IP & Routing), B2 (DNS), D1 (TLS/PKI)

---

## 1. Introduction and Problem Definition

### 1.1 What Is Web Infrastructure?
Modern web infrastructure comprises the HTTP protocol stack, reverse proxies, application gateways, static content servers, and Layer 4/Layer 7 load balancers that sit between clients and backend application runtimes (PHP-FPM, Gunicorn, Node.js, Go, JVM).

### 1.2 The Problem Solved
Application servers are rarely exposed directly to the public Internet because:
1. **Concurrency & C10K Problem**: Thread-per-connection application runtimes exhaust memory and context-switch budgets under thousands of slow or idle client connections. Event-driven proxies (Nginx, HAProxy) absorb slow clients in user-space event loops and feed backend pools over persistent connections.
2. **TLS Termination & Certificate Lifecycle**: Centralizing TLS 1.2/1.3, OCSP stapling, and ALPN negotiation simplifies key management and offloads CPU-heavy handshakes.
3. **High Availability & Horizontal Scaling**: A single backend process is a single point of failure. Load balancers distribute traffic across healthy backends using active health checks and pair with **VRRP (Keepalived)** to eliminate single points of failure at the load-balancer tier.
4. **Security & Traffic Shaping**: Reverse proxies enforce rate limits, header sanitization, WAF rules, and IP access controls before requests reach application logic.

---

## 2. History and Terminology

### 2.1 Evolution
- **1991–1999**: HTTP/0.9 → HTTP/1.0 (RFC 1945) → **HTTP/1.1** (RFC 2616, later RFC 7230–7235, now **RFC 9110 / 9112**). Introduced `Host` header (virtual hosting), persistent `Keep-Alive` connections, and chunked transfer encoding.
- **2004**: Igor Sysoev released **Nginx** to solve the C10K problem that process/thread-based Apache `prefork`/`worker` struggled with.
- **2000–Present**: Willy Tarreau created **HAProxy** for high-performance L4/L7 load balancing, stick tables, and zero-downtime reloads.
- **2015**: **HTTP/2** (RFC 7540 → **RFC 9113**) introduced binary framing, stream multiplexing, and HPACK header compression.
- **2022**: **HTTP/3** (**RFC 9114**) replaced TCP with **QUIC** (**RFC 9000**) over UDP/443, eliminating TCP head-of-line blocking.

### 2.2 Canonical Vocabulary
| Term | Definition |
| :--- | :--- |
| **Reverse Proxy** | Server-side intermediary accepting client requests and forwarding them to upstream backends on behalf of the origin. |
| **L4 vs. L7 Load Balancing** | **L4** forwards raw TCP/UDP streams by IP/port; **L7** terminates TCP/TLS, parses HTTP headers/URIs, and routes per request. |
| **SNI** | **Server Name Indication**: TLS extension allowing the client to declare the target hostname during `ClientHello` so one IP can serve many certificates. |
| **ALPN** | **Application-Layer Protocol Negotiation**: TLS extension selecting `h2` (HTTP/2) or `http/1.1` during the handshake. |
| **HoL Blocking** | **Head-of-Line Blocking**: Stall where one delayed packet/response blocks subsequent independent requests on the same connection. |
| **VRRP** | **Virtual Router Redundancy Protocol** (RFC 5798): Active/backup failover protocol sharing a floating Virtual IP (VIP). |

---

## 3. Fundamentals

### 3.1 HTTP/1.1 vs. HTTP/2 vs. HTTP/3
| Feature | HTTP/1.1 (RFC 9112) | HTTP/2 (RFC 9113) | HTTP/3 (RFC 9114) |
| :--- | :--- | :--- | :--- |
| Transport | TCP (port 80/443) | TCP + TLS (port 443, ALPN `h2`) | **QUIC over UDP** (port 443, Alt-Svc / HTTPS DNS) |
| Wire Format | Plaintext ASCII | Binary frames & multiplexed streams | QUIC encrypted frames & independent streams |
| Header Compression | None (verbose) | **HPACK** | **QPACK** |
| HoL Blocking | Application + TCP HoL | Application HoL solved; **TCP HoL remains** | **Both solved** (packet loss affects only 1 stream) |
| Connection Setup | TCP (1 RTT) + TLS (1–2 RTT) | TCP + TLS 1.3 (2 RTT) | QUIC + TLS 1.3 integrated (**1 RTT / 0-RTT**) |

### 3.2 HTTP Methods, Status Codes, Headers, and Cookies
- **Methods (RFC 9110)**:
  - **Safe & Idempotent**: `GET`, `HEAD`, `OPTIONS`, `TRACE`.
  - **Idempotent (not safe)**: `PUT`, `DELETE`.
  - **Non-idempotent**: `POST`, `PATCH`, `CONNECT`.
- **Key Status Codes**:
  - `200 OK`, `201 Created`, `204 No Content`, `206 Partial Content`.
  - `301 Moved Permanently` (cacheable, may change POST→GET), `302 Found`, `304 Not Modified`, `307 Temporary Redirect` / `308 Permanent Redirect` (preserve method).
  - `400 Bad Request`, `401 Unauthorized` (unauthenticated), `403 Forbidden` (unauthorized), `404 Not Found`, `413 Content Too Large`, `429 Too Many Requests`.
  - `500 Internal Server Error`, `502 Bad Gateway` (invalid upstream response/socket closed), `503 Service Unavailable`, `504 Gateway Timeout` (upstream did not respond in time).
- **Critical Proxy & Security Headers**:
  - `Host`: Mandatory in HTTP/1.1; selects virtual host.
  - `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Real-IP`, `Forwarded` (RFC 7239): Preserve client IP and original scheme behind proxies.
  - `Cache-Control`, `ETag`, `Vary`: Control intermediate and browser caching.
  - `Strict-Transport-Security` (HSTS, RFC 6797), `Content-Security-Policy`, `X-Content-Type-Options: nosniff`.
- **Cookies & Sessions (RFC 6265)**:
  - `Set-Cookie: sid=...; Path=/; HttpOnly; Secure; SameSite=Lax`: `HttpOnly` blocks JS `document.cookie` access (XSS mitigation); `Secure` restricts to HTTPS; `SameSite=Lax|Strict` mitigates CSRF.
  - **Session Architecture**: Avoid sticky sessions when possible by storing sessions in a shared **Redis** cluster or using stateless signed tokens; use HAProxy stick tables only for legacy stateful apps.

---

## 4. Architecture

### 4.1 High-Availability Web Edge Architecture
```mermaid
flowchart TB
    Clients["Clients<br/>(HTTP/1.1, HTTP/2, HTTP/3)"]
    VIP["Floating VIP (Keepalived VRRP)<br/>203.0.113.10"]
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
- **Master Process** (`root`): Reads `nginx.conf`, binds privileged ports (`80`, `443`), manages worker lifecycles, and handles zero-downtime binary upgrades (`USR2`/`WINCH`) and config reloads (`HUP`).
- **Worker Processes** (`www-data` or `nginx`): Single-threaded, non-blocking, asynchronous event loops using `epoll(7)` on Linux. Each worker handles thousands of concurrent connections via `worker_connections` without spawning threads per request.
- **Cache Manager / Loader**: Optional helper processes managing disk cache eviction (`proxy_cache_path`).

### 4.3 HAProxy Process Architecture
- **Single-Process Multi-Threaded Event-Driven Model** (HAProxy 2.x/3.x): Master-worker mode spawns one worker process with `nbthread` threads (auto-tuned to CPU cores), each running an `epoll` loop with shared stick tables and lockless/fine-grained synchronization.
- **Zero-Downtime Reloads**: `systemd` reload passes listening sockets across the master-worker boundary (`-x` socket transfer) so no SYN packets are dropped.

---

## 5. Internal Mechanisms

### 5.1 Kernel Interactions & Performance Primitives
- **`epoll(7)`**: Edge/level-triggered I/O readiness notification avoids `O(N)` `select`/`poll` scanning.
- **`sendfile(2)`**: Zero-copy kernel transfer from page cache (file descriptor) directly to socket buffer—bypassing user-space `read()`/`write()` buffers for static files.
- **`tcp_nopush` / `TCP_CORK` & `tcp_nodelay`**: Coalesces HTTP response headers with the first data frame, then disables Nagle's algorithm for low-latency streaming.
- **`SO_REUSEPORT`**: Allows multiple worker sockets/threads to bind the same port so the kernel load-balances incoming `accept()` calls without lock contention.

### 5.2 Nginx `location` Matching Precedence
Given a normalized URI, Nginx evaluates `location` blocks in strict order:
1. **`location = /exact`**: Exact string match → **stops immediately**.
2. **`location ^~ /prefix`**: Longest matching prefix with `^~` → **stops regex search**.
3. **`location ~ regex` / `location ~* regex`**: Case-sensitive (`~`) / insensitive (`~*`) regexes evaluated **in configuration file order** → **first match wins**.
4. **`location /prefix`**: Longest standard prefix match (saved during step 2 if no regex matched).

### 5.3 HAProxy Health Checks, LB Algorithms, and Stick Tables
- **LB Algorithms**: `roundrobin` (dynamic weights), `leastconn` (best for long-lived/variable requests), `source` (IP hash), `uri` (cache affinity).
- **Active Health Checks**: `option httpchk GET /healthz` with `inter 3s fall 3 rise 2` removes failing backends from rotation automatically.
- **Stick Tables**: In-memory fixed-size hash tables (`stick-table type ip size 100k expire 30s store http_req_rate(10s)`) enabling both sticky sessions and L7 rate-limiting/DDoS mitigation across threads.

---

## 6. Dependencies

| Dependency | Purpose | Failure Impact |
| :--- | :--- | :--- |
| **Linux Kernel (`epoll`, `sendfile`, `netfilter`, `ip_nonlocal_bind`)** | Event I/O, zero-copy, VRRP VIP binding | Degraded throughput or Keepalived VIP bind failure |
| **OpenSSL (1.1.1 / 3.x)** | TLS 1.2/1.3, ALPN, QUIC crypto | HTTPS / HTTP/3 listeners fail to start |
| **Upstream Runtimes (PHP-FPM, Gunicorn, Node)** | Dynamic content execution | `502 Bad Gateway` / `504 Gateway Timeout` |
| **Keepalived** | VRRP active/backup VIP management | Single point of failure at load balancer |
| **DNS & NTP** | Upstream service discovery, OCSP/TLS validity | Stale upstream IPs or TLS cert errors |

---

## 7. Command-Line Interface

### 7.1 `nginx` (13-Dimension Analysis)
1. **Binary identity**: `/usr/sbin/nginx`; package `nginx` (`nginx-core`/`nginx-full` on Debian).
2. **Purpose & problem solved**: Starts, validates, reloads, and inspects the Nginx HTTP/reverse-proxy daemon.
3. **Syntax grammar**: `nginx [-t | -T | -s signal | -c file | -V]`
4. **Options & modifiers**:
   - `-t`: Test configuration syntax and file permissions (TLS certs, log dirs).
   - `-T`: Test configuration **and** dump the entire resolved config (all `include`d files) to `stdout`.
   - `-s <stop|quit|reload|reopen>`: Send signal to master process (`quit` = graceful drain, `reload` = `HUP`, `reopen` = log rotation).
   - `-V`: Print version, compiler flags, and compiled-in modules (e.g., `--with-http_v3_module`).
5. **Input**: `/etc/nginx/nginx.conf` (and included snippets).
6. **Output**: `stdout`/`stderr` validation results; `-T` prints full effective config.
7. **Side effects**: `-t`/`-T` are read-only (except checking/creating PID/temp paths); `-s reload` spawns new workers and gracefully drains old workers.
8. **Permissions**: `root` required to bind ports `< 1024` and run `-t` when reading `0600` TLS keys.
9. **Exit status**: `0` = valid/success; `1` = syntax, permission, or bind failure.
10. **Verification**: `nginx -t && systemctl reload nginx`, `curl -I https://...`.
11. **Error diagnosis**:
    - `nginx: [emerg] bind() to 0.0.0.0:443 failed (98: Address already in use)` → another daemon (Apache/HAProxy) holds port 443.
    - `nginx: [emerg] unknown directive` → missing module (e.g., Brotli) or missing semicolon `;`.
12. **Discovery**: `man 8 nginx`, `nginx -h`, `nginx -V`.
13. **Distribution notes**: Debian splits `/etc/nginx/sites-available/` + `sites-enabled/` and runs as `www-data`; RHEL uses `/etc/nginx/conf.d/` and runs as `nginx`.

### 7.2 `haproxy` (13-Dimension Analysis)
1. **Binary identity**: `/usr/sbin/haproxy`; package `haproxy`.
2. **Purpose & problem solved**: Runs the HAProxy L4/L7 load balancer and validates `haproxy.cfg`.
3. **Syntax grammar**: `haproxy [-f cfgfile] [-c] [-V] [-vv] [-W]`
4. **Options & modifiers**:
   - `-c -f /etc/haproxy/haproxy.cfg`: Check configuration syntax and semantic rules without starting.
   - `-V`: Verbose validation output.
   - `-vv`: Show build options, OpenSSL version, and `epoll`/PCRE support.
   - `-W`: Master-worker mode (used by `systemd` unit).
5. **Input**: `/etc/haproxy/haproxy.cfg` (or directory `-f /etc/haproxy/conf.d`).
6. **Output**: `stdout`/`stderr` warnings (`[WARNING]`) and alerts (`[ALERT]`).
7. **Side effects**: `-c` is strictly read-only.
8. **Permissions**: `root` required for privileged port binds and reading TLS PEM bundles; drops to `user haproxy` / `group haproxy` in `global`.
9. **Exit status**: `0` = valid; `1` = `[ALERT]` fatal config error.
10. **Verification**: `haproxy -c -f /etc/haproxy/haproxy.cfg`, Runtime API via `socat /run/haproxy/admin.sock -` (`show stat`, `show servers state`).
11. **Error diagnosis**:
    - `[ALERT] parsing [...] : 'server web1' : could not resolve address` → DNS failure at startup (use `resolvers` + `init-addr libc,none`).
    - `cannot bind socket [203.0.113.10:443]` → VRRP VIP not yet local (`net.ipv4.ip_nonlocal_bind = 1` needed).
12. **Discovery**: `man 1 haproxy`, `/usr/share/doc/haproxy/`.
13. **Distribution notes**: Both Debian and RHEL use `/etc/haproxy/haproxy.cfg`; RHEL enforces SELinux (`setsebool -P haproxy_connect_any 1` often required for non-standard backend ports).

---

## 8. Configuration Language

### 8.1 `nginx.conf` Grammar
- **Structure**: Hierarchical contexts `{ ... }` with semicolon-terminated simple directives (`directive arg1 arg2;`). Comments start with `#`.
- **Context Hierarchy**:
  - `main`: `user`, `worker_processes`, `error_log`, `pid`.
  - `events`: `worker_connections`, `use epoll;`.
  - `http`: Global HTTP settings, `upstream` blocks, `limit_req_zone`, `proxy_cache_path`, `gzip`/`brotli`.
  - `server`: Virtual host (`listen`, `server_name`, `ssl_certificate`).
  - `location`: URI-scoped routing (`root`, `alias`, `try_files`, `proxy_pass`, `fastcgi_pass`).
- **Inheritance & Gotcha**: Array-type directives (`add_header`, `proxy_set_header`) inherit from outer blocks **only if none are defined in the inner block**—defining one `add_header` inside a `location` wipes out all `add_header` directives from `server`/`http`.
- **Validation**: `nginx -t` (fail-closed on reload: invalid config keeps old workers serving).

### 8.2 `haproxy.cfg` Grammar
- **Structure**: Flat, section-delimited blocks (`global`, `defaults`, `frontend`, `backend`, `listen`, `resolvers`). Indentation is conventional, not syntactically required; `#` starts comments.
- **Section Scope**:
  - `global`: Process-wide limits (`maxconn`, `nbthread`, `ssl-default-bind-ciphersuites`, `stats socket`).
  - `defaults`: Inherited defaults (`mode http`, `timeout connect 5s`, `timeout client 30s`, `timeout server 30s`, `option httplog`).
  - `frontend`: Client-facing listeners (`bind`, `acl`, `http-request`, `use_backend`, `default_backend`).
  - `backend`: Upstream pools (`balance`, `option httpchk`, `server`).
  - `listen`: Combined frontend+backend shorthand (commonly used for `stats` or simple TCP/LDAP balancing).
- **Validation**: `haproxy -c -f /etc/haproxy/haproxy.cfg` (fail-closed).

---

## 9. Installation and Implementation

### 9.1 Debian/Ubuntu vs. RHEL-Family Comparison
| Aspect | Debian / Ubuntu | RHEL 8/9 / Rocky / Alma |
| :--- | :--- | :--- |
| Nginx User | `www-data` | `nginx` |
| Nginx Config Layout | `/etc/nginx/sites-available/` + `sites-enabled/` | `/etc/nginx/conf.d/*.conf` |
| HAProxy Admin Socket | `/run/haproxy/admin.sock` | `/var/lib/haproxy/stats` |
| SELinux Booleans | AppArmor (optional) | `httpd_can_network_connect`, `haproxy_connect_any` |

### 9.2 HAProxy + Keepalived + Nginx Reference Implementation

**1. Sysctl for Keepalived VIP binding (`/etc/sysctl.d/99-haproxy-vip.conf`)**:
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
   ```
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
