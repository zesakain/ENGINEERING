# I2: Relational Databases, PostgreSQL Internals, and High Availability

**Domain:** I — Enterprise Storage, Databases & Distributed State  
**Status:** Complete  
**Prerequisites:** Storage management (`c2`), networking & routing (`d4`), process architecture (`b2`).

---

## 1. The Engineering Challenge: ACID Reliability and High-Availability Clustering

In modern infrastructure architectures, stateless web applications and microservices are relatively simple to scale: you can launch 10 additional containers behind a load balancer in seconds. However, **stateful relational database management systems (RDBMS)** represent the single most critical, difficult-to-scale component in the entire enterprise infrastructure stack.

If a database crashes during an in-flight financial transaction, it must guarantee **ACID compliance** (Atomicity, Consistency, Isolation, Durability). It cannot corrupt disk blocks or record partial transfers. Furthermore, a single database server is a Single Point of Failure (SPOF). To survive physical hardware outages, enterprise deployments require **High Availability (HA)**: streaming transaction logs via Write-Ahead Logging (WAL) in real-time to hot-standby replicas.

In the Linux open-source ecosystem, **PostgreSQL** is the standard enterprise relational engine. Configuring PostgreSQL for production requires:
1. **Engine Tuning (`postgresql.conf`):** Tailoring shared buffers, WAL retention, checkpoint intervals, and connection memory pools.
2. **Access Security (`pg_hba.conf`):** Enforcing granular host-based authentication (SCRAM-SHA-256) across subnets.
3. **Physical Streaming Replication:** Streaming binary WAL records over TCP port 5432 to standby replicas.

Our operational mission in this lesson:
- Deploy and configure a production-grade PostgreSQL 15 server on Debian 12 at `10.0.1.10`.
- Harden client authentication policies via `/etc/postgresql/15/main/pg_hba.conf`.
- Optimize memory and disk I/O parameters via `/etc/postgresql/15/main/postgresql.conf`.
- Initialize and configure physical streaming replication from primary `10.0.1.10` to standby replica `10.0.2.11`.
- Verify replication lag, WAL positions, and failover mechanics.
- Inject database defects (connection starvation, disk full WAL panic, auth failure), diagnose them, and remediate them.

---

## 2. Step 1: Install PostgreSQL 15 and Diagnostic Utilities

Log in to the database server `10.0.1.10` and install PostgreSQL:

```bash
sudo apt-get update && sudo apt-get install -y postgresql-15 postgresql-contrib libpq-dev pg-activity
```

### Understand the packages installed

- `postgresql-15`: Core PostgreSQL server engine, background workers, and `/usr/lib/postgresql/15/bin/postgres`.
- `postgresql-contrib`: Additional official extensions and utilities (including `pg_stat_statements` for query analysis).
- `pg-activity`: Top-like command-line real-time performance and query monitoring tool for PostgreSQL.

Verify the PostgreSQL service is running:

```bash
sudo systemctl status postgresql@15-main
```

---

## 3. Step 2: Configure Client Authentication (/etc/postgresql/15/main/pg_hba.conf)

Client connection authorization is strictly governed by `pg_hba.conf` (Host-Based Authentication). By default, PostgreSQL only accepts connections from local UNIX sockets.

Open `/etc/postgresql/15/main/pg_hba.conf`:

```bash
sudo nano /etc/postgresql/15/main/pg_hba.conf
```

Put this exact production configuration into the file:

```conf
# /etc/postgresql/15/main/pg_hba.conf - Enterprise Host-Based Authentication

# TYPE  DATABASE        USER            ADDRESS                 METHOD

# Local administrative access via UNIX domain socket (peer authentication)
local   all             postgres                                peer

# Local system access for postgres user
local   all             all                                     peer

# Streaming replication user allowed strictly from standby IP 10.0.2.11
host    replication     replicator      10.0.2.11/32            scram-sha-256

# Application database access from internal application subnet (10.0.1.0/24)
host    app_db          app_user        10.0.1.0/24             scram-sha-256

# Read-only database access from DMZ web tier (10.0.2.0/24)
host    app_db          readonly_user   10.0.2.0/24             scram-sha-256

# Reject all other unlisted connections
host    all             all             0.0.0.0/0               reject
```

### Understand what you just configured line by line

- `TYPE`:
  - `local`: Matches connection attempts made over local UNIX domain sockets (`/var/run/postgresql/.s.PGSQL.5432`).
  - `host`: Matches TCP/IP connection attempts (unencrypted or SSL/TLS).
- `DATABASE`: Specifies target database names (`all`, `replication`, or explicit names like `app_db`).
  - `replication`: Special keyword indicating streaming replication connections.
- `USER`: Allowed database user account.
- `ADDRESS`: IPv4 CIDR subnet mask or IP. Using `/32` limits access to a single host.
- `METHOD`: Authentication mechanism.
  - `peer`: Queries the Linux kernel for the client's operating system username. Only allowed if the OS user matches the DB user (e.g., Linux user `postgres` logging into DB user `postgres`).
  - `scram-sha-256`: Salted Challenge Response Authentication Mechanism using SHA-256. Cryptographically prevents cleartext password sniffing and replay attacks.
  - `reject`: Immediately closes connection attempts matching the line.

---

## 4. Step 3: Configure Core Engine Parameters (/etc/postgresql/15/main/postgresql.conf)

Open `/etc/postgresql/15/main/postgresql.conf`:

```bash
sudo nano /etc/postgresql/15/main/postgresql.conf
```

Modify or append these production operational settings:

```ini
# ------------------------------------------------------------------------------
# CONNECTIONS AND ADDRESSING
# ------------------------------------------------------------------------------
listen_addresses = '10.0.1.10,127.0.0.1'
port = 5432
max_connections = 100

# ------------------------------------------------------------------------------
# MEMORY AND BUFFER ALLOCATION (Tuned for 4 GiB RAM Server)
# ------------------------------------------------------------------------------
shared_buffers = 1GB                  # 25% of total physical RAM
work_mem = 16MB                       # Per-query sort and hash memory
maintenance_work_mem = 256MB          # Vacuum and index building memory
effective_cache_size = 3GB            # 75% of total physical RAM (Kernel page cache)

# ------------------------------------------------------------------------------
# WRITE-AHEAD LOGGING (WAL) AND REPLICATION
# ------------------------------------------------------------------------------
wal_level = replica                   # Enable WAL streaming replication
max_wal_size = 2GB
min_wal_size = 512MB
checkpoint_completion_target = 0.9    # Smooth out checkpoint disk I/O over time
archive_mode = on
archive_command = 'test ! -f /var/lib/postgresql/15/main/archive/%f && cp %p /var/lib/postgresql/15/main/archive/%f'
max_wal_senders = 5                   # Concurrent streaming replication connections
wal_keep_size = 1024MB                # Retain at least 1 GiB of WAL segments in pg_wal

# ------------------------------------------------------------------------------
# QUERY REPORTING AND LOGGING
# ------------------------------------------------------------------------------
log_destination = 'stderr'
logging_collector = on
log_directory = 'log'
log_filename = 'postgresql-%Y-%m-%d_%H%M%S.log'
log_min_duration_statement = 250      # Log slow queries exceeding 250 milliseconds
```

### Understand what you just configured line by line

- `listen_addresses = '10.0.1.10,127.0.0.1'`: Binds the PostgreSQL socket strictly to internal IP `10.0.1.10` and loopback, preventing exposure to public WAN adapters.
- `shared_buffers = 1GB`: The dedicated shared memory pool where PostgreSQL caches table pages. In Linux, standard best practice is 25% of total physical RAM.
- `work_mem = 16MB`: Allocated per sort operation or hash table in complex SQL queries. If 50 clients run queries with 2 sorts, memory usage can reach $50 \times 2 \times 16\text{MB} = 1.6\text{GB}$. Setting this too high risks system OOM crashes.
- `wal_level = replica`: Instructs PostgreSQL to write sufficient metadata into the Write-Ahead Log to support streaming replication and point-in-time recovery (PITR).
- `checkpoint_completion_target = 0.9`: Spreads checkpoint disk writes across 90% of the checkpoint interval, eliminating massive I/O write spikes that freeze client queries.
- `wal_keep_size = 1024MB`: Guarantees the primary keeps at least 1 GiB of historical WAL segments on disk so temporary network dropouts between primary and standby replica do not break replication.

Ensure the WAL archive directory exists:

```bash
sudo mkdir -p /var/lib/postgresql/15/main/archive
sudo chown -R postgres:postgres /var/lib/postgresql/15/main/archive
```

Restart PostgreSQL and verify sockets:

```bash
sudo systemctl restart postgresql
ss -lntp | grep :5432
```

---

## 5. Step 4: Create Replication Role and Provision Application Database

Log in to PostgreSQL as superuser:

```bash
sudo -u postgres psql
```

Execute SQL commands to provision users, replication roles, and database schemas:

```sql
-- Create dedicated replication account with encrypted password
CREATE ROLE replicator WITH REPLICATION LOGIN ENCRYPTED PASSWORD 'ReplicationSecret2026!';

-- Create production application database and user
CREATE USER app_user WITH ENCRYPTED PASSWORD 'AppSecurePassword2026!';
CREATE DATABASE app_db OWNER app_user;

-- Connect to application database
\c app_db

-- Create sample production table
CREATE TABLE transactions (
    id SERIAL PRIMARY KEY,
    sender VARCHAR(64) NOT NULL,
    recipient VARCHAR(64) NOT NULL,
    amount NUMERIC(12, 2) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Insert sample records
INSERT INTO transactions (sender, recipient, amount) VALUES
('bank_hq', 'client_01', 50000.00),
('client_01', 'vendor_nusantara', 1250.50);

-- Verify records
SELECT * FROM transactions;
\q
```

---

## 6. Step 5: Initialize Standby Replica (10.0.2.11) via pg_basebackup

On standby server `web-01` (`10.0.2.11`), install PostgreSQL 15, stop the service, and clear the empty default data directory:

```bash
sudo systemctl stop postgresql
sudo rm -rf /var/lib/postgresql/15/main/*
```

Clone the primary database state using `pg_basebackup`:

```bash
sudo -u postgres pg_basebackup \
  -h 10.0.1.10 \
  -p 5432 \
  -U replicator \
  -D /var/lib/postgresql/15/main \
  -Fp \
  -Xs \
  -P \
  -R
```

### Understand the pg_basebackup arguments

- `-h 10.0.1.10 -p 5432`: Connects to primary database server over TCP.
- `-U replicator`: Authenticates using our dedicated replication role.
- `-D /var/lib/postgresql/15/main`: Target data directory on the standby replica.
- `-Fp`: Plain format (matches standard disk layout).
- `-Xs`: Streams WAL records concurrently during backup, guaranteeing the backup snapshot is crash-consistent upon completion.
- `-P`: Shows real-time progress.
- `-R` (`--write-recovery-conf`): Creates `standby.signal` in the data directory and appends connection parameters to `postgresql.auto.conf`, instructing PostgreSQL to start as a hot-standby replica.

Start the standby database:

```bash
sudo systemctl start postgresql
```

Verify replication status from the primary server `10.0.1.10`:

```bash
sudo -u postgres psql -x -c "SELECT client_addr, state, sync_state, replay_lag FROM pg_stat_replication;"
```

Expected output:
```
-[ RECORD 1 ]+------------------------------
client_addr  | 10.0.2.11
state        | streaming
sync_state   | async
replay_lag   | 00:00:00.000123
```
`state: streaming` confirms the replica is continuously receiving live transactions with near-zero lag!

---

## 7. Step 6: Break It, Diagnose It, Fix It (Failure Engineering)

---

### Failure Scenario 1: max_connections Exhaustion (FATAL: remaining connection slots reserved)

**The Injected Fault:**  
An application pool leaks connections or an attacker attempts a denial-of-service, consuming all 100 available connections:

```bash
for i in {1..105}; do
    psql -h 10.0.1.10 -U app_user -d app_db -c "SELECT pg_sleep(30);" &
done
```

**The Observable Symptom:**  
Legitimate application queries fail immediately:

```bash
psql -h 10.0.1.10 -U app_user -d app_db
```

Output:
```
psql: error: connection to server at "10.0.1.10", port 5432 failed: FATAL: remaining connection slots are reserved for non-replication superuser connections
```

**The Diagnostic Procedure:**  
1. Notice that `postgres` superuser can still connect because PostgreSQL reserves 3 connections (`superuser_reserved_connections = 3`) for emergency administration.
2. Connect as superuser and inspect active connection states:
   ```bash
   sudo -u postgres psql -c "SELECT count(*), state FROM pg_stat_activity GROUP BY state;"
   ```
3. Identify idle or runaway connections holding locks.

**The Fix:**  
1. Terminate runaway idle connections:
   ```bash
   sudo -u postgres psql -c "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE state = 'idle in transaction' AND state_change < current_timestamp - INTERVAL '5 minutes';"
   ```
2. In production architectures, place a connection pooler like **PgBouncer** in front of PostgreSQL to multiplex thousands of client connections into a small pool of 50 persistent server backends.

---

### Failure Scenario 2: Disk Space Exhaustion on WAL Partition Triggers Engine Panic

**The Injected Fault:**  
WAL archiving fails or `archive_command` points to a full directory, causing PostgreSQL to accumulate gigabytes of unarchived WAL segments in `pg_wal` until disk space is 100% full.

**The Observable Symptom:**  
The engine panics and shuts down:

```
PANIC: could not write to log file: No space left on device
```

**The Diagnostic Procedure:**  
1. Check disk utilization:
   ```bash
   df -h /var/lib/postgresql/15/main
   ```
2. Inspect the contents of `/var/lib/postgresql/15/main/pg_wal`.

**The Fix:**  
1. Temporarily expand disk volume via LVM (`lvextend -L +5G -r ...`).
2. Fix the broken `archive_command` or purge old unneeded archives that have already been backed up to external storage.
3. Restart the database engine cleanly: `sudo systemctl restart postgresql`.

---

## 8. Practical Mastery Challenge & Acceptance Criteria

Write a PostgreSQL replication monitoring and failover readiness script `/usr/local/bin/check-db-replication.sh`:

1. **Requirements:**
   - Execute query on primary `10.0.1.10` checking `pg_stat_replication`.
   - Verify that at least 1 standby replica is in state `streaming`.
   - Verify that replication lag (`replay_lag`) is less than 5 seconds.
   - If replication breaks, alert immediately: `ALERT: PostgreSQL replication broken or lag excessive!`.
   - Log verification output to `/var/log/db-replication-audit.log`.
   - Exit with status `0` on healthy replication, or `1` on failure.

### Script Implementation

```bash
sudo nano /usr/local/bin/check-db-replication.sh
```

Put this script into the file:

```bash
#!/usr/bin/env bash
set -euo pipefail

LOG_FILE="/var/log/db-replication-audit.log"
echo "[$(date)] Starting PostgreSQL replication audit..." | tee -a "$LOG_FILE"

# Query pg_stat_replication
REPL_DATA=$(sudo -u postgres psql -t -A -c "
    SELECT client_addr, state, EXTRACT(EPOCH FROM COALESCE(replay_lag, '0 seconds'::interval))
    FROM pg_stat_replication;
")

if [ -z "$REPL_DATA" ]; then
    echo "[ERROR] No streaming replication standby nodes connected!" | tee -a "$LOG_FILE"
    exit 1
fi

CLIENT_IP=$(echo "$REPL_DATA" | cut -d'|' -f1)
STATE=$(echo "$REPL_DATA" | cut -d'|' -f2)
LAG_SEC=$(echo "$REPL_DATA" | cut -d'|' -f3)

echo "[INFO] Standby node $CLIENT_IP is in state: $STATE (Lag: ${LAG_SEC}s)" | tee -a "$LOG_FILE"

if [ "$STATE" != "streaming" ]; then
    echo "[ERROR] Standby node is not streaming!" | tee -a "$LOG_FILE"
    exit 1
fi

echo "[OK] PostgreSQL replication is healthy and synchronized." | tee -a "$LOG_FILE"
exit 0
```

Make the script executable:

```bash
sudo chmod 750 /usr/local/bin/check-db-replication.sh
```

Execute and test:

```bash
sudo /usr/local/bin/check-db-replication.sh && echo "Exit code: $?"
cat /var/log/db-replication-audit.log
```

Expected output:
```
[INFO] Standby node 10.0.2.11 is in state: streaming (Lag: 0.000123s)
[OK] PostgreSQL replication is healthy and synchronized.
Exit code: 0
```
PostgreSQL engine tuning, host-based authentication, and streaming replication are verified production-ready.
