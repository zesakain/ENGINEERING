# Lab 09: HAProxy TLS Termination, Health Checks, and Nginx Reverse-Proxy / FastCGI Backends

## 1. Objective

Architect a two-tier web delivery stack with **HAProxy** performing TLS termination (`443/tcp`), HTTP-to-HTTPS redirection (`80/tcp`), active Layer-7 health checks, and `X-Forwarded-For` header injection across two **Nginx + PHP-FPM** backend nodes (`web01`, `web02`). Configure Nginx on the backends to trust `X-Forwarded-For` via `ngx_http_realip_module`, serve static assets directly, and proxy dynamic requests to PHP-FPM over a Unix domain socket. Finally, inject and diagnose backend health check failures, FastCGI socket/permission errors, and `502 Bad Gateway` / `503 Service Unavailable` conditions.

---

## 2. Required Knowledge

- **HTTP & Reverse Proxying**: HTTP/1.1 vs HTTP/2, `X-Forwarded-For`, `X-Forwarded-Proto`, `Host` header preservation, `502`/`503`/`504` status semantics.
- **Load Balancing Algorithms**: Round-robin, least-connections, sticky sessions vs stateless backends, active vs passive health checks.
- **FastCGI Architecture**: Nginx `fastcgi_pass` to PHP-FPM Unix sockets vs TCP sockets, `SCRIPT_FILENAME`, socket permissions.
- **TLS Termination**: Combined PEM bundles (`cert + chain + key`) required by HAProxy.

---

## 3. Prerequisites

- Three VMs (or LXC/network-namespace hosts): `lb01.sea.lab`, `web01.sea.lab`, and `web02.sea.lab`.
- Combined PEM bundle `/etc/haproxy/certs/app.sea.lab.pem` (containing server cert, intermediate/CA chain, and private key) with SAN `DNS:app.sea.lab`.
- Internal CA trusted on the test client (`app01.sea.lab` or `lb01` itself).

---

## 4. Environment

| Component | Specification |
| :--- | :--- |
| **Virtualization** | KVM/QEMU + libvirt |
| **OS** | Debian 12 (Bookworm) / Ubuntu 24.04 LTS |
| **Load Balancer** | `haproxy` 2.6+ (`lb01.sea.lab`) |
| **Web Backends** | `nginx` + `php-fpm` (`web01.sea.lab`, `web02.sea.lab`) |
| **Compute** | 1 vCPU, 1 GB RAM per VM |

> [!NOTE]
> **Distribution Differences**: Debian/Ubuntu runs Nginx and PHP-FPM as `www-data` with PHP-FPM sockets under `/run/php/php8.2-fpm.sock` (version-dependent). RHEL/Rocky 9 runs Nginx as `nginx`, PHP-FPM as `apache` (or `nginx` if configured in `/etc/php-fpm.d/www.conf`), and enforces SELinux `httpd_can_network_connect` booleans.

---

## 5. Network Topology

```mermaid
flowchart LR
    CLI["Client<br/>10.20.20.10<br/>app01.sea.lab"]
    LB["lb01.sea.lab<br/>10.20.10.40<br/>HAProxy :80 / :443 (TLS) / :8404 (Stats)"]
    W1["web01.sea.lab<br/>10.20.10.41<br/>Nginx :80 <-> PHP-FPM Unix Socket"]
    W2["web02.sea.lab<br/>10.20.10.42<br/>Nginx :80 <-> PHP-FPM Unix Socket"]

    CLI -->|"HTTPS :443 (TLS 1.2/1.3)"| LB
    LB -->|"HTTP :80 + X-Forwarded-For"| W1
    LB -->|"HTTP :80 + X-Forwarded-For"| W2
    LB -.->|"GET /healthz every 3s"| W1
    LB -.->|"GET /healthz every 3s"| W2
```

```text
                    +------------------+
                    |   lb01.sea.lab   |
Client (HTTPS :443)-+  10.20.10.40     |
                    |  HAProxy TLS     |
                    +----+--------+----+
                         |        |
          HTTP :80       |        |      HTTP :80
     +-------------------+        +-------------------+
     v                                                v
+--------------------+                       +--------------------+
|   web01.sea.lab    |                       |   web02.sea.lab    |
|   10.20.10.41      |                       |   10.20.10.42      |
| Nginx -> PHP-FPM   |                       | Nginx -> PHP-FPM   |
+--------------------+                       +--------------------+
```

---

## 6. IP Addressing & Naming Plan

| Hostname (FQDN) | IPv4 Address | Role |
| :--- | :--- | :--- |
| `lb01.sea.lab` (`app.sea.lab`) | `10.20.10.40/24` | HAProxy TLS Terminator & L7 Load Balancer |
| `web01.sea.lab` | `10.20.10.41/24` | Nginx + PHP-FPM Backend 1 |
| `web02.sea.lab` | `10.20.10.42/24` | Nginx + PHP-FPM Backend 2 |
| `app01.sea.lab` | `10.20.20.10/24` | Client (`curl`, `ab`/`hey`) |

---

## 7. Initial System State

- All nodes have L3 connectivity and resolve `app.sea.lab` to `10.20.10.40`.
- `app.sea.lab.pem` is staged on `lb01.sea.lab` at `/etc/haproxy/certs/app.sea.lab.pem` (`chmod 0600`, owned by `root:root`).
- No web servers are installed yet on `web01` or `web02`.

---

## 8. Implementation Tasks

### Task 1: Configure Nginx + PHP-FPM Backends (`web01` and `web02`)

Execute on **both** `web01.sea.lab` and `web02.sea.lab`:

1. Install Nginx and PHP-FPM:
   ```bash
   sudo apt-get update
   sudo apt-get install -y nginx php-fpm
   ```
2. Create the web root `/var/www/app` with a PHP endpoint that reports the backend hostname and client IP (`X-Forwarded-For` resolved via `real_ip`), plus a lightweight `/healthz` endpoint:
   ```bash
   sudo mkdir -p /var/www/app
   ```
   Create `/var/www/app/index.php`:
   ```php
   <?php
   header('Content-Type: application/json');
   echo json_encode([
       'backend' => gethostname(),
       'client_ip' => $_SERVER['REMOTE_ADDR'],
       'x_forwarded_for' => $_SERVER['HTTP_X_FORWARDED_FOR'] ?? null,
       'x_forwarded_proto' => $_SERVER['HTTP_X_FORWARDED_PROTO'] ?? null,
   ], JSON_PRETTY_PRINT) . "\n";
   ```
   Create `/var/www/app/healthz`:
   ```text
   OK
   ```
   Set ownership:
   ```bash
   sudo chown -R www-data:www-data /var/www/app
   ```
3. Configure `/etc/nginx/sites-available/app.conf` (note the actual PHP-FPM socket path in `/run/php/`):
   ```nginx
   server {
       listen 80 default_server;
       server_name app.sea.lab _;

       root /var/www/app;
       index index.php index.html;

       # Trust HAProxy for real client IP
       set_real_ip_from 10.20.10.40;
       real_ip_header X-Forwarded-For;
       real_ip_recursive on;

       location = /healthz {
           access_log off;
           default_type text/plain;
           try_files /healthz =404;
       }

       location / {
           try_files $uri $uri/ /index.php?$query_string;
       }

       location ~ \.php$ {
           include snippets/fastcgi-php.conf;
           fastcgi_pass unix:/run/php/php-fpm.sock;
       }
   }
   ```
   *(Verify `ls /run/php/`—on Debian 12 with PHP 8.2, `/run/php/php-fpm.sock` is a symlink to `php8.2-fpm.sock`.)*

   Enable the site, validate, and reload:
   ```bash
   sudo rm -f /etc/nginx/sites-enabled/default
   sudo ln -s /etc/nginx/sites-available/app.conf /etc/nginx/sites-enabled/app.conf
   sudo nginx -t
   sudo systemctl enable --now php*-fpm nginx
   sudo systemctl reload nginx
   ```

### Task 2: Configure HAProxy on `lb01.sea.lab`

1. Install HAProxy:
   ```bash
   sudo apt-get update
   sudo apt-get install -y haproxy
   ```
2. Configure `/etc/haproxy/haproxy.cfg`:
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
       ssl-default-bind-options ssl-min-ver TLSv1.2 no-tls-tickets
       ssl-default-bind-ciphersuites TLS_AES_128_GCM_SHA256:TLS_AES_256_GCM_SHA384:TLS_CHACHA20_POLY1305_SHA256

   defaults
       log     global
       mode    http
       option  httplog
       option  dontlognull
       option  forwardfor except 127.0.0.0/8
       timeout connect 5s
       timeout client  30s
       timeout server  30s

   frontend http_in
       bind *:80
       http-request redirect scheme https code 301 unless { ssl_fc }

   frontend https_in
       bind *:443 ssl crt /etc/haproxy/certs/app.sea.lab.pem alpn h2,http/1.1
       http-request set-header X-Forwarded-Proto https
       default_backend web_backends

   backend web_backends
       balance roundrobin
       option httpchk GET /healthz HTTP/1.1
       http-check send hdr Host app.sea.lab
       http-check expect status 200
       server web01 10.20.10.41:80 check inter 3s fall 2 rise 2
       server web02 10.20.10.42:80 check inter 3s fall 2 rise 2

   listen stats
       bind 10.20.10.40:8404
       mode http
       stats enable
       stats uri /stats
       stats refresh 5s
   ```
3. Validate and start HAProxy:
   ```bash
   sudo haproxy -c -f /etc/haproxy/haproxy.cfg
   sudo systemctl enable --now haproxy
   ```

---

## 9. Expected Behavior

- HTTP requests to `http://app.sea.lab` receive `301 Moved Permanently` redirecting to `https://app.sea.lab`.
- HTTPS requests to `https://app.sea.lab` alternate between `web01` and `web02` (`roundrobin`), and `client_ip` in the JSON response reflects the real client IP (`10.20.20.10`) rather than `10.20.10.40`.
- Stopping Nginx on `web01` causes HAProxy to mark `web01` `DOWN` within ~6 seconds (`inter 3s` × `fall 2`) and route 100% of traffic to `web02` without dropping requests.

---

## 10. Verification Procedure

From `app01.sea.lab`:

1. **Verify HTTP-to-HTTPS redirect**:
   ```bash
   curl -I http://app.sea.lab
   # Expected: HTTP/1.1 301 Moved Permanently, Location: https://app.sea.lab/
   ```
2. **Verify load balancing and `X-Forwarded-For` preservation**:
   ```bash
   for i in 1 2 3 4; do curl -s https://app.sea.lab/; done
   ```
   Expected alternating output:
   ```json
   {
       "backend": "web01",
       "client_ip": "10.20.20.10",
       "x_forwarded_for": "10.20.20.10",
       "x_forwarded_proto": "https"
   }
   {
       "backend": "web02",
       "client_ip": "10.20.20.10",
       "x_forwarded_for": "10.20.20.10",
       "x_forwarded_proto": "https"
   }
   ```
3. **Verify HAProxy stats & runtime socket**:
   ```bash
   echo "show stat" | sudo socat stdio /run/haproxy/admin.sock | cut -d, -f1,2,18
   # Expected: web_backends,web01,UP and web_backends,web02,UP
   ```

---

## 11. Deliberate Failure Scenarios

### Failure 1: Backend Health Check Failure (`503 Service Unavailable`)
- **Injection**: On both `web01` and `web02`, rename `/var/www/app/healthz` to `/var/www/app/healthz.disabled` (or change `http-check expect status 204` in `haproxy.cfg`).
- **Symptom**: Within 6 seconds, HAProxy marks both backends `DOWN (L7STS/404)`. Clients receive `HTTP/1.1 503 Service Unavailable` (`No server is available to handle this request.`).
- **Diagnostic Workflow**:
  1. Check HAProxy backend state: `echo "show stat" | sudo socat stdio /run/haproxy/admin.sock | cut -d, -f1,2,18,37`.
  2. Inspect `/var/log/haproxy.log` (`Server web_backends/web01 is DOWN, reason: Layer7 wrong status, code: 404`).
  3. Curl the backend health check directly from `lb01`: `curl -i -H "Host: app.sea.lab" http://10.20.10.41/healthz`.
  4. Restore `/var/www/app/healthz` and verify `UP` state after `rise 2` (6s).

### Failure 2: Nginx FastCGI Socket / Permission Error (`502 Bad Gateway`)
- **Injection**: On `web01`, stop `php*-fpm` OR change `fastcgi_pass unix:/run/php/php-fpm.sock;` to a nonexistent path `/run/php/wrong.sock;`, OR `chmod 0600 /run/php/php*-fpm.sock` owned by `root:root`.
- **Symptom**: Requests routed to `web01` return `502 Bad Gateway` while `/healthz` still returns `200 OK` (so HAProxy keeps `web01` `UP`!). Half of all client requests fail with `502`.
- **Diagnostic Workflow**:
  1. Notice `/healthz` passes because Nginx serves static files directly without PHP-FPM.
  2. Inspect `/var/log/nginx/error.log` on `web01`:
     `connect() to unix:/run/php/php-fpm.sock failed (13: Permission denied)` or `(2: No such file or directory) while connecting to upstream`.
  3. Verify `ls -l /run/php/` and `systemctl status php*-fpm`.
  4. Fix socket path/permissions (`listen.owner = www-data`, `listen.group = www-data`, `listen.mode = 0660` in `/etc/php/*/fpm/pool.d/www.conf`) and reload.

---

## 12. Troubleshooting

1. **HAProxy Config & Logs**: `sudo haproxy -c -f /etc/haproxy/haproxy.cfg`, `journalctl -u haproxy -f`, `/var/log/haproxy.log`.
2. **HAProxy Runtime Socket**: `echo "show servers state" | sudo socat stdio /run/haproxy/admin.sock`.
3. **Nginx Logs & Config**: `sudo nginx -T`, `/var/log/nginx/error.log`, `/var/log/nginx/access.log`.
4. **PHP-FPM**: `sudo systemctl status php*-fpm`, `/var/log/php*-fpm.log`, `ss -xlnp | grep php`.

---

## 13. Cleanup and Reset

- **On `lb01.sea.lab`**: `sudo systemctl stop haproxy && sudo apt-get purge -y haproxy && sudo rm -rf /etc/haproxy`
- **On `web01` & `web02`**: `sudo systemctl stop nginx php*-fpm && sudo apt-get purge -y nginx php*-fpm && sudo rm -rf /var/www/app /etc/nginx/sites-available/app.conf`

---

## 14. Extension Challenges

1. **Deep Health Check**: Change `/healthz` to a PHP script (`/healthz.php`) that verifies PHP-FPM is alive so HAProxy automatically drains `web01` on FastCGI failure.
2. **High Availability VIP (`keepalived`)**: Deploy `lb02.sea.lab` with VRRP (`keepalived`) sharing VIP `10.20.10.45` across `lb01` and `lb02`.
3. **Rate Limiting & Security Headers**: Add HAProxy stick-table rate limiting (`http-request deny deny_status 429 if { sc_http_req_rate(0) gt 50 }`) and HSTS headers.
