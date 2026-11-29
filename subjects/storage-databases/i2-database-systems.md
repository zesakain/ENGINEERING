# Subject I2: Database Systems

> **Domain**: I — Storage and Databases
> **Status**: Complete
> **Prerequisites**: Enterprise Storage Systems (I1), Linux Kernel & Process Management, Networking Fundamentals (TCP/IP, TLS)

---

## 1. Introduction and Problem Definition

A filesystem provides durable byte arrays, but applications rarely want raw bytes—they want **structured, concurrent, atomic state transitions** across millions of related records.

Without a Database Management System (DBMS), application engineers must solve four brutal distributed/systems problems themselves:
1. **Concurrency anomalies**: Two threads reading and updating the same account balance simultaneously lose updates or read half-written state.
2. **Crash atomicity**: A multi-step transfer (debit A, credit B) interrupted by `SIGKILL` or power loss leaves money created or destroyed.
3. **Access path efficiency**: Scanning 100 million rows sequentially on every query is $O(N)$ and collapses under load.
4. **High availability & recovery**: Hardware failure or human error (`DROP TABLE` / `DELETE` without `WHERE`) requires replication and Point-in-Time Recovery (PITR) to an exact second.

Relational DBMSs (PostgreSQL, MariaDB/MySQL) solve these using **the relational model, ACID transactions, MVCC, B-tree/LSM-tree indexing, Write-Ahead Logging (WAL), and streaming/logical replication**.

---

## 2. History and Terminology

| Term / Acronym | Expansion / Origin | Meaning |
| :--- | :--- | :--- |
| **Relational Model** | E. F. Codd (1970, IBM) | Data represented as mathematical relations (tables) of tuples (rows) and attributes (columns), queried declaratively via relational algebra. |
| **SQL** | Structured Query Language | Declarative language (DDL, DML, DCL, TCL) standardized by ANSI/ISO (ISO/IEC 9075). |
| **ACID** | Atomicity, Consistency, Isolation, Durability | Coined by Haerder & Reuter (1983) to define transaction correctness guarantees. |
| **MVCC** | Multi-Version Concurrency Control | Concurrency model where readers never block writers and writers never block readers by maintaining multiple row versions. |
| **WAL** | Write-Ahead Logging | Durability invariant: log records describing a change must be flushed (`fsync`) to stable storage *before* dirty data pages are written. |
| **LSN** | Log Sequence Number | Monotonically increasing 64-bit byte offset in the PostgreSQL WAL stream (e.g., `0/16B4A80`). |
| **Binlog** | Binary Log (MySQL/MariaDB) | Ordered log of logical row/statement mutations used for replication and PITR (separate from InnoDB's physical redo log). |
| **GTID** | Global Transaction Identifier | Unique cluster-wide transaction ID in MariaDB/MySQL (`domain-server_id-seq`) simplifying replica failover. |
| **B+Tree** | Balanced Tree (Bayer & McCreight, 1972) | Page-oriented balanced search tree where keys reside in internal nodes and all data/tuple pointers reside in linked leaf pages. |
| **LSM-Tree** | Log-Structured Merge-Tree (O'Neil et al., 1996) | Write-optimized index buffering writes in memory (`MemTable`) and flushing immutable sorted runs (`SSTables`) compacted in background. |
| **PITR** | Point-in-Time Recovery | Restoring a physical base backup and replaying archived WAL/binlog segments up to a target timestamp, LSN, or transaction ID. |
| **XID** | Transaction ID | 32-bit (PostgreSQL) or 64-bit identifier assigned to mutating transactions for MVCC visibility. |

---

## 3. Fundamentals

### 3.1 The Relational Model & SQL Sublanguages
- **DDL (Data Definition Language)**: `CREATE`, `ALTER`, `DROP`, `TRUNCATE` (defines schema, constraints, indexes).
- **DML (Data Manipulation Language)**: `SELECT`, `INSERT`, `UPDATE`, `DELETE`, `MERGE`.
- **TCL (Transaction Control Language)**: `BEGIN`, `COMMIT`, `ROLLBACK`, `SAVEPOINT`.
- **DCL (Data Control Language)**: `GRANT`, `REVOKE`.

### 3.2 ACID Guarantees
- **Atomicity**: All operations in a transaction succeed (`COMMIT`) or none take effect (`ROLLBACK` / crash recovery via undo/WAL).
- **Consistency**: Transactions transition the database from one valid constraint-satisfying state to another (`PRIMARY KEY`, `FOREIGN KEY`, `CHECK`).
- **Isolation**: Concurrent transactions execute as if serialized, up to the configured isolation level.
- **Durability**: Once `COMMIT` returns success, data survives crashes via `fsync()` on the WAL/redo log.

### 3.3 Isolation Levels & Read Anomalies (ANSI SQL + Berenson et al.)

| Isolation Level | Dirty Read | Non-Repeatable Read | Phantom Read | Write Skew | Engine Default |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Read Uncommitted** | Possible (ANSI); N/A in PG | Possible | Possible | Possible | — |
| **Read Committed** | Prevented | Possible | Possible | Possible | **PostgreSQL default** |
| **Repeatable Read** | Prevented | Prevented | Prevented in PG (Snapshot); Possible in ANSI | Possible in PG (Snapshot) | **MariaDB/InnoDB default** |
| **Serializable** | Prevented | Prevented | Prevented | **Prevented** (SSI in PG / 2PL in InnoDB) | — |

*Note*: PostgreSQL maps `Read Uncommitted` to `Read Committed`. Its `Repeatable Read` uses Snapshot Isolation, preventing phantom reads, while `Serializable` adds **Serializable Snapshot Isolation (SSI)** using `SIREAD` predicate locks to detect dangerous rw-antidependency cycles.

### 3.4 B-Tree vs. LSM-Tree Indexes

| Property | B+Tree (PostgreSQL, InnoDB) | LSM-Tree (RocksDB, Cassandra, MyRocks) |
| :--- | :--- | :--- |
| **Write Path** | In-place random page update + WAL | Sequential append to WAL + RAM `MemTable` → immutable `SSTable` |
| **Read Path** | $O(\log_B N)$ tree traversal (3–4 page reads) | Check `MemTable` + Bloom filters + multiple `SSTable` levels |
| **Write Amplification** | Higher for random updates (full 8K/16K page dirtying) | Lower on initial write; background **compaction** rewrites SSTables |
| **Space Amplification** | Internal page fragmentation (~30% typical) | Temporary duplicates until compaction; high compression |
| **Best Workload** | Point lookups, range scans, OLTP mixed R/W | Write-heavy ingestion, time-series, append logs |

---

## 4. Architecture

### 4.1 PostgreSQL Process & Memory Architecture

```mermaid
flowchart TD
    CLI["Client (psql / App)"] -->|"TCP 5432 / Unix Socket"| PM["Postmaster (Supervisor Process)"]
    PM -->|"fork()"| BE["Backend Process (1 per connection)"]
    subgraph Shared Memory
        SB["Shared Buffers (8 KiB pages)"]
        WB["WAL Buffers"]
        CL["CLOG / Commit Log & Lock Tables"]
    end
    BE <--> SB
    BE --> WB
    BGW["Background Writer & Checkpointer"] -->|"Flush dirty pages"| DATA["PGDATA / base/ (Heap & B-Tree files)"]
    WALW["WAL Writer"] -->|"Sequential fsync()"| WAL["pg_wal/ (16 MiB segments)"]
    ARCH["Archiver"] -->|"archive_command / pgBackRest"| REPO["Backup Repository (S3 / NFS)"]
    WALS["WAL Sender"] -->|"Streaming Replication"| REP["Standby Replica"]
```

### 4.2 Streaming vs. Logical Replication
- **Physical (Streaming) Replication**: Replicates raw WAL byte-for-byte (`WAL Sender` → `WAL Receiver`). Replica is an exact physical clone (read-only Hot Standby). Supports synchronous (`synchronous_commit = on | remote_apply`) or asynchronous mode.
- **Logical Replication**: Decodes WAL into logical row changes (`INSERT`/`UPDATE`/`DELETE`) via a **Publication** (publisher) and **Subscription** (subscriber). Allows selective table replication, cross-major-version upgrades, and writable subscribers.

---

## 5. Internal Mechanisms

### 5.1 MVCC in PostgreSQL vs. MariaDB (InnoDB)
- **PostgreSQL (Append-Only Heap Tuples)**: Every row (`tuple`) stores `xmin` (creating XID) and `xmax` (deleting/updating XID). An `UPDATE` marks the old tuple's `xmax` and inserts a *new* tuple version in the heap. **Vacuum (`autovacuum`)** reclaims dead tuples and prevents **XID Wraparound** (since XIDs are 32-bit modulo $2^{32}$, `autovacuum` must freeze old tuples before 2 billion transactions elapse).
- **MariaDB InnoDB (Rollback Segments / Undo Logs)**: Updates modify the clustered index page *in place* and copy the prior version to an **Undo Log**. Readers reconstruct older snapshots by following undo pointers. No vacuum needed, but long-running transactions bloat the undo tablespace (`ibdata1` / `undo_001`).

### 5.2 Locking Hierarchy
1. **Row-level locks**: `FOR UPDATE`, `FOR SHARE` (stored in tuple headers in PG to avoid lock-table exhaustion; stored in lock hash table in InnoDB).
2. **Table-level locks**: `ACCESS SHARE` (`SELECT`), `ROW EXCLUSIVE` (`INSERT`/`UPDATE`/`DELETE`), `ACCESS EXCLUSIVE` (`ALTER TABLE`, `DROP TABLE`, `VACUUM FULL`—blocks everything, even `SELECT`!).
3. **Deadlocks**: Detected automatically via wait-for graph traversal (`deadlock_timeout = 1s` in PG); the engine aborts one victim transaction with `ERROR: deadlock detected`.

### 5.3 WAL, Checkpoints, and Crash Recovery
1. Client executes `UPDATE` → backend modifies page in `shared_buffers` and appends WAL record to `wal_buffers`.
2. Client executes `COMMIT` → `WAL Writer` flushes `wal_buffers` to `pg_wal/` via `fsync()`. `COMMIT` returns success.
3. Periodically (`checkpoint_timeout`, `max_wal_size`), the **Checkpointer** flushes all dirty pages from `shared_buffers` to `base/` datafiles and writes a `CHECKPOINT` record to WAL.
4. On crash, PostgreSQL starts from the last `CHECKPOINT` LSN in `pg_control` and replays WAL forward (**REDO**). Because `full_page_writes = on` logs the entire 8 KiB page on first modification after a checkpoint, **torn pages** (half-written 8 KiB PG pages on 4 KiB OS blocks) are cleanly healed.

---

## 6. Dependencies

| Component | PostgreSQL (Debian/Ubuntu \| RHEL-family) | MariaDB (Debian/Ubuntu \| RHEL-family) |
| :--- | :--- | :--- |
| **Packages** | `postgresql`, `postgresql-client`, `pgbackrest` \| `postgresql-server`, `pgbackrest` | `mariadb-server`, `mariadb-client`, `mariadb-backup` \| `mariadb-server`, `mariadb-backup` |
| **Systemd Unit** | `postgresql@16-main` (wrapper) \| `postgresql` | `mariadb.service` |
| **Default Port** | TCP `5432`, Unix `/var/run/postgresql/.s.PGSQL.5432` | TCP `3306`, Unix `/run/mysqld/mysqld.sock` |
| **Data Directory** | `/var/lib/postgresql/<ver>/main` \| `/var/lib/pgsql/data` | `/var/lib/mysql` |
| **Config Directory** | `/etc/postgresql/<ver>/main/` \| `/var/lib/pgsql/data/` | `/etc/mysql/mariadb.conf.d/` \| `/etc/my.cnf.d/` |
| **OS Dependencies** | SysV/POSIX shared memory (`/dev/shm`), `fsync`-capable FS (ext4/XFS), NTP/chrony (for PITR timestamps) | Same + `libaio` for InnoDB async I/O |

---

## 7. Command-Line Interface (13-Dimension Analysis)

### 7.1 `psql` — PostgreSQL Interactive Terminal
1. **Binary identity**: `/usr/bin/psql` (package `postgresql-client` / `postgresql`).
2. **Purpose**: Execute SQL queries, meta-commands (`\d`, `\l`, `\du`), and SQL scripts against PostgreSQL.
3. **Syntax grammar**: `psql [options] [dbname [username]]`
4. **Options**: `-h <host>`, `-p <port>`, `-U <user>`, `-d <db>`, `-c "<sql>"`, `-f <file.sql>`, `-v ON_ERROR_STOP=1`, `-X` (ignore `~/.psqlrc`), `-A -t` (unaligned tuples-only for scripting).
5. **Input**: Interactive TTY, `-c`, `-f`, `stdin`, `~/.pgpass`, env vars (`PGHOST`, `PGUSER`, `PGPASSWORD`, `PGSSLMODE`).
6. **Output**: Aligned tables on `stdout`; `stderr` for SQL errors/notices; `\pset format csv|json`.
7. **Side effects**: Mutates database state if DML/DDL executed; writes `~/.psql_history`.
8. **Permissions**: OS user for Unix peer auth, or DB role credentials.
9. **Exit status**: `0` normal; `1` fatal connection/internal error; `2` connection failed; `3` script error (with `ON_ERROR_STOP=1`).
10. **Verification**: `psql -c "SELECT version(), now();"` or `pg_isready`.
11. **Error diagnosis**: `"FATAL: Peer authentication failed for user \"postgres\""` → local Unix socket requires matching OS user (`sudo -u postgres psql`) or `scram-sha-256` over `-h 127.0.0.1`.
12. **Discovery**: `man 1 psql`, `\?` (meta-commands), `\h <SQL_CMD>` (SQL syntax help inside `psql`).
13. **Distro notes**: Debian wraps `psql` via `pg_wrapper` (`/usr/share/postgresql-common/pg_wrapper`) to support multi-version clusters.

### 7.2 `pg_basebackup` — Physical Base Backup Tool
1. **Binary identity**: `/usr/bin/pg_basebackup` (package `postgresql-client`).
2. **Purpose**: Take a consistent online physical copy of a running PostgreSQL cluster over the replication protocol.
3. **Syntax grammar**: `pg_basebackup [options] -D <target_dir>`
4. **Options**: `-h <host>`, `-U <rep_user>`, `-D /var/lib/pgsql/data`, `-F p|t` (plain/tar), `-X stream|fetch` (include WAL), `-R` (write `standby.signal` + `primary_conninfo` for replica setup), `-P` (progress), `-z` (gzip).
5. **Input**: Replication connection to primary; requires `pg_hba.conf` `replication` entry.
6. **Output**: Progress on `stderr`; backup files written to `-D`.
7. **Side effects**: Triggers checkpoint on primary (use `--checkpoint=fast` or default `spread`); streams WAL.
8. **Permissions**: OS write access to `-D`; DB role with `REPLICATION` attribute (or superuser).
9. **Exit status**: `0` success; `1` failure.
10. **Verification**: Check `backup_label` and `PG_VERSION` in `-D`, or start standby and check `pg_stat_replication` on primary.
11. **Error diagnosis**: `"requested WAL segment ... has already been removed"` → use `-X stream` (streams WAL concurrently) or replication slots (`-S <slot>`).
12. **Discovery**: `man 1 pg_basebackup`.
13. **Distro notes**: Identical upstream behavior; `pg_basebackup` binaries must match server major version.

### 7.3 `pgbackrest` — Enterprise Backup & PITR Manager
1. **Binary identity**: `/usr/bin/pgbackrest` (package `pgbackrest`).
2. **Purpose**: Perform parallel, compressed, checksummed full/differential/incremental backups, WAL archiving, and PITR to local/NFS/S3 repositories.
3. **Syntax grammar**: `pgbackrest --stanza=<name> [options] <command>`
   Commands: `stanza-create`, `check`, `backup`, `info`, `restore`, `archive-push`, `archive-get`.
4. **Options**: `--type=full|diff|incr`, `--delta` (restore only changed files), `--target="2026-11-29 10:15:00+00"`, `--target-action=promote`.
5. **Input**: `/etc/pgbackrest.conf` (or `/etc/pgbackrest/pgbackrest.conf`), `PGDATA`, WAL stream.
6. **Output**: `info` prints JSON (`--output=json`) or human summary of backup sets and WAL range.
7. **Side effects**: Writes backup manifests, compressed blocks, and WAL segments to repo; `restore` overwrites `PGDATA` (with `--delta`).
8. **Permissions**: Run as `postgres` OS user.
9. **Exit status**: `0` success; non-zero with specific error codes (e.g., `27` lock held, `42` archive timeout).
10. **Verification**: `pgbackrest --stanza=main check` and `pgbackrest --stanza=main info`.
11. **Error diagnosis**: `"WAL segment ... was not archived before timeout"` → check `archive_command` permissions, repo disk space, or network/S3 reachability.
12. **Discovery**: `pgbackrest help`, `https://pgbackrest.org/command.html`.
13. **Distro notes**: Config path is `/etc/pgbackrest.conf` (RHEL) or `/etc/pgbackrest/pgbackrest.conf` (Debian).

### 7.4 `mariadb-backup` — Hot Physical Backup for MariaDB
1. **Binary identity**: `/usr/bin/mariadb-backup` (formerly `mariabackup`, package `mariadb-backup`).
2. **Purpose**: Non-blocking hot physical backup of InnoDB tablespaces + binlog coordinates.
3. **Syntax grammar**: `mariadb-backup --backup --target-dir=<dir>` | `--prepare --target-dir=<dir>` | `--copy-back --target-dir=<dir>`.
4. **Options**: `--user=backup`, `--password=...`, `--incremental-basedir=<dir>`.
5. **Input**: `/etc/my.cnf`, running `mariadbd` data directory and redo log.
6. **Output**: Diagnostic log on `stderr`; `xtrabackup_binlog_info` records exact GTID/binlog position.
7. **Side effects**: `--prepare` applies redo log to make backup crash-consistent before restore.
8. **Permissions**: OS read on `/var/lib/mysql`; DB privileges `RELOAD, PROCESS, LOCK TABLES, BINLOG MONITOR`.
9. **Exit status**: `0` success (prints `completed OK!`); non-zero on error.
10. **Verification**: Inspect `xtrabackup_checkpoints` and `xtrabackup_binlog_info`.
11. **Error diagnosis**: `"InnoDB: Operating system error number 13"` → permission denied on `datadir`; run as `mysql` or `root`.
12. **Discovery**: `man 1 mariadb-backup`, `mariadb-backup --help`.
13. **Distro notes**: Symlinked as `mariabackup` on older releases; `mariadb-backup` is the canonical name in MariaDB 10.6+/11.x.

---

## 8. Configuration Language

### 8.1 `postgresql.conf`
- **Parser**: Flex/Bison parser in PostgreSQL postmaster (`guc-file.l`). Read at startup and reloaded on `SIGHUP` (`systemctl reload postgresql` or `SELECT pg_reload_conf();`).
- **Lexical & syntactic structure**: `parameter = value` (or space-separated); `#` comments; single-quoted strings (`'...'`); `include_dir = 'conf.d'` for modular drop-ins.
- **Data types**:
  - Booleans: `on`/`off`, `true`/`false`, `1`/`0`.
  - Memory/Size units: `128MB`, `4GB`, `64kB` (case-insensitive; binary 1024-based!).
  - Time units: `200ms`, `5s`, `10min`, `1h`.
  - Enums: `wal_level = replica`, `password_encryption = scram-sha-256`.
- **Scope & precedence**:
  1. `postgresql.conf` (base)
  2. `postgresql.auto.conf` (managed by `ALTER SYSTEM SET ...;`—**always overrides `postgresql.conf`**!)
  3. Per-database / per-role (`ALTER DATABASE ... SET`, `ALTER ROLE ... SET`)
  4. Per-session (`SET work_mem = '64MB';`)
- **Validation**: `SELECT name, error FROM pg_file_settings WHERE error IS NOT NULL;` or `postgres -C <param> -D $PGDATA`.
- **Error behavior**: Fatal syntax errors prevent startup; invalid values on `SIGHUP` reload are logged to `stderr`/log file and ignored (fail-open for reload).
- **Restart vs. Reload**: Parameters with `context = postmaster` (e.g., `shared_buffers`, `max_connections`, `wal_level`) require a **full restart**; `sighup` parameters (`work_mem`, `archive_command`, `log_min_duration_statement`) apply on reload.

### 8.2 `pg_hba.conf` (Host-Based Authentication)
- **Parser**: Line-oriented parser in postmaster; reloaded on `SIGHUP`.
- **Grammar (5–6 whitespace-separated fields)**:
  ```text
  # TYPE  DATABASE        USER            ADDRESS                 METHOD [OPTIONS]
  local   all             postgres                                peer
  hostssl appdb           appuser         10.10.30.0/24           scram-sha-256
  hostssl replication     replicator      10.10.30.12/32          scram-sha-256
  ```
- **Data types**:
  - `TYPE`: `local` (Unix socket), `host` (TCP plain or TLS), `hostssl` (TLS only), `hostnossl`.
  - `DATABASE` / `USER`: `all`, `sameuser`, `replication`, comma-separated names, or `@file`.
  - `ADDRESS`: IPv4/IPv6 CIDR (`10.10.30.0/24`, `::1/128`).
  - `METHOD`: `scram-sha-256` (recommended), `cert` (mutual TLS client cert), `peer` (local OS UID), `reject` (explicit deny), `trust` (**never in production**), `md5` (legacy/deprecated).
- **Precedence**: **First matching record wins!** If a connection matches line 3 and fails authentication, PostgreSQL **does not** fall through to line 4.
- **Validation**: `SELECT * FROM pg_hba_file_rules;` (shows parsed rules and any `error` column before or after reload).
- **Error behavior**: Malformed lines are flagged in `pg_hba_file_rules`; connections matching no rule fail closed with `no pg_hba.conf entry for host ...`.

---

## 9. Installation and Implementation

### 9.1 PostgreSQL 16 + Streaming Replication + `pgBackRest` (Manual Setup)

**Debian / Ubuntu**:
```bash
sudo apt-get update && sudo apt-get install -y postgresql pgbackrest
# Cluster auto-initialized at /var/lib/postgresql/16/main; config at /etc/postgresql/16/main/
```
**RHEL / Rocky / AlmaLinux**:
```bash
sudo dnf install -y postgresql-server pgbackrest
sudo postgresql-setup --initdb
sudo systemctl enable --now postgresql
```

1. **Configure Primary (`postgresql.conf`)**:
```ini
listen_addresses = '0.0.0.0'
password_encryption = scram-sha-256
wal_level = replica
archive_mode = on
archive_command = 'pgbackrest --stanza=main archive-push %p'
max_wal_senders = 5
wal_keep_size = 512MB
ssl = on
```
2. **Create replication role & configure `pg_hba.conf`**:
```sql
CREATE ROLE replicator WITH REPLICATION LOGIN PASSWORD 'StrongRepPassword!';
```
Add to `pg_hba.conf`:
```text
hostssl replication replicator 10.10.30.12/32 scram-sha-256
```
3. **Initialize Standby (`10.10.30.12`)**:
```bash
sudo systemctl stop postgresql
sudo -u postgres rm -rf /var/lib/postgresql/16/main/*   # RHEL: /var/lib/pgsql/data/*
sudo -u postgres pg_basebackup -h 10.10.30.11 -U replicator -D /var/lib/postgresql/16/main -Fp -Xs -P -R
sudo systemctl start postgresql
```
4. **Configure `pgBackRest` (`/etc/pgbackrest/pgbackrest.conf`)**:
```ini
[global]
repo1-path=/var/lib/pgbackrest
repo1-retention-full=2
process-max=2

[main]
pg1-path=/var/lib/postgresql/16/main
```
Run `sudo -u postgres pgbackrest --stanza=main stanza-create && sudo -u postgres pgbackrest --stanza=main check && sudo -u postgres pgbackrest --stanza=main backup --type=full`.

---

## 10. Verification and Validation

| Check | Command | Healthy Output |
| :--- | :--- | :--- |
| **Service & Port** | `pg_isready -h 127.0.0.1 -p 5432` | `127.0.0.1:5432 - accepting connections` |
| **Config Audit** | `SELECT name, error FROM pg_file_settings WHERE error IS NOT NULL;` | `0 rows` |
| **HBA Audit** | `SELECT line_number, type, database, auth_method, error FROM pg_hba_file_rules;` | `error` column empty on all lines |
| **Replication** | `SELECT client_addr, state, sync_state, pg_wal_lsn_diff(pg_current_wal_lsn(), replay_lsn) AS lag_bytes FROM pg_stat_replication;` | `state = streaming`, `lag_bytes` near `0` |
| **Replica Status** | `SELECT pg_is_in_recovery(), pg_last_wal_replay_lsn();` (on standby) | `pg_is_in_recovery = t` |
| **Backup/Archive** | `sudo -u postgres pgbackrest --stanza=main check` | `INFO: check command end: completed successfully` |

---

## 11. Troubleshooting

### 10-Step Structured Database Diagnostic Method
1. **Check process & socket**: `systemctl status postgresql`, `ss -tulpn | grep 5432`.
2. **Read database error logs**: `/var/log/postgresql/postgresql-16-main.log` (Debian) or `/var/lib/pgsql/data/log/` (RHEL).
3. **Test connectivity & auth**: `pg_isready`, `psql -h <ip> -U <user> -d <db>` (distinguish TCP/firewall vs. `pg_hba.conf` vs. password).
4. **Check disk & inode space**: `df -h`, `df -i` (full `pg_wal` or `PGDATA` causes immediate `PANIC: could not write to file`).
5. **Inspect active queries & locks**:
   ```sql
   SELECT pid, state, wait_event_type, wait_event, now() - query_start AS duration, left(query, 80)
   FROM pg_stat_activity WHERE state != 'idle' ORDER BY duration DESC;
   ```
6. **Identify blocking chains**: `SELECT pid, pg_blocking_pids(pid), query FROM pg_stat_activity WHERE cardinality(pg_blocking_pids(pid)) > 0;`
7. **Check replication lag & slots**: `pg_stat_replication` and `pg_replication_slots` (an inactive replication slot prevents WAL recycling and fills disk!).
8. **Check autovacuum & bloat**: `SELECT relname, n_dead_tup, last_autovacuum FROM pg_stat_user_tables ORDER BY n_dead_tup DESC LIMIT 10;`
9. **Analyze query plans**: `EXPLAIN (ANALYZE, BUFFERS) SELECT ...;` (look for `Seq Scan` on large tables, huge `actual rows` vs `rows` estimate → run `ANALYZE`).
10. **Verify backup/archive health**: `SELECT * FROM pg_stat_archiver;` (`failed_count`, `last_failed_wal`).

### Common Failure Modes
- **Inactive Replication Slot Filling `pg_wal/`**: A disconnected replica with a persistent slot holds WAL indefinitely until `PGDATA` hits 100% and PostgreSQL panics. Fix: set `max_slot_wal_keep_size` (PG 13+) and drop dead slots via `SELECT pg_drop_replication_slot('slot_name');`.
- **Connection Exhaustion (`FATAL: sorry, too many clients already`)**: Application lacks a connection pooler. Fix: deploy **PgBouncer** in `transaction` pooling mode rather than blindly raising `max_connections` (each PG backend consumes ~5–10 MB RAM + lock-table contention).

---

## 12. Security

- **Authentication**: Enforce `scram-sha-256` (RFC 5802 / salted challenge-response) or `cert` (mTLS) in `pg_hba.conf`. Never use `trust` or unencrypted `password`.
- **Transport Encryption**: Set `ssl = on`, `ssl_min_protocol_version = 'TLSv1.2'`, and use `hostssl` in `pg_hba.conf` so plaintext TCP connections are rejected.
- **Role Separation (Least Privilege)**: Applications must never connect as `postgres` (superuser). Create an **owner role** (for migrations) and a **runtime role** (`SELECT, INSERT, UPDATE, DELETE` only). Revoke `CREATE` on `public` schema (default in PG 15+).
- **SQL Injection Prevention**: Use parameterized queries / prepared statements exclusively—never string-concatenate user input into SQL.
- **Audit Logging**: Enable `pgaudit` extension or configure `log_statement = 'ddl'`, `log_connections = on`, `log_disconnections = on`.

---

## 13. Advanced Engineering

- **Memory Sizing (PostgreSQL)**:
  - `shared_buffers`: Start at **25% of total RAM** (OS page cache holds the rest; avoid >40% to prevent double-buffering overhead).
  - `effective_cache_size`: Set to **50–75% of total RAM** (planner hint only; tells optimizer how much OS + PG cache is likely warm).
  - `work_mem`: Per-sort/hash-node memory (not per-connection!). Keep modest (`16MB`–`64MB`) because a single complex query with 4 sorts across 100 connections can allocate $4 \times 100 \times \text{work\_mem}$.
- **Connection Pooling (`PgBouncer`)**: Multiplexes thousands of short-lived client connections onto a small pool (e.g., `2 × CPU cores` to `4 × CPU cores`) of backend PostgreSQL processes, slashing context-switch and snapshot overhead.
- **High Availability & Split-Brain Prevention**: Streaming replication alone does **not** provide automatic failover. Production HA requires a consensus-backed orchestrator (**Patroni** + `etcd`/`Consul`) using distributed leader locks and **watchdog/STONITH** so two nodes never accept writes simultaneously (split-brain).

---

## 14. Practical Laboratories

### Lab I2.1: PostgreSQL Streaming Replication & Point-in-Time Recovery (PITR)
1. **Learning Objective**: Configure physical streaming replication, perform a `pgBackRest` backup, inject an accidental `DROP TABLE`, and recover to the exact second before the drop.
2. **Required Knowledge**: Sections 3–10 of this module.
3. **Required Environment**: 2 VMs (`pg-primary` `10.10.30.11`, `pg-standby` `10.10.30.12`).
4. **Topology**: `pg-primary` (TCP 5432) → streaming WAL → `pg-standby`; `pg-primary` archives WAL to `/var/lib/pgbackrest`.
5. **Addressing**: `10.10.30.11` (primary), `10.10.30.12` (standby).
6. **Initial Conditions**: PostgreSQL 16 and `pgbackrest` installed on both nodes.
7. **Tasks**:
   - Configure `pg-primary` with `wal_level = replica`, `archive_mode = on`, and `pgBackRest` stanza `main`.
   - Take a full backup (`pgbackrest --stanza=main backup --type=full`).
   - Initialize `pg-standby` via `pg_basebackup -R` and verify streaming in `pg_stat_replication`.
   - Create table `orders (id int, amount numeric)`, insert 100 rows, note timestamp `T1 = now()`, wait 5s, run `DROP TABLE orders;`.
   - Stop PostgreSQL on `pg-primary`, run `pgbackrest --stanza=main --delta --type=time --target="<T1>" --target-action=promote restore`, start PostgreSQL, and verify `orders` is restored.
8. **Expected Behavior**: `orders` with 100 rows is present after PITR promotion.
9. **Verification**: `SELECT count(*) FROM orders;` returns `100`; `pg_is_in_recovery()` returns `f`.
10. **Failure Injection**: Misorder `pg_hba.conf` by placing `host all all 10.10.30.0/24 reject` above the `replicator` line, reload, and restart standby.
11. **Systematic Troubleshooting**: Inspect `pg-standby` logs (`FATAL: pg_hba.conf rejects connection for host "10.10.30.12", user "replicator"`), query `pg_hba_file_rules` on primary, fix rule order, reload.
12. **Cleanup**: Stop services, remove test stanza or snapshot VMs back to clean state.
13. **Further Experiments**: Test `synchronous_commit = remote_apply` and measure write latency impact when `tc netem delay 20ms` is injected on `pg-standby`.

---

## 15. Assessment (Competency Levels 1–5)

| Level | Assessment Task | Pass Criteria |
| :--- | :--- | :--- |
| **Level 1 (Foundations)** | Explain ACID, MVCC (PostgreSQL `xmin`/`xmax` vs. InnoDB undo logs), and why B+Trees differ from LSM-Trees for write-heavy workloads. | Clear, accurate mechanistic explanation of tuple visibility, autovacuum, and write/compaction trade-offs. |
| **Level 2 (Practitioner)** | Using `psql` and `man`, create a least-privilege application role, configure `pg_hba.conf` for `scram-sha-256` over TLS (`hostssl`), and verify via `pg_hba_file_rules`. | Non-superuser role, `hostssl` enforced, zero `error` in `pg_hba_file_rules`. |
| **Level 3 (Systems Engineer)** | Deploy PostgreSQL streaming replication between two nodes, take a `pgBackRest` backup, and prove replication lag is `< 1 MB` via `pg_stat_replication`. | Working streaming replica, verified backup `info`, SQL lag proof. |
| **Level 4 (Senior Engineer)** | Diagnose and resolve: (a) disk full in `pg_wal` caused by an orphaned replication slot, (b) `pg_hba.conf` precedence bug, and (c) table lock contention blocking writes. | Evidence from `pg_replication_slots`, `pg_hba_file_rules`, and `pg_blocking_pids()`, plus clean remediation. |
| **Level 5 (Principal Architect)** | Design an HA PostgreSQL architecture for a financial OLTP system requiring `RPO = 0`, `RTO < 30s`, and 5,000 concurrent app connections. | Defensible design specifying Patroni + etcd + watchdog, synchronous replication, PgBouncer transaction pooling, and off-site PITR. |

---

## 16. References

1. Codd, E. F. (1970). *A Relational Model of Data for Large Shared Data Banks*. Communications of the ACM, 13(6), 377–387.
2. Berenson, H., et al. (1995). *A Critique of ANSI SQL Isolation Levels*. ACM SIGMOD Record, 24(2), 1–10.
3. O'Neil, P., Cheng, E., Gawlick, D., & O'Neil, E. (1996). *The Log-Structured Merge-Tree (LSM-Tree)*. Acta Informatica, 33(4), 351–385.
4. **PostgreSQL Official Documentation**: *Server Configuration*, *Client Authentication (`pg_hba.conf`)*, *Concurrency Control (MVCC)*, *Write-Ahead Logging (WAL)*, *Continuous Archiving and Point-in-Time Recovery (PITR)* — `https://www.postgresql.org/docs/current/`
5. **pgBackRest Official User Guide**: `https://pgbackrest.org/user-guide.html`
6. **MariaDB Knowledge Base**: *InnoDB*, *Binary Log*, *Replication*, *Mariabackup* — `https://mariadb.com/kb/en/documentation/`
7. **RFC 5802**: *Salted Challenge Response Authentication Mechanism (SCRAM)* (IETF, 2010).
8. **Linux Man-Pages**: `psql(1)`, `pg_basebackup(1)`, `pg_ctl(1)`, `pg_isready(1)`, `mariadb-backup(1)`.
