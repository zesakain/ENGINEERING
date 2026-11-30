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

## 2. Database Architecture and Transaction Mechanics
Relational database management systems guarantee structural integrity and isolation through foundational computer science mechanisms:
- **Relational Data Model**: Conceived by E. F. Codd (1970, IBM). Entities and relationships are represented as mathematical relations (tables) composed of typed tuples (rows) and attributes (columns), queried via declarative relational algebra rather than physical disk offset pointers.
- **Structured Query Language (`SQL`)**: An ISO/IEC standard language divided into operational sublanguages: Data Definition (`DDL`), Data Manipulation (`DML`), Data Control (`DCL`), and Transaction Control (`TCL`).
- **ACID Transaction Guarantees**: Formulated by Haerder and Reuter (1983). **Atomicity** ensures all-or-nothing execution; **Consistency** preserves declared schema constraints; **Isolation** guarantees that concurrent transactions execute as if strictly serial; **Durability** guarantees committed mutations survive subsequent system crashes or power failures.
- **Multi-Version Concurrency Control (`MVCC`)**: A non-locking concurrency architecture. Instead of acquiring exclusive table or row locks during reads, the database preserves multiple historical row versions tagged with transaction identifiers (`XID`). Readers never block mutating writers, and writers never block concurrent readers.
- **Write-Ahead Logging (`WAL`)**: The fundamental durability invariant in database engines. Before any dirty in-memory data page is flushed to the table tablespace, the delta log entry describing the mutation must be forced to disk via `fsync()` into an append-only WAL segment. Progress is tracked via 64-bit monotonically increasing Log Sequence Numbers (`LSN`).
- **Binary Logging and Replication (`binlog` & `GTID`)**: In MySQL/MariaDB architectures, the binary log records logical statement or row modifications for cross-node replication and recovery, separate from InnoDB's internal physical redo logs. Global Transaction Identifiers (`GTID`) assign cluster-unique IDs (`domain-server_id-seq`) allowing seamless replica failover without manual log coordinate calculation.
- **Index Data Structures ($B^+$-Tree vs. LSM-Tree)**: Read-optimized database engines structure indexes as balanced, page-oriented $B^+$-Trees where internal nodes route searches and linked leaf nodes store row pointers. Write-heavy systems employ Log-Structured Merge-Trees (`LSM-Tree`), absorbing inserts into an in-memory `MemTable` and flushing sorted immutable runs (`SSTables`) compacted asynchronously.
- **Point-in-Time Recovery (`PITR`)**: A disaster recovery procedure that restores a consistent physical base backup and continuously replays archived WAL or binlog stream segments up to an exact microsecond timestamp, LSN, or transaction boundary, recovering the database from catastrophic operational errors.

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

Why do databases offer multiple isolation levels instead of always running `Serializable`? Because **stricter isolation costs concurrency and latency**. Understanding *which* anomaly each level permits is essential for preventing subtle financial and inventory bugs:

1. **Dirty Read**: Transaction $T_2$ reads uncommitted data written by $T_1$, which later rolls back.
2. **Non-Repeatable Read**: $T_1$ reads row $R$, $T_2$ commits an `UPDATE` to $R$, and $T_1$ re-reads $R$ seeing a different value within the same transaction.
3. **Phantom Read**: $T_1$ runs `SELECT ... WHERE dept = 'eng'` (gets 5 rows), $T_2$ commits an `INSERT` into `eng`, and $T_1$ re-runs the query seeing 6 rows.
4. **Write Skew (Snapshot Isolation Anomaly)**: Suppose two doctors (Alice and Bob) are on call, and a rule requires at least 1 doctor on call. Both concurrently read `count(*) = 2`, both decide it is safe to go off-call, and Alice updates `Alice` while Bob updates `Bob`. Because they modify **disjoint rows**, Snapshot Isolation (`Repeatable Read` in PostgreSQL) sees no write-write conflict and commits both—leaving **0 doctors on call**!

| Isolation Level | Dirty Read | Non-Repeatable Read | Phantom Read | Write Skew | Engine Default |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Read Uncommitted** | Possible (ANSI); N/A in PG | Possible | Possible | Possible | — |
| **Read Committed** | Prevented | Possible | Possible | Possible | **PostgreSQL default** |
| **Repeatable Read** | Prevented | Prevented | Prevented in PG (Snapshot); Possible in ANSI | Possible in PG (Snapshot) | **MariaDB/InnoDB default** |
| **Serializable** | Prevented | Prevented | Prevented | **Prevented** (SSI in PG / 2PL in InnoDB) | — |

*Engine Implementation*: PostgreSQL maps `Read Uncommitted` to `Read Committed`. Its `Repeatable Read` uses Snapshot Isolation (a transaction sees a frozen snapshot as of its first query), preventing phantom reads, while `Serializable` adds **Serializable Snapshot Isolation (SSI)** using `SIREAD` predicate locks to detect dangerous rw-antidependency cycles and abort one transaction (`SQLSTATE 40001`).

### 3.4 B+Tree vs. LSM-Tree Indexes (Algorithmic & RUM Trade-Offs)

Storage engines navigate the **RUM Conjecture**: you can optimize at most two of **Read**, **Update/Write**, and **Memory/Space** amplification.

1. **B+Tree (PostgreSQL, InnoDB)**:
   - **Structure**: Balanced $M$-ary tree of fixed-size pages (8 KiB in PG, 16 KiB in InnoDB). Internal nodes store routing keys; leaf nodes store tuple pointers (or clustered rows) linked doubly for range scans.
   - **Read Amplification (RA)**: With page size 8 KiB and ~16B per key+pointer, fanout $F \approx 500$. A 3-level tree indexes $500^3 = 125\text{ million}$ keys—so any point lookup takes at most **3–4 page reads** ($O(\log_F N)$).
   - **Write Amplification (WA)**: Updating a single 100-byte row dirties an entire 8 KiB leaf page (plus WAL record + full-page image after checkpoint), yielding **WA $\approx 8192 / 100 \approx 82\times$** random I/O.
2. **LSM-Tree (RocksDB, Cassandra, MyRocks)**:
   - **Structure**: Writes append sequentially to a WAL and insert into an in-memory sorted structure (**MemTable**, e.g., SkipList). When full, the MemTable flushes as an immutable **SSTable** (Sorted String Table) at Level 0 ($L_0$). Background **compaction** merge-sorts $L_i$ into $L_{i+1}$ (each level $T\times$ larger, typically $T = 10$).
   - **Write Amplification**: Initial writes are purely sequential ($1\times$). Over its lifetime, each key is rewritten during compaction across $L$ levels, giving $\text{WA} = O(T \cdot L)$ sequential I/O—far faster on SSDs/HDDs than random 8 KiB page overwrites.
   - **Read Amplification & Bloom Filters**: A point lookup may need to check the MemTable, all $L_0$ SSTables (overlapping ranges), and 1 SSTable per level $L_1 \dots L_k$. To avoid unnecessary disk seeks, each SSTable attaches an in-memory **Bloom filter**. With $m/n = 10$ bits per key and $k = 7$ hash functions, the false-positive probability is $p \approx (1 - e^{-kn/m})^k \approx 0.82\%$, eliminating >99% of negative disk reads.

| Property | B+Tree (PostgreSQL, InnoDB) | LSM-Tree (RocksDB, Cassandra, MyRocks) |
| :--- | :--- | :--- |
| **Write Path** | In-place random page update + WAL | Sequential append to WAL + RAM `MemTable` → immutable `SSTable` |
| **Read Path** | $O(\log_F N)$ tree traversal (3–4 page reads) | Check `MemTable` + Bloom filters + multiple `SSTable` levels |
| **Write Amplification** | High for random updates (full 8K/16K page dirtying) | Lower on initial write; background **compaction** rewrites SSTables |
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

### 4.2 Streaming vs. Logical Replication (Sync vs. Async Trade-Offs)
- **Physical (Streaming) Replication**: Replicates raw WAL byte-for-byte (`WAL Sender` → `WAL Receiver`). The replica is an exact physical clone (read-only Hot Standby).
- **Logical Replication**: Decodes WAL into logical row changes (`INSERT`/`UPDATE`/`DELETE`) via a **Publication** (publisher) and **Subscription** (subscriber), enabling selective table replication, cross-major-version upgrades, and writable subscribers.

**Synchronous vs. Asynchronous Commit Latency & Durability**:
In PostgreSQL, `synchronous_commit` controls when `COMMIT` returns success to the client:

| Mode | Primary `fsync` | Standby Action Required Before `COMMIT` Returns | RPO (Data Loss on Primary Crash) | Commit Latency $L_{\text{commit}}$ |
| :--- | :--- | :--- | :--- | :--- |
| `off` | Async (up to `3 × wal_writer_delay`) | None | Up to ~600 ms of WAL | Lowest ($L_{\text{RAM}}$) |
| `local` | `fsync` local WAL | None | 0 on OS crash; >0 on disk loss | $L_{\text{local fsync}}$ |
| `remote_write` | `fsync` local WAL | Standby OS `write()` (page cache, no `fsync`) | 0 unless simultaneous dual power loss | $L_{\text{local}} + \text{RTT}_{\text{net}}$ |
| `on` | `fsync` local WAL | Standby receives + `fsync`s WAL to disk | **0 (Zero data loss)** | $L_{\text{local}} + \text{RTT}_{\text{net}} + L_{\text{rep fsync}}$ |
| `remote_apply` | `fsync` local WAL | Standby `fsync`s + **replays** WAL (visible to reads) | **0** + read-your-writes on standby | $L_{\text{local}} + \text{RTT}_{\text{net}} + L_{\text{replay}}$ |

*CAP / Availability Trade-Off*: With `synchronous_commit = on` and a single synchronous standby, if that standby crashes or suffers a network partition, **all writes on the primary block indefinitely** until the standby returns! Production `RPO = 0` clusters mitigate this by configuring multiple standbys with quorum sync (`synchronous_standby_names = 'ANY 1 (stby1, stby2)'`).

---

## 5. Internal Mechanisms

### 5.1 MVCC, Vacuum, and 32-Bit XID Wraparound

To let readers never block writers and writers never block readers, databases maintain multiple versions of each row—but PostgreSQL and MariaDB/InnoDB implement this in opposite ways:

1. **PostgreSQL (Append-Only Heap Tuples + `autovacuum`)**:
   - Every row version (**tuple**) carries a 23-byte header containing `xmin` (the XID that inserted it), `xmax` (the XID that deleted/updated it, or `0` if live), and `ctid` (physical `(page, offset)` pointer).
   - An `UPDATE` **never modifies the old tuple's data in place**: it stamps `xmax = current_xid` on the old tuple and inserts a *brand-new* tuple into the heap (with `HOT`—Heap-Only Tuple—optimization avoiding index writes if no indexed column changed and free space exists on the same 8 KiB page).
   - **Dead Tuple Bloat & `VACUUM`**: Once no active transaction snapshot can see the old `xmax`, the old tuple is dead. `autovacuum` scans pages, marks dead space reusable in the Free Space Map (FSM), and updates the Visibility Map (VM) so Index-Only Scans can skip heap fetches. (Note: standard `VACUUM` frees space *inside* the table for future inserts; only `VACUUM FULL` rewrites the table to shrink OS disk usage, at the cost of an `ACCESS EXCLUSIVE` lock).
   - **32-Bit XID Wraparound**: PostgreSQL XIDs are 32-bit unsigned integers modulo $2^{32}$ ($\approx 4.29 \times 10^9$). Visibility uses **modular arithmetic**: $2^{31}$ ($\approx 2.14\text{ billion}$) XIDs behind the current XID are "in the past" (visible), and $2^{31}$ ahead are "in the future" (invisible). If a table's oldest unfrozen `xmin` falls more than $2^{31}$ transactions behind, **it suddenly wraps into the future and all historical rows vanish!**
     - *Prevention*: `autovacuum` marks old tuples with a special `FROZEN` bit (`age(relfrozenxid) > autovacuum_freeze_max_age`, default 200M). If `autovacuum` falls behind (e.g., blocked by long-running idle transactions or disabled), at $2^{31} - 3\times 10^6$ XIDs remaining, PostgreSQL **refuses all new writes** (`ERROR: database is not accepting commands to avoid wraparound data loss`) and requires single-user `VACUUM FREEZE`.
2. **MariaDB InnoDB (In-Place Clustered Index + Undo Logs)**:
   - Updates modify the clustered index page *in place* and copy the prior column values into a **Rollback Segment (Undo Log)**. Readers reconstruct older snapshots by following undo pointers. No `VACUUM` is needed, but long-running transactions prevent undo log purging, bloating `ibdata1` / `undo_001`.

### 5.2 Locking Hierarchy
1. **Row-level locks**: `FOR UPDATE`, `FOR SHARE` (stored in tuple headers in PG to avoid lock-table exhaustion; stored in lock hash table in InnoDB).
2. **Table-level locks**: `ACCESS SHARE` (`SELECT`), `ROW EXCLUSIVE` (`INSERT`/`UPDATE`/`DELETE`), `ACCESS EXCLUSIVE` (`ALTER TABLE`, `DROP TABLE`, `VACUUM FULL`—blocks everything, even `SELECT`!).
3. **Deadlocks**: Detected automatically via wait-for graph traversal (`deadlock_timeout = 1s` in PG); the engine aborts one victim transaction with `ERROR: deadlock detected`.

### 5.3 WAL, Checkpoints, and Torn-Page Healing
1. Client executes `UPDATE` → backend modifies page in `shared_buffers` and appends WAL record to `wal_buffers`.
2. Client executes `COMMIT` → `WAL Writer` flushes `wal_buffers` to `pg_wal/` via `fsync()`. `COMMIT` returns success.
3. Periodically (`checkpoint_timeout`, `max_wal_size`), the **Checkpointer** flushes all dirty pages from `shared_buffers` to `base/` datafiles and writes a `CHECKPOINT` record to WAL.
4. On crash, PostgreSQL starts from the last `CHECKPOINT` LSN in `pg_control` and replays WAL forward (**REDO**). Because PostgreSQL pages are **8 KiB** while OS/disk blocks are **4 KiB**, a power failure during a background write can leave half a page new and half old (**torn page**). With `full_page_writes = on`, PostgreSQL logs the *entire* 8 KiB page image to WAL on its first modification after every checkpoint, allowing crash recovery to overwrite and heal any torn page cleanly.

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

## 7. Command-Line Interface

Sections 7.1–7.4 provide the **13-dimension quick reference** for core database tools. Sections 7.5–7.6 provide **full 10-part Command Pedagogy** for `psql` and `pg_basebackup`.

### 7.1 `psql` — PostgreSQL Interactive Terminal (13-Dimension Quick Reference)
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

### 7.2 `pg_basebackup` — Physical Base Backup Tool (13-Dimension Quick Reference)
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

### 7.3 `pgbackrest` — Enterprise Backup & PITR Manager (13-Dimension Quick Reference)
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

### 7.4 `mariadb-backup` — Hot Physical Backup for MariaDB (13-Dimension Quick Reference)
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

### 7.5 Command Pedagogy: `psql`

- **A. Problem & Motivation**: Database administration, schema migrations, and incident diagnostics require a deterministic, scriptable client that speaks the PostgreSQL wire protocol directly—supporting both interactive inspection (`\d+`, `\x`, `\watch`) and non-interactive CI/CD migration pipelines with strict error-stop semantics.
- **B. Command Identity**: `/usr/bin/psql` (`postgresql-client` on Debian/Ubuntu; `postgresql` on RHEL). Note: on Debian/Ubuntu, `/usr/bin/psql` is a symlink to `pg_wrapper`, which selects the client binary matching the target cluster version.
- **C. Syntax Grammar**: `psql [option...] [dbname [username]]` (or libpq URI: `psql "postgresql://user@host:5432/db?sslmode=verify-full"`).
- **D. Token-by-Token Explanation of a Real Command**:
  ```bash
  psql -X -h 10.10.30.11 -p 5432 -U appuser -d appdb -v ON_ERROR_STOP=1 -1 -f /opt/migrations/004_idx.sql
  ```
  - `-X`: Ignores `~/.psqlrc` so user-local formatting aliases never break automated scripts.
  - `-h 10.10.30.11 -p 5432`: Connects via TCP (triggering `host`/`hostssl` rules in `pg_hba.conf`, rather than Unix socket `local` rules).
  - `-U appuser -d appdb`: Authenticates as role `appuser` into database `appdb`.
  - `-v ON_ERROR_STOP=1`: Sets `psql` variable `ON_ERROR_STOP` so any SQL error immediately aborts the script and returns exit code `3` (without this, `psql` prints the error and *keeps executing subsequent statements*!).
  - `-1` (`--single-transaction`): Wraps the entire `-f` file in `BEGIN; ... COMMIT;` so a failure midway rolls back cleanly.
  - `-f /opt/migrations/004_idx.sql`: Reads SQL statements from file.
- **E. Engineering Decision Analysis**: Why `-X -v ON_ERROR_STOP=1` in automation? Default `psql` is designed for interactive humans: it continues past errors in scripts and exits `0` on the last statement's success! Always pair `-v ON_ERROR_STOP=1` with `-X` in CI/CD.
- **F. Input/Output Semantics**: Reads SQL or backslash meta-commands (`\dt`, `\di+`, `\conninfo`, `\timing on`). Password is read from `PGPASSWORD`, `~/.pgpass` (`0600`), or interactive prompt—never pass passwords on CLI flags (visible in `ps aux`).
- **G. Reproducible Execution & Observation**:
  ```bash
  sudo -u postgres psql -c "\conninfo"
  # Output: You are connected to database "postgres" as user "postgres" via socket in "/var/run/postgresql" at port "5432".
  ```
- **H. Variations & Counterexamples**:
  - *Machine-parsable output*: `psql -X -A -t -c "SELECT count(*) FROM pg_stat_activity;"` (`-A` unaligned, `-t` tuples-only—no headers or row count footer).
  - *Counterexample*: Running `psql -U postgres` as non-root Linux user `alice` over local socket fails with `Peer authentication failed`, because `local` defaults to `peer` (OS UID must equal DB role). Use `sudo -u postgres psql` or `-h 127.0.0.1`.
- **I. Verification & Troubleshooting**: Exit `2` = TCP/socket/auth failure; Exit `3` = SQL error under `ON_ERROR_STOP=1`. Use `PGSSLMODE=require` or `verify-full` to enforce TLS client-side.
- **J. Discovery & Transfer**: `man 1 psql`, `\?` (meta-commands), `\h ALTER SYSTEM` (SQL grammar).

---

### 7.6 Command Pedagogy: `pg_basebackup`

- **A. Problem & Motivation**: You cannot back up or clone a running PostgreSQL server with `cp -r` or `rsync` alone, because datafiles are mutated continuously in `shared_buffers` and on disk—copying mid-write produces torn, inconsistent pages. `pg_basebackup` uses PostgreSQL's physical replication protocol (`START_BACKUP` / `STOP_BACKUP`) to stream a consistent base copy *plus* all WAL generated during the copy.
- **B. Command Identity**: `/usr/bin/pg_basebackup` (`postgresql-client` / `postgresql`).
- **C. Syntax Grammar**: `pg_basebackup [options] -D <target_directory>`
- **D. Token-by-Token Explanation of a Real Command**:
  ```bash
  sudo -u postgres pg_basebackup -h 10.10.30.11 -U replicator -D /var/lib/postgresql/16/main -Fp -Xs -P -R -c fast
  ```
  - `sudo -u postgres`: Ensures all restored files are owned by `postgres:postgres` with `0700`/`0600` permissions.
  - `-h 10.10.30.11 -U replicator`: Connects to the primary's replication pseudo-database (`pg_hba.conf` must allow `replication`).
  - `-D /var/lib/postgresql/16/main`: Destination `PGDATA` (must be empty).
  - `-Fp`: Plain format (writes raw directory tree ready to boot, vs `-Ft` tar format for archives).
  - `-Xs`: **Stream WAL** in parallel via a second connection while base files copy (critical so the primary does not recycle needed WAL before the backup finishes).
  - `-P`: Prints live progress (`KB/s`, percentage) to `stderr`.
  - `-R`: Automatically writes `standby.signal` and appends `primary_conninfo` to `postgresql.auto.conf`, turning the copy into a ready-to-start Hot Standby.
  - `-c fast`: Triggers an immediate checkpoint on the primary instead of spreading I/O over `checkpoint_completion_target`.
- **E. Engineering Decision Analysis**: Why `-Xs` (`stream`) instead of `-Xf` (`fetch`) or `-Xn` (`none`)? With `-Xf`, the primary might recycle old WAL segments during a multi-hour backup unless `wal_keep_size` is huge, causing backup failure at the end. `-Xs` streams WAL continuously as it is generated.
- **F. Input/Output Semantics**: Streams `BASE_BACKUP` tar/file chunks over TCP 5432; writes `backup_label` (recording the exact `START WAL LOCATION` LSN) and `PG_VERSION` into `-D`.
- **G. Reproducible Execution & Observation**: Run on standby after emptying `PGDATA`, then start `postgresql` and check `SELECT * FROM pg_stat_replication;` on primary.
- **H. Variations & Counterexamples**:
  - *Counterexample*: Omitting `-R` when building a replica causes the new node to boot as an **independent primary** (divergent timeline / split-brain) instead of entering recovery!
  - *Replication slot pinning*: Add `-S standby1 -C` to create and use a physical replication slot so WAL is guaranteed retained.
- **I. Verification & Troubleshooting**: Confirm `standby.signal` exists in `-D` and `pg_is_in_recovery()` returns `t` after startup.
- **J. Discovery & Transfer**: `man 1 pg_basebackup`.

---

## 8. Configuration Language

### 8.1 `postgresql.conf`

#### Character-Level & Lexical Mechanics
- **Parser**: Flex/Bison lexer/parser (`guc-file.l`) inside the postmaster process.
- **Syntax**: `parameter = value` (the `=` is optional; whitespace also separates key and value).
- **Comments**: `#` starts a comment anywhere on a line (outside single quotes).
- **Quoting & Escaping**: String values containing spaces, commas, or `#` must be wrapped in **single quotes** (`'...'`). A literal single quote inside a string is escaped by doubling it (`''`) or `\'`.
- **Data Types & Units**:
  - Booleans: `on`/`off`, `true`/`false`, `1`/`0` (case-insensitive).
  - Memory units: `kB`, `MB`, `GB`, `TB` — **strictly binary (1024-based)** and case-insensitive (`1MB = 1024 kB`).
  - Time units: `us`, `ms`, `s`, `min`, `h`, `d`.
  - Drop-ins: `include_dir = 'conf.d'` loads `*.conf` files in lexicographical order.

#### Semantic-Level Mechanics
- **Precedence Hierarchy (Lowest to Highest)**:
  1. `postgresql.conf` (and `include_dir` files in order; **last-match-wins**).
  2. `postgresql.auto.conf` (automatically included *last* by PostgreSQL; written by `ALTER SYSTEM SET ...;`—**always overrides `postgresql.conf`**!).
  3. Per-database / per-role (`ALTER DATABASE ... SET`, `ALTER ROLE ... SET`).
  4. Per-session (`SET work_mem = '64MB';` for `user`/`superuser` context parameters).
- **Context & Reload vs. Restart**:
  Every GUC (Grand Unified Configuration) parameter has a `context` (visible in `pg_settings.context`):
  - `postmaster`: Requires a **full service restart** (`shared_buffers`, `max_connections`, `wal_level`, `ssl`).
  - `sighup`: Applies dynamically on `systemctl reload postgresql` or `SELECT pg_reload_conf();` (`work_mem`, `archive_command`, `log_min_duration_statement`).
- **Validation & Error Behavior**:
  - `SELECT name, error FROM pg_file_settings WHERE error IS NOT NULL;`
  - **Asymmetric Failure**: Fatal syntax errors prevent initial startup (**fail-closed**), whereas invalid values during a `SIGHUP` reload are logged and **ignored** (**fail-open**—the server keeps running with the old value).

### 8.2 `pg_hba.conf` (Host-Based Authentication)

#### Character-Level & Lexical Mechanics
- **Parser**: Line-oriented tokenizer in postmaster; reloaded on `SIGHUP`.
- **Tokenization**: 5 or 6 whitespace-separated fields per line (`TYPE DATABASE USER [ADDRESS] METHOD [OPTIONS]`). `#` starts a comment.
- **Quoting & Special Tokens**:
  - Double-quotes (`"My DB"`) preserve spaces in database/role names.
  - Prefix `+` (`+app_group`) matches any role that is a member of `app_group`.
  - Prefix `@` (`@/etc/postgresql/allowed_dbs.txt`) includes a list from an external file.
  - Comma-separated lists (`appdb,analytics`) have **no spaces** after commas.
- **Field Primitives**:
  - `TYPE`: `local` (Unix domain socket—**has NO `ADDRESS` field!**), `host` (TCP plain or TLS), `hostssl` (TCP + TLS required), `hostnossl` (TCP plaintext only).
  - `ADDRESS`: IPv4/IPv6 CIDR (`10.10.30.0/24`, `::1/128`), or `samehost` / `samenet`.
  - `METHOD`: `scram-sha-256` (RFC 5802, recommended), `cert` (mTLS client cert), `peer` (local OS UID == DB role), `reject` (immediate deny), `trust` (**passwordless—never in production**), `md5` (legacy/deprecated).

#### Semantic-Level Mechanics (Order-Sensitive First-Match-Wins!)
PostgreSQL scans `pg_hba.conf` **top-to-bottom and stops at the VERY FIRST record whose `TYPE`, `DATABASE`, `USER`, and `ADDRESS` match the incoming connection**:
```text
# TYPE  DATABASE        USER            ADDRESS                 METHOD
local   all             postgres                                peer
host    all             all             10.10.30.0/24           reject       # <-- TRAP!
hostssl replication     replicator      10.10.30.12/32          scram-sha-256
```
In the example above, `replicator` connecting from `10.10.30.12` matches line 2 (`10.10.30.0/24` + `all` + `all`) and is **immediately rejected**—PostgreSQL **never** evaluates line 3! Even if line 2 had `scram-sha-256` and authentication failed, PostgreSQL does **not** fall through to subsequent lines.
- **Rule Ordering Discipline**: Always place **most specific** rules (`replicator` `/32`, `admin` `/32`, explicit `reject` exceptions) *above* broad subnet rules (`10.10.30.0/24`), and place `hostssl` above `host` catch-alls.
- **Validation & Error Behavior**: `SELECT line_number, type, database, user_name, address, auth_method, error FROM pg_hba_file_rules;` parses the file *and* surfaces syntax errors in the `error` column. Connections matching no rule **fail closed** (`FATAL: no pg_hba.conf entry for host ...`).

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
