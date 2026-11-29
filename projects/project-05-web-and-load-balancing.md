# Project 05: Web and Load-Balanced Infrastructure

**Stage**: Stage 4 — Core Network & Infrastructure Services  
**Prerequisites**: `F7`, `F4`, Projects 02–03  
**Target Competency Levels**: Levels 3–4 (Reverse Proxying, TLS Termination, & Traffic Control)

---

## 1. Requirements

### 1.1 Functional Requirements
- **FR-1 (Load Balancer — HAProxy)**:
  - Deploy HAProxy on `lb-01.corp.example.internal` (`10.20.1.130` in `VLAN 30 DMZ`).
  - Terminate **HTTPS** (TCP/443) using an `Example Issuing CA` certificate (`SAN: www.example.com, app.example.com`) and redirect all HTTP (TCP/80) traffic to HTTPS (`301 Moved Permanently`).
  - Load-balance requests across two backend web/application nodes (`web-01`: `10.20.1.135`, `web-02`: `10.20.1.136`) using `roundrobin` or `leastconn` with active HTTP health checks (`option httpchk GET /healthz`).
  - Inject `X-Forwarded-For` and `X-Forwarded-Proto: https` headers, and rate-limit abusive clients using HAProxy `stick-table` (`http_req_rate(10s) > 20` $\rightarrow$ `429 Too Many Requests`).
  - Expose HAProxy Prometheus metrics or stats socket (`/run/haproxy/admin.sock`) restricted to `MGMT` (`VLAN 10`).
- **FR-2 (Web & Application Tier — Nginx + PHP-FPM)**:
  - Deploy Nginx on `web-01` and `web-02` serving:
    1. Static virtual host (`www.example.com`) with gzip/brotli compression and security headers (`Strict-Transport-Security`, `X-Content-Type-Options`, `X-Frame-Options`).
    2. Dynamic PHP application (`app.example.com`) via **FastCGI** to a local `php-fpm` UNIX socket (`/run/php/php-fpm.sock`).
    3. A lightweight `/healthz` endpoint returning `200 OK` only when both Nginx and `php-fpm` are healthy.
  - Configure Nginx `set_real_ip_from 10.20.1.130; real_ip_header X-Forwarded-For;` so backend access logs record the true client IP rather than the load balancer IP.

### 1.2 Non-Functional Requirements
- **NFR-1 (Zero-Downtime Backend Drain)**: Taking `web-01` out of rotation (stopping Nginx or failing `/healthz`) must automatically drain traffic to `web-02` within $\le 6$ seconds without dropping active client connections.
- **NFR-2 (TLS Grade)**: Enforce TLS 1.2/1.3 only, strong AEAD cipher suites, and OCSP/HSTS headers.

---

## 2. Constraints

- **Backend Isolation**: `web-01` and `web-02` must only accept HTTP/HTTPS traffic from `lb-01` (`10.20.1.130`), enforced via local host firewall (`nftables`) on the web nodes.
- **No Unbounded Buffers**: `client_max_body_size` and FastCGI timeouts must be explicitly bounded to mitigate slowloris/resource-exhaustion attacks.

---

## 3. Architecture

```mermaid
flowchart LR
    CLIENT["External / CORP Client"] -->|HTTPS :443| GW["gw-edge-01 (DNAT :443)"]
    GW -->|TCP :443| LB["lb-01 (10.20.1.130)<br/>HAProxy TLS Termination<br/>Stick-Table Rate Limit"]

    LB -->|"HTTP/HTTPS + X-Forwarded-For<br/>httpchk GET /healthz"| WEB1["web-01 (10.20.1.135)<br/>Nginx + PHP-FPM"]
    LB -->|"HTTP/HTTPS + X-Forwarded-For<br/>httpchk GET /healthz"| WEB2["web-02 (10.20.1.136)<br/>Nginx + PHP-FPM"]
```

---

## 4. Dependency Analysis

| Component | Upstream Dependencies | Downstream Dependents | Failure Impact |
| :--- | :--- | :--- | :--- |
| **PKI Certificate Bundle** | `Project 03` Issuing CA (`cert + chain + key` concatenated for HAProxy) | HAProxy `bind :443 ssl crt` | HAProxy fails `haproxy -c` and refuses to start |
| **HAProxy (`haproxy.service`)** | `network-online.target`, backend health checks | External/CORP web traffic | Total outage (`503 Service Unavailable` if backends down; connection refused if HAProxy down) |
| **Nginx (`nginx.service`)** | `php-fpm.service` socket, `/etc/nginx/conf.d/` | HAProxy backend pool | Node marked `DOWN` by `httpchk`; traffic shifts to surviving node |
| **PHP-FPM (`php-fpm.service`)** | `www-data` / `nginx` user permissions on socket | Nginx `fastcgi_pass` | Dynamic routes return `502 Bad Gateway` |

---

## 5. Implementation Guidelines

### 5.1 HAProxy Configuration (`/etc/haproxy/haproxy.cfg`)
HAProxy requires a single PEM file containing `leaf_cert + intermediate_cert + private_key` (`0600`, owned by `root:haproxy`):
```bash
cat www.crt intermediate.crt www.key > /etc/haproxy/certs/www.example.com.pem
chmod 0600 /etc/haproxy/certs/www.example.com.pem
```
Core `haproxy.cfg` frontend/backend:
```haproxy
global
    log /dev/log local0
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

frontend ft_https
    bind *:80
    bind *:443 ssl crt /etc/haproxy/certs/www.example.com.pem alpn h2,http/1.1
    http-request redirect scheme https code 301 unless { ssl_fc }

    stick-table type ip size 100k expire 30s store http_req_rate(10s)
    http-request track-sc0 src
    http-request deny deny_status 429 if { sc_http_req_rate(0) gt 20 }

    http-request set-header X-Forwarded-Proto https
    default_backend bk_web

backend bk_web
    balance roundrobin
    option httpchk GET /healthz
    http-check expect status 200
    server web01 10.20.1.135:80 check inter 2s fall 3 rise 2
    server web02 10.20.1.136:80 check inter 2s fall 3 rise 2
```
Validate: `haproxy -c -f /etc/haproxy/haproxy.cfg`.

### 5.2 Nginx + PHP-FPM (`web-01` & `web-02`)
- **Debian/Ubuntu**: User `www-data`, PHP-FPM socket `/run/php/php8.2-fpm.sock` (version-dependent).
- **RHEL/Rocky**: User `nginx` (update `/etc/php-fpm.d/www.conf` `listen.owner = nginx`, `listen.group = nginx`), socket `/run/php-fpm/www.sock`.

Nginx site config (`/etc/nginx/conf.d/app.conf`):
```nginx
server {
    listen 80;
    server_name www.example.com app.example.com;

    set_real_ip_from 10.20.1.130;
    real_ip_header X-Forwarded-For;

    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-Frame-Options "SAMEORIGIN" always;

    root /var/www/app;
    index index.php index.html;

    location = /healthz {
        access_log off;
        return 200 "ok\n";
    }

    location ~ \.php$ {
        include fastcgi_params;
        fastcgi_param SCRIPT_FILENAME $document_root$fastcgi_script_name;
        fastcgi_pass unix:/run/php/php-fpm.sock;
    }
}
```
Validate: `nginx -t && systemctl reload nginx`.

---

## 6. Security Design

- **TLS Offloading + Header Hygiene**: HAProxy terminates TLS and strips/overwrites untrusted client `X-Forwarded-Proto` headers before forwarding.
- **Rate Limiting**: `stick-table` mitigates L7 HTTP floods (`429 Too Many Requests`) at the load balancer before requests consume PHP-FPM worker processes.
- **Host Firewalling**: `web-01` and `web-02` drop direct port 80 connections from any source other than `10.20.1.130`.

---

## 7. Verification Plan

| Test ID | Target | Command / Method | Expected Pass Criteria |
| :--- | :--- | :--- | :--- |
| **V-01** | Config Validation | `haproxy -c -f /etc/haproxy/haproxy.cfg` and `nginx -t` | Both exit 0 |
| **V-02** | HTTPS & Redirect | `curl -I http://www.example.com` and `curl -I https://www.example.com` | `301` redirect to HTTPS; `200 OK` with verified PKI cert (no `-k`) |
| **V-03** | Load Distribution | Loop 10 `curl` requests returning backend hostname | Requests alternate between `web-01` and `web-02` |
| **V-04** | Real IP Logging | Inspect `/var/log/nginx/access.log` on `web-01` | Logs actual client IP, not `10.20.1.130` |
| **V-05** | Rate Limiting | Send 30 rapid requests in <10s (`seq 1 30 \| xargs -P5 -I{} curl -s -o /dev/null -w "%{http_code}\n" https://www.example.com`) | Requests >20 return `429` |

---

## 8. Failure Testing

### Fault 1: Backend Node Failure (`web-01`)
- **Injection**: `systemctl stop nginx` on `web-01` while running a continuous `curl` loop.
- **Diagnostic**: HAProxy marks `web01` `DOWN` after 3 failed `/healthz` checks (6s) and routes 100% of traffic to `web-02`; inspect `echo "show stat" | socat stdio /run/haproxy/admin.sock`.

### Fault 2: PHP-FPM Socket Permission Mismatch (`502 Bad Gateway`)
- **Injection**: Change `listen.owner` in `php-fpm` pool config to `root` (`0660`).
- **Diagnostic**: Static `/healthz` returns `200 OK` (so HAProxy keeps node `UP`!), while `.php` routes return `502 Bad Gateway` -> `/var/log/nginx/error.log` shows `Permission denied while connecting to upstream` -> fix `listen.owner`/`listen.group` and update `/healthz` to execute a lightweight PHP check if needed.

### Fault 3: Missing Intermediate Cert in HAProxy PEM
- **Injection**: Omit intermediate CA from `www.example.com.pem`.
- **Diagnostic**: `curl` fails with `SSL certificate problem: unable to get local issuer certificate` -> rebuild combined PEM in order `leaf -> intermediate -> key`.

---

## 9. Documentation Requirements

1. **HAProxy & Nginx Config Architecture**: Annotated frontend/backend/FastCGI flow.
2. **Health Check & Failover Timing Calculation**: Justification for `inter`, `fall`, `rise` values.
3. **Verification & Failover Logs**: `curl` outputs, `socat` stats output, and Nginx `access.log` showing real client IP.

---

## 10. Evaluation Criteria

| Criterion | Weight | Assessment Level | Pass Standard |
| :--- | :--- | :--- | :--- |
| HAProxy TLS Termination, Redirects, & Rate Limiting | 30% | Level 3–4 | Verified HTTPS, HTTP->HTTPS 301, `429` triggered cleanly |
| Nginx + PHP-FPM FastCGI & Real-IP Propagation | 30% | Level 3 | Dynamic PHP works; backend logs show true client IP |
| Health Checks & Automatic Failover | 20% | Level 3–4 | `web-01` stop shifts traffic to `web-02` cleanly |
| Fault Injection (`502` & PKI Chain) | 20% | Level 4 | Root-cause identified via logs and `socat` stats |
