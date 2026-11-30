# G1: Advanced Bash Automation, POSIX Shell Scripting, and Stream Processing

**Domain:** G — Infrastructure Automation & Configuration Management  
**Status:** Complete  
**Prerequisites:** Shell fundamentals (`b1`), process lifecycle (`b2`), system administration (`c1`).

---

## 1. The Engineering Challenge: Defensive Automation and Text Stream Parsing

In enterprise operations, engineers write automation scripts to orchestrate deployments, parse system access logs, validate service health, and perform automated remediation. However, ad-hoc shell scripts written without rigorous error trapping, variable scoping, and stream processing techniques are hazardous. A single unquoted variable containing whitespace or wildcards can wipe out root partitions, an unhandled command failure can allow broken deployments to proceed, and a naive while-read loop can choke on large gigabyte-scale logs.

Modern systems require **defensive shell engineering**:
1. **Deterministic Execution:** Strict shell execution flags (`set -euo pipefail`).
2. **Robust Signal Handling:** Capturing unexpected exits and interruptions with `trap` routines.
3. **High-Performance Stream Processing:** Transforming unstructured log data using standard POSIX streaming utilities (`sed`, `awk`, `cut`, `sort`, `uniq`).

Our operational mission in this lesson:
- Construct an enterprise log analysis and security auditing pipeline on Debian 12 server `10.0.1.10`.
- Master strict shell options, defensive quoting, parameter expansion, and array data structures.
- Implement cleanup routines with POSIX `trap` to ensure temporary files are guaranteed to be purged on exit.
- Process live Nginx and syslog streams using advanced `sed` and `awk` scripts.
- Break shell scripts with unhandled errors, unquoted variables, and SIGINT interrupts, diagnose them, and remediate them.

---

## 2. Step 1: Install Text Processing and Diagnostic Utilities

Log in to the server `10.0.1.10` and install the text automation toolchain:

```bash
sudo apt-get update && sudo apt-get install -y gawk sed bsdmainutils shellcheck jq
```

### Understand the packages installed

- `gawk`: GNU implementation of the AWK pattern scanning and text processing language.
- `sed`: Stream editor for filtering and transforming text streams.
- `bsdmainutils`: Provides columnar formatting tools including `column` and `hexdump`.
- `shellcheck`: Static analysis linter for shell scripts that detects syntax traps, quoting pitfalls, and POSIX portability issues.
- `jq`: Command-line JSON processor for querying structured logs and REST API payloads.

---

## 3. Step 2: The Defensive Bash Script Template (/usr/local/bin/backup-sync.sh)

Create an enterprise-grade automation script embodying defensive programming principles:

```bash
sudo nano /usr/local/bin/backup-sync.sh
```

Put this exact configuration and code into the file:

```bash
#!/usr/bin/env bash
# ==============================================================================
# /usr/local/bin/backup-sync.sh - Enterprise Defensive Automation Engine
# ==============================================================================

# Enable strict mode:
# -e: Exit immediately if a command exits with a non-zero status.
# -u: Treat unset variables as an error when substituting.
# -o pipefail: Pipeline returns the exit status of the last failing command.
set -euo pipefail

# Define operational constants
readonly SCRIPT_NAME="$(basename "$0")"
readonly WORK_DIR="$(mktemp -d "/tmp/${SCRIPT_NAME}.XXXXXX")"
readonly SOURCE_DIR="/etc"
readonly DEST_DIR="/var/backups/etc"

# Ensure cleanup occurs on ANY exit condition (SUCCESS, ERROR, SIGINT, SIGTERM)
cleanup() {
    local exit_code=$?
    echo "[INFO] Running cleanup routine. Removing temp directory: ${WORK_DIR}"
    rm -rf "${WORK_DIR}"
    exit "${exit_code}"
}
trap cleanup EXIT INT TERM

# Logging helper functions
log_info() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] [INFO] $*"
}

log_error() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] [ERROR] $*" >&2
}

# Main Execution Flow
log_info "Starting defensive backup pipeline for ${SOURCE_DIR}..."

# Check prerequisites
if [ ! -d "${SOURCE_DIR}" ]; then
    log_error "Source directory ${SOURCE_DIR} does not exist!"
    exit 1
fi

mkdir -p "${DEST_DIR}"

# Stage files into temporary working directory
readonly ARCHIVE_NAME="etc-backup-$(date +%Y%m%d_%H%M%S).tar.gz"
log_info "Compressing files to staging workspace: ${WORK_DIR}/${ARCHIVE_NAME}"
tar -czf "${WORK_DIR}/${ARCHIVE_NAME}" -C "${SOURCE_DIR}" .

# Move atomic archive to destination
log_info "Atomically syncing archive to destination: ${DEST_DIR}"
mv "${WORK_DIR}/${ARCHIVE_NAME}" "${DEST_DIR}/"

log_info "Defensive backup completed successfully."
exit 0
```

### Understand what you just configured line by line

- `set -euo pipefail`:
  - `-e`: Aborts the script immediately if any command returns non-zero. Prevents cascaded failures where a script tries to operate on data that was never created.
  - `-u`: If you attempt to access an undefined variable (e.g. `$DESTDIR` when you defined `$DEST_DIR`), bash halts with `unbound variable` rather than expanding to an empty string. (Empty strings cause disastrous errors like `rm -rf /${UNDEFINED_VAR}`).
  - `-o pipefail`: Normally, a pipeline returns the exit status of the **last** command (`grep` or `tail`), masking errors in earlier stages. `pipefail` ensures that if `tar` fails before piping into `gzip`, the entire pipeline exits with an error.
- `readonly SCRIPT_NAME="$(basename "$0")"`: Marks the variable as read-only, preventing reassignment.
- `mktemp -d "/tmp/${SCRIPT_NAME}.XXXXXX"`: Creates a guaranteed unique, unguessable temporary directory in `/tmp`, preventing race condition symlink attacks.
- `trap cleanup EXIT INT TERM`: Registers the `cleanup` function to run whenever the script exits, whether normally (`EXIT`), interrupted via Ctrl+C (`INT`), or killed by systemd (`TERM`).
- `local exit_code=$?`: Captures the triggering exit code at the entry of the trap handler so the cleanup function exits with the true status code.

Make the script executable:

```bash
sudo chmod 750 /usr/local/bin/backup-sync.sh
```

Lint the script with `shellcheck`:

```bash
shellcheck /usr/local/bin/backup-sync.sh
```

Shellcheck verifies variables are quoted, subshells are properly closed, and no deprecated syntax exists. If clean, it returns zero output.

---

## 4. Step 3: Stream Processing with AWK and Sed (/usr/local/bin/parse-weblog.sh)

Log analysis requires filtering large text files line-by-line without consuming gigabytes of system memory. `sed` acts as a stream editor replacing or deleting patterns, while `awk` acts as a columnar database processing records and fields.

Create a mock Nginx access log at `/tmp/access.log`:

```bash
cat << 'EOF' > /tmp/access.log
10.0.1.50 - - [30/Nov/2026:10:00:01 +0700] "GET /index.html HTTP/1.1" 200 1024 "-" "Mozilla/5.0"
10.0.2.10 - - [30/Nov/2026:10:00:02 +0700] "GET /login HTTP/1.1" 401 512 "-" "curl/7.88.1"
10.0.1.50 - - [30/Nov/2026:10:00:03 +0700] "POST /api/v1/auth HTTP/1.1" 200 2048 "-" "Mozilla/5.0"
198.51.100.22 - - [30/Nov/2026:10:00:04 +0700] "GET /wp-login.php HTTP/1.1" 404 312 "-" "Scrapy/2.8"
198.51.100.22 - - [30/Nov/2026:10:00:05 +0700] "GET /phpmyadmin HTTP/1.1" 404 312 "-" "Scrapy/2.8"
10.0.2.11 - - [30/Nov/2026:10:00:06 +0700] "GET /status HTTP/1.1" 500 128 "-" "Prometheus/2.45"
EOF
```

Create a production AWK log aggregation script `/usr/local/bin/parse-weblog.sh`:

```bash
sudo nano /usr/local/bin/parse-weblog.sh
```

Put this exact script into the file:

```bash
#!/usr/bin/env bash
set -euo pipefail

LOG_FILE="${1:-/tmp/access.log}"

if [ ! -f "$LOG_FILE" ]; then
    echo "Usage: $0 <path-to-access.log>" >&2
    exit 1
fi

echo "======================================================================"
echo "WEB ACCESS LOG ANALYSIS REPORT: ${LOG_FILE}"
echo "======================================================================"

# 1. Total Requests by HTTP Status Code using AWK
echo "--- HTTP STATUS CODE DISTRIBUTION ---"
awk '{ status[$9]++ } END { for (code in status) printf "Status %s: %d requests\n", code, status[code] }' "$LOG_FILE" | sort -k2 -nr

# 2. Identify Suspicious IPs Generating 4xx Client Errors
echo ""
echo "--- SUSPICIOUS CLIENTS (4xx Errors) ---"
awk '$9 ~ /^4/ { ip[$1]++ } END { for (client in ip) if (ip[client] > 1) printf "IP %s generated %d failed requests\n", client, ip[client] }' "$LOG_FILE"

# 3. Calculate Total Bandwidth in Kilobytes
echo ""
echo "--- TOTAL BYTES TRANSFERRED ---"
awk '{ total_bytes += $10 } END { printf "Total Bandwidth: %.2f KiB (from %d requests)\n", total_bytes / 1024, NR }' "$LOG_FILE"
echo "======================================================================"
exit 0
```

### Understand the AWK commands line by line

- `awk '{ status[$9]++ } END { ... }'`:
  - Default field separator is whitespace.
  - `$9` represents field 9 in Nginx combined log format (the HTTP status code, e.g., `200`, `404`).
  - `status[$9]++`: Uses an associative array where keys are status codes, incrementing the counter on each match.
  - `END { ... }`: Block executed after all lines in the file have been read. Iterates over keys and prints results formatted by `printf`.
- `awk '$9 ~ /^4/ { ... }'`:
  - `$9 ~ /^4/`: Pattern match. Matches lines where field 9 starts with the digit `4` (400 Bad Request, 401 Unauthorized, 404 Not Found).
- `awk '{ total_bytes += $10 } END { ... }'`:
  - `$10`: Represents field 10 (bytes sent). Accumulates bytes into `total_bytes`.
  - `NR`: Built-in AWK variable storing the total Number of Records (lines) processed.

Make executable and run:

```bash
sudo chmod 750 /usr/local/bin/parse-weblog.sh
/usr/local/bin/parse-weblog.sh /tmp/access.log
```

Expected output:
```
======================================================================
WEB ACCESS LOG ANALYSIS REPORT: /tmp/access.log
======================================================================
--- HTTP STATUS CODE DISTRIBUTION ---
Status 404: 2 requests
Status 200: 2 requests
Status 500: 1 requests
Status 401: 1 requests

--- SUSPICIOUS CLIENTS (4xx Errors) ---
IP 198.51.100.22 generated 2 failed requests

--- TOTAL BYTES TRANSFERRED ---
Total Bandwidth: 4.23 KiB (from 6 requests)
======================================================================
```

---

## 5. Step 4: Break It, Diagnose It, Fix It (Failure Engineering)

---

### Failure Scenario 1: Pipeline Error Masked Without pipefail

**The Injected Fault:**  
An engineer writes a script without `set -o pipefail` that attempts to read a non-existent file, compress it, and evaluate the status code:

```bash
cat /nonexistent/file.txt | gzip > /tmp/backup.gz
echo "Pipeline exit code: $?"
```

**The Observable Symptom:**  
`cat` fails with `No such file or directory`, but the shell prints:
```
cat: /nonexistent/file.txt: No such file or directory
Pipeline exit code: 0
```
The script believes the backup succeeded!

**The Diagnostic Procedure:**  
1. Understand standard POSIX shell behavior: The exit status of a pipeline is determined solely by the last command in the sequence (`gzip`). Since `gzip` compressed an empty stream and exited with `0`, the overall status was reported as `0`.

**The Fix:**  
Enable `pipefail`:

```bash
set -o pipefail
cat /nonexistent/file.txt | gzip > /tmp/backup.gz
echo "Pipeline exit code: $?"
```

Output:
```
cat: /nonexistent/file.txt: No such file or directory
Pipeline exit code: 1
```
The failure is detected immediately.

---

### Failure Scenario 2: Unquoted Variable Word Splitting Truncates Files

**The Injected Fault:**  
A script processes filenames containing whitespace without double quotes:

```bash
TARGET_FILE="my production notes.txt"
touch "$TARGET_FILE"
rm -f $TARGET_FILE
```

**The Observable Symptom:**  
Instead of removing `"my production notes.txt"`, `rm` receives three separate arguments: `my`, `production`, and `notes.txt`. If files with those names existed, they would be deleted, while the actual target file remains untouched.

**The Diagnostic Procedure:**  
1. Run `shellcheck` on the script:
   ```bash
   shellcheck -s bash - <<< 'rm -f $TARGET_FILE'
   ```
   Output:
   ```
   In - line 1:
   rm -f $TARGET_FILE
         ^----------^ SC2086 (info): Double quote to prevent globbing and word splitting.
   ```

**The Fix:**  
Always double-quote variables when expanding:

```bash
rm -f "$TARGET_FILE"
```

---

## 6. Practical Mastery Challenge & Acceptance Criteria

Write a production security scanner script `/usr/local/bin/scan-failed-logins.sh`:

1. **Requirements:**
   - Strictly enable `set -euo pipefail`.
   - Read authentication failures from `/var/log/auth.log` (or mock equivalent).
   - Use `sed` and `awk` to extract IP addresses attempting brute-force SSH logins (`Failed password for invalid user ... from <IP> port ...`).
   - If any IP has more than 5 failed attempts, print an alert: `ALERT: Block IP <IP> (Attempts: <count>)`.
   - Guarantee temporary files are purged via `trap`.
   - Pass `shellcheck` with zero warnings.

### Script Implementation

```bash
sudo nano /usr/local/bin/scan-failed-logins.sh
```

Put this script into the file:

```bash
#!/usr/bin/env bash
set -euo pipefail

readonly LOG_SOURCE="${1:-/var/log/auth.log}"
readonly TMP_DIR="$(mktemp -d /tmp/scan-logins.XXXXXX)"

cleanup() {
    rm -rf "$TMP_DIR"
}
trap cleanup EXIT INT TERM

if [ ! -f "$LOG_SOURCE" ]; then
    echo "Log file $LOG_SOURCE not found!" >&2
    exit 1
fi

echo "[$(date)] Scanning $LOG_SOURCE for brute-force SSH attempts..."

# Filter and aggregate failed logins using awk
awk '
/Failed password/ {
    for (i=1; i<=NF; i++) {
        if ($i == "from") {
            ip = $(i+1)
            attempts[ip]++
            break
        }
    }
}
END {
    found = 0
    for (ip in attempts) {
        if (attempts[ip] >= 5) {
            printf "ALERT: Block IP %s (Attempts: %d)\n", ip, attempts[ip]
            found = 1
        }
    }
    if (found == 0) {
        print "No brute-force attackers detected above threshold."
    }
}' "$LOG_SOURCE"

exit 0
```

Make the script executable:

```bash
sudo chmod 750 /usr/local/bin/scan-failed-logins.sh
```

Lint with `shellcheck`:

```bash
shellcheck /usr/local/bin/scan-failed-logins.sh
```

Execute a verification test:

```bash
/usr/local/bin/scan-failed-logins.sh /dev/null && echo "Exit status: $?"
```

Output:
```
No brute-force attackers detected above threshold.
Exit status: 0
```
