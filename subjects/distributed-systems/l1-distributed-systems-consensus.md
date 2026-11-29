---
title: "L1: Distributed Systems, Consensus, and Messaging"
domain: "Domain L — Distributed Systems and Advanced Infrastructure"
module_id: "L1"
competency_levels: "1–5"
status: "Complete"
prerequisites:
  - "Linux Kernel & Process Model (System Calls, IPC, Epoll)"
  - "TCP/IP Networking, DNS, TLS, and Socket Programming"
  - "Storage I/O, Filesystems, and fsync Semantics"
---

# L1: Distributed Systems, Consensus, and Messaging

---

## 1. Introduction and Problem Definition

### What This Technology Is
A **distributed system** is a collection of autonomous computing nodes—connected over an asynchronous, unreliable network—that coordinate state, computation, and storage to appear to clients as a single coherent system or to provide fault-tolerant, horizontally scalable services. This module covers the foundational protocols, theoretical limits, coordination primitives, storage/replication architectures, caching layers, and asynchronous messaging systems that underpin modern distributed infrastructure.

### What Problem It Solves
Single-node systems face hard physical and economic ceilings:
1. **Vertical scaling limits**: CPU core count, memory bandwidth, PCIe lanes, and disk IOPS saturate on a single motherboard.
2. **Single Point of Failure (SPOF)**: A power supply failure, kernel panic, NIC failure, or rack switch outage takes down the entire service.
3. **Geographic latency**: Speed-of-light propagation delays make a single-region node unacceptably slow for globally distributed users.
4. **Throughput & state isolation**: Monolithic databases and tightly coupled services create contention bottlenecks and blast-radius coupling.

### Why That Problem Exists
Once state or execution spans more than one physical machine, **shared memory disappears** and **partial failure** emerges. On a single host, a process either works or the whole machine crashes together. Across a network, Node A can be healthy while Node B is dead, congested, or partitioned—and Node A cannot distinguish a dead Node B from a slow Node B or a dropped packet. Distributed systems engineering exists to build **correctness guarantees** (consistency, durability, ordering) and **liveness guarantees** (availability, progress) on top of unreliable networks and fallible hardware.

### Alternatives and Historical Motivation
- **Vertical Scaling (Scale-Up) & Shared-Memory Multiprocessors (SMP)**: Simpler programming model (mutexes, shared RAM, local `fsync`), but bounded by hardware cost curves and single-site availability.
- **Active-Passive Hardware Failover (Shared-Disk SAN + Heartbeat)**: Moves storage to a SAN and fails over a VIP/mount, but the SAN itself remains a scalability and fault-domain bottleneck.
- **Distributed Shared-Nothing Architectures**: Commodity nodes communicating via message passing (RPC, consensus logs, partitioned logs), popularized by Google (GFS, MapReduce, Bigtable, Chubby), Amazon (Dynamo), and open-source successors (`etcd`, Consul, Kafka, Redis, CockroachDB).

---

## 2. History and Terminology

### Historical Evolution
- **1978 — Lamport Clocks**: Leslie Lamport demonstrated that physical time cannot be synchronized perfectly across nodes and defined the *happens-before* ($\rightarrow$) relation and logical clocks.
- **1982 — Byzantine Generals Problem**: Lamport, Shostak, and Pease formalized agreement in the presence of arbitrary/malicious faults ($3f+1$ nodes required for $f$ Byzantine faults).
- **1985 — FLP Impossibility**: Fischer, Lynch, and Paterson proved that no deterministic consensus protocol can guarantee both safety and liveness in an asynchronous network if even one node can crash.
- **1989–1998 — Paxos**: Lamport designed Paxos to achieve safe consensus despite asynchronous networks and crash-recovery failures, assuming liveness only when synchrony holds long enough for leader election.
- **2000–2012 — CAP & PACELC**: Eric Brewer conjectured (2000) and Seth Gilbert & Nancy Lynch proved (2002) the CAP theorem; Daniel Abadi extended it with PACELC (2012) to capture latency vs. consistency trade-offs during normal operation.
- **2007–2011 — Dynamo, ZooKeeper, Kafka**: Amazon's Dynamo popularized leaderless quorums and eventual consistency; Yahoo! ZooKeeper (ZAB) brought consensus-backed coordination to open source; LinkedIn's Kafka reframed messaging as a distributed, persistent commit log.
- **2014 — Raft**: Diego Ongaro and John Ousterhout published Raft as an understandable, decomposable alternative to Multi-Paxos, now powering `etcd`, Consul, CockroachDB, and TiKV.

### Canonical Vocabulary & Abbreviations
| Term | Definition |
| :--- | :--- |
| **Partial Failure** | A failure mode where a subset of nodes or network links fail while others continue operating. |
| **RPC / gRPC** | Remote Procedure Call; gRPC is a high-performance RPC framework using HTTP/2 transport and Protocol Buffers (Protobuf) serialization. |
| **Linearizability** | Strongest single-object consistency model: every operation appears to take effect atomically at a single point in real time between its invocation and response. |
| **Sequential Consistency** | All processes observe all operations in the same total order, and each process's operations appear in program order (without requiring real-time ordering). |
| **Eventual Consistency** | A liveness guarantee that, if no new updates occur, all replicas will eventually converge to the same state. |
| **Quorum** | A minimum subset of nodes required to agree on an operation; for majority quorum in $N$ nodes, $Q = \lfloor N/2 \rfloor + 1$. |
| **Split-Brain** | A failure state where a network partition causes two disjoint subsets of nodes to each believe they hold exclusive leadership, risking divergent writes. |
| **Fencing Token** | A monotonically increasing number (e.g., Raft term/index) issued by a lock service and checked by the storage layer to reject stale writes from zombie leaders. |
| **WAL** | Write-Ahead Log; an append-only durable log flushed before state mutations are applied. |
| **ISR** | In-Sync Replicas (Kafka); the subset of partition replicas that are caught up with the leader within `replica.lag.time.max.ms`. |
| **AMQP** | Advanced Message Queuing Protocol; wire-level protocol used by brokers such as RabbitMQ. |

---

## 3. Fundamentals

### 3.1 Distributed Communication, RPC, and Partial Failures
In local function calls, memory pointers are valid and failures are binary (crash or return). In **RPC / gRPC**:
1. Client serializes arguments (e.g., Protobuf binary framing over HTTP/2 `DATA` frames with multiplexed streams).
2. Request traverses NIC, kernel TCP stack, switches, and server socket.
3. Server executes and returns a response.

Because the network can drop either the **request** or the **response**, the client faces an irreducible ambiguity on timeout:
- **At-most-once**: Do not retry (or deduplicate server-side via idempotency keys); risk lost execution.
- **At-least-once**: Retry on timeout; requires **idempotent** operations so duplicate execution does not corrupt state.
- **Exactly-once (effective)**: Achieved only by combining at-least-once delivery with server-side idempotency/deduplication state or transactional outbox/two-phase commit within a bounded boundary.

### 3.2 Time, Clocks, and Ordering
Physical clocks (`CLOCK_REALTIME` via NTP/PTP) drift and can jump backward on NTP step adjustments. **Monotonic clocks** (`CLOCK_MONOTONIC`) measure elapsed intervals locally without jumping backward, making them mandatory for timeouts and lease durations.
- **Lamport Logical Clocks**: If $a \rightarrow b$, then $L(a) < L(b)$. The converse is not true (cannot detect concurrency).
- **Vector Clocks**: Each node maintains a vector $V[1..N]$; $V_a < V_b$ iff $\forall i, V_a[i] \le V_b[i]$ and $\exists j, V_a[j] < V_b[j]$. Vector clocks detect causal relationships *and* concurrent conflicts (used in Dynamo-style conflict detection).
- **Hybrid Logical Clocks (HLC)**: Combines physical time with a logical counter (used in CockroachDB) to bound clock skew while preserving causality.

### 3.3 Consistency Models Hierarchy
From strongest to weakest:
1. **Strict Consistency**: Impossible in distributed systems (requires instantaneous global clock).
2. **Linearizability (Atomic Consistency)**: Real-time total order across all clients. Reads always return the latest completed write (or a concurrent write).
3. **Sequential Consistency**: Global total order consistent with each client's local program order, but *not* necessarily real-time order.
4. **Causal Consistency**: Operations that are causally related ($a \rightarrow b$) are seen by every node in the same order; concurrent operations may be seen in different orders.
5. **Eventual Consistency**: Replicas converge when updates cease; permits stale reads, read-your-own-writes violations (unless session-pinned), and lost updates without conflict resolution (LWW, CRDTs).

### 3.4 CAP and PACELC Theorems
- **CAP Theorem (Brewer / Gilbert-Lynch)**: Under a network **Partition (P)**, a distributed data store must choose between **Linearizable Consistency (C)** (rejecting writes/reads on the minority side) and **100% Availability (A)** (accepting requests on all reachable nodes, risking divergence). Since network partitions are inevitable in real infrastructure, systems are fundamentally **CP** (`etcd`, Consul, ZooKeeper, HBase) or **AP** (Dynamo, Cassandra, DNS).
- **PACELC Theorem (Abadi)**: CAP only describes behavior during a partition (**P**). **E**lse (normal operation without partitions), a system trades off **L**atency vs. **C**onsistency:
  - **PC/EC** (e.g., `etcd`, Spanner): Consistent under partition, consistent (higher latency for quorum/commit) during normal operation.
  - **PA/EL** (e.g., Dynamo, Cassandra with `ONE`): Available under partition, low-latency (async replication) during normal operation.
  - **PA/EC** (e.g., MongoDB with majority write concern, tunable): Available or configurable, prioritizes consistency in normal operation.

### 3.5 Replication Models
| Model | Write Path | Read Path | Conflict Handling | Typical Systems |
| :--- | :--- | :--- | :--- | :--- |
| **Single-Leader** | All writes go to 1 leader; replicated sync/async to followers. | Leader (linearizable) or followers (stale/eventual). | No write conflicts; failover risks split-brain or lost async writes. | PostgreSQL streaming replication, MySQL, Kafka partitions, `etcd` |
| **Multi-Leader** | Multiple leaders accept writes; replicated asynchronously between leaders. | Local leader/replica. | Write conflicts inevitable; resolved via LWW, CRDTs, or custom handlers. | Multi-DC MySQL, CouchDB |
| **Leaderless (Dynamo)** | Client sends writes to $W$ of $N$ replicas in parallel. | Client reads from $R$ of $N$ replicas; resolves via version/read-repair. | Tunable quorum: $W + R > N$ ensures overlap; uses vector clocks/LWW + anti-entropy Merkle trees. | Cassandra, Riak, ScyllaDB |

### 3.6 Failure Models
- **Crash-Stop**: A node halts permanently and never recovers.
- **Crash-Recovery**: A node crashes, loses volatile memory, and later restarts using durable disk state (WAL/snapshots). Raft and Paxos target this model.
- **Omission / Timing**: Network drops messages or delays them arbitrarily (asynchronous model).
- **Byzantine (Arbitrary)**: Nodes may lie, send conflicting messages to different peers, or act maliciously. Requires $N \ge 3f + 1$ nodes to tolerate $f$ faulty nodes (e.g., PBFT, Tendermint), whereas crash-fault tolerance (CFT) requires $N \ge 2f + 1$.

---

## 4. Architecture

### 4.1 Consensus & Coordination Cluster (`etcd` / Consul / Raft)
A Raft cluster typically consists of an odd number of voting nodes ($N = 3$ or $5$, tolerating $f = 1$ or $2$ crash failures).

```mermaid
flowchart LR
    Client["Client (gRPC / HTTP)"] -->|"Write / Linearizable Read"| Leader["Leader Node\n(Term T)"]
    Leader -->|"AppendEntries RPC (WAL)"| F1["Follower 1"]
    Leader -->|"AppendEntries RPC (WAL)"| F2["Follower 2"]
    F1 -->|"ACK (MatchIndex)"| Leader
    F2 -->|"ACK (MatchIndex)"| Leader
    Leader -->|"Commit & Apply to FSM\n(Quorum >= N/2 + 1)"| StateMachine["Replicated State Machine\n(B+Tree / MVCC KV)"]
```

### 4.2 Service Discovery Architecture
Service discovery decouples ephemeral instance IPs from logical service names:
1. **Client-Side Discovery**: Service registers with a registry (`etcd` or Consul); client queries registry (or watches for changes) and load-balances locally (e.g., gRPC client-side round-robin).
2. **Server-Side Discovery**: Client sends request to a stable DNS name/VIP (e.g., Consul DNS interface, kube-proxy, Envoy/HAProxy); the load balancer resolves healthy endpoints from the registry.
3. **Health Checking**: Active probes (TCP/HTTP/gRPC) or passive TTL heartbeats/leases (`etcd` LeaseKeepAlive, Consul Serf gossip).

### 4.3 Distributed Caching Architecture (Redis)
- **Cache-Aside (Lazy Loading)**: App checks Redis; on miss, reads DB, writes to Redis with TTL. Risk: thundering herd (cache stampede) on hot key expiration.
- **Write-Through / Write-Behind**: Cache sits inline with DB writes (sync vs. async batching).
- **Cache Invalidation**: Hard problem due to race conditions between concurrent DB update + cache delete/set. Mitigated via versioned keys, short TTLs, or CDC-driven invalidation (Debezium -> Kafka -> Redis).

### 4.4 Messaging & Event-Driven Architectures (RabbitMQ vs. Kafka)
- **Message Queue (RabbitMQ / AMQP)**: Smart broker, dumb consumer. Broker routes messages through Exchanges (direct, topic, fanout, headers) to Queues, tracks per-message `ACK`/`NACK`, and deletes messages once acknowledged. Ideal for task queues and complex routing.
- **Distributed Commit Log (Kafka)**: Dumb broker, smart consumer. Producers append immutable records to ordered **Partitions** within **Topics**. Brokers retain records by time/size (`retention.ms` / `retention.bytes`) regardless of consumption. Consumers track their own **offsets** (`__consumer_offsets`), enabling replay, independent consumer groups, and high sequential I/O throughput.

```mermaid
flowchart TB
    subgraph KafkaCluster["Kafka Cluster (Topic: orders, 2 Partitions)"]
        P0["Partition 0: Leader Broker 1\n[0][1][2][3] -> ISR: B1, B2"]
        P1["Partition 1: Leader Broker 2\n[0][1][2] -> ISR: B2, B3"]
    end
    Prod["Producer"] -->|"Key Hash -> P0/P1"| P0
    Prod -->|"Key Hash -> P0/P1"| P1
    P0 -->|"Pull (Offset 2)"| CG1["Consumer Group A\n(Instance 1)"]
    P1 -->|"Pull (Offset 1)"| CG2["Consumer Group A\n(Instance 2)"]
    P0 -->|"Independent Replay (Offset 0)"| Analytics["Consumer Group B\n(Analytics)"]
```

---

## 5. Internal Mechanisms

### 5.1 Raft Consensus Mechanics
Raft decomposes consensus into three subproblems:
1. **Leader Election**:
   - Every node starts as a **Follower** with a randomized election timeout (e.g., `150ms–300ms` or `1000ms` in `etcd`).
   - On timeout without `AppendEntries` heartbeat, a follower increments `currentTerm`, transitions to **Candidate**, votes for itself, and broadcasts `RequestVote(term, candidateId, lastLogIndex, lastLogTerm)`.
   - A voter grants its vote only if `candidate.term >= currentTerm`, it hasn't voted in `currentTerm`, and the candidate's log is **at least as up-to-date** (higher `lastLogTerm`, or equal term and $\ge$ `lastLogIndex`).
   - Majority votes $\rightarrow$ **Leader**.
2. **Log Replication**:
   - Leader appends client command to its local WAL (requires `fdatasync`/`fsync` to disk before replying or replicating safely).
   - Leader sends `AppendEntries(term, prevLogIndex, prevLogTerm, entries[], leaderCommit)`.
   - Follower performs a **consistency check** (`prevLogIndex`/`prevLogTerm` must match). If mismatched, follower rejects and leader decrements `nextIndex` until logs align, overwriting uncommitted divergent entries.
   - Once a majority of nodes persist the entry, it becomes **committed** and is applied to the deterministic Finite State Machine (FSM).
3. **Linearizable Reads (ReadIndex / LeaseRead)**:
   - A stale leader partitioned from the majority could serve stale reads if it answers from local memory.
   - **ReadIndex**: Leader records current `commitIndex`, sends a heartbeat round to confirm it is still leader with a quorum, waits until `appliedIndex >= readIndex`, and serves the read.

### 5.2 Kernel & I/O Interactions
- **Write-Ahead Logging & `fsync`**: Consensus safety collapses if a node acknowledges `AppendEntries` from OS page cache and then loses power. Production `etcd` and Kafka (when configured with `flush.messages=1` or relying on replication `acks=all`) depend on `fdatasync(2)`/`fsync(2)` and NVMe/SSD write barriers. Disk `fsync` latency spikes directly trigger Raft election timeouts.
- **Network Multiplexing**: gRPC uses HTTP/2 over a single persistent TCP connection per peer, using `epoll_wait(2)` on Linux. Head-of-line (HoL) blocking can still occur at the TCP layer if packets drop, even though HTTP/2 avoids application-layer HoL blocking.
- **Kafka Zero-Copy (`sendfile(2)`)**: Kafka consumers read directly from page cache to the NIC socket buffer using `sendfile(2)`, bypassing user-space memory copies and JVM heap allocation.

### 5.3 Microservices Trade-offs & Distributed Failure Amplification
Decomposing a monolith into microservices replaces in-process function calls (nanoseconds, reliable) with network RPCs (milliseconds, unreliable):
- **Cascading Failures & Retry Storms**: If Service B slows down and Service A retries 3x, Service C behind B sees $3\times$ load. Across $k$ hops, retries amplify load exponentially ($3^k$). Mitigated with **circuit breakers**, **exponential backoff with jitter**, **deadlines/timeouts propagation** (gRPC `grpc-timeout`), and **load shedding**.
- **Distributed Transactions**: Avoid 2PC (Two-Phase Commit) across microservices due to blocking coordinator failures. Prefer the **Saga Pattern** (choreography via events or orchestration via state machine with compensating transactions) and the **Transactional Outbox Pattern** (write business state + outbox event in one local ACID DB transaction, then relay to Kafka).

---

## 6. Dependencies

| Component | Required OS / Network / Service Dependencies | Why Required |
| :--- | :--- | :--- |
| **`etcd` / Consul** | Low-latency disk I/O (`fdatasync`), `systemd`, TCP ports (`2379/2380` for etcd; `8300-8302, 8500, 8600` for Consul), NTP/chrony, TLS PKI. | WAL persistence requires low `fsync` latency to prevent spurious leader elections; peer ports carry Raft RPCs and gossip. |
| **Redis** | Linux `vm.overcommit_memory=1`, `net.core.somaxconn`, THP disabled (`transparent_hugepage=never`), TCP `6379`. | `fork()` for RDB/AOF background saving uses Copy-on-Write (CoW); `overcommit_memory=1` prevents `fork()` ENOMEM failures; THP causes latency spikes during CoW. |
| **Kafka** | JVM (JDK 17+), XFS/ext4 local disks, `ulimit -n` (file descriptors $\ge 100,000$), `vm.max_map_count`, KRaft quorum (or ZooKeeper), TCP `9092/9093`. | Each partition segment opens `.log`, `.index`, and `.timeindex` file descriptors; memory-mapped files (`mmap`) require high `vm.max_map_count`. |
| **gRPC Services** | HTTP/2-capable L7 proxies (Envoy/HAProxy/Nginx), DNS/Service Discovery, TLS 1.2/1.3 ALPN (`h2`). | Standard L4 TCP load balancers pin long-lived HTTP/2 connections to a single backend pod, causing severe load imbalance unless L7 HTTP/2-aware balancing is used. |

---

## 7. Command-Line Interface

### 7.1 `etcdctl` (13-Dimension Analysis)
1. **Binary identity**: `/usr/bin/etcdctl` or `/usr/local/bin/etcdctl`; part of the `etcd` upstream distribution (`etcd-client` on Debian/Ubuntu, `etcd` on RHEL/EPEL).
2. **Purpose & problem solved**: CLI client for interacting with `etcd` v3 gRPC API (KV operations, watches, leases, cluster membership, snapshots, and endpoint health).
3. **Syntax grammar**: `etcdctl [global-flags] <subcommand> [subcommand-flags] [args]` (e.g., `etcdctl --endpoints=... put /key val`).
4. **Options & modifiers**: `--endpoints` (comma-separated URLs), `--cacert`, `--cert`, `--key` (mTLS), `--write-out=table|json|simple` (`-w`), `--consistency=l|s` (linearizable vs. serializable reads).
5. **Input**: Positional CLI arguments, `stdin` (when reading values or piping), environment variables (`ETCDCTL_API=3`, `ETCDCTL_ENDPOINTS`, `ETCDCTL_CACERT`).
6. **Output**: `stdout` in `simple`, `table`, or `json` (base64-encoded keys/values in JSON); diagnostics on `stderr`.
7. **Side effects**: Mutates replicated Raft state (KV puts/deletes, member add/remove, lease grants/revokes) or writes local snapshot files (`snapshot save`).
8. **Permissions**: Standard user can execute binary; cluster access governed by mTLS client certificates (`CN`/RBAC roles) or `root` if reading local `/etc/etcd/pki/` keys.
9. **Exit status**: `0` on success; non-zero (`1` general/API error, `2` usage/flag error, `124`/timeout on `--command-timeout`).
10. **Verification**: `etcdctl endpoint status -w table` (verifies `IS LEADER`, `RAFT TERM`, `RAFT INDEX`, `DB SIZE`) and `etcdctl member list -w table`.
11. **Error diagnosis**:
    - `etcdserver: mvcc: database space exceeded`: `NOSPACE` alarm triggered; compact and defrag required.
    - `context deadline exceeded`: Network partition, overloaded disk `fsync`, or wrong `--endpoints`/TLS mismatch.
12. **Discovery**: `etcdctl --help`, `etcdctl <subcommand> --help`, upstream docs (no standard man-page in minimal tarballs unless packaged by distro).
13. **Distribution/version notes**: `etcd` v3.4+ defaults to `ETCDCTL_API=3`; older distro packages (e.g., Ubuntu 20.04 `etcd-client` 3.2) defaulted to v2 API unless `ETCDCTL_API=3` was exported.

### 7.2 `consul` (13-Dimension Analysis)
1. **Binary identity**: `/usr/bin/consul` (HashiCorp official repository / binary release).
2. **Purpose & problem solved**: Unified binary acting as both the Consul agent daemon (`consul agent`) and CLI client for service catalog, KV, Raft operator, ACLs, and intentions.
3. **Syntax grammar**: `consul <subcommand> [subcommand] [options] [args]` (e.g., `consul operator raft list-peers`).
4. **Options & modifiers**: `-http-addr`, `-token` (ACL), `-datacenter`, `-format=json|pretty` (on `kv`/`catalog`), `-stale` (allow non-leader read).
5. **Input**: CLI flags, `stdin` (`consul kv put key -`), env vars (`CONSUL_HTTP_ADDR`, `CONSUL_HTTP_TOKEN`, `CONSUL_CACERT`).
6. **Output**: Human-readable tables/text on `stdout` (or JSON where supported); errors on `stderr`.
7. **Side effects**: Modifies Consul KV, registers/deregisters services, forces Raft peer removal, or triggers `consul reload`.
8. **Permissions**: Unprivileged local execution; remote actions gated by Consul ACL tokens (`CONSUL_HTTP_TOKEN`).
9. **Exit status**: `0` success; `1` error (connection refused, ACL permission denied, Raft no leader).
10. **Verification**: `consul members` (Serf gossip membership), `consul operator raft list-peers` (Raft voter/leader status), `consul info`.
11. **Error diagnosis**: `No cluster leader` (quorum lost); `Permission denied` (missing/invalid ACL token); `connection refused` (local agent not running on `127.0.0.1:8500`).
12. **Discovery**: `consul --help`, `consul <subcommand> -h`.
13. **Distribution/version notes**: Not in default Debian/RHEL base repos; installed from HashiCorp `apt`/`yum` repos or static Go binary.

### 7.3 `redis-cli` (13-Dimension Analysis)
1. **Binary identity**: `/usr/bin/redis-cli`; package `redis-tools` (Debian/Ubuntu) or `redis` (RHEL-family).
2. **Purpose & problem solved**: Interactive REPL and batch CLI for Redis commands, cluster management (`--cluster`), latency monitoring (`--latency`), and replication inspection.
3. **Syntax grammar**: `redis-cli [options] [cmd [arg [arg ...]]]`
4. **Options & modifiers**: `-h <host>`, `-p <port>`, `-a <password>` (prefer `REDISCLI_AUTH` env var to avoid `ps` exposure), `--tls --cacert`, `-c` (follow cluster `MOVED` redirects), `--scan --pattern`, `--stat`, `--bigkeys`, `--cluster check`.
5. **Input**: CLI args, interactive TTY, `stdin` (`-x` reads last arg from stdin; `--pipe` bulk-loads RESP protocol).
6. **Output**: RESP-decoded text on `stdout`, `--raw` for unquoted output, `--csv` for CSV; errors prefixed with `(error) ERR ...` or `(error) MOVED ...`.
7. **Side effects**: Mutates in-memory keyspace, triggers persistence (`BGSAVE`), or reconfigures runtime parameters (`CONFIG SET`).
8. **Permissions**: Unprivileged binary; server access controlled by `AUTH` / Redis ACLs (`ACL WHOAMI`).
9. **Exit status**: `0` on command execution (even if Redis returns `(error)` in some modes unless protocol/connection fails); non-zero on connection failure.
10. **Verification**: `redis-cli PING` (`PONG`), `redis-cli INFO replication`, `redis-cli CLUSTER INFO`.
11. **Error diagnosis**:
    - `NOAUTH Authentication required`: Supply `REDISCLI_AUTH`.
    - `MOVED <slot> <ip:port>`: Key belongs to another hash slot in Redis Cluster; pass `-c`.
    - `MISCONF Redis is configured to save RDB snapshots, but it is currently not able to persist on disk`: Disk full or `stop-writes-on-bgsave-error yes` triggered.
12. **Discovery**: `redis-cli --help`, `man redis-cli`, interactive `HELP <command>` or `HELP @generic`.
13. **Distribution/version notes**: Debian/Ubuntu splits `redis-tools` from `redis-server`; RHEL/Rocky ships both in `redis` (or `valkey` in newer RHEL-compatible/Fedora releases).

---

## 8. Configuration Language

### 8.1 `etcd` Configuration (`etcd.conf.yml`)
- **Purpose & parser**: Read by `etcd` daemon at startup (`--config-file=/etc/etcd/etcd.conf.yml`) using Go `sigs.k8s.io/yaml`.
- **Lexical & syntactic structure**: Standard YAML 1.2 (2-space indentation, `key: value`, `#` comments, string quoting for URLs/IPs).
- **Data types**: Strings (`name`, `data-dir`), URL lists (`initial-cluster`: `node1=https://10.0.1.11:2380,...`), integers (`heartbeat-interval: 100`, `election-timeout: 1000`, `quota-backend-bytes: 8589934592`), booleans (`client-cert-auth: true`).
- **Scope & precedence**: CLI flags override environment variables (`ETCD_*`), which are overridden/superseded depending on whether `--config-file` is passed (if `--config-file` is specified, `etcd` ignores CLI flags and env vars in favor of the YAML file).
- **Validation & error behavior**: Fail-closed on startup if YAML syntax, TLS paths, or `initial-cluster` topology mismatch (`cluster ID mismatch`). No hot-reload of cluster topology; membership changes happen dynamically via `etcdctl member` API.

### 8.2 Consul Configuration (HCL / JSON)
- **Purpose & parser**: Read by `consul agent -config-dir=/etc/consul.d/`. Supports **HashiCorp Configuration Language (HCL)** (`.hcl`) and JSON (`.json`).
- **Lexical & syntactic structure**: HCL uses blocks (`telemetry { ... }`, `acl { ... }`), `key = value` pairs, `#` or `//` comments, and lists `["10.0.1.11", "10.0.1.12"]`.
- **Data types**: Strings, integers, booleans, durations (`"10s"`, `"72h"`), CIDR/IP strings, nested maps.
- **Scope & precedence**: Files in `-config-dir` are loaded in lexicographical order; later files override earlier scalar keys.
- **Validation**: `consul validate /etc/consul.d/` performs static syntax and semantic validation before starting or reloading.
- **Runtime behavior**: `consul reload` (or `SIGHUP`) reloads services, checks, and log levels without restarting the agent; core parameters (`datacenter`, `data_dir`, `server`) require a full restart.

### 8.3 `redis.conf`
- **Purpose & parser**: Custom line-oriented parser read by `redis-server` at startup.
- **Lexical & syntactic structure**: `directive arg1 arg2 ...`, `#` comments, double/single quotes for strings with spaces.
- **Data types**: Booleans (`yes`/`no`), memory units (`2gb`, `512mb` — IEC/SI suffixes), integers, space-separated lists (`save 900 1`).
- **Scope & precedence**: Flat global scope (last occurrence wins), plus `include /path/to/local.conf` for modular overrides.
- **Validation & runtime**: No standalone `-t` dry-run flag in classic `redis-server`; test in isolated container/process or validate runtime changes via `CONFIG SET <param> <val>` followed by `CONFIG REWRITE` to persist atomically.

---

## 9. Installation and Implementation

### Manual Deployment of a 3-Node `etcd` Consensus Cluster
Always deploy manually first to understand paths, ownership, PKI, and systemd integration before using automation.

1. **System Preparation (All 3 Nodes: `10.0.1.11`, `10.0.1.12`, `10.0.1.13`)**:
   - Ensure time sync (`chronyd` active) and open TCP `2379` (client) and `2380` (peer).
   - Create dedicated unprivileged system user and directories:
     ```bash
     sudo groupadd --system etcd
     sudo useradd --system --gid etcd --home-dir /var/lib/etcd --shell /usr/sbin/nologin etcd
     sudo mkdir -p /etc/etcd/pki /var/lib/etcd
     sudo chown -R etcd:etcd /var/lib/etcd
     sudo chmod 700 /var/lib/etcd
     ```

2. **Install Binary / Packages**:
   - **Debian/Ubuntu**: `sudo apt-get update && sudo apt-get install -y etcd-server etcd-client` (or install upstream tarball to `/usr/local/bin/etcd{,ctl}` for latest v3.5.x).
   - **RHEL/Rocky**: `sudo dnf install -y epel-release && sudo dnf install -y etcd` (or upstream tarball).

3. **TLS PKI & Configuration (`/etc/etcd/etcd.conf.yml` on `node1`)**:
   ```yaml
   name: 'node1'
   data-dir: '/var/lib/etcd'
   listen-peer-urls: 'https://10.0.1.11:2380'
   listen-client-urls: 'https://10.0.1.11:2379,https://127.0.0.1:2379'
   initial-advertise-peer-urls: 'https://10.0.1.11:2380'
   advertise-client-urls: 'https://10.0.1.11:2379'
   initial-cluster: 'node1=https://10.0.1.11:2380,node2=https://10.0.1.12:2380,node3=https://10.0.1.13:2380'
   initial-cluster-token: 'sea-etcd-cluster-01'
   initial-cluster-state: 'new'
   client-transport-security:
     cert-file: '/etc/etcd/pki/server.crt'
     key-file: '/etc/etcd/pki/server.key'
     client-cert-auth: true
     trusted-ca-file: '/etc/etcd/pki/ca.crt'
   peer-transport-security:
     cert-file: '/etc/etcd/pki/peer.crt'
     key-file: '/etc/etcd/pki/peer.key'
     client-cert-auth: true
     trusted-ca-file: '/etc/etcd/pki/ca.crt'
   ```
   Ensure private keys (`*.key`) are `0600` owned by `etcd:etcd`.

4. **Systemd Unit (`/etc/systemd/system/etcd.service`)**:
   ```ini
   [Unit]
   Description=etcd key-value store
   After=network-online.target
   Wants=network-online.target

   [Service]
   User=etcd
   Group=etcd
   Type=notify
   ExecStart=/usr/local/bin/etcd --config-file=/etc/etcd/etcd.conf.yml
   Restart=always
   RestartSec=5s
   LimitNOFILE=65536

   [Install]
   WantedBy=multi-user.target
   ```
   Start simultaneously across nodes: `sudo systemctl daemon-reload && sudo systemctl enable --now etcd`.

### Debian/Ubuntu vs. RHEL-Family Comparison
| Aspect | Debian / Ubuntu | RHEL / Rocky / Alma |
| :--- | :--- | :--- |
| **Redis Package** | `redis-server`, `redis-tools` | `redis` (or `valkey`) |
| **Redis Config Path** | `/etc/redis/redis.conf` | `/etc/redis/redis.conf` (EL9) / `/etc/redis.conf` (EL8) |
| **Redis Service User** | `redis` | `redis` |
| **SELinux / AppArmor** | AppArmor profiles optional | SELinux `enforcing` by default (`semanage port` needed for non-default ports) |
| **Firewall** | `ufw` / `nftables` | `firewalld` (`firewall-cmd --add-port=2379-2380/tcp --permanent`) |

---

## 10. Verification

1. **Service & Socket State**:
   ```bash
   systemctl status etcd --no-pager
   ss -tulpn | grep -E '2379|2380'
   ```
   *Expected*: `active (running)` and `LISTEN` sockets on `2379` and `2380`.

2. **Cluster Quorum & Raft Health**:
   ```bash
   ETCDCTL_API=3 etcdctl \
     --endpoints=https://10.0.1.11:2379,https://10.0.1.12:2379,https://10.0.1.13:2379 \
     --cacert=/etc/etcd/pki/ca.crt --cert=/etc/etcd/pki/client.crt --key=/etc/etcd/pki/client.key \
     endpoint status -w table
   ```
   *Expected*: All 3 endpoints reachable, **exactly one** `IS LEADER = true`, identical `RAFT TERM`, and `RAFT INDEX` within 0–1 of each other.

3. **Linearizable Write/Read & Watch Probe**:
   ```bash
   etcdctl put /sea/healthcheck "ok"
   etcdctl get /sea/healthcheck --consistency=l
   ```
   *Expected*: `OK` on `put`, `/sea/healthcheck\nok` on `get`.

4. **Failure Indicators**:
   - `IS LEADER = false` on all nodes $\rightarrow$ Quorum lost or election loop.
   - `ERRORS` column non-empty $\rightarrow$ TLS SAN mismatch, firewall drop, or process down.

---

## 11. Troubleshooting

### 10-Step Structured Engineering Diagnostic Method
1. **Define the symptom precisely**: Is it write rejection, stale reads, high tail latency ($p_{99}$), or complete cluster unavailability?
2. **Establish scope**: Single client, single node, or entire cluster/region?
3. **Check process & host resources**: `systemctl status`, `df -h` (disk full), `free -m`, `iostat -xz 1` (`await` > 10ms on `etcd` WAL disk is critical).
4. **Verify network reachability & ports**: `ss -tulpn`, `nc -zv <peer> 2380`, `tcpdump -ni eth0 port 2380`.
5. **Inspect local firewall & MAC**: `nft list ruleset` / `firewall-cmd --list-all`, `ausearch -m AVC` (SELinux).
6. **Verify TLS & DNS/Time**: `openssl x509 -in server.crt -noout -text` (check SANs & expiry), `chronyc tracking` (clock skew).
7. **Inspect cluster consensus state**: `etcdctl endpoint status -w table`, `consul operator raft list-peers`, `redis-cli INFO replication`.
8. **Examine structured logs**: `journalctl -u etcd -n 200 --no-pager` (look for `failed to send out heartbeat on time`, `took too long`, `NOSPACE`).
9. **Isolate layer by layer**: Test local loopback (`127.0.0.1:2379`) vs. peer IP (`10.0.1.11:2380`) vs. client-to-cluster.
10. **Correlate metrics & remediate**: Fix root cause (disk I/O, MTU, split-brain, quota), then verify quorum and replication lag return to baseline.

### Common Real Failure Modes
| Failure Mode | Symptom / Log Signature | Root Cause | Remediation |
| :--- | :--- | :--- | :--- |
| **WAL Disk `fsync` Contention** | `etcd`: `apply request took too long`, frequent leader elections. | Shared noisy-neighbor HDD/EBS or swap activity stalling `fdatasync()`. | Move `/var/lib/etcd` to dedicated NVMe/SSD; tune `ionice -c2 -n0`; disable swap. |
| **etcd MVCC Space Exhausted** | `etcdserver: mvcc: database space exceeded` (`NOSPACE` alarm). | MVCC history grew past `--quota-backend-bytes` (default 2GB) without compaction. | `etcdctl compact <rev>`, `etcdctl defrag`, `etcdctl alarm disarm`. |
| **Split-Brain in Naive Failover** | Two nodes both write to shared DB/storage. | Missing quorum or missing fencing token during network partition. | Enforce odd-node Raft quorum + storage-layer fencing tokens. |
| **Redis Cache Stampede** | Sudden DB CPU 100% spike when hot key expires. | Hundreds of concurrent misses query DB simultaneously. | Use mutex/singleflight lock on miss, probabilistic early expiration, or stale-while-revalidate. |
| **Kafka Consumer Lag Explosion** | Consumer group lag climbs continuously; frequent rebalances. | `max.poll.interval.ms` exceeded during slow batch processing, triggering stop-the-world rebalance. | Increase `max.poll.interval.ms`, reduce `max.poll.records`, or decouple heavy work to async workers. |

---

## 12. Security

1. **Transport Encryption & mTLS**:
   - Encrypt both client-to-server (`2379`) and peer-to-peer (`2380`) traffic with TLS 1.3/1.2.
   - Enforce **mTLS** (`client-cert-auth: true`) with distinct CAs or strict SAN/EKU checks so compromised client certs cannot impersonate Raft peers.
2. **Authentication & RBAC**:
   - Enable `etcd` RBAC (`etcdctl auth enable`) or Consul ACLs (`acl { enabled = true, default_policy = "deny" }`) with least-privilege prefix/service rules.
   - In Redis 6+, replace shared `requirepass` with per-application **Redis ACLs** (`ACL SETUSER app1 on >secret ~app1:* +@read +@write -@dangerous`). Disable/rename `FLUSHALL`, `CONFIG`, `DEBUG` for untrusted clients.
3. **Secrets & Encryption at Rest**:
   - `etcd` stores Kubernetes Secrets in plaintext BoltDB unless **encryption at rest** (`EncryptionConfiguration` KMS/AES-CBC/AES-GCM) is enabled at the API server layer.
   - Protect `/var/lib/etcd`, `/etc/etcd/pki/*.key`, and Redis RDB/AOF snapshots with `0600`/`0700` permissions.
4. **Network Segmentation**:
   - Never expose `2379/2380` (etcd), `6379` (Redis), or `9092` (Kafka) to the public internet. Bind to private management/cluster VLANs and enforce host firewall rules.

---

## 13. Advanced Engineering

### Performance Tuning & Scaling Limits
- **Consensus Latency vs. Quorum Size**: A 3-node Raft cluster tolerates 1 failure; a 5-node cluster tolerates 2 failures; a 7-node cluster rarely improves availability enough to justify higher `AppendEntries` fan-out and network/CPU overhead.
- **Heartbeat & Election Tuning (`etcd`)**: Default `heartbeat-interval=100ms`, `election-timeout=1000ms`. Across WAN/multi-AZ links with 30ms RTT, increase `heartbeat-interval=250` and `election-timeout=2500` (rule of thumb: `election-timeout >= 10 * RTT`, `heartbeat-interval <= election-timeout / 10`).
- **Redis Memory & Persistence Trade-offs**:
  - `RDB`: Compact point-in-time snapshots via `fork()`, fast restart, potential data loss between snapshots.
  - `AOF` (`appendfsync everysec`): At most 1 second of data loss, larger disk footprint, background rewrite (`BGREWRITEAOF`).
  - Disable persistence entirely for pure ephemeral caches to eliminate `fork()` CoW latency spikes.
- **Kafka Throughput**: Scale horizontally by increasing **partition count** (parallelism unit for consumers). Use `acks=all` + `min.insync.replicas=2` + `replication.factor=3` for zero-data-loss durability, trading ~1–3ms write latency for safety.

---

## 14. Laboratory

### Lab L1-A: 3-Node `etcd` Consensus, Quorum Loss, and Fault Injection

1. **Learning Objective**: Deploy a 3-node `etcd` cluster, observe Raft leader election and linearizable reads, and diagnose quorum loss and recovery via deliberate fault injection.
2. **Required Knowledge**: Linux networking (`ss`, `ip`, `nft`), `systemd`, TLS basics, Raft fundamentals.
3. **Required Environment**: 3 Linux VMs or containers (`node1`, `node2`, `node3`) on a shared private subnet (`10.0.1.0/24`).
4. **Topology**:
   ```
   [Client] ---> (10.0.1.11:2379) node1 [Raft] <---> node2 (10.0.1.12:2380)
                                    ^                  ^
                                    +---> node3 <------+
                                       (10.0.1.13:2380)
   ```
5. **Addressing & Naming Plan**:
   - `node1`: `10.0.1.11` | `node2`: `10.0.1.12` | `node3`: `10.0.1.13`
6. **Initial Conditions**: Fresh Debian 12 or Rocky 9 nodes, `chronyd` synced, firewall permitting `2379-2380/tcp`.
7. **Tasks**:
   - Step 1: Configure and start `etcd` on all 3 nodes per Section 9.
   - Step 2: Verify cluster health and identify the current Raft leader.
   - Step 3: Write key `/lab/state` = `"v1"` and start a watch (`etcdctl watch /lab/ --prefix`).
   - Step 4: Execute Fault Injection 1 and 2 below, observing behavior at each stage.
8. **Expected Behavior**:
   - Cluster elects 1 leader in Term 2+.
   - Losing 1 follower or the leader (with 2 nodes remaining) triggers re-election within `election-timeout` (~1s); writes/reads continue succeeding.
   - Losing 2 nodes (leaving 1 of 3) breaks majority quorum ($1 < 2$); writes and linearizable reads fail/time out, while serializable reads (`--consistency=s`) still return local state.
9. **Verification Commands & Expected Outputs**:
   ```bash
   etcdctl --endpoints=10.0.1.11:2379,10.0.1.12:2379,10.0.1.13:2379 endpoint status -w table
   # Expected: 3 rows, 1 with IS LEADER=true
   ```
10. **Failure Scenarios (Fault Injection)**:
    - **Fault 1 (Leader Crash)**: Identify the leader and run `sudo systemctl stop etcd` on it. Observe re-election time and verify `etcdctl put /lab/state "v2"` succeeds on the remaining 2 nodes.
    - **Fault 2 (Quorum Loss via Network Partition)**: On `node2`, drop peer traffic using `nftables` (`sudo nft add rule inet filter input tcp dport 2380 drop`). Now only 1 node is reachable. Attempt `etcdctl put /lab/state "v3"` and `etcdctl get /lab/state --consistency=s`.
11. **Systematic Troubleshooting Guide**:
    - Check `systemctl status etcd` on each node.
    - Run `ss -tnp | grep 2380` to verify peer TCP connections.
    - Inspect `journalctl -u etcd -n 50` for `raft.node: lost leader` or `connection refused`.
    - Inspect `sudo nft list ruleset` to isolate the injected packet drop.
12. **Cleanup and Recovery**:
    - Remove the `nft` drop rule (`sudo nft flush table inet filter` or delete specific handle) and `sudo systemctl start etcd` on the stopped node. Confirm all 3 nodes rejoin the same `RAFT TERM` and `RAFT INDEX`.
13. **Further Experiments**:
    - Artificially slow disk I/O on the leader using `tc` or `cgroups` `blkio` throttling and observe `heartbeat` warnings in `journalctl`.

---

## 15. Assessment

| Level | Focus | Assessment Task / Question |
| :--- | :--- | :--- |
| **Level 1 (Foundational)** | Concepts & Vocabulary | Explain why an `etcd` or Raft cluster requires $2f+1$ nodes (odd numbers like 3 or 5) rather than 2 or 4 nodes. |
| **Level 2 (Operational)** | CLI & Inspection | Given a 3-node `etcd` cluster, use `etcdctl` to identify the current leader, check DB size, and verify whether a node is lagging in Raft index. |
| **Level 3 (Implementation)** | Configuration & Deployment | Configure a Redis instance with AOF persistence (`everysec`), an ACL user restricted to `app:*` keys, and `maxmemory-policy allkeys-lru`. |
| **Level 4 (Diagnostics)** | Troubleshooting | A Kafka consumer group stops making progress and repeatedly logs `CommitFailedException` / rebalance loops. Diagnose the root cause using consumer metrics and broker configs. |
| **Level 5 (Architecture)** | Trade-off Design | Design an order-processing workflow spanning Payment, Inventory, and Shipping microservices without 2PC. Justify your choice of Saga + Transactional Outbox, idempotency keys, and PACELC classification. |

---

## 16. References

1. Lamport, L. (1978). *Time, Clocks, and the Ordering of Events in a Distributed System*. Communications of the ACM, 21(7), 558–565.
2. Lamport, L., Shostak, R., & Pease, M. (1982). *The Byzantine Generals Problem*. ACM TOPLAS, 4(3), 382–401.
3. Fischer, M. J., Lynch, N. A., & Paterson, M. S. (1985). *Impossibility of Distributed Consensus with One Faulty Process*. Journal of the ACM, 32(2), 374–382.
4. Lamport, L. (2001). *Paxos Made Simple*. ACM SIGACT News, 32(4), 18–25.
5. Ongaro, D., & Ousterhout, J. (2014). *In Search of an Understandable Consensus Algorithm*. USENIX Annual Technical Conference (ATC '14), 305–320.
6. Brewer, E. (2012). *CAP Twelve Years Later: How the "Rules" Have Changed*. IEEE Computer, 45(2), 23–29.
7. Gilbert, S., & Lynch, N. (2002). *Brewer's Conjecture and the Feasibility of Consistent, Available, Partition-Tolerant Web Services*. ACM SIGACT News, 33(2), 51–59.
8. Abadi, D. J. (2012). *Consistency Tradeoffs in Modern Distributed Database System Design: CAP is Only Part of the Story*. IEEE Computer, 45(2), 37–42.
9. Vogels, W. (2009). *Eventually Consistent*. Communications of the ACM, 52(1), 40–44.
10. DeCandia, G., et al. (2007). *Dynamo: Amazon's Highly Available Key-value Store*. ACM SOSP '07, 205–220.
11. Kreps, J., Narkhede, N., & Rao, J. (2011). *Kafka: a Distributed Messaging System for Log Processing*. NetDB '11.
12. Kleppmann, M. (2017). *Designing Data-Intensive Applications*. O'Reilly Media.
13. Official Documentation: [etcd Documentation](https://etcd.io/docs/), [HashiCorp Consul Documentation](https://developer.hashicorp.com/consul/docs), [Redis Documentation](https://redis.io/docs/), [Apache Kafka Documentation](https://kafka.apache.org/documentation/).
14. Linux `man-pages`: `fsync(2)`, `fdatasync(2)`, `sendfile(2)`, `epoll_wait(2)`, `clock_gettime(2)`.
