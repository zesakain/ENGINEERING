# B3: POSIX Permissions, Linux Capabilities, and Access Control Lists

**Domain:** B — Linux Fundamentals & Kernel Internals  
**Status:** Complete  
**Prerequisites:** File manipulation, user administration fundamentals, process lifecycle (`b1`, `b2`).

---

## 1. The Engineering Challenge: Enforcing Least Privilege Without Full Root Compromise

In a traditional Unix security model, privilege is binary: a process either executes with effective user ID `0` (`root`) having unrestricted control over the entire system, or it runs as an unprivileged user unable to perform even basic administrative actions. This all-or-nothing dichotomy represents a severe architectural vulnerability. If a daemon needs to bind to a privileged port below 1024 (e.g., port 80/443) or set the system clock via NTP, granting it `root` via SUID (`chmod u+s`) means any buffer overflow or remote code execution flaw hands an attacker complete, total control over the server.

Modern Linux resolves this through granular security layers:
1. **POSIX Discretionary Access Control (DAC):** Traditional `rwx` permissions and special bits (`setuid`, `setgid`, `sticky`).
2. **POSIX Access Control Lists (ACLs):** Multi-user and multi-group permissions overriding standard 3-tier masks.
3. **Linux Kernel Capabilities (`capabilities(7)`):** Dividing root's omnipotent privilege into 41 distinct, independent slices (e.g., `CAP_NET_BIND_SERVICE`, `CAP_SYS_TIME`, `CAP_NET_ADMIN`).

Our operational mission in this lesson:
- Harden file and directory access on Debian 12 server `10.0.1.10`.
- Eliminate dangerous `SUID` root binaries by assigning targeted Linux Capabilities (`setcap`).
- Configure complex collaborative permissions with POSIX ACLs (`setfacl`, `getfacl`).
- Secure shared directories with the Sticky bit (`+t`) and SGID inheritance (`g+s`).
- Break permissions, diagnose security violations with `strace` and audit logs, and restore least-privilege operations.

---

## 2. Step 1: Install Extended Attribute and Capability Diagnostic Tools

Log in to the server `10.0.1.10` and install the security administration suite:

```bash
sudo apt-get update && sudo apt-get install -y libcap2-bin acl attr
```

### Understand the packages installed

- `libcap2-bin`: Provides command-line utilities `setcap` (assigns capabilities to file executables), `getcap` (inspects capabilities stored in extended attributes), and `capsh` (capability shell wrapper for debugging process capabilities).
- `acl`: Provides `setfacl` and `getfacl` to administer POSIX extended access control lists.
- `attr`: Provides tools to view and modify user-defined extended filesystem attributes (`xattr`).

---

## 3. Step 2: Configure Fine-Grained POSIX Access Control Lists (setfacl)

Standard Unix permissions only permit one owner user, one owner group, and everyone else. When an engineering team needs multiple departments (e.g., developers and audit staff) to have distinct access rights without giving them administrative ownership, standard permissions break down.

Create a shared project workspace at `/srv/engineering`:

```bash
sudo mkdir -p /srv/engineering && sudo chown root:root /srv/engineering && sudo chmod 750 /srv/engineering
```

Apply default and explicit ACL rules:

```bash
sudo setfacl -m u:lux:rwx /srv/engineering
sudo setfacl -d -m u:lux:rwx /srv/engineering
sudo setfacl -m g:www-data:r-x /srv/engineering
sudo setfacl -d -m g:www-data:r-x /srv/engineering
```

### Understand what you just configured line by line

- `setfacl`: Utility used to set, modify, or remove Access Control Lists on files and directories.
- `-m`: Modify the active ACL without removing existing entries.
- `u:lux:rwx`: Grants user `lux` explicit read (`r`), write (`w`), and directory traverse/execute (`x`) permissions.
- `-d`: Sets **default** ACLs on the directory. Default ACLs do not alter permissions of the directory itself; instead, they are automatically inherited by any newly created file or subdirectory inside `/srv/engineering`.
- `g:www-data:r-x`: Grants the web server group `www-data` read and execute access so it can serve static content without write permission.

Inspect the applied ACL configuration:

```bash
getfacl /srv/engineering
```

Expected output:
```
# file: srv/engineering
# owner: root
# group: root
user::rwx
user:lux:rwx
group::r-x
group:www-data:r-x
mask::rwx
other::---
default:user::rwx
default:user:lux:rwx
default:group::r-x
default:group:www-data:r-x
default:mask::rwx
default:other::---
```

Notice the `mask::rwx`. In POSIX ACLs, the **mask** defines the maximum allowable permissions for all named users and groups. Even if `lux` has `rwx`, if the mask is reduced to `r--`, `lux`'s effective permission is reduced to read-only!

---

## 4. Step 3: Replace Vulnerable SUID Binaries with Linux Capabilities

Historically, network diagnostic tools like `ping` or custom web servers were marked with the SUID bit (`chmod 4755 /path/to/binary`). When an unprivileged user executes a SUID root binary, the process's Effective User ID (EUID) transitions to `0` (`root`), exposing the entire system to memory corruption exploits.

Linux Capabilities solve this by granting only the exact kernel subsystem permission required.

### The Capability Model Explained

| Capability | Linux Kernel Mechanism Granted | Safe Replacement For |
| :--- | :--- | :--- |
| `CAP_NET_BIND_SERVICE` | Bind a socket to privileged Internet ports (< 1024) | Running web servers (Nginx/Node.js) as root |
| `CAP_NET_RAW` | Open raw sockets (required for ICMP ping / packet capture) | `chmod +s /bin/ping` |
| `CAP_SYS_TIME` | Modify the system real-time clock and hardware RTC | Running NTP/Chrony daemons as full root |
| `CAP_DAC_OVERRIDE` | Bypass file read, write, and execute permission checks | Indiscriminate root file access |

### Practical Implementation: Granting Low-Port Binding Without Root

Create a simple custom Python web server `/usr/local/bin/dummy_web`:

```bash
sudo tee /usr/local/bin/dummy_web << 'EOF' > /dev/null
#!/usr/bin/env python3
import http.server, socketserver

PORT = 80
Handler = http.server.SimpleHTTPRequestHandler
with socketserver.TCPServer(("", PORT), Handler) as httpd:
    print(f"Serving HTTP on port {PORT} as unprivileged user...")
    httpd.serve_forever()
EOF
sudo chmod 755 /usr/local/bin/dummy_web
```

Test running this script as unprivileged user `lux`:

```bash
/usr/local/bin/dummy_web
```

It immediately fails with:
```
PermissionError: [Errno 13] Permission denied
```
Because binding to port 80 requires root privileges.

Now assign `CAP_NET_BIND_SERVICE` directly to the Python interpreter binary or create a specialized runner:

```bash
sudo cp /usr/bin/python3.11 /usr/local/bin/python-web
sudo setcap 'cap_net_bind_service=+ep' /usr/local/bin/python-web
```

### Understand the capability flags

- `cap_net_bind_service`: The specific capability granted.
- `+`: Adds the capability.
- `e` (Effective): The capability is active and enforced by the kernel immediately upon execution.
- `p` (Permitted): The process has permission to use this capability.

Verify the capability is stored in the filesystem extended attribute:

```bash
getcap /usr/local/bin/python-web
```

Output:
```
/usr/local/bin/python-web cap_net_bind_service=ep
```

Now run the web server using `/usr/local/bin/python-web` without `sudo`:

```bash
/usr/local/bin/python-web /usr/local/bin/dummy_web &
WEB_PID=$!
sleep 1
ss -lntp | grep ":80 "
kill $WEB_PID
```

The unprivileged user binds port 80 successfully without possessing root permissions to edit files, kill other processes, or alter firewall rules!

---

## 5. Step 4: Secure Shared Collaboration Directories (SGID and Sticky Bit)

When multiple team members share a directory (e.g., `/srv/shared`), two classic failures occur:
1. Files created by User A are owned by User A's primary group, preventing User B from modifying them.
2. User B can delete User A's files because standard directory write permission (`w`) allows deleting any file inside that directory regardless of who owns the file.

### Configure SGID and Sticky Bit:

```bash
sudo mkdir -p /srv/shared
sudo chown root:users /srv/shared
sudo chmod 2775 /srv/shared
```

Add the sticky bit:

```bash
sudo chmod +t /srv/shared
```

Inspect the permissions:

```bash
ls -ld /srv/shared
```

Expected output:
```
drwxrwsr-t 2 root users 4096 Nov 30 10:10 /srv/shared
```

### Understand the special permission bits

- `2` (SGID on directory - `s` in group execute position): Any new file created inside `/srv/shared` automatically inherits the group ownership of the directory (`users`), rather than the primary group of the creating user.
- `+t` (Sticky Bit - `t` in others execute position): Only the file owner, the directory owner, or `root` can rename or delete files inside `/srv/shared`. Other users with write permissions in the directory cannot delete someone else's files.

---

## 6. Step 5: Break It, Diagnose It, Fix It (Failure Engineering)

---

### Failure Scenario 1: Access Denied Despite Valid Group ACL Due to Mask Restricting Effective Rights

**The Injected Fault:**  
An engineer adds user `lux` with `rwx` permissions via `setfacl`, but another administrator runs `chmod g-w /srv/engineering`:

```bash
sudo chmod g-w /srv/engineering
```

**The Observable Symptom:**  
User `lux` tries to create a file inside `/srv/engineering`:

```bash
touch /srv/engineering/test.txt
```

Output:
```
touch: cannot touch '/srv/engineering/test.txt': Permission denied
```

**The Diagnostic Procedure:**  
1. Check `getfacl`:
   ```bash
   getfacl /srv/engineering
   ```
   Output:
   ```
   user:lux:rwx     #effective:r-x
   mask::r-x
   ```
2. Understand the POSIX ACL mechanism: Standard `chmod` commands on a file with an ACL do not modify the owning group; instead, they overwrite the **ACL mask**. Because the mask was reduced to `r-x`, `lux`'s write bit is stripped at the kernel VFS layer.

**The Fix:**  
Restore the ACL mask to `rwx`:

```bash
sudo setfacl -m m::rwx /srv/engineering
```

User `lux` can now create files.

---

### Failure Scenario 2: SUID Binary Fails or Security Audit Flags Unauthorized SUID Binaries

**The Injected Fault:**  
A developer attempts to test an administrative binary by setting `chmod 4755 /usr/local/bin/admin_tool`. An automated security scanner flags unauthorized SUID binaries across the filesystem.

**The Diagnostic Procedure:**  
1. Find all SUID and SGID executables across the root filesystem:
   ```bash
   sudo find / -perm /6000 -type f -exec ls -ld {} + 2>/dev/null
   ```
2. Identify unnecessary legacy SUID binaries (e.g., binaries that only need network or time access).

**The Fix:**  
Remove the SUID bit and replace with targeted capabilities:

```bash
sudo chmod u-s /usr/local/bin/admin_tool
sudo setcap 'cap_net_raw=+ep' /usr/local/bin/admin_tool
```

Verify the SUID bit is gone and capability is registered:

```bash
ls -l /usr/local/bin/admin_tool && getcap /usr/local/bin/admin_tool
```

---

## 7. Practical Mastery Challenge & Acceptance Criteria

Build a security hardening script `/usr/local/bin/audit-permissions.sh` that enforces least-privilege standards:

1. **Requirements:**
   - Scan `/bin`, `/sbin`, `/usr/bin`, `/usr/sbin` for any binary having SUID root (`-perm -4000`).
   - If an unauthorized SUID file is found (allow only `/usr/bin/sudo`, `/usr/bin/su`, `/usr/bin/passwd`), log a warning to `/var/log/perm-audit.log`.
   - Inspect `/srv/shared` and verify that the sticky bit (`+t`) and SGID bit (`g+s`) are actively set. If not, automatically restore permissions `2775` with `+t`.
   - Exit with status `0` if clean or corrected, or `1` if unresolvable security breaches exist.

### Test Script Implementation

```bash
sudo nano /usr/local/bin/audit-permissions.sh
```

Put this script into the file:

```bash
#!/usr/bin/env bash
set -euo pipefail

LOG_FILE="/var/log/perm-audit.log"
ALLOWED_SUID="(/usr/bin/sudo|/usr/bin/su|/usr/bin/passwd|/usr/bin/newgrp|/usr/bin/chfn|/usr/bin/chsh|/usr/bin/gpasswd)"

echo "[$(date)] Starting permissions audit..." >> "$LOG_FILE"

# Find unauthorized SUID files
UNAUTHORIZED_COUNT=0
for binary in $(find /usr/bin /usr/sbin -type f -perm -4000 2>/dev/null); do
    if ! echo "$binary" | grep -Eq "$ALLOWED_SUID"; then
        echo "[$(date)] WARNING: Unauthorized SUID binary detected: $binary" >> "$LOG_FILE"
        UNAUTHORIZED_COUNT=$((UNAUTHORIZED_COUNT + 1))
    fi
done

# Audit shared directory
if [ -d "/srv/shared" ]; then
    PERMS=$(stat -c "%a" /srv/shared)
    if [ "$PERMS" != "3775" ] && [ "$PERMS" != "2775" ] && [ "$PERMS" != "1775" ]; then
        echo "[$(date)] Restoring SGID/Sticky bit on /srv/shared..." >> "$LOG_FILE"
        chmod 2775 /srv/shared
        chmod +t /srv/shared
    fi
fi

echo "[$(date)] Audit finished. Unauthorized SUID binaries: $UNAUTHORIZED_COUNT" >> "$LOG_FILE"

if [ "$UNAUTHORIZED_COUNT" -gt 0 ]; then
    echo "Audit failed: $UNAUTHORIZED_COUNT unauthorized SUID binaries found." >&2
    exit 1
fi

echo "Audit passed cleanly."
exit 0
```

Make the script executable:

```bash
sudo chmod 750 /usr/local/bin/audit-permissions.sh
```

Execute and verify exit code:

```bash
sudo /usr/local/bin/audit-permissions.sh && echo "Exit code: $?"
cat /var/log/perm-audit.log
```

Expected output:
```
Audit passed cleanly.
Exit code: 0
```
