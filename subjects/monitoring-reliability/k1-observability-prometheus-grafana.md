# K1: Observability, Prometheus, Grafana, and Centralized Logging

> **Domain:** K — Monitoring, Observability, and Reliability  
> **Subject Code:** K1  
> **Prerequisites:** Linux Process & Kernel Fundamentals, Networking (TCP/IP, HTTP, TLS), `systemd` Service Management

---

## 1. Introduction and Problem Definition

### The Blindness Problem in Distributed Systems
In a single-process program on a single host, failure is usually total and obvious: the process exits with a non-zero status, writes a stack trace to `stderr`, or hits a kernel panic. In distributed systems, failure is **partial, asynchronous, and emergent**. A microservice architecture can exhibit a 400% spike in p99 checkout latency while CPU utilization sits at 18%, memory usage is flat, and every health check returns `HTTP 200 OK`. Causes include tail-latency amplification across fan-out RPCs, a single noisy-neighbor tenant exhausting a connection pool, silent queue backlogs, clock skew, or cascading retry storms.

Without systematic telemetry, operators are forced into "guesswork operations"—restarting pods or VMs blindly without knowing *what* failed, *where* latency accumulated, or *why* an outage occurred. Observability engineering replaces guesswork with empirical, evidence-driven hypothesis testing.

### Monitoring vs. Observability
A common misconception is that "observability" is merely a marketing rebrand of "monitoring." In reality, they answer fundamentally different operational questions:

| Dimension | Traditional Monitoring | Observability |
| :--- | :--- | :--- |
| **Core Question** | "Is the system healthy?" (*Known-unknowns*) | "Why is the system behaving this way?" (*Unknown-unknowns*) |
| **Data Model** | Pre-aggregated metrics, static threshold checks (`CPU > 90%`) | High-cardinality structured events, distributed traces, logs, and metrics |
| **Failure Mode** | Thresholds miss novel failures (e.g., 1 tenant timing out while global average is healthy) | Arbitrary slicing/dicing by `user_id`, `az`, `pod`, `build_sha`, `tenant_tier` |
| **Approach** | **Black-box** (external HTTP/TCP/ICMP probes) + host resource checks | **White-box** (instrumented application internals) + black-box probes |
| **Output** | Binary alerts (`OK` / `CRIT`) and static dashboards | Iterative hypothesis testing and root-cause isolation without redeploying |

**Why both are required:** Monitoring tells you *when* a system violates a service-level objective (symptom detection—waking up the on-call engineer). Observability gives you the diagnostic resolution to explain *why* it happened without shipping new debug code during an active incident.

### Historical Motivation and Alternatives
Early Unix monitoring relied on polling local `/proc` counters (`sar`, `vmstat`, `iostat`) and shipping unstructured text logs over UDP (`syslog`). Enterprise Network Management Systems (Nagios, Icinga, Zabbix) introduced scheduled check scripts and SNMP polling. That model broke down in the cloud-native era: when containers and autoscaling VMs live for minutes, static host inventories constantly drift and produce false-positive alerts.

Modern cloud-native stacks converged on three specialized telemetry pipelines:
- **Metrics:** Prometheus (pull-based TSDB), VictoriaMetrics, Thanos/Grafana Mimir, InfluxDB.
- **Logs:** `rsyslog` / `syslog-ng` (OS/network), Fluent Bit / Vector (shippers), Grafana Loki, OpenSearch/Elasticsearch.
- **Traces:** OpenTelemetry (OTel) SDKs and Collector, Jaeger, Grafana Tempo.

---

## 2. History and Terminology

### Evolution
- **1980s–2001:** BSD `syslog` emerged informally and was later documented in **RFC 3164** (2001) and standardized with structured data and ISO-8601 timestamps in **RFC 5424** (2009).
- **2012:** SoundCloud engineers created **Prometheus**, inspired by Google's internal **Borgmon**—pioneering white-box time-series monitoring with a functional query language (PromQL) and dynamic service discovery. Prometheus joined the CNCF in 2016 as its second graduated project.
- **2014:** **Grafana** forked from Kibana 3 to provide unified time-series visualization across Graphite, InfluxDB, and Prometheus.
- **2018:** **Grafana Loki** introduced "Prometheus for logs"—indexing only stream metadata labels rather than full-text log bodies, slashing storage and RAM costs by an order of magnitude.
- **2019:** OpenTracing and OpenCensus merged into **OpenTelemetry (OTel)** under the CNCF to standardize vendor-neutral generation and context propagation for metrics, logs, and traces.

### Observability Architecture and Telemetry Primitives
Engineering reliable distributed architectures requires understanding how modern telemetry pipelines process system states:
- **Telemetry Streams**: The automated generation, collection, and aggregation of system health indicators across three core modalities: numeric aggregates (`metrics`), discrete contextual event records (`logs`), and causal execution graphs across distributed services (`traces`).
- **Time Series Data Architecture**: An ordered stream of `(timestamp_ms, float64_value)` sample pairs. In Prometheus, each individual time series is uniquely identified by an immutable composite key consisting of the metric name and an unordered set of key-value dimensions (`http_requests_total{method="GET",status="500"}`).
- **Series Cardinality and Index Explosion**: Cardinality represents the total count of unique active time series held within a Time Series Database (`TSDB`). Adding high-entropy dimensions (such as `user_id`, raw IP addresses, or unbounded URL parameters) triggers an exponential explosion in inverted memory indexes, resulting in catastrophic out-of-memory crashes.
- **Exposition Format and Pull Scraping**: Standardized HTTP payloads (such as OpenMetrics text format) exposed on an application's `/metrics` endpoint. Prometheus pulls these metrics via regular HTTP `GET` scrapes, controlling collection frequency centrally rather than burdening backends with push storms.
- **Telemetry Exporters**: Purpose-built translation daemons or sidecars (such as `node_exporter`, `blackbox_exporter`, or `mysqld_exporter`) that query underlying OS interfaces (`/proc`, `/sys`) or proprietary system state tables and expose them in the standard Prometheus scraping format.
- **Alert Fatigue Prevention**: Operational degradation occurring when on-call engineers are bombarded by non-actionable, flapping, or noisy alerts. Resilient monitoring shifts focus from symptom-level thresholds to user-impacting Service Level Objectives.
- **Error Budget Burn Rate**: The mathematical consumption velocity of an error budget relative to a defined SLO sliding window. A burn rate of `1.0` depletes exactly 100% of the allocated error budget over the compliance window (e.g., 30 days), enabling multi-window multi-burn-rate alerting algorithms.

---

## 3. Fundamentals

### The Three Pillars of Observability
To understand any production anomaly, you must know which telemetry pillar to reach for—and what each pillar *cannot* tell you:

1. **Metrics (Aggregatable Numeric Measurements):**
   Compact, fixed-overhead numbers sampled over time. Metrics are cheap to store and fast to alert on, but they **lose per-request context** (you know *that* 5% of requests failed, not *which* `user_id` failed).
   - **Counter:** Monotonically increasing cumulative value (e.g., `http_requests_total`). Resets to `0` only on process restart. Never graph a raw counter; always wrap it in `rate()` or `increase()`.
   - **Gauge:** Point-in-time measurement that can move up or down (e.g., `node_memory_MemAvailable_bytes`, `go_goroutines`, queue depth).
   - **Histogram:** Client-side bucketed observations exposing cumulative `_bucket{le="..."}` counters, `_sum`, and `_count`. Because buckets are cumulative counters, histograms can be **aggregated across instances** using `sum(rate(...))` before computing quantiles with `histogram_quantile()`.
   - **Summary:** Client-side pre-computed quantiles (`quantile="0.99"`). **Cannot be aggregated across instances** (you cannot mathematically average two p99s). Prefer histograms (or Prometheus Native Histograms) in distributed services.

2. **Logs (Discrete Timestamped Events):**
   Immutable records of discrete occurrences. Unstructured text logs require fragile regexes at query time; **structured logs** (JSON or `logfmt`) emit typed `key=value` fields that parse deterministically.

3. **Traces (Request-Scoped Causal Graphs):**
   Track a single request across process, thread, and network boundaries.
   - **Trace:** A Directed Acyclic Graph (DAG) of **Spans** sharing a 128-bit `trace_id`.
   - **Span:** A timed operation containing `span_id`, `parent_span_id`, start/end timestamps, key-value attributes, and status.
   - **Context Propagation:** Passing the W3C `traceparent` HTTP/gRPC header (`00-<trace_id>-<parent_span_id>-<flags>`) so downstream services attach child spans to the same causal tree.

```text
[Client] --(traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01)--> [API Gateway: Span A (0-120ms)]
                                                                                           |
                                                                                           +--> [Auth Service: Span B (5-25ms)]
                                                                                           +--> [Order Service: Span C (26-115ms)]
                                                                                                     |
                                                                                                     +--> [PostgreSQL: Span D (30-110ms)]
```

### PromQL Data Types and Evaluation Semantics
PromQL evaluates expressions at a specific evaluation timestamp $t$ and returns one of four types:
- **Instant Vector:** Set of time series containing a single sample per series at timestamp $t$ (e.g., `http_requests_total{job="api"}`).
- **Range Vector:** Set of time series containing all samples over a lookback window $[t - d, t]$ (e.g., `http_requests_total{job="api"}[5m]`). Range vectors cannot be graphed directly; they must be reduced to an instant vector by a range function (`rate()`, `increase()`, `avg_over_time()`).
- **Scalar:** A single floating-point number (e.g., `100`).
- **String:** A string literal (rarely used).

### Mathematical Semantics of `rate()`, `irate()`, and `histogram_quantile()`

#### 1. `rate(v[d])` vs. `irate(v[d])`
Suppose a counter $C$ has samples $(t_1, v_1), (t_2, v_2), \dots, (t_k, v_k)$ inside window $[t - d, t]$.
- **Counter Reset Handling:** If $v_{i} < v_{i-1}$, Prometheus detects a process restart (counter reset) and adds $v_{i-1}$ to all subsequent samples so the total delta $\Delta v$ remains positive and monotonic.
- **`rate(v[d])`:** Computes the per-second average rate across the **entire** window $d$, then **extrapolates** to the window boundaries if the first/last samples do not land exactly on $t - d$ and $t$ (capped at $1.1 \times$ the average sample interval to avoid wild extrapolation on sparse data):
  $$\text{rate}(v[d]) = \frac{\Delta v_{\text{adjusted}}}{t_k - t_1} \times \text{extrapolation\_factor}$$
  Because it integrates across all samples in $d$, `rate()` smooths transient spikes and is **mandatory for alerting rules**.
- **`irate(v[d])`:** Uses **only the last two samples** $(t_{k-1}, v_{k-1})$ and $(t_k, v_k)$ inside window $d$:
  $$\text{irate}(v[d]) = \frac{v_k - v_{k-1} \text{ (reset-adjusted)}}{t_k - t_{k-1}}$$
  `irate()` captures sub-minute micro-bursts for volatile diagnostic graphs, but **must never be used in alerts** because a single scrape jitter or brief spike triggers false pages, and it completely ignores everything before $t_{k-1}$.

#### 2. `histogram_quantile(φ, b)`
To estimate the $\phi$-th quantile (e.g., $\phi = 0.99$ for p99) from cumulative histogram buckets $B_i$ with upper bounds $le_i$:
1. Prometheus finds the bucket $i$ where the cumulative count crosses $\phi \times N_{\text{total}}$.
2. It performs **linear interpolation** within that bucket $[le_{i-1}, le_i]$:
   $$q_\phi \approx le_{i-1} + (le_i - le_{i-1}) \times \frac{\phi \cdot N_{\text{total}} - B_{i-1}}{B_i - B_{i-1}}$$
   *Implication:* Accuracy depends entirely on bucket placement around your SLO threshold. If your p99 latency is `180ms` and your buckets jump from `0.1` to `0.5`, linear interpolation can misreport p99 by > 100ms.

### Error Budget & Burn Rate Mathematics
Given an availability $\text{SLO}$ (e.g., $99.9\% = 0.999$) over a compliance window $W_{\text{SLO}}$ (typically $30\text{ days} = 43{,}200\text{ minutes}$):
- **Error Budget:** $EB = 1 - \text{SLO} = 0.001$ ($0.1\%$, or $43.2\text{ minutes}$ of total unavailability).
- **Burn Rate ($BR$):** The ratio of the observed error rate $e_{\text{obs}}$ to the sustainable error rate $(1 - \text{SLO})$:
  $$BR = \frac{e_{\text{obs}}}{1 - \text{SLO}}$$
- **Time to Exhaustion:**
  $$T_{\text{exhaust}} = \frac{W_{\text{SLO}}}{BR}$$
  For a $99.9\%$ 30-day SLO:
  - If $e_{\text{obs}} = 0.1\%$: $BR = \frac{0.001}{0.001} = 1.0 \implies T_{\text{exhaust}} = 30\text{ days}$ (sustainable).
  - If $e_{\text{obs}} = 1.44\%$: $BR = \frac{0.0144}{0.001} = 14.4 \implies T_{\text{exhaust}} = \frac{720\text{ h}}{14.4} = 50\text{ hours}$ (consumes $2\%$ of the 30-day budget in just **1 hour**).

---

## 4. Architecture

### Prometheus & Alertmanager Ecosystem
Prometheus uses a **pull model**: the server discovers targets via Service Discovery (SD), periodically sends HTTP `GET /metrics` requests, ingests samples into its local Time-Series Database (TSDB), evaluates recording and alerting rules on `evaluation_interval`, and pushes firing alerts to Alertmanager.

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
Unlike Elasticsearch (which builds a full-text inverted index over every word in every log line), **Grafana Loki** indexes only stream **labels** (`{host="web01", unit="nginx.service"}`) and stores compressed log chunks in object storage (S3/GCS/MinIO).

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
Prometheus TSDB (v2/v3) is engineered for high write throughput of append-only time series while keeping disk footprint tiny:

1. **Head Block (In-Memory + WAL):** Incoming samples are appended sequentially to the **Write-Ahead Log (WAL)** (`/var/lib/prometheus/wal/`) for crash recovery, and buffered in the mutable in-memory **Head** block.
2. **Gorilla Compression (Delta-of-Delta Timestamps + XOR Values):**
   Every 2 hours, completed series chunks are compressed using Facebook's **Gorilla** algorithm, typically achieving **1.3–1.5 bytes per sample** (down from 16 bytes uncompressed for `int64` timestamp + `float64` value):
   - **Timestamp Compression (Delta-of-Delta):**
     Instead of storing 64-bit Unix millisecond timestamps $t_n$, TSDB computes the second-order difference:
     $$D = (t_n - t_{n-1}) - (t_{n-1} - t_{n-2})$$
     Because scrapes occur at regular intervals (e.g., `15000ms`), $D$ is almost always `0` (or $\pm 1\text{–}2\text{ms}$ jitter):
     - If $D = 0$: emit a single `0` bit (**1 bit total**).
     - If $D \in [-63, 64]$: emit `10` + 7-bit signed $D$ (**9 bits**).
     - If $D \in [-255, 256]$: emit `110` + 9-bit signed $D$ (**12 bits**).
     - If $D \in [-2047, 2048]$: emit `1110` + 12-bit signed $D$ (**16 bits**).
     - Otherwise: emit `1111` + 64-bit value.
     *Worked Example:* Suppose `scrape_interval = 15s` and timestamps are $t_0 = 10000$, $t_1 = 25000$ ($\Delta_1 = 15000$), $t_2 = 40000$ ($\Delta_2 = 15000$), $t_3 = 55002$ ($\Delta_3 = 15002$).
     For $t_2$: $D = 15000 - 15000 = 0 \implies$ stored as **`0`** (1 bit).
     For $t_3$: $D = 15002 - 15000 = +2 \in [-63, 64] \implies$ stored as **`10` + `0000010`** (9 bits).
   - **Value Compression (IEEE-754 `float64` XOR):**
     Consecutive metric values (especially gauges or steady counters) often share most leading and trailing bits. TSDB computes $X = v_n \oplus v_{n-1}$:
     - If $X = 0$ (value unchanged): emit a single `0` bit (**1 bit total**).
     - If $X \ne 0$: emit `1`, then check if the non-zero bits fit within the previous sample's leading/trailing zero window (`control bit 0` + meaningful bits), or emit `control bit 1` + 5-bit leading-zero count + 6-bit meaningful-bit length + the meaningful bits themselves.
3. **Compaction & Inverted Index:** The Head block flushes to immutable on-disk **2-hour blocks** (`ulid/` directories containing `chunks/`, `index`, `meta.json`, `tombstones`). An **inverted index** maps label pairs (`job="api"`) to sorted posting lists of series IDs. Background compaction merges smaller 2-hour blocks into larger blocks (up to retention limits) to bound open file descriptors and accelerate range queries.

### Scrape Lifecycle & Atomic Config Reload
1. Prometheus parses `prometheus.yml` on startup.
2. For each `scrape_config`, a scrape loop runs every `scrape_interval` with a `scrape_timeout` (strictly `<= scrape_interval`).
3. Prometheus appends synthetic metrics per scrape: `up{job="...", instance="..."}` (`1` = success, `0` = failure), `scrape_duration_seconds`, and `scrape_samples_scraped`.
4. Configuration reloads occur without restarting via `SIGHUP` (`kill -HUP <pid>`) or `POST /-/reload` (if `--web.enable-lifecycle` is enabled). Reloads are **atomic and fail-closed**: if the new config has a syntax or semantic error, Prometheus logs the error, increments `prometheus_config_last_reload_successful 0`, and continues running with the previous valid configuration.

### Alertmanager Deduplication & HA Gossip
Alertmanager receives alert payloads from HA Prometheus pairs (`POST /api/v2/alerts`). It deduplicates identical alert fingerprints, groups them by `group_by` labels, waits `group_wait` before sending the initial notification (batching simultaneous failures from a single outage), and uses a **HashiCorp Memberlist gossip mesh** (TCP/UDP port `9094`) to synchronize silence and notification-log state across Alertmanager replicas so an HA pair does not page twice.

---

## 6. Dependencies

| Component | Required OS / Network / Package Dependencies | Why Required |
| :--- | :--- | :--- |
| **Prometheus** | Synchronized clock (`chrony`/`systemd-timesyncd`), local POSIX filesystem with sufficient IOPS/inodes, outbound TCP to target `/metrics` ports, `prometheus` system user | Accurate sample timestamps; TSDB WAL & `mmap`'d blocks require POSIX `mmap` and reliable `fsync` (never use NFS for TSDB data); least-privilege execution |
| **node_exporter** | Read access to `/proc`, `/sys`, `/run/udev` | Collects kernel CPU, memory, disk, and network statistics directly from procfs/sysfs |
| **Alertmanager** | Outbound HTTPS/SMTP to receivers; TCP/UDP `9094` between peers (if HA) | Notification delivery and cluster state gossip |
| **Grafana** | SQLite (default) or PostgreSQL/MySQL; outbound HTTP to Prometheus/Loki | Persisting dashboards, users, orgs, and alert rules |
| **rsyslog** | `imuxsock` (`/dev/log`) or `imjournal` (`/run/log/journal`), `libestr`, `libfastjson`, `gnutls`/`openssl` (for TLS) | Ingesting local kernel/systemd logs and encrypting forwarded log streams |

---

## 7. Command-Line Interface

### Primary Tool Pedagogy: `promtool`

#### A. Problem & Motivation
Deploying a broken `prometheus.yml` or a subtly invalid PromQL alerting rule directly to production either crashes Prometheus on startup or silently breaks paging during an outage. Furthermore, diagnosing cardinality explosions requires inspecting on-disk TSDB blocks without querying a live, OOM-stressed Prometheus server. `promtool` solves this by providing **offline validation, unit testing, ad-hoc querying, and TSDB forensic analysis** in a single standalone binary.

#### B. Command Identity
- **Binary:** `/usr/bin/promtool` (distro package) or `/usr/local/bin/promtool` (upstream tarball).
- **Origin:** Upstream Prometheus project (written in Go, statically linked).

#### C. Syntax Grammar
```text
promtool [global-flags] <command> [subcommand] [flags] [arguments...]
```
Core command families: `check config`, `check rules`, `check metrics`, `test rules`, `query instant`, `query range`, `tsdb analyze`, `tsdb dump`.

#### D. Token-by-Token Explanation of Real Commands
```bash
promtool check config --lint=all /etc/prometheus/prometheus.yml
```
- `promtool`: Invokes the Prometheus CLI utility.
- `check`: Selects the static validation command family.
- `config`: Specifies that the target is a main Prometheus configuration file (also recursively validates any referenced `rule_files`!).
- `--lint=all`: Enables strict linter checks (warns on duplicate scrape configs, deprecated fields, or non-standard naming).
- `/etc/prometheus/prometheus.yml`: Positional file path argument to parse and validate.

```bash
promtool tsdb analyze --extended /var/lib/prometheus
```
- `tsdb analyze`: Inspects the latest TSDB block on disk to compute series cardinality and label-value distribution.
- `--extended`: Prints the top highest-cardinality metric names, label names, and label pairs (essential for isolating OOMKill culprits).
- `/var/lib/prometheus`: Path to `--storage.tsdb.path`.

#### E. Engineering Decision Analysis

1. **Pull (Prometheus Scraping) vs. Push (StatsD / Graphite / OTel Push):**
   - *Pull (`GET /metrics`):* Prometheus controls scrape frequency and timeouts centrally, automatically detects dead targets (`up == 0`) without a separate heartbeat daemon, and avoids overwhelming the collector during traffic spikes. *Trade-off:* Targets behind NAT/firewalls require a pull-accessible endpoint or Prometheus Pushgateway (only for short-lived batch jobs, never for long-running services).
   - *Push:* Useful for ephemeral serverless functions or outbound-only edge devices, but makes target-down detection harder (absence of data vs. dead host) and risks thundering-herd overload on the collector.

2. **`rate()` vs. `irate()`:**
   - Use **`rate(metric[4 * scrape_interval])`** (e.g., `[1m]` for a `15s` scrape interval) for **all alerting rules, SLO burn rates, and capacity dashboards**. It integrates over the full window and resists single-scrape noise.
   - Use **`irate(metric[5m])`** **only** for interactive, high-resolution diagnostic graphs when hunting sub-minute micro-bursts. Never put `irate()` in an alert rule.

#### F. Input/Output Semantics
- **Input:** File paths (`prometheus.yml`, `rules.yml`, unit-test YAML), `stdin` (e.g., `curl -s localhost:9100/metrics | promtool check metrics`), or HTTP API URLs (`http://localhost:9090`).
- **Output:** `SUCCESS` / `FAILED` summaries and tabular TSDB stats on `stdout` (or JSON with `--format=json`); structured YAML/PromQL parse errors on `stderr`.
- **Exit Codes:** `0` = valid/pass; `1` = syntax, semantic, or unit-test assertion failure; `2` = invalid CLI flag usage.

#### G. Reproducible Execution & Observation
```bash
# 1. Validate local exporter exposition format
curl -s http://127.0.0.1:9100/metrics | promtool check metrics

# 2. Run an ad-hoc instant query against a live Prometheus server
promtool query instant http://127.0.0.1:9090 'sum by (job) (up)'
```

#### H. Variations & Counterexamples
- **Good:** `promtool test rules /etc/prometheus/tests/alerts_test.yml` — runs deterministic, offline unit tests against alerting rules with mocked time series before merging to `main`.
- **Counterexample (Anti-pattern):** Running `systemctl reload prometheus` directly after editing `prometheus.yml` without `promtool check config` first. Even though Prometheus fails closed on reload, an unvalidated broken config leaves monitoring silently stale (`prometheus_config_last_reload_successful == 0`).

#### I. Verification & Troubleshooting
- `yaml: unmarshal errors: line 14: field scrape_interval not found in type config.plain` → Misindented `scrape_interval` or placed under the wrong YAML block.
- `FAILED: rules/alerts.yml: parse error: unexpected character` → Invalid PromQL syntax in `expr:`.

#### J. Discovery & Transfer
- `promtool --help`, `promtool check --help`, `promtool tsdb --help`.
- Upstream tarball installs do not ship `man` pages; Debian's `prometheus` package ships generated man pages (`man promtool`).

---

### `promtool` Quick Reference (13-Dimension Summary)
1. **Binary identity:** `/usr/bin/promtool` or `/usr/local/bin/promtool` (Go binary).
2. **Purpose:** Offline validation, unit testing, ad-hoc PromQL querying, and TSDB block analysis.
3. **Syntax:** `promtool [global-flags] <command> [subcommand] [flags] [args...]`
4. **Key flags:** `--lint=all`, `--extended` (`tsdb analyze`), `--format=json` (`query`).
5. **Input:** YAML/test files, `stdin` (`check metrics`), HTTP API URLs.
6. **Output:** `SUCCESS`/`FAILED` or JSON on `stdout`; parse errors on `stderr`.
7. **Side effects:** `check`/`test`/`query` are read-only; `tsdb create-blocks-from` writes blocks.
8. **Permissions:** Unprivileged for `check`/`test`/`query`; read access to TSDB dir for `tsdb`.
9. **Exit codes:** `0` pass, `1` validation/test failure, `2` bad CLI flags.
10. **Verification:** Run `promtool check config` before every `systemctl reload prometheus`.
11. **Error diagnosis:** Line-numbered YAML unmarshal errors or PromQL parser errors.
12. **Discovery:** `promtool --help`, `man promtool` (Debian).
13. **Distro notes:** Debian `apt install prometheus` installs older LTS; RHEL/Rocky uses EPEL or upstream tarballs. Prometheus v3.0 tightened UTF-8 label validation.

### Supporting CLI Tools (Quick Reference)
- `amtool`: Alertmanager CLI (`amtool check-config alertmanager.yml`, `amtool alert query`, `amtool config routes test`, `amtool silence add`).
- `rsyslogd -N1`: Validates `/etc/rsyslog.conf` and `/etc/rsyslog.d/*.conf` syntax and module loading without starting the daemon.
- `logger -p local0.err "test message"`: Injects a test syslog message into `/dev/log` to verify log pipelines.

---

## 8. Configuration Language

### 8.1 `prometheus.yml` (Character-Level & Semantic Analysis)
- **Parser:** Go `gopkg.in/yaml.v2` / `yaml.v3` (YAML 1.2). Parsed on startup and `SIGHUP`/`POST /-/reload`.
- **Character-Level Rules:**
  - **Indentation:** Strictly **ASCII spaces** (typically 2 spaces per level). **Tab characters (`\t`, `0x09`) are illegal** in YAML indentation and cause immediate parse failure.
  - **Key-Value Delimiters:** `:` followed by at least one space (`scrape_interval: 15s`). Omitting the space (`scrape_interval:15s`) treats the whole token as a scalar string.
  - **List Items:** Hyphen `-` followed by a space (`- targets: [...]`).
  - **Comments:** `#` (must be preceded by whitespace or start of line).
  - **Quoting & Regex Escaping:** Double quotes `"..."` interpret backslash escapes (`"([^:]+):\\d+"` requires `\\` to pass a literal `\d` to Go's RE2 engine). Single quotes `'...'` treat backslashes literally (`'([^:]+):\d+'`).
  - **Primitives:** `duration` (`[0-9]+(y|w|d|h|m|s|ms)`), `label_name` (`[a-zA-Z_][a-zA-Z0-9_]*`; `__` prefix is reserved for internal meta-labels dropped after relabeling).
- **Semantic Rules (Scope, Precedence & Relabeling):**
  - `global:` sets defaults (`scrape_interval`, `evaluation_interval`, `scrape_timeout`, `external_labels`). Per-job `scrape_configs` override `global:`.
  - **`relabel_configs`** execute **before** scraping (mutating target metadata like `__address__` or `__metrics_path__`, or dropping targets with `action: drop`).
  - **`metric_relabel_configs`** execute **after** scraping and **before** TSDB ingestion (dropping high-cardinality metrics/labels).
  - **Reload Behavior:** Atomic and **fail-closed**.

```yaml
global:
  scrape_interval: 15s            # Default scrape period for all jobs
  evaluation_interval: 15s        # How often rule_files are evaluated
  scrape_timeout: 10s             # Must be <= scrape_interval

rule_files:
  - /etc/prometheus/rules/*.yml   # Globbing supported; validated by promtool check config

alerting:
  alertmanagers:
    - static_configs:
        - targets: ["127.0.0.1:9093"]

scrape_configs:
  - job_name: "node"
    scrape_interval: 10s          # Overrides global 15s for this job only
    static_configs:
      - targets: ["10.0.1.10:9100", "10.0.1.11:9100"]
    relabel_configs:
      - source_labels: [__address__]
        regex: '([^:]+):\d+'      # Single quotes: \d passed literally to RE2 (implicitly anchored)
        target_label: instance    # Strips :9100 port from instance label
        replacement: "${1}"       # ${1} expands first regex capture group
```

### 8.2 `alertmanager.yml` (Character-Level & Semantic Analysis)
- **Parser:** YAML 1.2 parsed on startup and `SIGHUP` / `POST /-/reload`.
- **Character-Level Rules:** Same strict space-only YAML indentation; matchers in `routes:` use `key="value"` or `key=~"regex"` syntax (modern `matchers: ['severity="critical"', 'env=~"prod|staging"']` list syntax replaces deprecated `match`/`match_re` maps).
- **Semantic Rules (Tree Inheritance & `continue`):**
  - `route:` defines a **recursive routing tree**.
  - Child `routes:` **inherit** `group_by`, `group_wait`, `group_interval`, `repeat_interval`, and `receiver` from their parent unless explicitly overridden.
  - **Short-Circuit Evaluation:** By default (`continue: false`), the first matching child route stops traversal. Setting `continue: true` allows an alert to fan out to multiple sibling routes (e.g., both Slack and PagerDuty).
  - **`inhibit_rules:`** Suppresses lower-severity alerts (`target_matchers`) when a higher-severity alert (`source_matchers`) sharing `equal:` labels is already firing (e.g., suppress `HighLatency` if `InstanceDown` is firing on the same `instance`).
  - **Validation:** `amtool check-config /etc/alertmanager/alertmanager.yml`. Fail-closed on startup/reload.

```yaml
route:
  receiver: "slack-default"
  group_by: ["alertname", "cluster"]
  group_wait: 30s                 # Wait to batch simultaneous alerts in the same group
  group_interval: 5m              # Wait before sending updates for new alerts in an active group
  repeat_interval: 4h             # Re-notify if alert remains firing
  routes:
    - matchers:
        - 'severity="page"'
      receiver: "pagerduty-oncall"
      continue: true              # Also fall through to subsequent sibling routes if needed

inhibit_rules:
  - source_matchers: ['alertname="InstanceDown"']
    target_matchers: ['severity="warning"']
    equal: ["instance"]
```

### 8.3 `rsyslog.conf` — RainerScript (Character-Level & Semantic Analysis)
- **Parser:** Custom `rsyslogd` lexer/parser reading `/etc/rsyslog.conf` and `/etc/rsyslog.d/*.conf` at startup.
- **Character-Level Rules:**
  - **Three Historical Syntaxes:** Legacy `sysklogd` (`facility.severity /var/log/file`), legacy `$Directives` (`$ModLoad imuxsock`), and modern **RainerScript** (`module(...)`, `input(...)`, `action(...)`, `if ... then { ... }`). Always use RainerScript in modern systems.
  - **Delimiters & Blocks:** Function-like calls use parentheses `(...)` with `key="value"` parameters separated by whitespace (no commas required between parameters). Conditionals use C-style braces `{ ... }`.
  - **String Literals:** Double-quoted `"..."`; backslashes escape characters inside strings.
  - **Variables & Properties:** Message properties begin with `$` (e.g., `$syslogseverity`, `$programname`, `$msg`); local variables begin with `$.` (e.g., `$.custom`).
  - **Comments:** `#` to end of line, or C-style `/* ... */` multi-line comments.
- **Semantic Rules:**
  - Modules must be loaded (`module(load="...")`) *before* any `input()` or `action()` referencing them.
  - Rules are evaluated top-to-bottom. Adding `stop` inside an `if` block halts further rule processing for that message.
  - **Error Behavior (Fail-Partial):** Unlike Prometheus, `rsyslogd` is **fail-partial**—if one `action()` has a bad parameter, `rsyslogd` may log an error and skip that action while continuing to process other rules. Always gate reloads with `rsyslogd -N1`.

```text
# Modern RainerScript (/etc/rsyslog.d/10-forward.conf)
module(load="imuxsock")                               # Local /dev/log Unix socket
module(load="imjournal" StateFile="imjournal.state")  # systemd-journald ingestion

if ($syslogseverity <= 4) then {                      # 0=emerg .. 4=warning
    action(
        type="omfwd"                                  # Built-in forwarding module
        target="logs.internal.example"
        port="6514"
        protocol="tcp"
        StreamDriver="gtls"                           # GnuTLS encrypted transport
        StreamDriverMode="1"                          # 1 = TLS enabled
        StreamDriverAuthMode="x509/name"              # Verify server cert CN/SAN
        queue.type="LinkedList"                       # In-memory + disk-assisted queue
        queue.filename="fwd_queue"
        queue.saveOnShutdown="on"
        action.resumeRetryCount="-1"                  # Retry indefinitely on outage
    )
}
```

### 8.4 Grafana Provisioning Grammar
Grafana supports declarative YAML provisioning in `/etc/grafana/provisioning/datasources/` and `/etc/grafana/provisioning/dashboards/`, eliminating manual UI configuration drift:
- `apiVersion: 1`, `datasources:` list with `uid`, `type: prometheus`, `url`, `isDefault: true`, `jsonData` (e.g., `timeInterval: 15s`), and `secureJsonData`.

---

## 9. Installation and Implementation

### Manual Upstream Deployment (Prometheus + `node_exporter`)
Deploying from upstream tarballs first teaches exact binary paths, least-privilege permissions, and `systemd` unit mechanics:

```bash
# 1. Create dedicated unprivileged system user and directories
sudo useradd --no-create-home --shell /usr/sbin/nologin prometheus
sudo mkdir -p /etc/prometheus/rules /var/lib/prometheus
sudo chown -R prometheus:prometheus /etc/prometheus /var/lib/prometheus
sudo chmod 750 /etc/prometheus /var/lib/prometheus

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
sudo promtool check config /etc/prometheus/prometheus.yml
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
7. **Inspect TSDB / memory health:** Check `prometheus_tsdb_head_series` and `process_resident_memory_bytes` (or `promtool tsdb analyze --extended`) for cardinality explosions.
8. **Verify PromQL / LogQL logic:** Test sub-expressions in Prometheus UI Graph/Explore; check for missing labels or wrong time ranges.
9. **Trace Alertmanager routing:** Use `amtool alert` and `amtool config routes test` to see which route and receiver matched.
10. **Verify external dependencies:** Check DNS resolution, NTP/chrony clock sync (`chronyc tracking`), and disk space (`df -h /var/lib/prometheus`).

### Common Real-World Failure Modes
- **Cardinality Explosion (OOMKill):** An unindexed label like `request_id` or unbounded `url_path` creates millions of unique series. Prometheus Head block memory balloons until the Linux OOM killer terminates `prometheus` (`dmesg -T | grep -i oom`). *Fix:* Identify top offenders via `promtool tsdb analyze --extended`, then drop high-cardinality labels in `metric_relabel_configs` or fix instrumentation.
- **Flat-line Graphs with `rate()`:** Querying `rate(metric[15s])` when `scrape_interval` is `15s` yields empty results because `rate()` requires at least 2 samples inside the range window. *Fix:* Always set range window $\ge 4 \times \text{scrape\_interval}$ (e.g., `[1m]`).
- **Missing Alerts Due to Inhibition or Silences:** An alert fires in Prometheus (`/alerts` shows `FIRING`) but no Slack/page arrives. Often caused by an overly broad `inhibit_rules` matcher, an active silence, or `continue: false` on a parent route.

---

## 12. Security

1. **Transport Encryption & Authentication:** By default, Prometheus `/metrics` endpoints and Alertmanager APIs serve unauthenticated plaintext HTTP. Use `--web.config.file=web.yml` to enforce **TLS** and **basic auth** (bcrypt-hashed passwords) or **mTLS** client certificates.
2. **Principle of Least Privilege:** Run `prometheus`, `node_exporter`, `alertmanager`, and `grafana-server` as dedicated non-root system users (`nologin` shell). Never run exporters as `root` unless strictly required for specific kernel probes, and prefer Linux capabilities over full root.
3. **Network Segmentation:** Bind exporters to internal management/overlay interfaces or restrict port `9100` via `nftables`/`firewalld` so only the Prometheus server IP can scrape `/metrics` (which can leak hostnames, mount points, and kernel versions).
4. **Secrets & PII in Logs:** Never log bearer tokens, passwords, or PII in application logs. Use Fluent Bit/Vector `modify` or `remap` (VRL) transforms to redact sensitive fields before shipping to Loki.
5. **Syslog Security:** Plaintext UDP/514 syslog is spoofable and unencrypted. Use RFC 5424 over TCP+TLS (`gtls`/`ossl` on port `6514`) with mutual X.509 verification.

---

## 13. Advanced Engineering

### Symptom-Based & Multi-Window Multi-Burn-Rate (MWMBR) Alerting
- **Cause-based alerting** ("CPU > 85%") pages engineers even when users are unaffected, causing alert fatigue.
- **Symptom-based alerting** pages on user-visible SLO impact. The Google SRE **MWMBR** pattern pairs a **long window** (to detect sustained burn) with a **short window** ($1/12$ of the long window, to stop paging immediately once an incident is mitigated):

| Severity | Budget Consumed | Long Window | Short Window | Burn Rate ($99.9\%$ SLO) | Notification |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Page (Critical)** | $2\%$ in 1h | `1h` | `5m` | `14.4x` ($1.44\%$ error rate) | Immediate Page |
| **Page (High)** | $5\%$ in 6h | `6h` | `30m` | `6.0x` ($0.60\%$ error rate) | Immediate Page |
| **Ticket (Low)** | $10\%$ in 3d | `3d` | `6h` | `1.0x` ($0.10\%$ error rate) | Issue Tracker / Ticket |

Example PromQL MWMBR rule (`AND` ensures both windows breach simultaneously):
```yaml
expr: |
  (
    sum(rate(http_requests_total{status=~"5.."}[1h])) / sum(rate(http_requests_total[1h])) > (14.4 * 0.001)
  )
  and
  (
    sum(rate(http_requests_total{status=~"5.."}[5m])) / sum(rate(http_requests_total[5m])) > (14.4 * 0.001)
  )
```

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

1. **Learning Objective:** Deploy Prometheus, `node_exporter`, and Alertmanager manually; configure a symptom-based alerting rule; inject scrape, config-reload, and PromQL faults; and diagnose systematically.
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
    - **Fault B (Broken Reload):** Introduce a tab character (`\t`) in `prometheus.yml` and send `SIGHUP` (`systemctl reload prometheus`). Verify Prometheus rejects the reload (`prometheus_config_last_reload_successful == 0`) and stays up with the old config.
    - **Fault C (Dead Rate Query):** Query `rate(node_cpu_seconds_total[5s])` (shorter than `10s` scrape interval) and observe empty vector.
11. **Systematic Troubleshooting Guide:** Follow the 10-step method in Section 11: check `journalctl -u prometheus`, run `promtool check config`, inspect `/api/v1/targets` `lastError`, and adjust range vector to `[1m]`.
12. **Cleanup and Recovery:** `systemctl start node_exporter`, fix indentation, `promtool check config`, `systemctl reload prometheus`.
13. **Further Experiments:** Write a `promtool test rules` unit test YAML file that mocks `up` values at `0m`, `1m`, `2m` and asserts `InstanceDown` fires at `1m`.

---

## 15. Assessment

| Level | Focus | Assessment Prompt |
| :--- | :--- | :--- |
| **Level 1 (Recall)** | Core Concepts | Explain the difference between a Prometheus Counter and Gauge, and why `rate()` is required for counters. |
| **Level 2 (Comprehension)** | Internals & Math | Explain how Prometheus TSDB compresses timestamps via delta-of-delta encoding and values via Gorilla XOR. Given `scrape_interval = 15s` and samples at `t=0s, 15s, 30s, 45.002s`, compute the delta-of-delta bits for the 4th sample. |
| **Level 3 (Application)** | CLI & Config | Write a `prometheus.yml` `metric_relabel_configs` rule that drops any time series with `instance=~"dev-.*"` and validate it with `promtool`. |
| **Level 4 (Analysis)** | Troubleshooting | An alert `HighErrorRate` is `FIRING` in Prometheus, but no notification reached Slack. List 4 distinct causes in Alertmanager or network state and how to isolate each using `amtool` and `curl`. |
| **Level 5 (Synthesis)** | Architecture Design | Design a multi-region observability architecture for 500 microservices covering metrics, Loki logs, and OTel traces with exemplars, addressing HA, MWMBR SLO alerting, cardinality control, and PII redaction. |

---

## 16. References

- **Prometheus Official Documentation:** *Architecture, TSDB Storage, PromQL, Configuration, `promtool`* — https://prometheus.io/docs/
- **Pelkonen, T., et al. (2015):** *Gorilla: A Fast, Scalable, In-Memory Time Series Database*. Proceedings of the VLDB Endowment, 8(12), 1816–1827.
- **OpenMetrics Specification (CNCF / IETF Draft):** Exposition format specification for metrics and exemplars.
- **Alertmanager Documentation:** *Configuration, Routing Tree, HA Gossip* — https://prometheus.io/docs/alerting/latest/alertmanager/
- **Google SRE Workbook:** *Alerting on SLOs (Multi-Window, Multi-Burn-Rate)* — https://sre.google/workbook/alerting-on-slos/
- **Grafana & Loki Documentation:** *Provisioning, LogQL, Architecture* — https://grafana.com/docs/
- **RFC 5424:** *The Syslog Protocol* (IETF, March 2009).
- **RFC 3164:** *The BSD Syslog Protocol* (Informational, August 2001).
- **W3C Trace Context:** *`traceparent` and `tracestate` HTTP Header Specification* — https://www.w3.org/TR/trace-context/
- **Linux Man-Pages:** `rsyslogd(8)`, `rsyslog.conf(5)`, `logger(1)`, `systemd-journald.service(8)`, `systemd.service(5)`.
