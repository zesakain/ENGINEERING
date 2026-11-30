# Milestone 13: Roundcube Webmail with Nginx, PHP-FPM & TLS

- **Target Host:** `int-mail.nusantara.id` (`vmbr3=INT`)
- **Primary Lab OS:** Debian 12 (Bookworm)
- **URL:** `https://int-mail.nusantara.id`
- **Prerequisite Milestones:** M11 (Postfix SMTP Submission port 587), M12 (Dovecot IMAPS port 993 + LDAP auth for `boaz` and `budi`), TLS `mail.pem`

---

## A. Learning Objective

By the end of this milestone, you will deploy **Roundcube Webmail** on `int-mail.nusantara.id` behind **Nginx + PHP-FPM** with **HTTPS (`mail.pem`)**, connecting securely to local **Dovecot IMAPS** and **Postfix Submission**. Specifically, you will:

1. Understand the architectural separation between the webmail client (Roundcube), its metadata database (MariaDB or SQLite), the IMAP store (Dovecot), and the SMTP submission server (Postfix).
2. Configure **Nginx** and **PHP-FPM (PHP 8.2 on Debian 12)** to serve Roundcube over HTTPS (`https://int-mail.nusantara.id`) using `mail.pem`, redirecting HTTP port 80 to HTTPS port 443.
3. Configure Roundcube 1.6 (`config.inc.php`) to authenticate against Dovecot IMAPS (`ssl://int-mail.nusantara.id:993`) and send mail via Postfix Submission (`tls://int-mail.nusantara.id:587`).
4. Verify end-to-end webmail login, inbox rendering, and message composition as `boaz` (`boaz@nusantara.id`).

---

## B. Prerequisites & Lab Context

| Component | Expected State | Verification |
| :--- | :--- | :--- |
| **Postfix (M11)** | Listening on port `587` (`submission`) with `STARTTLS` + Dovecot SASL | `ss -tlpn \| grep :587` |
| **Dovecot (M12)** | Listening on port `993` (`imaps`) with LDAP auth for `boaz` and `budi` | `sudo doveadm auth test boaz 'PASS'` |
| **DNS Resolution** | `int-mail.nusantara.id` resolves to this host's IP on `vmbr3=INT` | `dig +short int-mail.nusantara.id` |
| **TLS Certificate** | `/etc/ssl/mail/mail.pem` (contains cert + key, or paired with key) | `openssl x509 -in /etc/ssl/mail/mail.pem -noout -subject` |

---

## C. Core Concepts & Protocol Fundamentals

### Progressive Mental Model: Webmail as a Stateless Protocol Translator
1. **Level 1 (Browser $\neq$ Mail Protocol):** Web browsers only speak HTTP/HTTPS—they cannot open raw IMAPS (993) or SMTP Submission (587) sockets. Roundcube is a **PHP-based IMAP/SMTP client** that translates browser clicks into IMAP commands and SMTP submissions on the server side.
2. **Level 2 (No Email Storage in SQL):** Roundcube does **not** store email bodies in MariaDB or SQLite. Emails remain in `/var/mail/vhosts/nusantara.id/<user>/Maildir` managed by Dovecot. The SQL database stores only **application metadata** (sessions, user preferences, identities, contacts, and optional header cache).
3. **Level 3 (Process Isolation):** Nginx terminates TLS (`mail.pem`), serves static JS/CSS assets directly, and forwards `.php` requests over a FastCGI UNIX socket (`/run/php/php8.2-fpm.sock`) to PHP-FPM worker processes running as `www-data`.

### 1. Engineering Trade-Off: Roundcube Database Backend (MariaDB vs. SQLite3)
| Database Backend | Debian 12 Package | Best For | Trade-offs |
| :--- | :--- | :--- | :--- |
| **SQLite3** | `roundcube-sqlite3` | Single-server labs, zero daemon overhead | File-level write locking (`SQLITE_BUSY` under concurrent logins); single-host only; no network replication |
| **MariaDB / MySQL** (**Chosen**) | `roundcube-mysql` + `mariadb-server` | Production, concurrent users, row-level InnoDB locking, hot backups (`mysqldump`) | Extra daemon (`mariadb.service`) and DB user/grant management (automated by Debian `dbconfig-common`) |

### 2. Engineering Trade-Off: Nginx + PHP-FPM vs. Apache2 + `mod_php`
- **Nginx + PHP-FPM (`php8.2-fpm`) — Chosen:** Event-driven Nginx handles thousands of idle keepalive TLS connections with minimal RAM, while PHP-FPM isolates PHP execution in a dedicated worker pool (`www-data`) over `/run/php/php8.2-fpm.sock`. Gives explicit control over FastCGI parameters and dotfile/config blocking.
- **Apache2 + `mod_php`:** Embeds the PHP interpreter into every Apache worker process, increasing per-connection memory footprint even when serving static CSS/PNG files.

---

## D. Architecture & Data Flow

```mermaid
flowchart LR
    Browser["Browser (HTTPS :443)"] -->|"TLS (mail.pem)"| Nginx["Nginx Reverse Proxy / Static"]
    Nginx -->|"FastCGI (/run/php/php8.2-fpm.sock)"| PHPFPM["PHP-FPM 8.2 (Roundcube)"]
    PHPFPM -->|"SQL (Sessions, Contacts, Prefs)"| DB["MariaDB / SQLite3"]
    PHPFPM -->|"IMAPS :993 (Read/List Mail)"| Dovecot["Dovecot (M12)"]
    PHPFPM -->|"SMTP :587 STARTTLS (Send Mail)"| Postfix["Postfix MSA (M11)"]
```

---

## E. Dependencies & Package Inventory

| Package (Debian 12) | Purpose | Key Paths |
| :--- | :--- | :--- |
| `nginx` | HTTP/HTTPS web server and FastCGI proxy | `/etc/nginx/sites-available/`, `/usr/sbin/nginx` |
| `php-fpm` (`php8.2-fpm`) | FastCGI Process Manager executing Roundcube PHP | `/run/php/php8.2-fpm.sock`, `/etc/php/8.2/fpm/` |
| `roundcube` + `roundcube-core` | Roundcube 1.6 webmail application | `/usr/share/roundcube/`, `/etc/roundcube/config.inc.php` |
| `roundcube-mysql` + `mariadb-server` *(or `roundcube-sqlite3`)* | Database driver and backend for Roundcube metadata | `/etc/roundcube/debian-db.php` |
| `php-ldap`, `php-intl`, `php-mbstring`, `php-xml` | Required PHP extensions (pulled in by `roundcube-core`) | `/etc/php/8.2/mods-available/` |

---

## F. Filesystem Layout & Permissions

| Path | Owner : Group | Mode | Purpose |
| :--- | :--- | :--- | :--- |
| `/usr/share/roundcube/` | `root:root` | `0755` | Roundcube application root (`index.php`, `skins/`, `plugins/`) |
| `/etc/roundcube/config.inc.php` | `root:www-data` | `0640` | Main Roundcube config (contains `des_key`; must be readable by `www-data`, not world!) |
| `/etc/roundcube/debian-db.php` | `root:www-data` | `0640` | Auto-generated DB connection DSN (`dbconfig-common`) |
| `/var/lib/roundcube/temp/` | `www-data:www-data` | `0750` | Temporary attachment uploads |
| `/var/log/roundcube/` | `www-data:adm` | `0750` | Roundcube `errors.log`, `imap.log`, `smtp.log` |
| `/etc/nginx/sites-available/roundcube.conf` | `root:root` | `0644` | Nginx virtual host for `int-mail.nusantara.id` |
| `/run/php/php8.2-fpm.sock` | `www-data:www-data` | `0660` | FastCGI socket between Nginx and PHP-FPM |

---

## G. Command Anatomy

Primary commands for validating Nginx and PHP-FPM are analyzed below using the **10-part Command Pedagogy (A–J)**.

### Command 1: `nginx -t` — Validate Nginx Configuration Syntax & TLS Paths

#### A. Problem & Motivation
Reloading Nginx with a missing semicolon `;`, unclosed `{`, or unreadable `ssl_certificate` path can leave a running web server in a broken or un-reloadable state. `nginx -t` dry-runs the entire configuration tree and verifies file readability before touching the live master/worker processes.

#### B. Command Identity
- **Binary:** `/usr/sbin/nginx` (package `nginx`)
- **Role:** Nginx HTTP/HTTPS daemon binary invoked in configuration-test mode.

#### C. Syntax Grammar
```text
nginx [-t | -T] [-c <config-file>]
```

#### D. Token-by-Token Explanation
```bash
sudo nginx -t
```
| Token | Role | Mechanism / Meaning |
| :--- | :--- | :--- |
| `sudo` | Privilege Wrapper | Required because `nginx -t` reads `/etc/ssl/mail/mail.pem` (`0640 root:ssl-cert`) and tests opening the PID file. |
| `nginx` | Binary | Invokes `/usr/sbin/nginx`. |
| `-t` | Test Flag | Parses `/etc/nginx/nginx.conf` and all `include`d files (`sites-enabled/*`), checks syntax and SSL cert/key readability, then exits without binding ports. |

#### E. Engineering Decision Analysis
- **Why `nginx -t && sudo systemctl reload nginx`?** Chaining with `&&` guarantees `systemctl reload` is never executed if `nginx -t` returns non-zero.
- **`-t` vs. `-T`:** `-t` prints only pass/fail; `-T` dumps the entire merged configuration across all `include` files—invaluable when debugging conflicting `server_name` blocks.

#### F. I/O Semantics
- **stdin:** Not read.
- **stdout / stderr:** Nginx writes diagnostic lines (`nginx: the configuration file /etc/nginx/nginx.conf syntax is ok`, `nginx: configuration file /etc/nginx/nginx.conf test is successful`) to **`stderr`**.
- **Exit Codes:** `0` = syntax and TLS files valid; `1` = syntax error, missing include, or unreadable cert/key.

#### G. Reproducible Execution & Observation
```bash
sudo nginx -t
```
Expected output:
```text
nginx: the configuration file /etc/nginx/nginx.conf syntax is ok
nginx: configuration file /etc/nginx/nginx.conf test is successful
```

#### H. Variations & Counterexamples
- **Dump Full Effective Config:** `sudo nginx -T | grep -A 5 server_name`.
- **Counterexample (Enabling site via `ln -s` without removing `default`):** If `/etc/nginx/sites-enabled/default` remains, `nginx -t` may pass, but requests without matching `Host` or IP-only requests hit the default site instead of Roundcube.

#### I. Verification & Troubleshooting
- If `nginx -t` reports `emerg` `unknown directive` or `unexpected "}"`, check the exact file and line number printed in `stderr` for a missing `;` on the preceding line.

#### J. Discovery & Transfer
- `man 8 nginx`, `nginx -h`.

---

### Command 2: `php -m` (and `php-fpm8.2 -t`) — Verify PHP Modules & FPM Pool Config

#### A. Problem & Motivation
Roundcube 1.6 silently fails or throws `500 Internal Server Error` (`Call to undefined function mb_internal_encoding()`) if required PHP extensions (`pdo_mysql`, `mbstring`, `intl`, `xml`, `openssl`) are missing, or if PHP-FPM's pool config has syntax errors.

#### B. Command Identity
- **Binaries:** `/usr/bin/php` (CLI, package `php8.2-cli`) and `/usr/sbin/php-fpm8.2` (FPM daemon, package `php8.2-fpm`).
- **Role:** Runtime module inspector (`php -m`) and FPM pool syntax validator (`php-fpm8.2 -t`).

#### C. Syntax Grammar
```text
php -m
php-fpm8.2 -t
```

#### D. Token-by-Token Explanation
```bash
php -m | grep -E 'pdo|mbstring|intl|xml|openssl'
```
| Token | Role | Mechanism / Meaning |
| :--- | :--- | :--- |
| `php` | Binary | Invokes PHP 8.2 CLI interpreter. |
| `-m` | Modules Flag | Prints all compiled-in and dynamically loaded `.so` extensions (`[PHP Modules]` and `[Zend Modules]`). |
| `\| grep -E '...'` | Pipeline Filter | Filters output using Extended Regular Expressions for Roundcube's mandatory extensions. |

#### E. Engineering Decision Analysis
- **CLI (`php -m`) vs. FPM (`php-fpm8.2`):** On Debian 12, extensions enabled via `phpenmod` are symlinked into both `/etc/php/8.2/cli/conf.d/` and `/etc/php/8.2/fpm/conf.d/`, so `php -m` is a fast sanity check. However, if someone edited `fpm/php.ini` specifically, verify FPM pool health with `sudo php-fpm8.2 -t`.

#### F. I/O Semantics
- **stdin:** Not read.
- **stdout:** List of active module names (one per line).
- **stderr:** Prints warnings if a `.ini` file references a missing `.so` extension.
- **Exit Codes:** `0` = success (or `grep` matched at least one module); `1` = `grep` found no matches or `php-fpm8.2 -t` failed.

#### G. Reproducible Execution & Observation
```bash
php -m | grep -E 'pdo|mbstring|intl|xml|openssl'
sudo php-fpm8.2 -t
```
Expected: `intl`, `mbstring`, `openssl`, `PDO`, `pdo_mysql`, `xml` appear, and `php-fpm8.2 -t` prints `test is successful`.

#### H. Variations & Counterexamples
- **Check PHP syntax of `config.inc.php` directly:** `sudo php -l /etc/roundcube/config.inc.php` catches missing `;` or unclosed quotes before a browser ever hits Nginx!
- **Supporting CLI Tools:** `sudo ln -s /etc/nginx/sites-available/roundcube.conf /etc/nginx/sites-enabled/roundcube.conf` (enables vhost cleanly) and `curl -Ik https://int-mail.nusantara.id/` (verifies HTTP `301` redirect and HTTPS `200` headers).

#### I. Verification & Troubleshooting
- If `pdo_mysql` is missing, install `php-mysql` (`roundcube-mysql` pulls it in) and restart `php8.2-fpm`.

#### J. Discovery & Transfer
- `man 1 php`, `man 8 php-fpm8.2`.

---

## H. Configuration Anatomy

This milestone combines two distinct configuration languages: **PHP** (`/etc/roundcube/config.inc.php`) and **Nginx** (`/etc/nginx/sites-available/roundcube.conf`).

### 1. Character-Level Grammar

#### A. Roundcube `/etc/roundcube/config.inc.php` (PHP Array Syntax)
| Character / Token | Syntax Role | Behavior & Common Pitfalls |
| :--- | :--- | :--- |
| `<?php` | PHP Open Tag | Mandatory first line; without it, PHP outputs the file as raw text (exposing `des_key`!). |
| `$config['key']` | Associative Array Key | `$` denotes a PHP variable; `['key']` indexes the global `$config` array. |
| `=` | Assignment | Assigns scalar, array, or boolean to `$config['key']`. |
| `;` | Statement Terminator | **Mandatory** at the end of every PHP statement. Missing `;` causes `500 Internal Server Error` (`ParseError`). |
| `'...'` vs. `"..."` | String Quotes | Single quotes `'...'` are **literal** (best for `des_key` and `'%u'`/`'%p'` so `$` is never interpolated). Double quotes `"..."` interpolate `$variables` and `\n`. |
| `[...]` | Array Literal | Used for `$config['plugins'] = ['archive', 'zipdownload'];` (PHP 5.4+ short array syntax). |
| `//` or `/* */` | Comments | Single-line (`//`) or block (`/* ... */`) comments. |
| `%u`, `%p` | Roundcube Placeholders | Expanded at runtime inside `smtp_user`/`smtp_pass` to the logged-in user's username and password. |

#### B. Nginx `/etc/nginx/sites-available/roundcube.conf`
| Character / Token | Syntax Role | Behavior & Common Pitfalls |
| :--- | :--- | :--- |
| `{` and `}` | Context Blocks | Group directives (`server { ... }`, `location / { ... }`). |
| `;` | Directive Terminator | **Every** simple directive (`listen 80;`, `root /usr/share/roundcube;`) must end with `;`. |
| `~` | Regex Location Modifier | `location ~ \.php$` performs a case-sensitive PCRE regex match (`\` escapes `.`, `$` anchors end-of-URI). |
| `$` | Nginx Runtime Variable | `$host`, `$request_uri`, `$document_root`, `$fastcgi_script_name`. |
| `#` | Comment | Ignores rest of line. |

### 2. Semantic Level: Roundcube 1.6 Changes, Precedence & Reload
> [!IMPORTANT]
> Debian 12 Bookworm ships **Roundcube 1.6.x**. In Roundcube 1.6, legacy directives were renamed:
> - `$config['default_host']` $\rightarrow$ **`$config['imap_host']`**
> - `$config['smtp_server']` $\rightarrow$ **`$config['smtp_host']`**
> Using the old 1.4 names triggers deprecation warnings or connection failures!

- **Nginx `location` Precedence:** Exact (`=`) > Longest prefix with `^~` > First matching regex (`~` / `~*` in file order) > Longest standard prefix (`location /`). That is why `location ~ \.php$` is evaluated before `location /`.
- **Reload Behavior:**
  - `sudo nginx -t && sudo systemctl reload nginx` reloads virtual hosts gracefully without dropping active TLS sessions.
  - Changes to `/etc/roundcube/config.inc.php` take effect **immediately** on the next HTTP request (run `sudo php -l /etc/roundcube/config.inc.php` to verify syntax; `systemctl reload php8.2-fpm` clears OPcache if enabled).
- **Security:** `/etc/roundcube/config.inc.php` and `/etc/roundcube/debian-db.php` must be `0640 root:www-data` (readable by `php8.2-fpm`, hidden from unprivileged local users), and Nginx `location ~ ^/(config|temp|logs)/ { deny all; }` prevents web download.

### 3. Core Directives
| Directive | Type | Lab Value | Purpose |
| :--- | :--- | :--- | :--- |
| `$config['imap_host']` | String/Array | `'ssl://int-mail.nusantara.id:993'` | Connects to Dovecot IMAPS on port 993 |
| `$config['smtp_host']` | String | `'tls://int-mail.nusantara.id:587'` | Connects to Postfix Submission on port 587 with STARTTLS |
| `$config['smtp_user']` | String | `'%u'` | Reuses logged-in username for SMTP AUTH |
| `$config['smtp_pass']` | String | `'%p'` | Reuses logged-in password for SMTP AUTH |
| `$config['mail_domain']` | String | `'nusantara.id'` | Appended when user logs in as `boaz` without `@nusantara.id` |
| `$config['des_key']` | String (24 bytes) | Random 24-char secret | Encrypts IMAP password inside the user session |
| `$config['username_domain']` | String | `'nusantara.id'` | Normalizes `boaz` $\rightarrow$ `boaz@nusantara.id` if needed |

##### Directive-by-Directive Engineering Breakdown (`config.inc.php` & `roundcube.conf`)

1. **`$config['imap_host'] = 'ssl://int-mail.nusantara.id:993';`**
   - **What it controls:** Sets the upstream Dovecot IMAP storage endpoint.
   - **Protocol mechanics:** The `ssl://` prefix instructs PHP stream wrappers to initiate an immediate TLS handshake upon TCP socket connection to port 993 (IMAPS).
   - **Host Validation Rule:** Using the hostname `int-mail.nusantara.id` (instead of `localhost` or `127.0.0.1`) ensures that PHP's OpenSSL SNI and certificate verification matches the Subject Alternative Name (SAN) inside `/etc/ssl/mail/mail.pem`.
   - **Roundcube 1.6 Change:** Renamed from legacy `$config['default_host']`.

2. **`$config['smtp_host'] = 'tls://int-mail.nusantara.id:587';`**
   - **What it controls:** Specifies the outgoing mail submission gateway.
   - **Protocol mechanics:** The `tls://` prefix instructs Roundcube to connect on port 587, issue the `EHLO` banner, and send the `STARTTLS` command to upgrade the cleartext connection to TLS before transmitting credentials.
   - **Roundcube 1.6 Change:** Renamed from legacy `$config['smtp_server']`.

3. **`$config['smtp_user'] = '%u';` & `$config['smtp_pass'] = '%p';`**
   - **What it controls:** Automated credential pass-through for outgoing SMTP authentication.
   - **Operational meaning:** Roundcube substitutes `%u` with the authenticated IMAP username and `%p` with the session's decrypted password, ensuring that all outgoing emails are submitted under the user's authentic SASL identity.

4. **`$config['des_key'] = 'rcmail-Lks2026!SecretKey';`**
   - **What it controls:** Symmetric encryption key (must be exactly 24 bytes).
   - **Cryptographic role:** Webmail clients must retain the user's IMAP password across HTTP page loads to perform folder polling and message fetches. Roundcube encrypts the password with 3DES/AES using `des_key` before persisting it in `$_SESSION`.
   - **Security requirement:** Must be a cryptographically random secret string. Exposing this key allows an attacker with session database access to decrypt all stored user passwords!

5. **Nginx FastCGI Integration: `fastcgi_pass unix:/run/php/php8.2-fpm.sock;`**
   - **What it controls:** Passes incoming HTTP requests for `.php` scripts to the PHP-FPM UNIX domain socket.
   - **Privilege model:** The socket is owned by `www-data:www-data`, matching the unprivileged worker process identity of Nginx.

6. **Nginx Directory Protection: `location ~ ^/(config|temp|logs)/ { deny all; }`**
   - **What it controls:** Restricts direct web browser access to sensitive application directories.
   - **Defense mechanism:** Prevents malicious visitors from downloading configuration backups or reading application log traces via direct HTTP `GET /config/config.inc.php` requests.

---

#### Meaningful Variations & Troubleshooting

- **Enabling Core Plugins:** To enable attachment zip downloads and folder archiving, add `$config['plugins'] = ['archive', 'zipdownload'];` in `config.inc.php`.
- **Pre-flight PHP Syntax Check:** Always check configuration syntax before restarting daemons:
  `sudo php -l /etc/roundcube/config.inc.php`

| Misconfiguration Pattern | Failure Type | Observable Error / Diagnostic Symptom | Root Cause & Exact Fix |
| :--- | :--- | :--- | :--- |
| Using deprecated `default_host` | Connection Failure | Roundcube login page displays empty server input; logs report IMAP connect error. | Roundcube 1.6 ignores legacy 1.4 config parameters. Fix: Use `$config['imap_host']`. |
| Hostname mismatch in `imap_host` | TLS Validation Failure | Webmail error: `Connection to storage server failed`; PHP log: `peer certificate CN does not match`. | Connected via `localhost` instead of FQDN. Fix: Set `$config['imap_host'] = 'ssl://int-mail.nusantara.id:993'`. |
| PHP-FPM socket path incorrect | 502 Bad Gateway | Browser returns `502 Bad Gateway`; Nginx error log: `connect() to unix:/... failed (2: No such file or directory)`. | Mismatched PHP version in `fastcgi_pass`. Fix: Verify exact socket path: `ls -la /run/php/php*-fpm.sock`. |
| Syntax error (missing `;`) in `config.inc.php` | 500 Internal Server Error | Blank page or HTTP 500; PHP error log: `Parse error: syntax error, unexpected ...`. | PHP parser syntax violation. Fix: Run `php -l /etc/roundcube/config.inc.php` and add missing semicolon. |

---

## I. Guided Implementation

### Lesson 1: Install MariaDB, Nginx, PHP-FPM, and Roundcube
```bash
sudo apt-get update
sudo apt-get install -y mariadb-server nginx php-fpm roundcube roundcube-mysql
```
During `dbconfig-common` prompts (or if run non-interactively, configure afterwards with `dpkg-reconfigure roundcube-core`):
- Configure database for `roundcube` with `dbconfig-common`: **Yes**
- Database type: **mysql** (MariaDB)
- Let `dbconfig-common` generate `/etc/roundcube/debian-db.php` and initialize the `roundcube` schema automatically.

Verify the `roundcube` database tables exist:
```bash
sudo mariadb -e "SHOW TABLES FROM roundcube;"
```
*(You should see `users`, `session`, `contacts`, `identities`, `cache`, etc.)*

### Lesson 2: Configure Roundcube (`/etc/roundcube/config.inc.php`)
Edit `/etc/roundcube/config.inc.php` (preserving the `include_once("/etc/roundcube/debian-db.php");` line at the top):
```php
<?php
$config = [];
include_once("/etc/roundcube/debian-db.php");

$config['imap_host'] = 'ssl://int-mail.nusantara.id:993';
$config['smtp_host'] = 'tls://int-mail.nusantara.id:587';
$config['smtp_user'] = '%u';
$config['smtp_pass'] = '%p';

$config['mail_domain'] = 'nusantara.id';
$config['username_domain'] = 'nusantara.id';
$config['support_url'] = '';
$config['product_name'] = 'Nusantara Webmail';

// Generate a 24-character key with: openssl rand -base64 18
$config['des_key'] = 'REPLACE_WITH_24_CHAR_KEY';

$config['plugins'] = ['archive', 'zipdownload'];
$config['language'] = 'en_US';
```
Validate PHP syntax immediately:
```bash
sudo php -l /etc/roundcube/config.inc.php
```
*(If `mail.pem` uses an internal lab CA that PHP does not yet trust system-wide, install your lab CA into `/usr/local/share/ca-certificates/nusantara-ca.crt` and run `sudo update-ca-certificates` — **best practice!**)*

### Lesson 3: Configure Nginx Virtual Host (`/etc/nginx/sites-available/roundcube.conf`)
Create `/etc/nginx/sites-available/roundcube.conf`:
```nginx
server {
    listen 80;
    server_name int-mail.nusantara.id;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl http2;
    server_name int-mail.nusantara.id;

    root /usr/share/roundcube;
    index index.php;

    ssl_certificate     /etc/ssl/mail/mail.pem;
    ssl_certificate_key /etc/ssl/mail/mail.pem;
    ssl_protocols       TLSv1.2 TLSv1.3;

    access_log /var/log/nginx/roundcube_access.log;
    error_log  /var/log/nginx/roundcube_error.log;

    location / {
        try_files $uri $uri/ /index.php?$args;
    }

    location ~ \.php$ {
        include snippets/fastcgi-php.conf;
        fastcgi_pass unix:/run/php/php8.2-fpm.sock;
        fastcgi_param SCRIPT_FILENAME $document_root$fastcgi_script_name;
    }

    location ~ ^/(config|temp|logs)/ {
        deny all;
    }

    location ~ /\. {
        deny all;
    }
}
```
Enable the site and disable the default Nginx site if it conflicts:
```bash
sudo rm -f /etc/nginx/sites-enabled/default
sudo ln -s /etc/nginx/sites-available/roundcube.conf /etc/nginx/sites-enabled/roundcube.conf
sudo nginx -t
sudo systemctl enable --now php8.2-fpm nginx
sudo systemctl reload nginx
```

---

## J. Verification & Validation

1. **Listening Ports & FPM Socket:**
   ```bash
   ss -tlpn | grep -E ':80|:443'
   ls -l /run/php/php8.2-fpm.sock
   ```
2. **HTTP $\rightarrow$ HTTPS Redirect & TLS Check:**
   ```bash
   curl -I http://int-mail.nusantara.id/
   # Expect: HTTP/1.1 301 Moved Permanently -> Location: https://int-mail.nusantara.id/
   curl -Ik https://int-mail.nusantara.id/
   # Expect: HTTP/2 200 and Roundcube HTML login page
   ```
3. **Database Connectivity Check:**
   ```bash
   sudo mariadb -e "SELECT user_id, username, mail_host FROM roundcube.users;"
   ```
4. **Browser Login & Inbox Verification (`boaz`):**
   - Open `https://int-mail.nusantara.id` in a browser (or via `curl`/headless check).
   - Log in with Username: `boaz` and `boaz`'s LDAP password.
   - Verify the **INBOX** loads and displays any test messages previously sent to `boaz@nusantara.id`.
   - Compose and send a new email from `boaz@nusantara.id` to `budi@nusantara.id`.
   - Verify delivery in `budi`'s mailbox via `sudo doveadm mailbox list -u budi@nusantara.id` and `sudo ls -la /var/mail/vhosts/nusantara.id/budi/Maildir/new/`, or log in to Roundcube as `budi` to confirm receipt.

---

## K. Failure Injection

1. **Fault 1 — Stopped PHP-FPM Service:**
   Run `sudo systemctl stop php8.2-fpm` and request `https://int-mail.nusantara.id/`. Observe Nginx returning **502 Bad Gateway** and `/var/log/nginx/roundcube_error.log` reporting `connect() to unix:/run/php/php8.2-fpm.sock failed (111: Connection refused)`. Start `php8.2-fpm` again.
2. **Fault 2 — Untrusted / Mismatched `imap_host`:**
   Change `$config['imap_host']` to `'ssl://127.0.0.1:993'` (when `mail.pem` SAN only lists `int-mail.nusantara.id`). Attempt login as `boaz`. Observe `Login failed` and `/var/log/roundcube/errors.log` showing `Peer certificate CN='int-mail.nusantara.id' did not match expected CN='127.0.0.1'`. Restore `'ssl://int-mail.nusantara.id:993'`.
3. **Fault 3 — Database Service Down:**
   Stop `mariadb` (`sudo systemctl stop mariadb`) and reload Roundcube. Observe `DATABASE ERROR: CONNECTION FAILED!`. Start `mariadb`.

---

## L. Troubleshooting

### Structured 10-Step Engineering Diagnostic Method
1. **Define Symptom:** `502 Bad Gateway`, `500 Internal Server Error`, `Login failed`, or `SMTP Error (-1)`.
2. **Check Web & FPM Services:** `systemctl status nginx php8.2-fpm mariadb`.
3. **Check Listening Ports:** `ss -tlpn | grep -E ':80|:443|:993|:587'`.
4. **Check Nginx Logs:** `/var/log/nginx/roundcube_error.log`.
5. **Check PHP-FPM Logs:** `/var/log/php8.2-fpm.log`.
6. **Check Roundcube Logs:** `/var/log/roundcube/errors.log`.
7. **Check Mail Logs (Dovecot/Postfix):** `journalctl -u dovecot -u postfix -n 40`.
8. **Verify TLS Trust:** Confirm PHP/OpenSSL trusts the CA that signed `mail.pem` (`/etc/ssl/certs/`).
9. **Verify File Permissions:** `/etc/roundcube/config.inc.php` readable by `www-data`.
10. **Verify DNS inside Host:** `getent hosts int-mail.nusantara.id`.

### Common Failure Modes
| Symptom | Root Cause | Resolution |
| :--- | :--- | :--- |
| `502 Bad Gateway` | `php8.2-fpm` stopped or wrong socket path in Nginx | `systemctl start php8.2-fpm`; match `fastcgi_pass` to `/run/php/php8.2-fpm.sock` |
| `Connection to storage server failed` | Dovecot IMAPS down, or PHP OpenSSL rejects `mail.pem` CA | Trust lab CA via `update-ca-certificates` and test `openssl s_client` |
| `SMTP Error (-1): Connection to server failed` | Postfix port 587 down or `smtp_host` wrong | Verify `ss -tlpn \| grep 587` and `$config['smtp_host']` |
| `403 Forbidden` on `/` | Nginx `index index.php;` missing or `root` wrong | Set `root /usr/share/roundcube; index index.php;` |

---

## M. Knowledge Check

1. *(Level 1 — Recall)* Does Roundcube store user emails in MariaDB/SQLite? If not, what data *does* Roundcube store in its database?
2. *(Level 2 — Comprehension)* Why did Roundcube 1.6 on Debian 12 replace `$config['default_host']` and `$config['smtp_server']` with `$config['imap_host']` and `$config['smtp_host']`?
3. *(Level 3 — Application)* Write the Nginx `location ~ \.php$` block required to pass PHP requests to PHP-FPM 8.2 on Debian 12.
4. *(Level 4 — Analysis)* Roundcube renders the login page over HTTPS, but submitting `boaz`'s credentials returns `Connection to storage server failed` while `doveadm auth test boaz` succeeds. List two likely causes between PHP-FPM and Dovecot IMAPS.
5. *(Level 5 — Synthesis)* Trace the full request lifecycle when `boaz` clicks **Send** in Roundcube to email `budi@nusantara.id`, naming every component (Browser, Nginx, PHP-FPM, MariaDB, Postfix `smtpd`, Dovecot `auth`, Postfix `qmgr`, Dovecot `lmtp`, Maildir).

---

## N. Practical Challenge

1. Log in to `https://int-mail.nusantara.id` as `boaz`.
2. In **Settings $\rightarrow$ Identities**, verify `boaz@nusantara.id` is configured and add a display name `Boaz Nusantara`.
3. Send an email to `budi@nusantara.id` with subject `Roundcube Webmail Verified`.
4. Verify in `roundcube.users` (MariaDB) that `boaz`'s user row was created, and verify in `budi`'s Maildir (`doveadm fetch`) that the message arrived with `From: Boaz Nusantara <boaz@nusantara.id>`.

---

## O. Acceptance Criteria

- [ ] `http://int-mail.nusantara.id` redirects (`301`) to `https://int-mail.nusantara.id`.
- [ ] `https://int-mail.nusantara.id` serves Roundcube over TLSv1.2+ using `mail.pem`.
- [ ] `nginx -t` exits with status `0` and `php8.2-fpm` is active.
- [ ] `/etc/roundcube/config.inc.php` uses `imap_host = 'ssl://int-mail.nusantara.id:993'` and `smtp_host = 'tls://int-mail.nusantara.id:587'`.
- [ ] `boaz` can log in via Roundcube, view his `INBOX`, and send an email to `budi@nusantara.id` successfully.

---

## P. Further Reading

- **Roundcube Official Documentation:** *Configuration & Installation* — [https://github.com/roundcube/roundcubemail/wiki](https://github.com/roundcube/roundcubemail/wiki)
- **Nginx Documentation:** *ngx_http_fastcgi_module & SSL Termination* — [https://nginx.org/en/docs/http/ngx_http_fastcgi_module.html](https://nginx.org/en/docs/http/ngx_http_fastcgi_module.html)
- **PHP Documentation:** *FastCGI Process Manager (FPM)* — [https://www.php.net/manual/en/install.fpm.php](https://www.php.net/manual/en/install.fpm.php)
- **Debian 12 Man Pages:** `man 8 nginx`, `man 8 php-fpm8.2`, `man 1 mariadb`
