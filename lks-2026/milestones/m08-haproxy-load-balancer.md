# Milestone 08: HAProxy TLS Termination & Load Balancing (`web-lb`)

**Track:** LKS 2026 Linear Engineering Learning Path  
**Primary OS:** Debian 12 (Bookworm)  
**Target Host:** `web-lb.nusantara.id` (`10.0.2.10`)  
**Prerequisites:** Milestone 07 (`web-01` & `web-02` on `:8080`), PKI/TLS certificates (`web.pem` + private key)

---

## A. Learning Objective

By the end of this milestone, you will be able to:

1. Deploy **HAProxy** on `web-lb.nusantara.id` (`10.0.2.10`) as an L7 reverse proxy and TLS-terminating load balancer.
2. Enforce HTTPS by redirecting plaintext HTTP (`:80`) requests to HTTPS (`:443`) with an explicit `301` (or `302`) redirect.
3. Terminate TLS 1.2/1.3 at HAProxy using a combined PEM bundle (`web.pem` containing certificate + private key + chain) with least-privilege file permissions.
4. Distribute incoming requests in **round-robin** order over HTTP to `10.0.2.11:8080` (`web-01`) and `10.0.2.12:8080` (`web-02`), injecting the custom response header `via-proxy: web-lb.nusantara.id`.
5. Configure active HTTP health checks (`option httpchk`), observe backend state transitions (`UP` → `DOWN` → `UP`) during simulated backend failures, and validate traffic failover.

---

## B. Prerequisites

| Requirement | Verification Command | Expected State |
| :--- | :--- | :--- |
| DMZ addressing & gateway | `ip -4 addr show; ip route show` | `10.0.2.10/24`, default via `10.0.2.254` |
| Backend `web-01` healthy | `curl -s http://10.0.2.11:8080/healthz` | `OK` (`200`) |
| Backend `web-02` healthy | `curl -s http://10.0.2.12:8080/healthz` | `OK` (`200`) |
| TLS certificate & key present | `ls -l /etc/ssl/nusantara/` (or PKI output) | Server cert for `web-lb.nusantara.id` signed by Nusantara Root CA + private key |
| Internal DNS resolution | `dig +short web-lb.nusantara.id @10.0.1.10` | `10.0.2.10` |

---

## C. Topology & Addressing Scope

Clients from **INT** (`vmbr3`, `10.0.1.0/24`), VPN, or **WAN** (`vmbr2`, via DNAT) connect to `web-lb.nusantara.id` (`10.0.2.10` in **DMZ**, `vmbr4`) on ports `80` and `443`. HAProxy redirects port `80` to `443`, terminates TLS, injects `via-proxy: web-lb.nusantara.id` on responses, and forwards plaintext HTTP/1.1 requests to `web-01` and `web-02` on port `8080`.

```mermaid
flowchart LR
    C["Client<br/>(INT vmbr3 / VPN / WAN vmbr2 DNAT)"] -->|"HTTP :80 (301/302 -> HTTPS)"| LB["web-lb.nusantara.id<br/>10.0.2.10 (DMZ / vmbr4)<br/>HAProxy :80 & :443 (TLS)"]
    C -->|"HTTPS :443 (TLS)"| LB
    LB -->|"HTTP :8080 (Round-Robin + httpchk)"| W1["web-01.nusantara.id<br/>10.0.2.11:8080 (DMZ / vmbr4)"]
    LB -->|"HTTP :8080 (Round-Robin + httpchk)"| W2["web-02.nusantara.id<br/>10.0.2.12:8080 (DMZ / vmbr4)"]
```

| Hostname | Zone (Bridge) | IPv4 | Role | Listening Ports | Upstream Targets |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `web-lb.nusantara.id` | DMZ (`vmbr4`) | `10.0.2.10/24` | TLS Reverse Proxy / LB | `0.0.0.0:80`, `0.0.0.0:443` | `10.0.2.11:8080`, `10.0.2.12:8080` |
| `web-01.nusantara.id` | DMZ (`vmbr4`) | `10.0.2.11/24` | Backend Origin 1 | `0.0.0.0:8080` | — |
| `web-02.nusantara.id` | DMZ (`vmbr4`) | `10.0.2.12/24` | Backend Origin 2 | `0.0.0.0:8080` | — |

---

## D. Architecture & Design Reasoning

### Progressive Mental Model
1. **Level 1 — Intuitive Analogy (Security Checkpoint + Dispatcher)**: `web-lb` acts like an airport security checkpoint and gate dispatcher: it forces everyone through the encrypted HTTPS lane (`:80` → `:443`), unwraps TLS envelopes, stamps a `via-proxy` boarding pass on responses, and alternates passengers evenly between Gate `web-01` and Gate `web-02`.
2. **Level 2 — `frontend` / `backend` + Active Health State Machine**: Traffic enters a `frontend` (`ft_http` or `ft_https`), passes through `http-request` rules, and is routed to a `backend` (`bk_web`). Independently, HAProxy's health checker probes `/healthz` every `3s` (`inter 3s`), driving each server through `UP` → `DOWN` (`fall 3`) → `UP` (`rise 2`).
3. **Level 3 — Multi-Threaded `epoll` + FD-Passing Reloads**: HAProxy runs a single worker process with `nbthread` threads pinned to kernel `epoll` loops, and passes listening socket file descriptors over `/run/haproxy/admin.sock` (`expose-fd listeners`) during reloads so zero SYN packets are dropped.

### Why HAProxy in `mode http` (L7) Instead of `mode tcp` (L4)?
- **TLS Termination & Inspection:** In `mode http`, HAProxy terminates TLS using OpenSSL, inspects/modifies HTTP headers (`X-Forwarded-For`, `via-proxy: web-lb.nusantara.id`), and performs HTTP-aware redirects (`http-request redirect scheme https`).
- **Connection Multiplexing & Keep-Alive:** HAProxy maintains persistent TCP connections to clients while pooling or reusing connections to backend Nginx servers.
- **Active L7 Health Checks:** Rather than merely checking if TCP port `8080` accepts a SYN (`L4` check), `option httpchk` sends `GET /healthz HTTP/1.1` and verifies an HTTP `200` status, catching wedged or misconfigured application workers.

### Engineering Trade-Offs
| Decision Axis | Option A | Option B | LKS 2026 Engineering Choice |
| :--- | :--- | :--- | :--- |
| **TLS Termination vs. Passthrough** | **TLS Termination (`mode http`)**: HAProxy decrypts `:443`, injects `via-proxy` / `X-Forwarded-For`, redirects `:80` → `:443`, and runs L7 `/healthz` checks. | **TLS Passthrough (`mode tcp`)**: HAProxy forwards encrypted bytes blindly based on SNI (`req.ssl_sni`); backends hold certs, no header injection or L7 health checks. | **TLS Termination (`mode http`)** — required for `via-proxy` header injection, `:80` → `:443` redirect, and centralized `web.pem` management. |
| **Load-Balancing Algorithm** | **`balance roundrobin`**: Deterministic alternation (`web-01`, `web-02`, ...); supports dynamic weights. | **`balance leastconn`**: Routes to the server with fewest active connections; ideal for slow/uneven DB/API queries. | **`balance roundrobin`** for fast, uniform static Nginx backends and deterministic verification. |
| **Redirect Status Code** | **`301 Moved Permanently`**: Cached aggressively by browsers; standard for production HTTPS enforcement. | **`302 Found`**: Not cached by browsers; safer during staging/lab changes. | **`301`** (with `302` noted as a reversible staging alternative). |

### Why a Combined PEM File (`web.pem`)?
HAProxy's `crt /etc/haproxy/certs/web.pem` directive expects a single PEM file containing:
1. The leaf server certificate (`-----BEGIN CERTIFICATE-----`)
2. Any intermediate CA certificate(s) (if applicable)
3. The unencrypted private key (`-----BEGIN PRIVATE KEY-----` or `-----BEGIN RSA PRIVATE KEY-----`)

*(Note: Modern HAProxy 2.2+ also supports `web.pem` + `web.pem.key` side-by-side, but a combined `web.pem` with `0640 root:haproxy` permissions is universally supported and clean.)*

---

## E. Protocol & Kernel Mechanics

1. **Event-Driven Single-Process Multi-Threading:** On Debian 12 (HAProxy 2.6), HAProxy runs as a single master/worker process (`haproxy -Ws` under systemd) using `nbthread` worker threads pinned to `epoll` event loops.
2. **HTTP-to-HTTPS Redirect Flow:**
   - Client sends `GET / HTTP/1.1` to `10.0.2.10:80`.
   - HAProxy matches `frontend ft_http`, does not contact any backend, and immediately writes `HTTP/1.1 301 Moved Permanently` with `Location: https://<host>/`.
3. **TLS Termination & Backend Forwarding Flow:**
   - Client connects to `10.0.2.10:443`, completes TCP handshake, and initiates TLS `ClientHello` (SNI: `web-lb.nusantara.id`).
   - HAProxy presents `web.pem`, completes TLS 1.2/1.3 handshake via OpenSSL, decrypts the HTTP request into a memory buffer, appends `X-Forwarded-For`, and selects the next healthy server (`web-01` or `web-02`) via `balance roundrobin`.
   - HAProxy opens/reuses a plaintext TCP socket to `10.0.2.11:8080` or `10.0.2.12:8080`, forwards the HTTP request, receives the response, injects `via-proxy: web-lb.nusantara.id`, encrypts the response into TLS records, and writes it back to the client.
4. **Zero-Downtime Reload (`-sf` / Socket Passing):** On `systemctl reload haproxy`, the systemd wrapper spawns a new HAProxy process, passes listening socket FDs over a Unix domain socket (`-x /run/haproxy/admin.sock`), and signals the old process to finish active connections before exiting.

---

## F. Package, Service, and File Layout

| Path / Unit | Purpose | Owner / Mode |
| :--- | :--- | :--- |
| `/usr/sbin/haproxy` | HAProxy binary (v2.6.x on Debian 12) | `root:root` `0755` |
| `/lib/systemd/system/haproxy.service` | Systemd service (`ExecStartPre=/usr/sbin/haproxy -f $CONFIG -c -q`) | `root:root` `0644` |
| `/etc/haproxy/haproxy.cfg` | Main configuration (`global`, `defaults`, `frontend`, `backend`) | `root:root` `0644` |
| `/etc/haproxy/certs/web.pem` | Combined cert + private key for TLS termination | `root:haproxy` `0640` |
| `/etc/haproxy/errors/*.http` | Default HTTP error templates (502, 503, etc.) | `root:root` `0644` |
| `/run/haproxy/admin.sock` | Runtime stats & control Unix socket | `haproxy:haproxy` `0660` |
| `/var/log/haproxy.log` | HAProxy log via `rsyslog` (`local0` facility) | `root:adm` `0640` |

---

## G. Command Anatomy

The primary daemon command (`haproxy`) is analyzed below using the **10-part Command Pedagogy (A–J)**, followed by the supporting verification utilities.

### 1. `haproxy`

#### A. Problem & Motivation
HAProxy configurations combine L4 socket bindings, TLS PEM bundles, ACL expressions, and backend health-check syntax. Reloading `haproxy.service` with a broken `haproxy.cfg` or an unreadable `web.pem` will fail `ExecStartPre` or crash the proxy. You need a dedicated pre-flight validator that parses the entire config, loads and verifies TLS certificates/keys, and resolves backend hostnames **before** touching the running daemon.

#### B. Command Identity
- **Binary**: `/usr/sbin/haproxy` (package `haproxy` on Debian 12 and RHEL 9).
- **Privilege**: Requires `sudo` / `root` to read `/etc/haproxy/certs/web.pem` (`0640 root:haproxy`) and test privileged port bindings (`:80`, `:443`).

#### C. Syntax Grammar
```text
haproxy -f <cfgfile|dir> [-c] [-q] [-V] [-db] [-Ws] [-x <unix_socket>] [-sf <pids...>]
```

#### D. Token-by-Token Explanation
```bash
sudo haproxy -c -f /etc/haproxy/haproxy.cfg
```
| Token | Role | Mechanics & Details |
| :--- | :--- | :--- |
| `sudo` | Privilege escalation | Grants `root` so `haproxy` can read `0640 root:haproxy` PEM files and chroot paths. |
| `haproxy` | Daemon binary | Invokes the HAProxy 2.6 executable. |
| `-c` | Check mode | Parses the config, validates all keywords, loads `crt` PEM files, and exits `0` (valid) or `1` (error) without binding sockets or forking. |
| `-f /etc/haproxy/haproxy.cfg` | Config path | Specifies the configuration file (or directory of `*.cfg` files) to parse. |

#### E. Engineering Decision Analysis
- **`haproxy -c -f ...` vs `systemctl reload haproxy` directly**: `haproxy -c` prints exact `[ALERT]` file/line diagnostics (e.g., missing private key in `web.pem` or missing `timeout` in `defaults`) directly to your terminal, whereas `systemctl reload` only says `Job for haproxy.service failed`.
- **`-Ws` (systemd master-worker) vs `-D` (legacy daemon)**: Debian 12's `haproxy.service` uses `-Ws` so systemd can track the master PID directly and pass listening FDs via `-x /run/haproxy/admin.sock` on reload.

#### F. I/O Semantics
- **Output (`stdout` / `stderr`)**: Prints `[NOTICE]`, `[WARNING]` (e.g., missing timeout), and `[ALERT]` (fatal parse/PEM errors) to `stderr`, followed by `Configuration file is valid` on `stdout` if exit `0`.
- **Exit Codes**: `0` = valid; `1` = fatal `[ALERT]` error (syntax error, missing cert/key, unresolvable backend hostname).

#### G. Reproducible Execution & Observation
```bash
sudo haproxy -c -f /etc/haproxy/haproxy.cfg
# Expected output:
# Configuration file is valid
```

#### H. Variations & Counterexamples
- **Check + quiet (`-c -q`)**: Used in `ExecStartPre=/usr/sbin/haproxy -f $CONFIG -c -q` inside `haproxy.service`.
- **Check version & OpenSSL build (`-vv`)**: `haproxy -vv` shows compiled OpenSSL version, `epoll` support, and PCRE2 regex engine.
- **Counterexample**: Running `haproxy -c -f /etc/haproxy/haproxy.cfg` without `sudo` fails with `unable to load SSL private key from PEM file '/etc/haproxy/certs/web.pem'` if `web.pem` is `0640 root:haproxy`!

#### I. Verification & Troubleshooting
- Always run `sudo haproxy -c -f /etc/haproxy/haproxy.cfg` before `sudo systemctl reload haproxy`. Warnings (`[WARNING]`) still exit `0`—always read them!

#### J. Discovery & Transfer
- `man 1 haproxy`, `haproxy -h`, `haproxy -vv`.

---

### Supporting Utilities
- **`sudo install -d -o root -g haproxy -m 0750 /etc/haproxy/certs`**: Atomically creates the cert directory with `root:haproxy` ownership and `0750` (`rwxr-x---`) mode so only `root` and `haproxy` can enter.
- **`curl -k -i -L https://10.0.2.10/`**: `-k` skips CA check when testing raw IP (use `--cacert` or OS trust store with FQDN `https://web-lb.nusantara.id/`), `-i` prints response headers (`via-proxy`), `-L` follows `301`/`302` redirects.
- **`echo "show stat" | sudo socat stdio /run/haproxy/admin.sock | cut -d, -f1,2,18`**: Queries HAProxy's Runtime API over the Unix socket and extracts CSV columns 1 (`pxname`), 2 (`svname`), and 18 (`status`: `UP`/`DOWN`).

---

## H. Configuration Anatomy

HAProxy uses a **section-and-keyword line-oriented grammar** in `/etc/haproxy/haproxy.cfg`—completely different from Nginx's `{};` syntax!

### 1. Character-Level Grammar
```haproxy
# '#' begins a comment (valid at start of line or after whitespace).
global
    log /dev/log local0
    log /dev/log local1 notice
    chroot /var/lib/haproxy
    stats socket /run/haproxy/admin.sock mode 660 level admin expose-fd listeners
    stats timeout 30s
    user haproxy
    group haproxy
    daemon

    # ':' separates TLS 1.3 ciphersuites in OpenSSL format
    ssl-default-bind-ciphersuites TLS_AES_128_GCM_SHA256:TLS_AES_256_GCM_SHA384:TLS_CHACHA20_POLY1305_SHA256
    ssl-default-bind-options ssl-min-ver TLSv1.2 no-tls-tickets

defaults
    log     global
    mode    http
    option  httplog
    option  dontlognull
    timeout connect 5s
    timeout client  50s
    timeout server  50s
    errorfile 400 /etc/haproxy/errors/400.http
    errorfile 403 /etc/haproxy/errors/403.http
    errorfile 408 /etc/haproxy/errors/408.http
    errorfile 500 /etc/haproxy/errors/500.http
    errorfile 502 /etc/haproxy/errors/502.http
    errorfile 503 /etc/haproxy/errors/503.http
    errorfile 504 /etc/haproxy/errors/504.http

frontend ft_http
    bind *:80                                           # '*:' binds all IPv4 interfaces on port 80
    mode http
    http-request redirect scheme https code 301 unless { ssl_fc }  # '{ ... }' = inline anonymous ACL!

frontend ft_https
    bind *:443 ssl crt /etc/haproxy/certs/web.pem
    mode http
    http-request set-header X-Forwarded-Proto https
    http-request set-header X-Forwarded-For %[src]      # '%[...]' = sample fetch expression
    http-response set-header via-proxy web-lb.nusantara.id
    default_backend bk_web

backend bk_web
    mode http
    balance roundrobin
    option httpchk GET /healthz HTTP/1.1\r\nHost:\ web-lb.nusantara.id   # '\r\n' = CRLF; '\ ' = escaped space!
    http-check expect status 200
    server web-01 10.0.2.11:8080 check inter 3s fall 3 rise 2
    server web-02 10.0.2.12:8080 check inter 3s fall 3 rise 2
```

| Character / Token | Exact Syntactic Role | Common Trap |
| :--- | :--- | :--- |
| Newline (`\n`) | **Directive terminator** (HAProxy uses **no `;`**). | Adding `;` at the end of a line causes a syntax error (`unknown keyword` or `invalid argument`)! |
| `{` and `}` | **Inline anonymous ACL delimiters** (`unless { ssl_fc }`). Must have spaces inside `{` and `}`! | Writing `{ssl_fc}` without spaces inside braces fails ACL parsing; using `{}` around `frontend`/`backend` blocks is invalid. |
| `%[...]` | **Sample fetch / log-format expression** (`%[src]` extracts client IPv4). | Writing `$remote_addr` (Nginx syntax) sends literal text `$remote_addr`! |
| `\r\n` and `\ ` | **Escaped CRLF and escaped literal space** inside `option httpchk`. | HAProxy tokenizes on unescaped spaces—forgetting `\ ` in `Host:\ web-lb.nusantara.id` splits `Host:` and `web-lb.nusantara.id` into separate arguments! |
| `*:` | **Wildcard IPv4 bind** (`*:80`, `*:443`). | Writing `listen 80;` (Nginx syntax) is invalid; HAProxy uses `bind *:80`. |
| `:` | **1. `IP:port` separator** (`10.0.2.11:8080`). **2. OpenSSL cipher delimiter** (`TLS_AES_128_...:TLS_AES_256_...`). | Putting spaces around `:` in cipher lists breaks TLS config. |
| `#` | **Comment marker** (start of line or after whitespace). | Inline `#` inside a regex or string without escaping can truncate the line. |
| Indentation | **Visual convention only**; section keywords (`global`, `defaults`, `frontend`, `backend`) start new scopes regardless of leading spaces. | Misleading indentation can trick humans into thinking a directive belongs to the previous section. |

### 2. Semantic Level: Parser Lifecycle, Scope, Precedence & Security
1. **Parser Lifecycle**: HAProxy parses `/etc/haproxy/haproxy.cfg` **top-to-bottom in a single pass**.
2. **Scope & Precedence**:
   - `global`: Process-wide settings (`user`, `chroot`, `stats socket`, TLS defaults).
   - `defaults`: Inherited **only by `frontend`/`backend`/`listen` sections that appear *below* it** until the next `defaults` block. Putting `frontend` *above* `defaults` skips all timeouts!
   - `http-request` / `http-response` rules: Evaluated **top-to-bottom**; terminating actions (`redirect`, `deny`) stop further rule evaluation.
3. **Validation & Reload/Restart**:
   - Validate with `sudo haproxy -c -f /etc/haproxy/haproxy.cfg`.
   - Reload with `sudo systemctl reload haproxy` (`-Ws` + `-x /run/haproxy/admin.sock` `expose-fd listeners`) for zero-downtime FD handoff.
4. **Security**:
   - `chroot /var/lib/haproxy` + `user haproxy` confines the worker process.
   - `/etc/haproxy/certs/web.pem` must be `0640 root:haproxy` (never `0644`).
   - `ssl-min-ver TLSv1.2 no-tls-tickets` disables legacy SSLv3/TLS 1.0/1.1 and static session-ticket keys.

##### Directive-by-Directive Engineering Breakdown (`haproxy.cfg`)

1. **`stats socket /run/haproxy/admin.sock mode 660 level admin expose-fd listeners`**
   - **What it controls:** Creates a local UNIX domain socket for the HAProxy Runtime API.
   - **Parameter breakdown:**
     - `mode 660`: Sets socket permissions so the `haproxy` group can interact with it without root.
     - `level admin`: Grants administrative control (enabling/disabling backend servers, clearing tables).
     - `expose-fd listeners`: Enables seamless zero-downtime reloads (`systemctl reload haproxy`) by passing open listening file descriptors from the old worker to the new process without dropping TCP SYN packets.

2. **`mode http` (vs `mode tcp`)**
   - **What it controls:** Determines whether HAProxy operates as a Layer 4 TCP stream proxy or a Layer 7 HTTP reverse proxy.
   - **Operational meaning:** In `mode http`, HAProxy buffers and parses HTTP request lines and headers. This enables Layer 7 URL routing, header manipulation (`X-Forwarded-For`), HTTP health checks, and TLS termination.
   - **Failure effect:** If set to `mode tcp`, directives like `http-request`, `http-response`, and `httpchk` trigger fatal syntax errors during validation.

3. **`timeout connect 5s`, `timeout client 50s`, `timeout server 50s`**
   - **What it controls:** Connection lifecycle timeouts.
   - **Operational meaning:**
     - `timeout connect 5s`: Maximum duration allowed to establish a TCP 3-way handshake with backend nodes (`web-01`, `web-02`).
     - `timeout client 50s`: Inactivity timeout while waiting for client data.
     - `timeout server 50s`: Inactivity timeout while waiting for backend response bytes.
   - **Failure effect:** Omitting timeouts produces a fatal validation error in modern HAProxy: `parsing [/etc/haproxy/haproxy.cfg:...]: 'timeout connect' missing in defaults/proxy`.

4. **`http-request redirect scheme https code 301 unless { ssl_fc }`**
   - **What it controls:** Automatic HTTPS upgrade rule on frontend port 80.
   - **Mechanism:** Inspects the fetch sample `ssl_fc` (front connection SSL). If false, HAProxy immediately returns an HTTP `301 Moved Permanently` response redirecting the client to the `https://` URI scheme.

5. **`bind *:443 ssl crt /etc/haproxy/certs/web.pem`**
   - **What it controls:** TLS listening socket on port 443 across all IPv4 interfaces.
   - **PEM bundle requirement:** HAProxy requires the server certificate, intermediate chain, and private key to be concatenated into a single `.pem` file (`cat server.crt intermediate.crt server.key > web.pem`).
   - **Permission trap:** File permissions must allow the unprivileged `haproxy` user to read the bundle (`0640 root:haproxy`).

6. **`balance roundrobin`**
   - **What it controls:** The load balancing distribution algorithm across backend servers.
   - **Operational mechanism:** Distributes incoming HTTP requests sequentially across available UP servers in proportion to their `weight` (default `1`). State is dynamic and supports real-time weight adjustments without process restarts.

7. **`option httpchk GET /healthz HTTP/1.1\r\nHost:\ web-lb.nusantara.id`**
   - **What it controls:** Active Layer 7 health monitoring.
   - **Operational constraint:** Sends an explicit HTTP/1.1 request line and `Host:` header terminated by CRLF (`\r\n`). Notice the escaped literal space (`\ `) between `Host:` and the hostname—without it, the HAProxy line parser splits the argument and fails.

8. **`server web-01 10.0.2.11:8080 check inter 3s fall 3 rise 2`**
   - **What it controls:** Backend server pool member registration and health probing parameters.
   - **Parameter breakdown:**
     - `check`: Enables active health checking using `option httpchk`.
     - `inter 3s`: Sends health probe every 3 seconds.
     - `fall 3`: Marks the server DOWN only after 3 consecutive probe failures (9 seconds), avoiding premature failover during transient blips.
     - `rise 2`: Requires 2 consecutive successful probes before returning a recovered server to the active rotation.

---

#### Meaningful Variations & Troubleshooting

- **Session Stickiness:** To pin a client session to the same backend server, add `cookie SERVERID insert indirect nocache` in the backend and `cookie web-01` on each server line.
- **Failover / Backup Server:** Appending `backup` to `server web-02 ... backup` designates it as a standby server that receives traffic only if `web-01` goes DOWN.

| Misconfiguration Pattern | Failure Type | Observable Error / Diagnostic Symptom | Root Cause & Exact Fix |
| :--- | :--- | :--- | :--- |
| Semicolon at end of line (`bind *:80;`) | Syntax Error | `[ALERT] ...: error detected while parsing : unknown keyword 'bind *:80;'` | Nginx semicolon syntax habit. Fix: Remove all trailing `;` in HAProxy config. |
| Missing private key in `.pem` bundle | TLS Load Failure | `cannot load certificate ... unable to load SSL private key` | Only certificate was copied to `web.pem`. Fix: Append private key: `cat server.key >> /etc/haproxy/certs/web.pem`. |
| Unescaped space in `option httpchk` | Probe Failure (400) | Backend marked DOWN (`Layer7 wrong status: 400`); error log shows invalid HTTP request. | Line parser split `Host:` argument. Fix: Use escaped space: `Host:\ web-lb.nusantara.id`. |
| `frontend` placed above `defaults` | Missing Defaults | Warning: `no timeout set in frontend/backend; connections will never expire` | Top-to-bottom parser hierarchy. Fix: Move `defaults` block above all `frontend` and `backend` blocks. |

---

## I. Guided Implementation

Perform all steps on **`web-lb.nusantara.id` (`10.0.2.10`, `vmbr4` DMZ)**.

### Lesson 1: Install HAProxy and `socat`
```bash
sudo apt-get update
sudo apt-get install -y haproxy socat curl
```

### Lesson 2: Prepare `web.pem` for TLS Termination
> [!IMPORTANT]
> **PEM Ordering & Permissions**: HAProxy expects the leaf certificate **first** and the unencrypted private key **second** inside `/etc/haproxy/certs/web.pem`. Protect it with `0640 root:haproxy` so the unprivileged `haproxy` user can read it while other local users cannot.

Create the restricted certificate directory:
```bash
sudo install -d -o root -g haproxy -m 0750 /etc/haproxy/certs
```
Combine the `web-lb.nusantara.id` certificate (signed by Nusantara Root CA) and its private key into `/etc/haproxy/certs/web.pem`:
```bash
# Replace source paths with your actual PKI artifact paths from earlier milestones
sudo sh -c 'cat /etc/ssl/nusantara/web.crt /etc/ssl/nusantara/web.key > /etc/haproxy/certs/web.pem'
sudo chown root:haproxy /etc/haproxy/certs/web.pem
sudo chmod 0640 /etc/haproxy/certs/web.pem
```
*(If you do not yet have `web.crt`/`web.key` staged on `web-lb`, copy them from your CA host first, or temporarily generate a self-signed test cert for lab validation and replace it with the Nusantara CA-signed cert.)*

### Lesson 3: Write `/etc/haproxy/haproxy.cfg`
Back up the stock config and deploy the new configuration:
```bash
sudo cp /etc/haproxy/haproxy.cfg /etc/haproxy/haproxy.cfg.bak
```
Write `/etc/haproxy/haproxy.cfg` using the exact configuration from **Section H**.

### Lesson 4: Validate, Enable, and Start HAProxy
```bash
sudo haproxy -c -f /etc/haproxy/haproxy.cfg
sudo systemctl enable --now haproxy
sudo systemctl reload haproxy
```

---

## J. Verification

### 1. Listening Ports (`:80` and `:443`)
```bash
sudo ss -tlnp | grep haproxy
```
Expected: `0.0.0.0:80` and `0.0.0.0:443` owned by `haproxy`.

### 2. HTTP-to-HTTPS Redirect Check (`:80` → `:443`)
```bash
curl -I http://10.0.2.10/
```
Expected:
```http
HTTP/1.1 301 Moved Permanently
content-length: 0
location: https://10.0.2.10/
```

### 3. TLS Termination, `via-proxy` Header, and Round-Robin Verification
Run multiple requests against `https://web-lb.nusantara.id/` (using `--cacert` with the Nusantara Root CA, or `-k` if testing by IP):
```bash
for i in 1 2 3 4; do
  echo "=== Request $i ==="
  curl -sk -i https://10.0.2.10/ | grep -E "HTTP/|via-proxy|Hello from"
done
```
Expected alternating output:
```text
=== Request 1 ===
HTTP/1.1 200 OK
via-proxy: web-lb.nusantara.id
  <h1>Hello from web-01</h1>
=== Request 2 ===
HTTP/1.1 200 OK
via-proxy: web-lb.nusantara.id
  <h1>Hello from web-02</h1>
=== Request 3 ===
HTTP/1.1 200 OK
via-proxy: web-lb.nusantara.id
  <h1>Hello from web-01</h1>
=== Request 4 ===
HTTP/1.1 200 OK
via-proxy: web-lb.nusantara.id
  <h1>Hello from web-02</h1>
```

### 4. Active Health Check Status
```bash
echo "show stat" | sudo socat stdio /run/haproxy/admin.sock | cut -d, -f1,2,18
```
Expected:
```text
bk_web,web-01,UP
bk_web,web-02,UP
bk_web,BACKEND,UP
```

---

## K. Failure Injection

### Fault 1: Backend Node Failure Simulation (`web-02` Down)
1. **Inject:** On **`web-02` (`10.0.2.12`)**, stop Nginx:
   ```bash
   sudo systemctl stop nginx
   ```
2. **Observe (within ~9 seconds, `3s * 3` checks):** On `web-lb`, check HAProxy stats and logs:
   ```bash
   echo "show stat" | sudo socat stdio /run/haproxy/admin.sock | grep bk_web | cut -d, -f1,2,18
   sudo tail -n 10 /var/log/haproxy.log
   ```
   `web-02` transitions to `DOWN`. Run 4 `curl` requests:
   ```bash
   for i in 1 2 3 4; do curl -sk https://10.0.2.10/ | grep "Hello from"; done
   ```
   All 4 requests return `Hello from web-01` with zero client errors.
3. **Recover:** On `web-02`, run `sudo systemctl start nginx`. Within ~6 seconds (`3s * 2` checks), `web-02` transitions back to `UP` and round-robin resumes.

### Fault 2: All Backends Down (`503 Service Unavailable`)
1. **Inject:** Stop `nginx` on both `web-01` and `web-02`.
2. **Observe:** `curl -sk -i https://10.0.2.10/` returns `HTTP/1.1 503 Service Unavailable` (served by HAProxy's `errorfile 503`).
3. **Recover:** Start `nginx` on both `web-01` and `web-02`.

### Fault 3: Wrong Order or Missing Key in `web.pem`
1. **Inject:** Omit the private key from `web.pem` and run `sudo haproxy -c -f /etc/haproxy/haproxy.cfg`.
2. **Observe:** `[ALERT] ... parsing [/etc/haproxy/haproxy.cfg:32] : 'bind *:443' : unable to load SSL private key from PEM file '/etc/haproxy/certs/web.pem'.`
3. **Recover:** Rebuild `web.pem` with both cert and key, and verify `0640 root:haproxy`.

---

## L. Troubleshooting

1. **Config Check:** `sudo haproxy -c -f /etc/haproxy/haproxy.cfg`
2. **Service & Journal:** `systemctl status haproxy` and `journalctl -u haproxy -n 30 --no-pager`
3. **Socket State:** `sudo ss -tlnp | grep -E ':80|:443'`
4. **Backend Health:** `echo "show stat" | sudo socat stdio /run/haproxy/admin.sock | cut -d, -f1,2,18,37` (field 37 shows `check_status` such as `L7OK` or `L4CON`)
5. **Direct Backend Isolation:** Test `curl -i http://10.0.2.11:8080/healthz` directly from `web-lb` to separate network/backend failures from HAProxy config issues.
6. **TLS Handshake Inspection:** `openssl s_client -connect 10.0.2.10:443 -servername web-lb.nusantara.id`

---

## M. Knowledge Check

1. *(Level 1)* What are the three mandatory timeout directives in HAProxy's `defaults` section, and why does HAProxy warn or fail without them?
2. *(Level 2)* Why must `/etc/haproxy/certs/web.pem` contain both the certificate and the private key, and what permissions should it have?
3. *(Level 3)* With `inter 3s fall 3 rise 2`, how many seconds does it take for a failed backend to be marked `DOWN`, and how many seconds to return to `UP`?
4. *(Level 4)* Why does `curl -I http://10.0.2.10/` return `301` even if both `web-01` and `web-02` are stopped?
5. *(Level 5)* Explain how `expose-fd listeners` on `stats socket` enables zero-downtime reloads during `systemctl reload haproxy`.

---

## N. Practical Challenge

1. Switch the HTTP-to-HTTPS redirect to `302` temporarily, verify with `curl -I http://10.0.2.10/`, then restore `301`.
2. Configure HAProxy so that `https://web-lb.nusantara.id/haproxy-stats` (or an internal-only port `:8404`) exposes the built-in HTML stats dashboard (`stats enable`, `stats uri /haproxy-stats`), and verify both backends appear green (`UP`).

---

## O. Acceptance Criteria

- [ ] `haproxy` is active and enabled on `web-lb.nusantara.id` (`10.0.2.10`).
- [ ] `http://10.0.2.10/` returns `301` (or `302`) redirecting to `https://10.0.2.10/`.
- [ ] `https://10.0.2.10/` terminates TLS using `/etc/haproxy/certs/web.pem` (`0640 root:haproxy`).
- [ ] Responses from `https://10.0.2.10/` include the header `via-proxy: web-lb.nusantara.id`.
- [ ] Repeated requests alternate between `Hello from web-01` and `Hello from web-02`.
- [ ] Stopping `nginx` on `web-02` causes HAProxy to mark `web-02` `DOWN` and route 100% of requests to `web-01` without errors.

---

## P. Further Reading

- HAProxy 2.6 Configuration Manual: <https://docs.haproxy.org/2.6/configuration.html>
- HAProxy Runtime API (`show stat`, `set server`): <https://docs.haproxy.org/2.6/management.html>
- Mozilla SSL Configuration Generator (HAProxy): <https://ssl-config.mozilla.org/>
- RFC 9110 — HTTP Semantics (Status Codes 301, 302, 503): <https://www.rfc-editor.org/rfc/rfc9110>
