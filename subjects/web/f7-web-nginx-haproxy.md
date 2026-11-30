# F7: Web Infrastructure, HTTP Protocols, Nginx, and HAProxy

**Domain:** F — Identity, Mail, and Web Infrastructure  
**Status:** Complete  
**Prerequisites:** Linux networking, systemd service management, DNS resolution.

---

## 1. The Engineering Challenge: Edge Web Delivery and Load Balancing

Exposing an application runtime directly to the public Internet fails under real-world traffic. High-concurrency mobile clients, slow network connections, and unencrypted HTTP traffic quickly exhaust system resources.

To build scalable web delivery:
1. **Nginx** acts as the high-performance backend web server, serving static assets and proxying requests to local application runtimes (`127.0.0.1:3000`).
2. **HAProxy** acts as the Layer 7 reverse proxy and load balancer at `10.0.2.10`, terminating TLS, inspecting HTTP headers, and distributing traffic across backend nodes (`10.0.2.11` and `10.0.2.12`).

In this lesson, you will configure, validate, test, break, and fix both Nginx and HAProxy step by step.

---

## 2. Step 1: Install Nginx, HAProxy, and Diagnostic Tools

On your web servers (`web-01` and `web-02`), install Nginx:

```bash
sudo apt-get update && sudo apt-get install -y nginx curl
```

On your load balancer (`web-lb`), install HAProxy:

```bash
sudo apt-get update && sudo apt-get install -y haproxy curl socat
```

### Understand the commands and packages

- `sudo`: Executes the package manager with root privileges required to write to `/etc/nginx` and `/etc/haproxy`.
- `apt-get update`: Downloads package lists from Debian mirrors to ensure latest package indices.
- `apt-get install -y`: Installs packages without interactive confirmations.
- `nginx`: Event-driven HTTP web server and reverse proxy.
- `haproxy`: High-performance Layer 4 and Layer 7 TCP/HTTP load balancer.
- `curl`: Command-line HTTP/TLS testing tool.
- `socat`: Bidirectional data transfer utility used to communicate with the HAProxy UNIX management socket (`/run/haproxy/admin.sock`).

---

## 3. Step 2: Configure the Nginx Backend Server (/etc/nginx/sites-available/nusantara)

On `web-01` (`10.0.2.11`), create the document root and sample index page:

```bash
sudo mkdir -p /var/www/nusantara
echo "<h1>Hello from web-01.nusantara.id</h1>" | sudo tee /var/www/nusantara/index.html
```

Open `/etc/nginx/sites-available/nusantara`:

```bash
sudo nano /etc/nginx/sites-available/nusantara
```

Put this exact configuration into the file:

```nginx
server {
    listen 80;
    server_name www.nusantara.id;

    root /var/www/nusantara;
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }

    location /api/ {
        proxy_pass http://127.0.0.1:3000/;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
```

### Understand what you just configured line by line

**`server { ... }`**

Creates an HTTP virtual server configuration block. Nginx uses server blocks to determine how incoming TCP connections on specific sockets and hostnames should be handled.

**`listen 80;`**

- `listen`: Specifies the local IP address and port on which the Nginx worker processes will accept incoming TCP connections.
- `80`: The standard port for unencrypted HTTP traffic. If no IP address is prefixed, Nginx binds to all interfaces (`0.0.0.0:80`).
- Semicolons (`;`) are mandatory terminators for all simple directives in Nginx.

**`server_name www.nusantara.id;`**

- `server_name`: Specifies the domain name matched against the client's HTTP `Host:` request header.
- When multiple virtual hosts listen on port 80, Nginx inspects the `Host:` header to route the request to the correct `server` block.

**`root /var/www/nusantara;`**

- `root`: Sets the base directory on the local filesystem used to resolve requests for static files.
- Nginx resolves file paths by appending the request URI to this path (e.g. `GET /index.html` resolves to `/var/www/nusantara/index.html`).

**`index index.html;`**

- `index`: Specifies the default file returned when a request URI targets a directory ending with a slash (`/`).

**`location / { ... }`**

- `location /`: Matches any request URI starting with the root prefix `/`.

**`try_files $uri $uri/ =404;`**

- `try_files`: Checks for the existence of files on disk in sequential order.
- `$uri`: First checks if a file matching the exact URI exists relative to `root`.
- `$uri/`: If not, checks if a directory matching the URI exists (triggering `index` resolution).
- `=404`: If neither exists, terminates processing immediately and returns HTTP `404 Not Found`.

**`location /api/ { ... }`**

- Creates a dedicated location block matching all request URIs beginning with `/api/`.

**`proxy_pass http://127.0.0.1:3000/;`**

- `proxy_pass`: Forwards matching HTTP requests to an upstream application server listening on loopback port 3000.
- **The Trailing Slash URI Transformation:** Because a trailing slash is present (`http://127.0.0.1:3000/`), Nginx strips the matching `/api/` prefix from the incoming URI before forwarding it to the backend! For example, `GET /api/users` is rewritten to `GET /users` on the backend. If the trailing slash were omitted, Nginx would pass `GET /api/users` verbatim.

**`proxy_set_header Host $host;`**

- Forwards the client's original HTTP `Host:` header to the upstream application, ensuring virtual hosting and redirection URLs remain accurate.

**`proxy_set_header X-Real-IP $remote_addr;`**

- Injects the client's immediate IP address into the `X-Real-IP` request header so backend application logs reflect the actual visitor.

**`proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;`**

- Appends the client's IP to the existing `X-Forwarded-For` proxy chain, maintaining full traceability through multiple proxy tiers.

---

## 4. Step 3: Validate, Apply, and Test the Nginx Service

Enable the site by linking it to `sites-enabled`:

```bash
sudo ln -sf /etc/nginx/sites-available/nusantara /etc/nginx/sites-enabled/nusantara
sudo rm -f /etc/nginx/sites-enabled/default
```

### Validate the configuration syntax

```bash
sudo nginx -t
```

- `nginx -t`: Parses `/etc/nginx/nginx.conf` and all included configuration files, verifying directive grammar, block nesting, and checking that referenced document roots and SSL certificates can be opened.
- **Expected output:**
  ```text
  nginx: the configuration file /etc/nginx/nginx.conf syntax is ok
  nginx: configuration file /etc/nginx/nginx.conf test is successful
  ```

### Apply the configuration

```bash
sudo systemctl reload nginx
```

- `reload`: Sends `SIGHUP` to the master process. Nginx checks syntax, spawns new worker processes with the new configuration, and drains connections from old workers without dropping in-flight requests.

### Verify listening sockets

```bash
sudo ss -lntup | grep ':80'
```

- Verifies that Nginx is actively listening on TCP port 80.

### Test the HTTP response with curl

```bash
curl -i http://www.nusantara.id/ --resolve www.nusantara.id:80:127.0.0.1
```

- `curl -i`: Includes HTTP response status and headers in the output.
- `--resolve www.nusantara.id:80:127.0.0.1`: Forces `curl` to send the request to `127.0.0.1` while preserving the Host header `www.nusantara.id`.
- **Expected output:**
  ```http
  HTTP/1.1 200 OK
  Server: nginx/...
  Content-Type: text/html
  Content-Length: ...

  <h1>Hello from web-01.nusantara.id</h1>
  ```

---

## 5. Step 4: Configure the HAProxy Load Balancer (/etc/haproxy/haproxy.cfg)

Now log in to `web-lb` (`10.0.2.10`).

Open `/etc/haproxy/haproxy.cfg`:

```bash
sudo nano /etc/haproxy/haproxy.cfg
```

Put this exact configuration into the file:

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

defaults
    log     global
    mode    http
    option  httplog
    option  dontlognull
    timeout connect 5s
    timeout client  50s
    timeout server  50s

frontend ft_web
    bind *:80
    mode http
    default_backend bk_web

backend bk_web
    mode http
    balance roundrobin
    option httpchk GET / HTTP/1.1\r\nHost:\ www.nusantara.id
    http-check expect status 200
    server web-01 10.0.2.11:80 check inter 3s fall 3 rise 2
    server web-02 10.0.2.12:80 check inter 3s fall 3 rise 2
```

### Understand what you just configured line by line

**The `global` Section**

- `log /dev/log local0`: Sends general daemon logs to the local syslog socket.
- `chroot /var/lib/haproxy`: Jails the HAProxy process into an empty directory, preventing filesystem traversal if compromised.
- `stats socket /run/haproxy/admin.sock mode 660 level admin expose-fd listeners`: Creates an administrative UNIX socket. `expose-fd listeners` passes listening file descriptors between old and new processes during reloads, enabling hitless zero-downtime reloads!
- `user haproxy` & `group haproxy`: Drops privileges to an unprivileged system account after binding port 80.

**The `defaults` Section**

- `mode http`: Operates in Layer 7 HTTP mode, parsing request lines and headers.
- `timeout connect 5s`: Maximum wait time to establish a TCP connection to a backend server.
- `timeout client 50s`: Inactivity timeout on the client-to-proxy connection.
- `timeout server 50s`: Inactivity timeout on the proxy-to-backend connection.

**The `frontend ft_web` Section**

- `frontend ft_web`: Defines the listener interface accepting client requests.
- `bind *:80`: Binds port 80 across all IPv4 interfaces.
- `default_backend bk_web`: Routes all matching requests to the `bk_web` server pool.

**The `backend bk_web` Section**

- `backend bk_web`: Defines the pool of application servers.
- `balance roundrobin`: Distributes incoming requests sequentially across available healthy backend servers.
- `option httpchk GET / HTTP/1.1\r\nHost:\ www.nusantara.id`: Active Layer 7 health monitoring. Sends an explicit HTTP/1.1 request line and Host header. Notice the escaped space (`\ `)—HAProxy tokenizes on spaces, so `Host:\ ` is required to pass the space literal!
- `http-check expect status 200`: Declares that a backend server is healthy only if it responds with HTTP status 200.
- `server web-01 10.0.2.11:80 check inter 3s fall 3 rise 2`:
  - `check`: Enables active health checking.
  - `inter 3s`: Sends health probes every 3 seconds.
  - `fall 3`: Marks the server DOWN only after 3 consecutive failed probes.
  - `rise 2`: Requires 2 consecutive successful probes before returning a recovered server to active rotation.

---

## 6. Step 5: Validate, Apply, and Test the HAProxy Load Balancer

### Validate HAProxy configuration syntax

```bash
sudo haproxy -c -f /etc/haproxy/haproxy.cfg
```

- `-c`: Check configuration syntax only without starting the daemon.
- `-f`: Path to the configuration file.
- **Expected output:**
  ```text
  Configuration file is valid
  ```

### Apply the configuration

```bash
sudo systemctl reload haproxy
```

### Verify backend health via the Runtime API

Query the administrative socket using `socat`:

```bash
echo "show stat" | sudo socat stdio /run/haproxy/admin.sock | grep bk_web
```

- Confirms that both `web-01` and `web-02` report status `UP`.

### Test load balancing behavior

Send multiple requests from a client to the load balancer at `10.0.2.10`:

```bash
for i in {1..4}; do curl -s http://10.0.2.10/ -H "Host: www.nusantara.id"; done
```

- **Expected output:** Alternating responses between `web-01` and `web-02`, proving round-robin Layer 7 load balancing works.

---

## 7. Step 6: Break It, Diagnose It, Fix It (Failure Scenarios)

### Failure 1: The Missing Semicolon in Nginx

**Inject the fault:** In `/etc/nginx/sites-available/nusantara`, remove the semicolon after `index index.html`:

```nginx
    index index.html
```

**Diagnose:**
```bash
sudo nginx -t
```

**Observable Output:**
```text
nginx: [emerg] unexpected "}" in /etc/nginx/sites-available/nusantara:10
```
Notice that Nginx reports the error on line 10 (the location block or closing brace) because it expected a semicolon to terminate the previous directive.

**Fix:** Add the semicolon `;` at the end of `index index.html;` and re-verify with `sudo nginx -t`.

---

### Failure 2: Unescaped Space in HAProxy `option httpchk`

**Inject the fault:** In `/etc/haproxy/haproxy.cfg`, remove the backslash escape before the space in `Host:\ `:

```haproxy
option httpchk GET / HTTP/1.1\r\nHost: www.nusantara.id
```

**Diagnose:**
```bash
sudo haproxy -c -f /etc/haproxy/haproxy.cfg
```

**Observable Output:**
```text
[ALERT] ... : backend 'bk_web' : 'option httpchk' takes at most 3 arguments.
```
**Root cause:** HAProxy parsed `Host:` and `www.nusantara.id` as separate arguments because the space was not escaped.

**Fix:** Restore the escaped space `Host:\ www.nusantara.id`.

---

### Failure 3: All Backends Down (503 Service Unavailable)

**Inject the fault:** Stop Nginx on both `web-01` and `web-02`:

```bash
sudo systemctl stop nginx
```

**Test client response:**
```bash
curl -i http://10.0.2.10/ -H "Host: www.nusantara.id"
```

**Observable Output:**
```http
HTTP/1.0 503 Service Unavailable
No server is available to handle this request.
```

**Diagnose:**
```bash
echo "show stat" | sudo socat stdio /run/haproxy/admin.sock | grep bk_web
```
Output reveals both backends report status `DOWN`.

**Fix:** Restart Nginx on backend nodes (`sudo systemctl start nginx`). Within 6 seconds (`rise 2` $\times$ `inter 3s`), HAProxy detects recovery and restores traffic automatically.

---

## 8. Practical Mastery Challenge & Acceptance Criteria

To complete this subject, implement the following requirements independently:

1. Add an exact health check location block `location = /healthz { return 200 "OK\n"; }` in Nginx on both backends.
2. Update HAProxy `option httpchk` to check `GET /healthz HTTP/1.1\r\nHost:\ www.nusantara.id`.
3. Validate both configurations with `nginx -t` and `haproxy -c -f /etc/haproxy/haproxy.cfg`.
4. Apply the changes with zero downtime (`systemctl reload`).

**Acceptance Test:**
- `nginx -t` and `haproxy -c -f /etc/haproxy/haproxy.cfg` report 0 syntax errors.
- HAProxy routes requests evenly between `web-01` and `web-02`.
- Killing one backend results in 0 dropped client requests; HAProxy routes 100% of traffic to the surviving backend.
- Bringing the failed backend back up restores round-robin distribution within 6 seconds.
