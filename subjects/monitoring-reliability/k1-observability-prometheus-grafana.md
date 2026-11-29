# K1: Observability, Prometheus, Grafana, and Centralized Logging

> **Domain:** K — Monitoring, Observability, and Reliability  
> **Subject Code:** K1  
> **Prerequisites:** Linux Process & Kernel Fundamentals, Networking (TCP/IP, HTTP, TLS), `systemd` Service Management

---

## 1. Introduction and Problem Definition

Distributed systems fail in ways that single-host systems do not: partial network partitions, tail-latency amplification across microservices, silent queue backlogs, clock skew, and cascading retries. Without systematic telemetry, operators are reduced to guesswork—restarting services blindly without knowing *what* failed, *where* latency accumulated, or *why* an outage occurred.

### Monitoring vs. Observability

| Dimension | Traditional Monitoring | Observability |
| :--- | :--- | :--- |
| **Core Question** | "Is the system healthy?" (*Known-unknowns*) | "Why is the system behaving this way?" (*Unknown-unknowns*) |
| **Data Model** | Pre-aggregated metrics, threshold checks (CPU > 90%) | High-cardinality structured events, traces, logs, and metrics |
| **Failure Mode** | Thresholds miss novel failure modes (e.g., 1 tenant timing out) | Arbitrary slicing/dicing by `user_id`, `az`, `pod`, `build_sha` |
| **Approach** | **Black-box** (external probes) + basic host checks | **White-box** (instrumented internals) + black-box probes |
| **Output** | Binary alerts (OK / CRIT) and static dashboards | Iterative hypothesis testing and root-cause isolation |

**Why both are required:** Monitoring tells you *when* a system violates a service-level objective (symptom detection). Observability gives you the diagnostic resolution to explain *why* it happened without deploying new debug code.

### Historical Motivation and Alternatives

Early Unix monitoring relied on polling local `/proc` counters (`sar`, `vmstat`) and shipping unstructured text logs over UDP (`syslog`). Enterprise NMS tools (Nagios, Icinga, Zabbix) introduced scheduled check scripts and SNMP polling, which struggled with ephemeral containers and dynamic cloud autoscaling because static host inventories broke when pods lived for minutes.

Modern cloud-native stacks converged on:
- **Metrics:** Prometheus (pull-based TSDB), VictoriaMetrics, Thanos/Mimir, InfluxDB, Datadog.
- **Logs:** `rsyslog` / `syslog-ng` (OS/network), Fluent Bit / Vector (shippers), Grafana Loki, Elasticsearch/OpenSearch.
- **Traces:** OpenTelemetry (OTel) SDKs/Collector, Jaeger, Grafana Tempo.

---

## 2. History and Terminology

### Evolution
- **1980s–2001:** BSD `syslog` (informal, later standardized in RFC 3164 and RFC 5424).
- **2012:** SoundCloud created **Prometheus**, inspired by Google's **Borgmon** (white-box time-series monitoring with a functional query language and dynamic service discovery). Donated to CNCF in 2016.
- **2014:** **Grafana** forked from Kibana 3 to provide time-series visualization across Graphite, InfluxDB, and later Prometheus.
- **2018:** **Grafana Loki** introduced "Prometheus for logs"—indexing only stream metadata labels rather than full-text log bodies.
- **2019:** OpenTracing and OpenCensus merged into **OpenTelemetry (OTel)** under CNCF to standardize metrics, logs, and traces.

### Canonical Vocabulary
- **Telemetry:** Automated generation, collection, and transmission of measurements (`metrics`, `logs`, `traces`).
- **Time Series:** A stream of `(timestamp, float64_value)` pairs uniquely identified by a metric name and an unordered set of `key=value` **labels**.
- **Cardinality:** The number of unique time series (unique combinations of metric name + label values). High-cardinality labels (e.g., `user_id`, `request_id`) cause memory exhaustion in TSDB inverted indexes.
- **Exposition Format:** Text-based (or OpenMetrics/protobuf) HTTP payload exposed on `/metrics` for Prometheus scraping.
- **Exporter:** A sidecar or standalone daemon that translates non-Prometheus telemetry (kernel `/proc`, MySQL `SHOW GLOBAL STATUS`, ICMP probes) into the Prometheus exposition format.
- **Alert Fatigue:** Operator desensitization caused by high-noise, non-actionable, or redundant pages.
- **Burn Rate:** The rate at which an error budget is consumed relative to the SLO window (burn rate `1.0` consumes 100% of the budget in exactly the SLO window).

---

## 3. Fundamentals

### The Three Pillars of Observability

1. **Metrics (Aggregatable Numeric Measurements):**
   Compact, fixed-overhead numbers sampled over time. Ideal for alerting, capacity planning, and dashboards. Lose per-request context.
   - **Counter:** Monotonically increasing cumulative value (e.g., `http_requests_total`). Resets to `0` only on process restart. Always query with `rate()` or `increase()`.
   - **Gauge:** Point-in-time value that can go up or down (e.g., `node_memory_MemAvailable_bytes`, `go_goroutines`).
   - **Histogram:** Client-side bucketed observations (`_bucket{le="0.1"}`, `_sum`, `_count`). Cumulative buckets allow server-side quantile estimation (`histogram_quantile()`) and aggregation across instances.
   - **Summary:** Client-side pre-computed quantiles (`quantile="0.99"`). Cannot be meaningfully aggregated across multiple instances.

2. **Logs (Discrete Timestamped Events):**
   Immutable records of discrete occurrences. Structured logs (JSON/logfmt) enable deterministic parsing; unstructured logs require fragile regexes.

3. **Traces (Request-Scoped Causal Graphs):**
   Track a single request across process and network boundaries.
   - **Trace:** A DAG of **Spans** sharing a `trace_id`.
   - **Span:** A timed operation with `span_id`, `parent_span_id`, start/end timestamps, attributes, and status.
   - **Context Propagation:** Passing `traceparent` (W3C Trace Context) in HTTP/gRPC headers so downstream services attach child spans to the same trace.

```
[Client] --(traceparent: 00-4bf9...01)--> [API Gateway: Span A (0-120ms)]
                                               |
                                               +--> [Auth Service: Span B (5-25ms)]
                                               +--> [Order Service: Span C (26-115ms)]
                                                         |
                                                         +--> [PostgreSQL: Span D (30-110ms)]
```

### PromQL Data Types & Core Semantics
PromQL evaluates expressions at a query timestamp and returns one of four types:
- **Instant Vector:** Set of time series containing a single sample per series at the evaluation timestamp (e.g., `http_requests_total{job="api"}`).
- **Range Vector:** Set of time series containing a range of samples over a time window (e.g., `http_requests_total{job="api"}[5m]`). Cannot be graphed directly; must be passed to a range function like `rate()`.
- **Scalar:** A simple floating-point value (e.g., `100`).
- **String:** A string value (rarely used in queries).

**`rate()` vs `irate()`:**
- `rate(v[5m])`: Per-second average rate of increase over the entire 5-minute window, automatically handling counter resets and extrapolating to window boundaries. Use for alerting and capacity trends.
- `irate(v[5m])`: Instantaneous per-second rate calculated from only the *last two* data points in the window. Highly sensitive to spikes; never use in alerts.

---

## 4. Architecture

### Prometheus & Alertmanager Ecosystem

Prometheus uses a **pull model**: the server discovers targets via Service Discovery (SD), periodically scrapes HTTP `/metrics` endpoints, stores samples in a local Time-Series Database (TSDB), evaluates recording/alerting rules, and pushes firing alerts to Alertmanager.

```mermaid
flowchart LR
    subgraph Targets["Monitored Targets"]
        App["App (/metrics)"]
        Node["node_exporter (:9100)"]
        Blackbox["blackbox_exporter (:9115)"]
    end

    SD["Service Discovery\n(file_sd, k8s, consul)"] --> Prom
    Prom["Prometheus Server\n(Scraper + TSDB + PromQL)"] -->|HTTP GET /metrics| Targets
    Prom -->|POST /api/v2/alerts| AM["Alertmanager\n(Group, Inhibit, Silence, Route)"]
    AM --> Pager["PagerDuty / Slack / Email"]
    Grafana["Grafana\n(Dashboards & Explore)"] -->|PromQL HTTP API| Prom
```

### Centralized Logging Architecture (Syslog + Shippers + Loki)

```mermaid
flowchart LR
    Kernel["Kernel / systemd-journald"] -->|/run/systemd/journal/syslog| Rsyslog["rsyslogd\n(RFC 5424 / RainerScript)"]
    AppLog["App Logs (/var/log/*.log)"] --> Shipper["Fluent Bit / Vector"]
    Rsyslog -->|TCP+TLS :6514| Shipper
    Shipper -->|HTTP POST /loki/api/v1/push| Loki["Grafana Loki\n(Distributor -> Ingester -> Object Store)"]
    Grafana["Grafana"] -->|LogQL| Loki
```

---

## 5. Internal Mechanisms

### Prometheus TSDB Storage Engine
Prometheus TSDB (v2/v3) is optimized for high write throughput of append-only time series:
1. **Head Block (In-Memory + WAL):** Incoming samples are appended to the **Write-Ahead Log (WAL)** (`/var/lib/prometheus/wal/`) via sequential writes for crash recovery, and buffered in the mutable in-memory **Head** block.
2. **Chunk Encoding:** Every 2 hours, completed series chunks are compressed using **Gorilla XOR** encoding for `float64` values (XORing consecutive values and storing only changed bits) and **delta-of-delta** encoding for `int64` timestamps. Typical compression achieves ~1.3–1.5 bytes per sample.
3. **Compaction & Inverted Index:** The Head block is flushed to immutable on-disk **2-hour blocks** (`ulid/` directories containing `chunks/`, `index`, `meta.json`, `tombstones`). An **inverted index** maps label pairs (`job="api"`) to posting lists of series IDs. Background compaction merges smaller blocks into larger blocks (up to retention limits) to bound file descriptor counts and speed up queries.

### Scrape Lifecycle & Config Reload
1. Prometheus parses `prometheus.yml` on startup.
2. For each `scrape_config`, a scrape loop runs every `scrape_interval` with a `scrape_timeout` (must be `<= scrape_interval`).
3. Prometheus appends synthetic metrics per scrape: `up{job="...", instance="..."}` (`1` = success, `0` = failure) and `scrape_duration_seconds`.
4. Configuration reloads occur without restarting via `SIGHUP` (`kill -HUP <pid>`) or `POST /-/reload` (if `--web.enable-lifecycle` is set). Reloads are **atomic and fail-closed**: if the new config is invalid, Prometheus logs an error and keeps running with the previous valid config.

### Alertmanager Deduplication & HA Gossip
Alertmanager receives alert payloads from multiple Prometheus servers (often an HA pair). It deduplicates identical alert fingerprints, groups them by `group_by` labels, waits `group_wait` before firing the initial notification (to batch simultaneous failures), and uses a **HashiCorp Memberlist gossip mesh** (TCP/UDP port `9094`) to synchronize silence and notification state across Alertmanager replicas.

---

## 6. Dependencies

| Component | Required OS / Network / Package Dependencies | Why Required |
| :--- | :--- | :--- |
| **Prometheus** | Synchronized clock (`chrony`/`systemd-timesyncd`), local POSIX filesystem with sufficient IOPS/inodes, outbound TCP to target `/metrics` ports, `prometheus` system user | Accurate sample timestamps; TSDB WAL & mmap'd blocks require POSIX `mmap` and reliable fsync (avoid NFS for TSDB data); least-privilege execution |
| **node_exporter** | Read access to `/proc`, `/sys`, `/run/udev` | Collects kernel CPU, memory, disk, and network statistics directly from procfs/sysfs |
| **Alertmanager** | Outbound HTTPS/SMTP to receivers; TCP/UDP `9094` between peers (if HA) | Notification delivery and cluster state gossip |
| **Grafana** | SQLite (default) or PostgreSQL/MySQL; outbound HTTP to Prometheus/Loki | Persisting dashboards, users, orgs, and alert rules |
| **rsyslog** | `imuxsock` (`/dev/log`) or `imjournal` (`/run/log/journal`), `libestr`, `libfastjson`, `gnutls`/`openssl` (for TLS) | Ingesting local kernel/systemd logs and encrypting forwarded log streams |

---

## 7. Command-Line Interface

### Primary Tool Analysis: `promtool` (13-Dimension Analysis)

1. **Binary identity:** `/usr/bin/promtool` (or `/usr/local/bin/promtool`), part of the upstream `prometheus` distribution suite (written in Go).
2. **Purpose & problem solved:** Offline validation, unit testing, debugging, and TSDB inspection for Prometheus configurations, recording/alerting rules, metrics exposition, and TSDB blocks—preventing broken configs or faulty PromQL expressions from reaching production.
3. **Syntax grammar:**
   ```text
   promtool [global-flags] <command> [subcommand] [flags] [arguments...]
   ```
   Core commands: `check config`, `check rules`, `check metrics`, `test rules`, `query instant`, `query range`, `tsdb analyze`, `tsdb dump`, `debug pprof`.
4. **Options & modifiers:**
   - `--extended` (with `tsdb analyze`): Prints detailed cardinality per metric/label.
   - `--lint=all` (with `check config` / `check rules`): Enables strict linter checks for naming and best practices.
   - `--format=json` (with `query instant` / `query range`): Outputs machine-readable JSON instead of text.
5. **Input:** File paths (`prometheus.yml`, `rules.yml`, test YAML files), `stdin` (e.g., `curl -s localhost:9100/metrics | promtool check metrics`), or HTTP API URLs (`http://localhost:9090`).
6. **Output:** Human-readable `SUCCESS` / `FAILED` summaries on `stdout`, JSON when `--format=json` is used, and structured parse/lint errors on `stderr`.
7. **Side effects:** `check` and `test` commands are read-only. `tsdb create-blocks-from openmetrics` writes new TSDB block directories to disk.
8. **Permissions:** Unprivileged user for `check`/`test`/`query`. Needs read permissions on `/var/lib/prometheus` for `tsdb` subcommands.
9. **Exit status:** `0` on valid config/passing unit tests; `1` on syntax, semantic, or test assertion failures; `2` on invalid CLI flags.
10. **Verification:** Run `promtool check config /etc/prometheus/prometheus.yml` before every `systemctl reload prometheus`, or integrate into CI/CD pipelines.
11. **Error diagnosis:**
    - `yaml: unmarshal errors: line 14: field scrape_interval not found in type config.plain` → Misindented `scrape_interval` or placed under wrong YAML block.
    - `FAILED: rules/alerts.yml: ... parse error: unexpected character` → Invalid PromQL syntax in `expr:`.
12. **Discovery:** `promtool --help`, `promtool check --help`, `command -v promtool`, upstream docs (`prometheus.io/docs/prometheus/latest/command-line/promtool/`). Note: upstream tarball installs do not ship `man` pages; Debian's `prometheus` package ships generated man pages (`man promtool`).
13. **Distribution/version notes:** Debian/Ubuntu `apt install prometheus` installs `promtool` at `/usr/bin/promtool` (often older LTS versions). RHEL/Rocky lacks Prometheus in base repos (available via EPEL or upstream tarballs). `promtool` v2.x vs v3.x: v3.0 deprecated legacy flags and tightened UTF-8 label validation.

### Supporting CLI Tools (Quick Reference)
- `amtool`: Alertmanager CLI (`amtool check-config alertmanager.yml`, `amtool alert query`, `amtool silence add`).
- `rsyslogd -N1`: Validates `/etc/rsyslog.conf` syntax and module loading without starting the daemon.
- `logger -p local0.err "test message"`: Injects a test syslog message into `/dev/log` to verify log pipelines.

---

## 8. Configuration Language

### 8.1 `prometheus.yml` Grammar
- **Purpose & parser:** Parsed by Prometheus (`gopkg.in/yaml.v2` / `yaml.v3` Go YAML parser) on startup and `SIGHUP`/`/-/reload`.
- **Lexical & syntactic structure:** Indentation-sensitive YAML (spaces only, never tabs). Comments start with `#`. Key-value pairs (`key: value`), lists (`- item`), and nested maps.
- **Data types & primitives:**
  - `duration`: `[0-9]+(y|w|d|h|m|s|ms)` (e.g., `15s`, `1m30s`).
  - `label_name`: Must match `[a-zA-Z_][a-zA-Z0-9_]*` (reserved `__` prefix is internal/meta-labels).
  - `regex`: Go RE2 syntax (implicitly anchored `^(?:...)$` in relabel configs).
- **Scope & precedence:** `global:` sets defaults (`scrape_interval`, `evaluation_interval`, `scrape_timeout`, `external_labels`). Per-job `scrape_configs` override `global:` settings. `relabel_configs` run *before* scraping (modifying target labels/metadata); `metric_relabel_configs` run *after* scraping (dropping or rewriting ingested series).
- **Validation & error behavior:** `promtool check config /etc/prometheus/prometheus.yml`. **Fail-closed** on startup (daemon exits non-zero) and reload (keeps old config).

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

rule_files:
  - /etc/prometheus/rules/*.yml

alerting:
  alertmanagers:
    - static_configs:
        - targets: ["127.0.0.1:9093"]

scrape_configs:
  - job_name: "node"
    scrape_interval: 10s          # Overrides global 15s
    static_configs:
      - targets: ["10.0.1.10:9100", "10.0.1.11:9100"]
    relabel_configs:
      - source_labels: [__address__]
        regex: "([^:]+):\\d+"
        target_label: instance
        replacement: "${1}"
```

### 8.2 `alertmanager.yml` Grammar
- **Purpose & parser:** Parsed by Alertmanager on startup and `SIGHUP` / `POST /-/reload`.
- **Scope & inheritance:** `route:` defines a recursive tree. Child `routes` inherit `group_by`, `group_wait`, `group_interval`, `repeat_interval`, and `receiver` from their parent unless explicitly overridden.
- **Key routing semantics:** By default, a matching child route stops evaluation (`continue: false`). Setting `continue: true` allows an alert to match multiple sibling routes.
- **Validation:** `amtool check-config /etc/alertmanager/alertmanager.yml`. Fail-closed on startup/reload.

### 8.3 `rsyslog.conf` Grammar (RainerScript)
- **Purpose & parser:** Parsed by `rsyslogd` at startup (`/etc/rsyslog.conf` and `/etc/rsyslog.d/*.conf`).
- **Lexical & syntactic structure:** Supports three syntaxes—legacy `sysklogd` (`facility.severity /var/log/file`), legacy `$Directives`, and modern **RainerScript** (`module(...)`, `input(...)`, `action(...)`, `if ... then { ... }`). Modern configurations should strictly use RainerScript for clarity and queue control.
- **Validation & error behavior:** `rsyslogd -N1` (level 1 syntax check). `rsyslog` is **fail-partial**: invalid `action()` blocks may be skipped while valid rules continue running, logging errors to `syslog` itself.

```text
# Modern RainerScript (/etc/rsyslog.d/10-forward.conf)
module(load="imuxsock")
module(load="imjournal" StateFile="imjournal.state")

if ($syslogseverity <= 4) then {
    action(
        type="omfwd"
        target="logs.internal.example"
        port="6514"
        protocol="tcp"
        StreamDriver="gtls"
        StreamDriverMode="1"
        StreamDriverAuthMode="x509/name"
        queue.type="LinkedList"
        queue.filename="fwd_queue"
        queue.saveOnShutdown="on"
        action.resumeRetryCount="-1"
    )
}
```

### 8.4 Grafana Provisioning Grammar
Grafana supports declarative YAML provisioning in `/etc/grafana/provisioning/datasources/` and `/etc/grafana/provisioning/dashboards/`, preventing manual UI drift:
- `apiVersion: 1`, `datasources:` list with `uid`, `type: prometheus`, `url`, `isDefault: true`, and `jsonData`/`secureJsonData`.

---

## 9. Installation and Implementation

### Manual Upstream Deployment (Prometheus + node_exporter)
Installing from upstream binaries ensures current versions and transparent understanding of every file, user, and systemd unit:

```bash
# 1. Create dedicated unprivileged system user and directories
sudo useradd --no-create-home --shell /usr/sbin/nologin prometheus
sudo mkdir -p /etc/prometheus/rules /var/lib/prometheus
sudo chown -R prometheus:prometheus /etc/prometheus /var/lib/prometheus

# 2. Extract upstream tarball (verify SHA256 checksum first)
tar -xzf prometheus-2.53.0.linux-amd64.tar.gz
sudo cp prometheus-2.53.0.linux-amd64/{prometheus,promtool} /usr/local/bin/
sudo chown prometheus:prometheus /usr/local/bin/{prometheus,promtool}
```

Create `/etc/systemd/system/prometheus.service`:
```ini
[Unit]
Description=Prometheus Monitoring System
Wants=network-online.target
After=network-online.target

[Service]
User=prometheus
Group=prometheus
Type=simple
ExecStart=/usr/local/bin/prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/var/lib/prometheus/ \
  --storage.tsdb.retention.time=15d \
  --web.enable-lifecycle
ExecReload=/bin/kill -HUP $MAINPID
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now prometheus
```

### Distribution Differences: Debian/Ubuntu vs. RHEL-Family

| Aspect | Debian / Ubuntu | RHEL / Rocky / AlmaLinux |
| :--- | :--- | :--- |
| **Package Availability** | `prometheus`, `prometheus-node-exporter`, `prometheus-alertmanager` in `apt` | Not in BaseOS/AppStream; use upstream tarballs or EPEL/Grafana repos |
| **Service User** | `prometheus` | `prometheus` (manual) or `grafana` (from Grafana RPM) |
| **Config / Data Paths (Pkg)** | `/etc/prometheus/prometheus.yml`, `/var/lib/prometheus/metrics2/` | `/etc/prometheus/prometheus.yml`, `/var/lib/prometheus/` |
| **Syslog Ingestion** | `rsyslog` (optional on modern Debian; `systemd-journald` default) | `rsyslog` via `imjournal` module; SELinux restricts non-standard ports (`semanage port`) |
| **Firewall** | `ufw` / `nftables` (open `9090/tcp`, `9100/tcp`, `3000/tcp`) | `firewalld` (`firewall-cmd --add-port=9090/tcp --permanent`) |

---

## 10. Verification

Prove end-to-end correctness across every layer:
1. **Syntax & Rules:**
   ```bash
   promtool check config /etc/prometheus/prometheus.yml
   amtool check-config /etc/alertmanager/alertmanager.yml
   rsyslogd -N1
   ```
2. **Service & Socket State:**
   ```bash
   systemctl status prometheus alertmanager grafana-server
   ss -tulpn | grep -E '9090|9093|9100|3000'
   ```
3. **Protocol-Level Probes:**
   ```bash
   # Verify exporter exposition format
   curl -s http://localhost:9100/metrics | promtool check metrics
   # Verify Prometheus target health via API
   curl -s http://localhost:9090/api/v1/targets | jq '.data.activeTargets[] | {job: .labels.job, health: .health, lastError: .lastError}'
   # Verify PromQL evaluation
   curl -s --data-urlencode 'query=up' http://localhost:9090/api/v1/query | jq .
   ```
4. **Log Pipeline Probe:**
   ```bash
   logger -p local0.warn "SEA_LOG_PROBE_TEST"
   journalctl -n 5 --no-pager
   ```

---

## 11. Troubleshooting

### 10-Step Structured Engineering Diagnostic Method
1. **Define the symptom precisely:** Is data missing in Grafana, failing to scrape in Prometheus, or failing to notify in Alertmanager?
2. **Check process & systemd state:** `systemctl status <svc>` and `journalctl -u <svc> -n 50`.
3. **Verify configuration syntax:** Run `promtool check config` / `amtool check-config` / `rsyslogd -N1`.
4. **Check listening sockets & ports:** `ss -tulpn` to confirm bind address (`127.0.0.1` vs `0.0.0.0`).
5. **Test network & firewall reachability:** `curl -v http://<target>:9100/metrics` from the *Prometheus host* (tests routing, `nftables`/`firewalld`, TLS).
6. **Inspect scrape status & errors:** Check `up == 0` or Prometheus `/targets` (`context deadline exceeded` = timeout; `connection refused` = target down).
7. **Inspect TSDB / memory health:** Check `prometheus_tsdb_head_series` and `process_resident_memory_bytes` for cardinality explosions.
8. **Verify PromQL / LogQL logic:** Test sub-expressions in Prometheus UI Graph/Explore; check for missing labels or wrong time ranges.
9. **Trace Alertmanager routing:** Use `amtool alert` and `amtool config routes test` to see which route and receiver matched.
10. **Verify external dependencies:** Check DNS resolution, NTP/chrony clock sync (`chronyc tracking`), and disk space (`df -h /var/lib/prometheus`).

### Common Real-World Failure Modes
- **Cardinality Explosion (OOMKill):** An unindexed label like `request_id` or `url_path` creates millions of unique series. Prometheus Head block memory balloons until the Linux OOM killer terminates `prometheus` (`dmesg -T | grep -i oom`). *Fix:* Drop high-cardinality labels in `metric_relabel_configs` or fix instrumentation.
- **Flat-line Graphs with `rate()`:** Querying `rate(metric[15s])` when `scrape_interval` is `15s` yields empty results because `rate()` requires at least 2 samples inside the range window. *Fix:* Always set range window $\ge 4 \times \text{scrape\_interval}$ (e.g., `[1m]`).
- **Missing Alerts Due to Inhibition or Silences:** An alert fires in Prometheus (`/alerts` shows `FIRING`) but no Slack/page arrives. Often caused by an overly broad `inhibit_rules` matcher or `continue: false` on a parent route.

---

## 12. Security

1. **Transport Encryption & Authentication:** By default, Prometheus `/metrics` endpoints and Alertmanager APIs serve unauthenticated plaintext HTTP. Use `--web.config.file=web.yml` to enforce **TLS** and **basic auth** (bcrypt-hashed passwords) or **mTLS** client certificates.
2. **Principle of Least Privilege:** Run `prometheus`, `node_exporter`, `alertmanager`, and `grafana-server` as dedicated non-root system users (`nologin` shell). Never run exporters as `root` unless strictly required for specific kernel probes, and prefer Linux capabilities over full root.
3. **Network Segmentation:** Bind exporters to internal management/overlay interfaces or restrict port `9100` via `nftables`/`firewalld` so only the Prometheus server IP can scrape `/metrics` (which can leak hostnames, mount points, and kernel versions).
4. **Secrets & PII in Logs:** Never log bearer tokens, passwords, or PII in application logs. Use Fluent Bit/Vector `modify` or `remap` (VRL) transforms to redact sensitive fields before shipping to Loki.
5. **Syslog Security:** Plaintext UDP/514 syslog is spoofable and unencrypted. Use RFC 5424 over TCP+TLS (`gtls`/`ossl` on port `6514`) with mutual X.509 verification.

---

## 13. Advanced Engineering

### Alerting Design: Symptom-Based vs. Cause-Based
- **Cause-based alerting** (e.g., "CPU > 85%", "Disk Queue > 10") pages engineers even when users are unaffected, causing alert fatigue.
- **Symptom-based alerting** pages on user-visible impact (e.g., "HTTP 5xx error rate > 1%", "p99 checkout latency > 500ms", or **Multi-Window Multi-Burn-Rate SLO alerts**). Cause metrics belong on diagnostic dashboards, not pagers.

### Scaling Prometheus: Federation, Remote Write, Thanos/Mimir
A single Prometheus instance scales vertically to millions of active series, but lacks global views and long-term HA object storage:
- **Hierarchical Federation:** A global Prometheus scrapes `/federate` from regional Prometheus servers for aggregated recording rules.
- **Remote Write (`remote_write`):** Streams samples over HTTP/Protobuf (Snappy-compressed) to long-term distributed TSDBs (**Grafana Mimir**, **Thanos Receive**, **VictoriaMetrics**).
- **Thanos Sidecar:** Runs alongside Prometheus, uploads 2-hour TSDB blocks to S3/GCS, and exposes a gRPC StoreAPI for global deduplicated PromQL queries.

### Exemplars (Connecting Metrics to Traces)
OpenMetrics supports **Exemplars**: attaching a `trace_id` sample to a histogram bucket increment. In Grafana, clicking an exemplar dot on a p99 latency spike jumps directly to the exact Tempo/Jaeger trace that caused the spike.

---

## 14. Practical Laboratories

### Lab K1: Prometheus + Alertmanager Deployment & Fault Injection

1. **Learning Objective:** Deploy Prometheus, `node_exporter`, and Alertmanager manually; configure a symptom-based alerting rule; inject scrape, cardinality/syntax, and routing faults; and diagnose systematically.
2. **Required Knowledge:** Linux `systemd`, HTTP, YAML, basic PromQL.
3. **Required Environment:** 1 Linux VM (Debian 12 or Rocky 9) or 3 OCI containers on a shared bridge network.
4. **Topology:**
   ```text
   [node_exporter :9100] <---scrape--- [Prometheus :9090] ---alerts---> [Alertmanager :9093]
                                              ^
                                              | PromQL
                                       [Grafana :3000]
   ```
5. **Addressing & Naming Plan:** `127.0.0.1:9100` (`node_exporter`), `127.0.0.1:9090` (`prometheus`), `127.0.0.1:9093` (`alertmanager`).
6. **Initial Conditions:** Clean Linux host with `curl`, `jq`, and `tar` installed.
7. **Tasks:**
   - Install `prometheus`, `promtool`, `node_exporter`, and `alertmanager` as systemd services under unprivileged users.
   - Configure `prometheus.yml` to scrape `prometheus` and `node_exporter` every `10s`.
   - Write an alerting rule `InstanceDown` (`expr: up == 0`, `for: 30s`).
   - Validate with `promtool check config` and `promtool check rules`, then start services.
8. **Expected Behavior:** Both targets show `health: "up"` in Prometheus; no alerts firing.
9. **Verification Commands:**
   ```bash
   promtool check config /etc/prometheus/prometheus.yml
   curl -s http://127.0.0.1:9090/api/v1/targets | jq '.data.activeTargets[].health'
   # Expected: "up", "up"
   ```
10. **Failure Scenarios (Deliberate Fault Injection):**
    - **Fault A (Scrape Timeout / Down):** Stop `node_exporter` (`systemctl stop node_exporter`) and observe `up{job="node"}` transition to `0` and `InstanceDown` fire after `30s`.
    - **Fault B (Broken Reload):** Introduce a tab character in `prometheus.yml` and send `SIGHUP` (`systemctl reload prometheus`). Verify Prometheus rejects the reload and stays up with the old config.
    - **Fault C (Dead Rate Query):** Query `rate(node_cpu_seconds_total[5s])` (shorter than `10s` scrape interval) and observe empty vector.
11. **Systematic Troubleshooting Guide:** Follow the 10-step method in Section 11: check `journalctl -u prometheus`, run `promtool check config`, inspect `/api/v1/targets` `lastError`, and adjust range vector to `[1m]`.
12. **Cleanup and Recovery:** `systemctl start node_exporter`, fix indentation, `promtool check config`, `systemctl reload prometheus`.
13. **Further Experiments:** Write a `promtool test rules` unit test YAML file that mocks `up` values at `0m`, `1m`, `2m` and asserts `InstanceDown` fires at `1m`.

---

## 15. Assessment

| Level | Focus | Assessment Prompt |
| :--- | :--- | :--- |
| **Level 1 (Recall)** | Core Concepts | Explain the difference between a Prometheus Counter and Gauge, and why `rate()` is required for counters. |
| **Level 2 (Comprehension)** | Architecture | Trace the path of a sample from `/metrics` HTTP scrape through the Prometheus WAL, Head block, and 2-hour disk compaction. |
| **Level 3 (Application)** | CLI & Config | Write a `prometheus.yml` `metric_relabel_configs` rule that drops any time series with `instance=~"dev-.*"` and validate it with `promtool`. |
| **Level 4 (Analysis)** | Troubleshooting | An alert `HighErrorRate` is `FIRING` in Prometheus, but no notification reached Slack. List 4 distinct causes in Alertmanager or network state and how to isolate each using `amtool` and `curl`. |
| **Level 5 (Synthesis)** | Architecture Design | Design a multi-region observability architecture for 500 microservices covering metrics, Loki logs, and OTel traces with exemplars, addressing HA, cardinality control, and PII redaction. |

---

## 16. References

- **Prometheus Official Documentation:** *Architecture, TSDB Storage, PromQL, Configuration, `promtool`* — https://prometheus.io/docs/
- **OpenMetrics Specification (CNCF / IETF Draft):** Exposition format specification for metrics and exemplars.
- **Alertmanager Documentation:** *Configuration, Routing Tree, HA Gossip* — https://prometheus.io/docs/alerting/latest/alertmanager/
- **Grafana & Loki Documentation:** *Provisioning, LogQL, Architecture* — https://grafana.com/docs/
- **RFC 5424:** *The Syslog Protocol* (IETF, March 2009).
- **RFC 3164:** *The BSD Syslog Protocol* (Informational, August 2001).
- **W3C Trace Context:** *`traceparent` and `tracestate` HTTP Header Specification* — https://www.w3.org/TR/trace-context/
- **Linux Man-Pages:** `rsyslogd(8)`, `rsyslog.conf(5)`, `logger(1)`, `systemd-journald.service(8)`, `systemd.service(5)`.
