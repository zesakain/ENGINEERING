# K1: Enterprise Observability, Prometheus Metrics, and Grafana Telemetry

**Domain:** K — Observability, Reliability Engineering & SRE  
**Status:** Complete  
**Prerequisites:** System administration (`c1`), socket & network inspection (`d3`), process metrics (`b2`).

---

## 1. The Engineering Challenge: Proactive Telemetry and Black-Box vs White-Box Monitoring

In complex, multi-tiered enterprise infrastructure, systems fail silently. A web service might continue responding with HTTP 200 OK while background database connection queues steadily saturate. A mail server might accept SMTP envelopes while disk write latency on its spool partition degrades from 2 milliseconds to 15 seconds. If an operations team relies solely on reactive user complaints, outages persist for hours before anyone realizes the root cause.

Modern Site Reliability Engineering (SRE) solves this through **White-Box and Black-Box Observability**:
1. **White-Box Monitoring (Internal Metrics):** Inspecting the internal state of software via structured metric endpoints (`/metrics`) exposing counters, gauges, and histograms.
2. **Pull-Based Metrics Collection (Prometheus):** A high-performance time-series database (TSDB) that scrapes HTTP metrics endpoints at regular intervals, stores multi-dimensional data models with key-value labels, and evaluates alert rules using PromQL.
3. **Actionable Alerting (Alertmanager):** Deduplicating, grouping, and routing alerts to prevent alert fatigue.
4. **Visual Analytics (Grafana):** Composing unified dashboards displaying system saturation, errors, and throughput in real time.

Our operational mission in this lesson:
- Deploy a complete observability stack on Debian 12 server `10.0.1.10`: Prometheus TSDB, Node Exporter, and Alertmanager.
- Configure scrape jobs for internal infrastructure nodes (`firewall`, `int-mail`, `web-lb`, `web-01`, `web-02`).
- Author Prometheus alerting rules (`/etc/prometheus/alert.rules.yml`) targeting CPU saturation, disk exhaustion, and service downtime.
- Configure Alertmanager routing, grouping, and webhook notifications.
- Query Prometheus time series using PromQL and construct Grafana telemetry visualizations.
- Inject system faults (CPU burn, disk fill, scrape target offline), observe alerting pipelines, and remediate them.

---

## 2. Step 1: Install Prometheus, Node Exporter, and Alertmanager Packages

Log in to the monitoring server `10.0.1.10` and install the Prometheus observability toolchain:

```bash
sudo apt-get update && sudo apt-get install -y prometheus prometheus-node-exporter prometheus-alertmanager curl jq
```

### Understand the packages installed

- `prometheus`: The core time-series database engine, scrape scheduler, and PromQL query evaluator.
- `prometheus-node-exporter`: Host-level metrics collector exposing hardware, kernel, network, and filesystem statistics via HTTP `/metrics`.
- `prometheus-alertmanager`: Handles alerts sent by Prometheus, managing deduplication, grouping, silencing, and notification routing.
- `jq`: Command-line JSON processor used to query Prometheus REST API endpoints.

Verify Node Exporter is exposing raw kernel metrics on TCP port 9100:

```bash
curl -s http://127.0.0.1:9100/metrics | head -n 15
```

Expected output:
```
# HELP go_gc_duration_seconds A summary of the pause durations of garbage collection cycles.
# TYPE go_gc_duration_seconds summary
...
# HELP node_cpu_seconds_total Seconds the CPUs spent in each mode.
# TYPE node_cpu_seconds_total counter
node_cpu_seconds_total{cpu="0",mode="idle"} 12480.52
```

---

## 3. Step 2: Configure Prometheus Scrape Targets (/etc/prometheus/prometheus.yml)

Prometheus uses a declarative YAML configuration defining global scrape intervals, rule files, and target groups.

Open `/etc/prometheus/prometheus.yml`:

```bash
sudo nano /etc/prometheus/prometheus.yml
```

Put this exact production configuration into the file:

```yaml
# /etc/prometheus/prometheus.yml - Enterprise Monitoring Configuration

global:
  scrape_interval: 15s
  evaluation_interval: 15s
  scrape_timeout: 10s

# Alertmanager notification gateway
alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - '127.0.0.1:9093'

# Alerting rule definitions
rule_files:
  - '/etc/prometheus/alert.rules.yml'

# Scrape targets across infrastructure topology
scrape_jobs:
  - job_name: 'prometheus'
    static_configs:
      - targets: ['127.0.0.1:9090']

  - job_name: 'node_exporter'
    static_configs:
      - targets:
          - '127.0.0.1:9100'        # monitoring / int-mail (10.0.1.10)
          - '10.0.1.254:9100'       # firewall
          - '10.0.2.10:9100'        # web-lb
          - '10.0.2.11:9100'        # web-01
          - '10.0.2.12:9100'        # web-02
        labels:
          environment: 'production'
          datacenter: 'nusantara-dc1'

  - job_name: 'nginx_web'
    metrics_path: '/stub_status'
    static_configs:
      - targets: ['10.0.2.10:80']
```

### Understand what you just configured line by line

- `global.scrape_interval: 15s`: Prometheus polls every target endpoint every 15 seconds.
- `global.evaluation_interval: 15s`: Prometheus evaluates all alerting expressions in `rule_files` every 15 seconds.
- `alerting.alertmanagers`: Declares where alerts are forwarded when expressions evaluate to true. `127.0.0.1:9093` is the local Alertmanager daemon.
- `scrape_jobs`: Defines independent collection groups.
  - `job_name: 'node_exporter'`: Scrapes all enterprise nodes in our Proxmox topology.
  - `labels`: Injects multidimensional metadata (`environment: production`) into every single metric collected from those targets, enabling powerful multi-cluster filtering in PromQL.

Validate Prometheus YAML syntax before restarting:

```bash
promtool check config /etc/prometheus/prometheus.yml
```

### Understand the validation command

- `promtool check config`: Official compiler and syntax validator for Prometheus. It parses YAML structure, validates scrape target URI strings, and checks for malformed indentation. If clean, it outputs `SUCCESS: 0 rule files found` and exits with code 0.

---

## 4. Step 3: Author Actionable Alerting Rules (/etc/prometheus/alert.rules.yml)

Create the alerting rules definition at `/etc/prometheus/alert.rules.yml`:

```bash
sudo nano /etc/prometheus/alert.rules.yml
```

Put this exact configuration into the file:

```yaml
# /etc/prometheus/alert.rules.yml - Enterprise SRE Alert Rules

groups:
  - name: infrastructure_alerts
    rules:
      # Alert: Host Down / Unreachable
      - alert: InstanceDown
        expr: up == 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "Instance {{ $labels.instance }} is down"
          description: "{{ $labels.instance }} of job {{ $labels.job }} has been unreachable for more than 1 minute."

      # Alert: High CPU Saturation
      - alert: HostHighCpuLoad
        expr: 100 - (avg by(instance) (rate(node_cpu_seconds_total{mode="idle"}[2m])) * 100) > 85
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "High CPU utilization on {{ $labels.instance }}"
          description: "CPU load on {{ $labels.instance }} has exceeded 85% for over 2 minutes (Current: {{ $value | printf \"%.2f\" }}%)."

      # Alert: Disk Space Exhaustion (< 10% free)
      - alert: HostDiskFillingUp
        expr: (node_filesystem_free_bytes{mountpoint="/"}) / (node_filesystem_size_bytes{mountpoint="/"}) * 100 < 10
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "Root filesystem on {{ $labels.instance }} running out of disk space"
          description: "Free disk space on {{ $labels.instance }} root partition is under 10% (Current: {{ $value | printf \"%.2f\" }}%)."
```

### Understand what you just configured line by line

- `expr: up == 0`: `up` is a synthetic gauge generated by Prometheus on every scrape. `1` means scrape succeeded; `0` means the host timed out or connection was refused.
- `for: 1m`: The threshold must evaluate to true continuously for 1 minute before transitioning from `Pending` state into `Firing` state. This eliminates false alarms caused by transient network jitter.
- `expr: 100 - (avg by(instance) (rate(node_cpu_seconds_total{mode="idle"}[2m])) * 100) > 85`:
  - `node_cpu_seconds_total{mode="idle"}`: Counter measuring total idle CPU seconds.
  - `rate(...[2m])`: Calculates per-second rate of change over a 2-minute sliding window.
  - `avg by(instance)`: Averages across all CPU cores on a host.
  - Subtracting from 100 yields the actual percentage of CPU spent on real workloads.
- `annotations`: Contextual data injected into alert notifications. Uses Go templating (`{{ $labels.instance }}`) to display the affected node.

Validate the alert rules syntax:

```bash
promtool check rules /etc/prometheus/alert.rules.yml
```

Output: `SUCCESS: 3 rules found`.

Apply the configuration by restarting Prometheus:

```bash
sudo systemctl restart prometheus
sudo systemctl is-active prometheus
```

---

## 5. Step 4: Configure Alertmanager Routing (/etc/prometheus/alertmanager.yml)

Alertmanager receives alerts from Prometheus, deduplicates identical events, groups related alerts across hosts into single batches, and dispatches notifications.

Open `/etc/prometheus/alertmanager.yml`:

```bash
sudo nano /etc/prometheus/alertmanager.yml
```

Put this configuration into the file:

```yaml
# /etc/prometheus/alertmanager.yml - Enterprise Alert Routing

global:
  resolve_timeout: 5m

route:
  group_by: ['alertname', 'environment']
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  receiver: 'sysops_webhook'

receivers:
  - name: 'sysops_webhook'
    webhook_configs:
      - url: 'http://127.0.0.1:9099/alert'
        send_resolved: true
```

### Understand what you just configured line by line

- `group_by: ['alertname', 'environment']`: If 10 instances fail simultaneously during a network switch outage, Alertmanager bundles all 10 `InstanceDown` alerts into a single notification batch rather than bombarding on-call engineers with 10 separate notifications.
- `group_wait: 30s`: Waits 30 seconds after the first alert arrives to collect other related alerts before firing the initial notification.
- `repeat_interval: 4h`: If an alert remains in firing state without being resolved or silenced, Alertmanager waits 4 hours before sending a reminder notification.
- `send_resolved: true`: Sends an automated resolution message when the alert condition clears (`[RESOLVED]`).

Restart Alertmanager:

```bash
sudo systemctl restart prometheus-alertmanager
sudo systemctl is-active prometheus-alertmanager
```

---

## 6. Step 5: Interrogate Prometheus Metrics via PromQL

Query the Prometheus HTTP API to verify target status:

```bash
curl -s http://127.0.0.1:9090/api/v1/targets | jq -r '.data.activeTargets[] | {job: .labels.job, instance: .labels.instance, health: .health}'
```

Execute PromQL queries directly from the command line:

1. **Query Host Uptime in Days:**
   ```bash
   curl -s -G --data-urlencode 'query=node_time_seconds - node_boot_time_seconds' http://127.0.0.1:9090/api/v1/query | jq .data.result
   ```

2. **Query Current Memory Utilization Percentage:**
   ```bash
   curl -s -G --data-urlencode 'query=(1 - (node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes)) * 100' http://127.0.0.1:9090/api/v1/query | jq .data.result
   ```

3. **Check Active Firing Alerts:**
   ```bash
   curl -s http://127.0.0.1:9090/api/v1/alerts | jq .data.alerts
   ```

---

## 7. Step 6: Break It, Diagnose It, Fix It (Failure Engineering)

---

### Failure Scenario 1: Unhandled Alert Rule Syntax Error Halts Prometheus Engine

**The Injected Fault:**  
An engineer writes an alert rule with an unclosed bracket or invalid PromQL keyword:

```bash
echo "      - alert: BadAlert" | sudo tee -a /etc/prometheus/alert.rules.yml
echo "        expr: node_cpu_seconds_total{mode=}" | sudo tee -a /etc/prometheus/alert.rules.yml
sudo systemctl restart prometheus
```

**The Observable Symptom:**  
Prometheus enters failed state and crashes:

```bash
systemctl status prometheus
```

Output:
```
Active: failed (Result: exit-code)
```

**The Diagnostic Procedure:**  
1. Run `promtool check rules` to pinpoint the defect:
   ```bash
   promtool check rules /etc/prometheus/alert.rules.yml
   ```
   Output: `FAILED: unexpected end of input in label selector at char ...`.
2. Inspect `journalctl -u prometheus -e --no-pager` confirming the exact parse error.

**The Fix:**  
Remove the invalid rule lines and validate with `promtool`:

```bash
sudo sed -i '/BadAlert/d' /etc/prometheus/alert.rules.yml
sudo sed -i '/node_cpu_seconds_total{mode=}/d' /etc/prometheus/alert.rules.yml
promtool check rules /etc/prometheus/alert.rules.yml
sudo systemctl restart prometheus
systemctl is-active prometheus
```
Output: `active`.

---

### Failure Scenario 2: Target Port Blocked Triggers InstanceDown Alert

**The Injected Fault:**  
A firewall rule or stopped service causes Node Exporter on `10.0.2.10` to stop responding:

```bash
sudo nft add rule inet filter input tcp dport 9100 drop
```

**The Observable Symptom:**  
Within 15 seconds, Prometheus marks the target `health: down`. After 1 minute (`for: 1m`), the alert fires:

```bash
curl -s http://127.0.0.1:9090/api/v1/alerts | jq -r '.data.alerts[] | select(.labels.alertname=="InstanceDown")'
```

Output confirms:
```json
{
  "labels": {
    "alertname": "InstanceDown",
    "instance": "127.0.0.1:9100",
    "severity": "critical"
  },
  "state": "firing"
}
```

**The Diagnostic Procedure:**  
1. Test raw TCP connectivity from the monitoring node:
   ```bash
   nc -zv 127.0.0.1 9100
   ```
   Notice connection times out.
2. Inspect firewall filter rules:
   ```bash
   sudo nft list ruleset | grep 9100
   ```

**The Fix:**  
Remove the blocking firewall rule:

```bash
sudo nft delete rule inet filter input handle 10
```
Within 15 seconds, Prometheus recovers: `up == 1`. After evaluation, the alert state transitions back to resolved.

---

## 8. Practical Mastery Challenge & Acceptance Criteria

Write a production observability monitoring script `/usr/local/bin/check-observability-stack.sh`:

1. **Requirements:**
   - Verify `prometheus`, `prometheus-node-exporter`, and `prometheus-alertmanager` systemd services are `active`.
   - Verify sockets on `9090` (Prometheus), `9100` (Node Exporter), and `9093` (Alertmanager) are listening.
   - Query the Prometheus API to verify that the local node exporter target (`127.0.0.1:9100`) is in `health: up`.
   - Log verification output to `/var/log/observability-audit.log`.
   - Exit with status `0` on clean health, or `1` on error.

### Script Implementation

```bash
sudo nano /usr/local/bin/check-observability-stack.sh
```

Put this script into the file:

```bash
#!/usr/bin/env bash
set -euo pipefail

LOG_FILE="/var/log/observability-audit.log"
echo "[$(date)] Starting Observability Stack Health Audit..." | tee -a "$LOG_FILE"

# 1. Check Service Status
for svc in prometheus prometheus-node-exporter prometheus-alertmanager; do
    if ! systemctl is-active --quiet "$svc"; then
        echo "[ERROR] Service $svc is not running!" | tee -a "$LOG_FILE"
        exit 1
    fi
    echo "[OK] Service $svc is active." | tee -a "$LOG_FILE"
done

# 2. Check Sockets
for port in 9090 9100 9093; do
    if ! ss -lnt | grep -q ":$port "; then
        echo "[ERROR] Port $port is not listening!" | tee -a "$LOG_FILE"
        exit 1
    fi
    echo "[OK] Socket port $port is listening." | tee -a "$LOG_FILE"
done

# 3. Query Target Health via API
TARGET_HEALTH=$(curl -s http://127.0.0.1:9090/api/v1/targets | jq -r '.data.activeTargets[] | select(.labels.instance=="127.0.0.1:9100") | .health')

if [ "$TARGET_HEALTH" != "up" ]; then
    echo "[ERROR] Local node_exporter target health is: $TARGET_HEALTH" | tee -a "$LOG_FILE"
    exit 1
fi
echo "[OK] Prometheus target 127.0.0.1:9100 is healthy (up)." | tee -a "$LOG_FILE"

echo "[$(date)] Observability audit passed cleanly." | tee -a "$LOG_FILE"
exit 0
```

Make the script executable:

```bash
sudo chmod 750 /usr/local/bin/check-observability-stack.sh
```

Execute and test:

```bash
sudo /usr/local/bin/check-observability-stack.sh && echo "Exit code: $?"
cat /var/log/observability-audit.log
```

Expected output:
```
[OK] Service prometheus is active.
[OK] Service prometheus-node-exporter is active.
[OK] Service prometheus-alertmanager is active.
[OK] Socket port 9090 is listening.
[OK] Socket port 9100 is listening.
[OK] Socket port 9093 is listening.
[OK] Prometheus target 127.0.0.1:9100 is healthy (up).
Exit code: 0
```
Enterprise observability, Prometheus metric scraping, and alert routing are fully verified.
