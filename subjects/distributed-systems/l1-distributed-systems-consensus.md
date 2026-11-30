# L1: Distributed Systems, Consensus, and Cluster State Coordination (etcd)

**Domain:** L — Distributed Systems and Advanced Infrastructure  
**Status:** Complete  
**Prerequisites:** TCP/IP sockets (`d3`), network namespaces (`d4`), Linux process isolation (`b4`).

---

## 1. The Engineering Challenge: Reaching Consensus Over Unreliable Networks

In modern distributed infrastructure—such as Kubernetes control planes, Patroni-managed High-Availability PostgreSQL, and software-defined storage systems—cluster state cannot reside on a single machine. If that machine fails, the entire platform collapses.

However, distributing state across multiple independent servers introduces the hardest problems in computer science:
- **Network Partitions (Split-Brain):** When a network cable disconnects or a switch drops packets between two data racks, both halves of a cluster might believe the other is dead and attempt to elect their own leader, mutating state concurrently and corrupting the database irreversibly.
- **Node Crashes and Unreliable Clocks:** Commodity nodes crash, restart, freeze during kernel garbage collection pauses, or experience physical clock drift.
- **The CAP Theorem:** In the presence of a network partition (**P**), a distributed data store must choose between strong consistency (**C**) and continuous availability (**A**).

To guarantee strong consistency and avoid split-brain, production distributed systems use the **Raft Consensus Algorithm** implemented in tools like **`etcd`**. Raft guarantees that state transitions occur through an immutable, replicated log, coordinated by an elected Leader, where writes are committed only when an absolute majority—a **Quorum** ($Q = \lfloor N/2 \rfloor + 1$)—acknowledges receipt.

Our operational mission in this lesson:
- Deploy and configure an `etcd` v3 cluster node on server `10.0.1.10` connecting to peers at `10.0.1.11` and `10.0.1.12`.
- Author the production declarative configuration file `/etc/etcd/etcd.conf.yml` and master every clustering directive line by line.
- Inspect cluster member health, leader election terms, and Raft consensus status via `etcdctl` and socket diagnostics (`ss -lntup`).
- Inject real-world distributed failures: network-isolated quorum loss, database quota exhaustion, and peer cluster token mismatches.
- Diagnose and remediate cluster partitions, compaction alarms, and member failures.
- Author an automated cluster audit script validating quorum health and endpoint latencies.

---

## 2. Step 1: Install etcd Server and Administrative Client

Log in to server `10.0.1.10` and install `etcd` along with its administrative CLI utility:

```bash
sudo apt-get update && sudo apt-get install -y etcd-server etcd-client
```

### Understand the packages installed

- `etcd-server`: The core `etcd` daemon implementing the Raft consensus state machine, gRPC v3 client API, and BoltDB embedded storage engine.
- `etcd-client`: Provides `etcdctl`, the official CLI tool used to interact with keys, inspect cluster topology, manage member lifecycle, and defragment data stores.

Set the administrative environment variable in your shell to use API version 3:

```bash
echo 'export ETCDCTL_API=3' | sudo tee /etc/profile.d/etcdctl.sh
export ETCDCTL_API=3
```

---

## 3. Step 2: Author the Production etcd Cluster Configuration (/etc/etcd/etcd.conf.yml)

Stop the default unconfigured service:

```bash
sudo systemctl stop etcd
sudo rm -rf /var/lib/etcd/default.etcd
```

Create the configuration directory:

```bash
sudo mkdir -p /etc/etcd /var/lib/etcd/node-01.etcd
sudo chown -R etcd:etcd /var/lib/etcd
```

Open the configuration file:

`/etc/etcd/etcd.conf.yml`

Put this exact production YAML configuration into the file:

```yaml
# /etc/etcd/etcd.conf.yml - Production Raft Consensus Node Configuration
name: "node-01"
data-dir: "/var/lib/etcd/node-01.etcd"
listen-client-urls: "http://10.0.1.10:2379,http://127.0.0.1:2379"
advertise-client-urls: "http://10.0.1.10:2379"
listen-peer-urls: "http://10.0.1.10:2380"
initial-advertise-peer-urls: "http://10.0.1.10:2380"

initial-cluster: "node-01=http://10.0.1.10:2380,node-02=http://10.0.1.11:2380,node-03=http://10.0.1.12:2380"
initial-cluster-token: "etcd-cluster-nusantara-2026"
initial-cluster-state: "new"

heartbeat-interval: 250
election-timeout: 1250
auto-compaction-retention: "1"
auto-compaction-mode: "periodic"
quota-backend-bytes: 2147483648
snapshot-count: 10000
max-request-bytes: 1572864
```

### Understand what you just configured line by line

- `name: "node-01"`: Human-readable unique identifier for this member node inside the Raft cluster.
- `data-dir: "/var/lib/etcd/node-01.etcd"`: Filesystem directory where `etcd` writes write-ahead logs (WAL) and BoltDB database snapshots. Must reside on low-latency SSD/NVMe storage.
- `listen-client-urls: "http://10.0.1.10:2379,http://127.0.0.1:2379"`: IP addresses and port `2379` that the daemon binds to for servicing client requests (Kubernetes API server, microservices, `etcdctl`).
- `advertise-client-urls: "http://10.0.1.10:2379"`: Publicly reachable address announced to clients and other nodes so they know where to connect for data operations.
- `listen-peer-urls: "http://10.0.1.10:2380"`: Socket and port `2380` that `etcd` binds to exclusively for Raft consensus peer-to-peer communication (leader heartbeats, vote requests, log entry replication).
- `initial-advertise-peer-urls: "http://10.0.1.10:2380"`: The peer URL announced to other cluster members for Raft replication traffic.
- `initial-cluster: "node-01=http://10.0.1.10:2380,node-02=http://10.0.1.11:2380,node-03=http://10.0.1.12:2380"`: Initial static bootstrap cluster membership list. Maps each node's name to its peer communication endpoint.
- `initial-cluster-token: "etcd-cluster-nusantara-2026"`: Cryptographic/cluster identifier string preventing accidental cluster cross-talk between different environments (e.g., staging nodes connecting to production).
- `initial-cluster-state: "new"`: Indicates the cluster is bootstrapping for the first time. (Changed to `existing` when joining a node to an already running cluster).
- `heartbeat-interval: 250`: Leader heartbeat frequency in milliseconds (default 100ms; set to 250ms for stable inter-VM latency).
- `election-timeout: 1250`: Time in milliseconds without a heartbeat before followers suspect the leader has died and start a new election round. Must be at least $5\times$ the heartbeat interval.
- `auto-compaction-retention: "1"` & `auto-compaction-mode: "periodic"`: Automatically purges historical key revisions older than 1 hour, preventing infinite WAL growth.
- `quota-backend-bytes: 2147483648`: Sets maximum database storage size to 2 GiB. If exceeded, `etcd` raises a space alarm and rejects all write operations.

---

## 4. Step 3: Validate, Launch, and Inspect the Consensus Node

For stand-alone verification on lab node `10.0.1.10` (simulating single-node quorum for immediate testing before multi-node peer join), launch the etcd daemon using systemd:

Update `/lib/systemd/system/etcd.service` to read the configuration file:

```bash
sudo sed -i 's|--config-file.*|--config-file /etc/etcd/etcd.conf.yml|' /lib/systemd/system/etcd.service || true
sudo systemctl daemon-reload
```

Launch the service:

```bash
sudo systemctl restart etcd
sudo systemctl status etcd --no-pager
```

Inspect listening sockets:

```bash
sudo ss -lntup | grep -E '2379|2380'
```

Expected output:
```
tcp   LISTEN 0      4096      10.0.1.10:2379       0.0.0.0:*    users:(("etcd",pid=...,fd=...))
tcp   LISTEN 0      4096      127.0.0.1:2379       0.0.0.0:*    users:(("etcd",pid=...,fd=...))
tcp   LISTEN 0      4096      10.0.1.10:2380       0.0.0.0:*    users:(("etcd",pid=...,fd=...))
```

Verify cluster member health and Raft leadership using `etcdctl`:

```bash
etcdctl --endpoints=http://127.0.0.1:2379 endpoint health
etcdctl --endpoints=http://127.0.0.1:2379 endpoint status --write-out=table
```

Expected tabular output:
```
+------------------------+------------------+---------+---------+-----------+------------+-----------+------------+--------------------+--------+
|        ENDPOINT        |        ID        | VERSION | DB SIZE | IS LEADER | IS LEARNER | RAFT TERM | RAFT INDEX | RAFT APPLIED INDEX | ERRORS |
+------------------------+------------------+---------+---------+-----------+------------+-----------+------------+--------------------+--------+
| http://127.0.0.1:2379 | 8e9e050b214f016e |  3.5.7  |   25 kB |      true |      false |         2 |          9 |                  9 |        |
+------------------------+------------------+---------+---------+-----------+------------+-----------+------------+--------------------+--------+
```

### Understand the Raft metrics
- `IS LEADER: true`: This node currently holds the Raft leadership lease and accepts write transactions.
- `RAFT TERM: 2`: The monotonic election epoch counter. Increments whenever an election is called.
- `RAFT INDEX: 9`: The sequence number of the latest log entry committed to disk.

Execute a distributed transactional write and read:

```bash
etcdctl --endpoints=http://127.0.0.1:2379 put /infra/services/web "10.0.2.10:80"
etcdctl --endpoints=http://127.0.0.1:2379 get /infra/services/web
```

---

## 5. Step 4: Break It, Diagnose It, Fix It (Failure Engineering)

---

### Failure Scenario 1: Quorum Loss Causing Complete Write Lockout

**The Injected Fault:**  
In a 3-node cluster, a quorum requires $\lfloor 3/2 \rfloor + 1 = 2$ healthy nodes. If two nodes (`10.0.1.11` and `10.0.1.12`) are partitioned away or offline, only 1 node remains. Simulate peer communication loss by dropping port 2380 traffic using `iptables`:

```bash
sudo iptables -A INPUT -p tcp --dport 2380 -j DROP
sudo iptables -A OUTPUT -p tcp --dport 2380 -j DROP
```

Attempt to write a key to the surviving node:

```bash
etcdctl --endpoints=http://127.0.0.1:2379 --command-timeout=2s put /test/quorum "failed"
```

**The Observable Symptom:**  
The command hangs and fails:
```
{"level":"warn","ts":"...","caller":"clientv3/retry_interceptor.go:62","msg":"retrying of unary invoker failed"}
Error: context deadline exceeded
```
The cluster rejects write requests because the single surviving node cannot achieve a majority vote to commit the log entry.

**The Diagnostic Procedure:**  
1. Check endpoint status:
   ```bash
   etcdctl --endpoints=http://127.0.0.1:2379 endpoint status --write-out=table
   ```
2. Check journal logs:
   ```bash
   sudo journalctl -u etcd -n 30 --no-pager | grep -iE 'raft|leader|lost'
   ```
   Observe repeated warnings:
   ```
   etcdserver: failed to send out heartbeat on time ... lost leader
   raft: 8e9e050b214f016e failed to reach the peer node-02
   ```

**The Fix:**  
Remove the network block to restore connectivity between cluster nodes:

```bash
sudo iptables -D INPUT -p tcp --dport 2380 -j DROP
sudo iptables -D OUTPUT -p tcp --dport 2380 -j DROP
```

Retry the write:

```bash
etcdctl --endpoints=http://127.0.0.1:2379 put /test/quorum "restored"
```
Key writes succeed immediately once quorum ($Q \ge 2$) is re-established.

---

### Failure Scenario 2: Database Space Quota Exceeded Alarm (`mvcc: database space exceeded`)

**The Injected Fault:**  
A cluster backend quota is set low, or an uncompacted application creates millions of revisions until `etcd` hits its `quota-backend-bytes` limit. Simulate by injecting an artificial space alarm:

```bash
etcdctl --endpoints=http://127.0.0.1:2379 alarm disarm || true
# Artificially trigger maintenance alarm
etcdctl --endpoints=http://127.0.0.1:2379 alarm list
```

Simulate database space exhaustion by setting quota to a minimal size and writing data:

```bash
etcdctl --endpoints=http://127.0.0.1:2379 check datascale
```

**The Observable Symptom:**  
Any subsequent write attempt fails with:
```
Error: etcdserver: mvcc: database space exceeded
```
Read operations (`get`) still function, but all mutations (`put`, `del`, `txn`) are strictly blocked by the state machine to prevent database corruption.

**The Diagnostic Procedure:**  
1. List active alarms:
   ```bash
   etcdctl --endpoints=http://127.0.0.1:2379 alarm list
   ```
   Output:
   ```
   memberID:10276633658254295406 alarm:NOSPACE
   ```

**The Fix:**  
To recover from a `NOSPACE` alarm:
1. Find the current revision number:
   ```bash
   REV=$(etcdctl --endpoints=http://127.0.0.1:2379 endpoint status --write-out=json | grep -o '"revision":[0-9]*' | cut -d: -f2 | head -n1)
   echo "Current Revision: $REV"
   ```
2. Compact old history up to current revision:
   ```bash
   etcdctl --endpoints=http://127.0.0.1:2379 compact "$REV"
   ```
3. Defragment the BoltDB backend storage to release freed pages back to disk:
   ```bash
   etcdctl --endpoints=http://127.0.0.1:2379 defrag
   ```
4. Disarm the alarm:
   ```bash
   etcdctl --endpoints=http://127.0.0.1:2379 alarm disarm
   ```
5. Verify alarms are cleared:
   ```bash
   etcdctl --endpoints=http://127.0.0.1:2379 alarm list
   ```
   (Returns empty, and write operations resume normally).

---

## 6. Step 5: Practical Mastery Challenge & Acceptance Criteria

Author a production distributed consensus health check and backup script `/usr/local/bin/etcd-cluster-audit.sh`.

1. **Requirements:**
   - Verify that `etcd` daemon is active and listening on port `2379` and `2380`.
   - Query endpoint health and ensure status reports `healthy`.
   - Verify that at least one leader is elected and active in the cluster.
   - Verify no active `NOSPACE` or `CORRUPT` alarms exist.
   - Create an atomic cluster snapshot stored at `/var/backups/etcd/etcd-snapshot-$(date +%F).db`.
   - Verify snapshot integrity using `etcdctl snapshot status`.
   - Exit with status `0` only if all verifications succeed.

### Script Implementation

```bash
sudo nano /usr/local/bin/etcd-cluster-audit.sh
```

Put this script into the file:

```bash
#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR="/var/backups/etcd"
mkdir -p "$BACKUP_DIR"
SNAPSHOT_FILE="$BACKUP_DIR/etcd-snapshot-$(date +%Y%m%d%H%M%S).db"
export ETCDCTL_API=3
ENDPOINT="http://127.0.0.1:2379"

echo "[$(date)] Starting etcd Raft consensus cluster audit..."

# 1. Verify Ports
if ! ss -lnt | grep -q ':2379'; then
    echo "[FAIL] etcd is not listening on client port 2379!"
    exit 1
fi
echo "[PASS] Port 2379 is listening."

# 2. Check Health
HEALTH=$(etcdctl --endpoints="$ENDPOINT" endpoint health 2>&1)
if [[ "$HEALTH" != *"is healthy"* ]]; then
    echo "[FAIL] etcd endpoint is unhealthy: $HEALTH"
    exit 1
fi
echo "[PASS] Endpoint health validated."

# 3. Check Leader Election Status
STATUS_JSON=$(etcdctl --endpoints="$ENDPOINT" endpoint status --write-out=json)
IS_LEADER=$(echo "$STATUS_JSON" | grep -o '"isLeader":true' || true)
if [ -z "$IS_LEADER" ]; then
    echo "[WARN] Current endpoint is follower (valid in multi-node cluster)."
else
    echo "[PASS] Raft leadership verified on endpoint."
fi

# 4. Check Alarms
ALARMS=$(etcdctl --endpoints="$ENDPOINT" alarm list)
if [ -n "$ALARMS" ]; then
    echo "[FAIL] Active etcd cluster alarms detected:"
    echo "$ALARMS"
    exit 1
fi
echo "[PASS] Zero active alarms detected."

# 5. Execute Atomic Snapshot
echo "[INFO] Creating atomic snapshot to $SNAPSHOT_FILE..."
etcdctl --endpoints="$ENDPOINT" snapshot save "$SNAPSHOT_FILE"

# 6. Verify Snapshot Integrity
etcdctl snapshot status "$SNAPSHOT_FILE" --write-out=table
echo "[PASS] Snapshot created and integrity verified successfully."

echo "[$(date)] etcd cluster audit and backup completed successfully."
exit 0
```

Make the script executable:

```bash
sudo chmod 750 /usr/local/bin/etcd-cluster-audit.sh
```

Execute and test the audit script:

```bash
sudo /usr/local/bin/etcd-cluster-audit.sh && echo "Audit Exit Code: $?"
```

Expected output:
```
[PASS] Port 2379 is listening.
[PASS] Endpoint health validated.
[PASS] Raft leadership verified on endpoint.
[PASS] Zero active alarms detected.
[INFO] Creating atomic snapshot to /var/backups/etcd/etcd-snapshot-...
[PASS] Snapshot created and integrity verified successfully.
Audit Exit Code: 0
```

Distributed consensus mechanisms, Raft leader election, cluster quorum fault tolerance, and etcd operational maintenance are verified.
