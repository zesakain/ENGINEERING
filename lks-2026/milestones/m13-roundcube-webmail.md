# Milestone 13: Roundcube Webmail with Nginx, PHP-FPM & TLS

- **Target Host:** `int-mail.nusantara.id`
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
| **DNS Resolution** | `int-mail.nusantara.id` resolves to this host's IP | `dig +short int-mail.nusantara.id` |
| **TLS Certificate** | `/etc/ssl/mail/mail.pem` (contains cert + key, or paired with key) | `openssl x509 -in /etc/ssl/mail/mail.pem -noout -subject` |

---

## C. Core Concepts & Protocol Fundamentals

### 1. What Roundcube Actually Is (and Is Not)
Roundcube is a **stateless-mail IMAP/SMTP web client** written in PHP—it is **not** a mail server and does **not** store email bodies on disk or in SQL.
- **Reading Mail:** Roundcube opens an IMAP(S) connection to Dovecot (port 993) on behalf of the logged-in browser user.
- **Sending Mail:** Roundcube opens an SMTP Submission connection to Postfix (port 587) using the user's session credentials (`%u` / `%p`).

### 2. The Role of Roundcube's Database (SQLite vs. MariaDB)
Because Roundcube does not store emails, its database is strictly for **application metadata**:
- **User profiles & preferences** (timezone, skin, signature, identities like `boaz@nusantara.id`)
- **Web sessions** (PHP/Roundcube session tokens and encrypted IMAP password in session)
- **Personal address book / contacts**
- **Optional IMAP header cache** (speeds up folder listing)

| Database Backend | Debian 12 Package | Best For | Trade-offs |
| :--- | :--- | :--- | :--- |
| **SQLite3** | `roundcube-sqlite3` | Single-server labs, zero daemon overhead | File-level locking; single-host only |
| **MariaDB / MySQL** | `roundcube-mysql` + `mariadb-server` | Production, concurrent users, easy backups (`mysqldump`) | Extra daemon (`mariadb.service`) and DB user management |

### 3. Nginx + PHP-FPM vs. Apache2 + `mod_php`
On Debian 12, **Nginx + PHP-FPM (`php8.2-fpm`)** is preferred for memory efficiency and process isolation:
- **Nginx** handles TLS termination (`mail.pem`), static assets (CSS/JS/images), and proxies `.php` requests over a FastCGI UNIX socket (`/run/php/php8.2-fpm.sock`) to PHP-FPM.
- *(Alternative)* **Apache2** (`apache2` + `libapache2-mod-php8.2` or `php8.2-fpm`) works via Debian's `/etc/roundcube/apache.conf`, but Nginx gives explicit control over FastCGI parameters and TLS headers.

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

## G. Command Anatomy (Token-by-Token)

### 1. `nginx -t` — Validate Nginx Configuration Syntax
```bash
sudo nginx -t
```
| Token | Role | Explanation |
| :--- | :--- | :--- |
| `nginx` | Binary | `/usr/sbin/nginx` |
| `-t` | Test Flag | Parses `/etc/nginx/nginx.conf` and all included `sites-enabled/*`, checks certificate paths and syntax without reloading |

### 2. `ln -s` — Enable Nginx Virtual Host
```bash
sudo ln -s /etc/nginx/sites-available/roundcube.conf /etc/nginx/sites-enabled/roundcube.conf
```
| Token | Role | Explanation |
| :--- | :--- | :--- |
| `ln -s` | Symlink | Creates a symbolic link so Nginx loads the site from `sites-enabled/` |
| Target / Link | Paths | Keeping the master file in `sites-available/` allows disabling the site by removing only the symlink |

### 3. `curl -I` — Verify HTTPS Redirect and Response Headers
```bash
curl -Ik https://int-mail.nusantara.id/
```
| Token | Role | Explanation |
| :--- | :--- | :--- |
| `curl` | Binary | HTTP/HTTPS CLI client |
| `-I` | HEAD Request | Fetches HTTP status line and response headers only |
| `-k` | Insecure (lab) | Allows testing self-signed/internal CA certs before trusting CA locally (or pass `--cacert /path/to/ca.crt` for strict verification) |

### 4. `php -m` — Verify Loaded PHP Modules
```bash
php -m | grep -E 'pdo|mbstring|intl|xml|openssl'
```
Confirms required PHP extensions are enabled in CLI/FPM.

---

## H. Configuration Anatomy

### 1. Roundcube 1.6 (`config.inc.php`) Grammar & Debian 12 Changes
`/etc/roundcube/config.inc.php` is a PHP array (`$config[...] = ...;`).

> [!IMPORTANT]
> Debian 12 Bookworm ships **Roundcube 1.6.x**. In Roundcube 1.6, legacy directives were renamed:
> - `$config['default_host']` $\rightarrow$ **`$config['imap_host']`**
> - `$config['smtp_server']` $\rightarrow$ **`$config['smtp_host']`**
> Using the old 1.4 names triggers deprecation warnings or connection failures!

| Directive | Type | Lab Value | Purpose |
| :--- | :--- | :--- | :--- |
| `$config['imap_host']` | String/Array | `'ssl://int-mail.nusantara.id:993'` | Connects to Dovecot IMAPS on port 993 |
| `$config['smtp_host']` | String | `'tls://int-mail.nusantara.id:587'` | Connects to Postfix Submission on port 587 with STARTTLS |
| `$config['smtp_user']` | String | `'%u'` | Reuses logged-in username for SMTP AUTH |
| `$config['smtp_pass']` | String | `'%p'` | Reuses logged-in password for SMTP AUTH |
| `$config['mail_domain']` | String | `'nusantara.id'` | Appended when user logs in as `boaz` without `@nusantara.id` |
| `$config['des_key']` | String (24 bytes) | Random 24-char secret | Encrypts IMAP password inside the user session |
| `$config['username_domain']` | String | `'nusantara.id'` | Normalizes `boaz` $\rightarrow$ `boaz@nusantara.id` if needed |

### 2. Nginx FastCGI & TLS Directives
- `ssl_certificate /etc/ssl/mail/mail.pem;` & `ssl_certificate_key /etc/ssl/mail/mail.pem;`
- `fastcgi_pass unix:/run/php/php8.2-fpm.sock;` — forwards `.php` URIs to PHP-FPM.
- `location ~ ^/(README|INSTALL|LICENSE|CHANGELOG|UPGRADING)$ { deny all; }` and `location ~ /\.(?!well-known) { deny all; }` — blocks access to sensitive dotfiles and metadata.

### 3. Reload Behavior
- `nginx -t && systemctl reload nginx` reloads virtual hosts gracefully without dropping active TLS sessions.
- Changes to `/etc/roundcube/config.inc.php` take effect **immediately** on the next HTTP request (no service restart required, though `systemctl reload php8.2-fpm` clears OPcache if enabled).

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
*(If `mail.pem` uses an internal lab CA that PHP does not yet trust system-wide, either install your lab CA into `/usr/local/share/ca-certificates/nusantara-ca.crt` and run `sudo update-ca-certificates` — **best practice!** — or temporarily set `imap_conn_options` / `smtp_conn_options`.)*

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
