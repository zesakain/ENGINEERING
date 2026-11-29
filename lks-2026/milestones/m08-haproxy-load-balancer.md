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

Clients connect to `web-lb.nusantara.id` (`10.0.2.10`) on ports `80` and `443`. HAProxy redirects port `80` to `443`, terminates TLS, injects `via-proxy: web-lb.nusantara.id` on responses, and forwards plaintext HTTP/1.1 requests to `web-01` and `web-02` on port `8080`.

```mermaid
flowchart LR
    C["Client<br/>(INT / VPN / WAN DNAT)"] -->|"HTTP :80 (301/302 -> HTTPS)"| LB["web-lb.nusantara.id<br/>10.0.2.10<br/>HAProxy :80 & :443 (TLS)"]
    C -->|"HTTPS :443 (TLS)"| LB
    LB -->|"HTTP :8080 (Round-Robin + httpchk)"| W1["web-01.nusantara.id<br/>10.0.2.11:8080"]
    LB -->|"HTTP :8080 (Round-Robin + httpchk)"| W2["web-02.nusantara.id<br/>10.0.2.12:8080"]
```

| Hostname | IPv4 | Role | Listening Ports | Upstream Targets |
| :--- | :--- | :--- | :--- | :--- |
| `web-lb.nusantara.id` | `10.0.2.10/24` | TLS Reverse Proxy / LB | `0.0.0.0:80`, `0.0.0.0:443` | `10.0.2.11:8080`, `10.0.2.12:8080` |
| `web-01.nusantara.id` | `10.0.2.11/24` | Backend Origin 1 | `0.0.0.0:8080` | — |
| `web-02.nusantara.id` | `10.0.2.12/24` | Backend Origin 2 | `0.0.0.0:8080` | — |

---

## D. Architecture & Design Reasoning

### Why HAProxy in `mode http` (L7) Instead of `mode tcp` (L4)?
- **TLS Termination & Inspection:** In `mode http`, HAProxy terminates TLS using OpenSSL, inspects/modifies HTTP headers (`X-Forwarded-For`, `via-proxy: web-lb.nusantara.id`), and performs HTTP-aware redirects (`http-request redirect scheme https`).
- **Connection Multiplexing & Keep-Alive:** HAProxy maintains persistent TCP connections to clients while pooling or reusing connections to backend Nginx servers.
- **Active L7 Health Checks:** Rather than merely checking if TCP port `8080` accepts a SYN (`L4` check), `option httpchk` sends `GET /healthz HTTP/1.1` and verifies an HTTP `200` status, catching wedged or misconfigured application workers.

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

### 1. `sudo haproxy -c -f /etc/haproxy/haproxy.cfg`
- `haproxy`: HAProxy daemon binary.
- `-c`: **Check mode** — parses the configuration file, validates syntax, resolves backend addresses/certs, and exits `0` (valid) or `1` (error) without binding sockets.
- `-f /etc/haproxy/haproxy.cfg`: Path to the configuration file to validate.

### 2. `sudo install -d -o root -g haproxy -m 0750 /etc/haproxy/certs`
- `install`: Coreutils file/directory creator that atomically sets ownership and mode.
- `-d`: Create directory (including parents if needed).
- `-o root`: Set owner to `root`.
- `-g haproxy`: Set group to `haproxy`.
- `-m 0750`: Directory permissions (`rwxr-x---`), allowing `haproxy` to traverse and read files inside while blocking other unprivileged users.

### 3. `curl -k -i -L https://10.0.2.10/`
- `curl`: HTTP client.
- `-k` (`--insecure`): Skips CA verification (use only when testing by IP before importing Nusantara Root CA; use `--cacert /etc/ssl/certs/nusantara-ca.crt` for full trust verification).
- `-i`: Include response headers in output (shows `via-proxy: web-lb.nusantara.id`).
- `-L`: Follow HTTP `301`/`302` `Location` redirects automatically.

### 4. `echo "show stat" | sudo socat stdio /run/haproxy/admin.sock | cut -d, -f1,2,18`
- `echo "show stat"`: Sends the HAProxy Runtime API command `show stat` to `stdout`.
- `socat stdio /run/haproxy/admin.sock`: Bridges standard input/output to the HAProxy admin Unix socket.
- `cut -d, -f1,2,18`: Splits CSV output on `,` and extracts fields 1 (`pxname`), 2 (`svname`), and 18 (`status`: `UP`, `DOWN`, `OPEN`).

---

## H. Configuration Anatomy

### `/etc/haproxy/haproxy.cfg`

```haproxy
global
    log /dev/log local0
    log /dev/log local1 notice
    chroot /var/lib/haproxy
    stats socket /run/haproxy/admin.sock mode 660 level admin expose-fd listeners
    stats timeout 30s
    user haproxy
    group haproxy
    daemon

    # TLS hardening (TLS 1.2+ only)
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
    bind *:80
    mode http
    http-request redirect scheme https code 301 unless { ssl_fc }

frontend ft_https
    bind *:443 ssl crt /etc/haproxy/certs/web.pem
    mode http
    http-request set-header X-Forwarded-Proto https
    http-request set-header X-Forwarded-For %[src]
    http-response set-header via-proxy web-lb.nusantara.id
    default_backend bk_web

backend bk_web
    mode http
    balance roundrobin
    option httpchk GET /healthz HTTP/1.1\r\nHost:\ web-lb.nusantara.id
    http-check expect status 200
    server web-01 10.0.2.11:8080 check inter 3s fall 3 rise 2
    server web-02 10.0.2.12:8080 check inter 3s fall 3 rise 2
```

| Section / Directive | Meaning & Behavior |
| :--- | :--- |
| `global` | Process-wide settings: syslog socket, `chroot`, `stats socket` (`expose-fd listeners` enables seamless reloads), unprivileged `user`/`group`, and minimum TLS 1.2. |
| `defaults` | Inherited by all `frontend`/`backend` sections: `mode http`, `option httplog` (logs HTTP method, URI, status, timers), and mandatory `connect`/`client`/`server` timeouts. |
| `frontend ft_http` | Listens on `:80`. `http-request redirect scheme https code 301` returns `301 Moved Permanently` (use `302` if temporary redirect is required). |
| `frontend ft_https` | Listens on `:443` with TLS termination via `/etc/haproxy/certs/web.pem`. Injects `via-proxy: web-lb.nusantara.id` on every HTTP response returning to the client. |
| `balance roundrobin` | Alternates new HTTP requests sequentially across healthy servers (`web-01`, `web-02`, `web-01`, ...). |
| `option httpchk ...` | Sends `GET /healthz HTTP/1.1` every `3s` (`inter 3s`). Marks server `DOWN` after `3` consecutive failures (`fall 3`) and `UP` after `2` consecutive `200` responses (`rise 2`). |

---

## I. Guided Implementation

Perform all steps on **`web-lb.nusantara.id` (`10.0.2.10`)**.

### Lesson 1: Install HAProxy and `socat`
```bash
sudo apt-get update
sudo apt-get install -y haproxy socat curl
```

### Lesson 2: Prepare `web.pem` for TLS Termination
Create the restricted certificate directory:
```bash
sudo install -d -o root -g haproxy -m 0750 /etc/haproxy/certs
```
Combine the `web-lb.nusantara.id` certificate (signed by Nusantara Root CA) and its private key into `/etc/haproxy/certs/web.pem` (certificate **first**, private key **second**):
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
