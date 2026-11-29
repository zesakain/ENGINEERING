# Lab 11: Observability Stack — Prometheus, `node_exporter`, Alertmanager, Grafana, and Centralized `rsyslog`

## 1. Objective

Deploy a full-stack observability platform combining **metrics** (**Prometheus** + **`node_exporter`** + **Alertmanager** + **Grafana**) and **centralized logging** (**`rsyslog`** over TCP/514 with structured per-host log archival). Author PromQL alerting rules for host availability (`up == 0`), CPU saturation, and disk/inode exhaustion, route alerts to Alertmanager, and visualize telemetry in Grafana. Finally, inject and diagnose scrape target failures, alert evaluation issues, and centralized logging drops.

---

## 2. Required Knowledge

- **Time-Series Metrics**: Pull-based scraping (`HTTP GET /metrics`), metric types (`counter`, `gauge`, `histogram`, `summary`), PromQL (`rate()`, `irate()`, `node_filesystem_avail_bytes`).
- **Alerting Pipeline**: Rule evaluation (`for:` duration to prevent flapping) -> `FIRING` -> Alertmanager grouping/inhibition/routing.
- **Syslog Architecture**: RFC 3164 / RFC 5424 facilities and severities, `imtcp` / `imrelp`, `rsyslog` RainerScript templates and disk-assisted queues.

---

## 3. Prerequisites

- At least two VMs: `mon01.sea.lab` (Prometheus, Alertmanager, Grafana, central rsyslog) and `web01.sea.lab` (monitored target running `node_exporter` and `rsyslog` forwarder).
- Synchronized clocks (`chronyd` or `systemd-timesyncd`) across all nodes (critical for PromQL time-window accuracy and log correlation).

---

## 4. Environment

| Component | Specification |
| :--- | :--- |
| **Virtualization** | KVM/QEMU + libvirt |
| **OS** | Debian 12 (Bookworm) / Ubuntu 24.04 LTS |
| **Monitoring Server** | `mon01.sea.lab` (`10.20.10.50`) — 2 vCPU, 2–4 GB RAM |
| **Target Host** | `web01.sea.lab` (`10.20.10.41`) — 1 vCPU, 1 GB RAM |

> [!NOTE]
> **Distribution Differences**: Debian 12 ships `prometheus`, `prometheus-node-exporter`, and `prometheus-alertmanager` in official APT repositories (listening on `9090`, `9100`, `9093`), whereas RHEL/Rocky 9 requires upstream tarballs or COPR/EPEL packages, plus `firewalld` port exceptions (`9090/tcp`, `9100/tcp`, `9093/tcp`, `3000/tcp`, `514/tcp`).

---

## 5. Network Topology

```mermaid
flowchart LR
    subgraph Target["web01.sea.lab (10.20.10.41)"]
        NE["node_exporter<br/>:9100/tcp (/metrics)"]
        RSYSC["rsyslog client<br/>(imuxsock/imjournal)"]
    end

    subgraph Mon["mon01.sea.lab (10.20.10.50)"]
        PROM["Prometheus<br/>:9090/tcp"]
        AM["Alertmanager<br/>:9093/tcp"]
        GRAF["Grafana<br/>:3000/tcp"]
        RSYSS["rsyslog server<br/>:514/tcp -> /var/log/remote/"]
    end

    PROM -->|"HTTP Scrape every 15s"| NE
    PROM -->|"POST /api/v2/alerts"| AM
    GRAF -->|"PromQL HTTP :9090"| PROM
    RSYSC -->|"Syslog TCP :514"| RSYSS
```

```text
web01.sea.lab (10.20.10.41)             mon01.sea.lab (10.20.10.50)
+---------------------------+           +-------------------------------+
| node_exporter (:9100)     |<--scrape--| Prometheus (:9090) -> Alertmgr|
| rsyslog (forwarder)       |---TCP/514>| rsyslog (:514)     (:9093)    |
+---------------------------+           | Grafana (:3000)               |
                                        +-------------------------------+
```

---

## 6. IP Addressing & Naming Plan

| Hostname (FQDN) | IPv4 Address | Role |
| :--- | :--- | :--- |
| `mon01.sea.lab` | `10.20.10.50/24` | Prometheus, Alertmanager, Grafana, Rsyslog Server |
| `web01.sea.lab` | `10.20.10.41/24` | Monitored Target (`node_exporter` + `rsyslog` client) |
| `web02.sea.lab` | `10.20.10.42/24` | Optional 2nd Monitored Target |

---

## 7. Initial System State

- `mon01.sea.lab` and `web01.sea.lab` have bidirectional IP connectivity and synchronized NTP time.
- No monitoring services are running on ports `9090`, `9093`, `9100`, `3000`, or `514`.

---

## 8. Implementation Tasks

### Task 1: Deploy `node_exporter` on `web01.sea.lab` (and `mon01.sea.lab`)

```bash
sudo apt-get update
sudo apt-get install -y prometheus-node-exporter
sudo systemctl enable --now prometheus-node-exporter
curl -s http://localhost:9100/metrics | head -n 10
```

### Task 2: Deploy Prometheus, Alert Rules, and Alertmanager on `mon01.sea.lab`

1. Install Prometheus and Alertmanager:
   ```bash
   sudo apt-get update
   sudo apt-get install -y prometheus prometheus-alertmanager
   ```
2. Create `/etc/prometheus/rules/node-alerts.yml`:
   ```yaml
   groups:
     - name: sea_node_alerts
       rules:
         - alert: InstanceDown
           expr: up == 0
           for: 30s
           labels:
             severity: critical
           annotations:
             summary: "Instance {{ $labels.instance }} down"
             description: "{{ $labels.instance }} (job {{ $labels.job }}) has been unreachable for >30s."

         - alert: HighDiskUsage
           expr: (1 - (node_filesystem_avail_bytes{fstype!~"tmpfs|overlay"} / node_filesystem_size_bytes{fstype!~"tmpfs|overlay"})) * 100 > 85
           for: 1m
           labels:
             severity: warning
           annotations:
             summary: "Disk usage > 85% on {{ $labels.instance }}"
   ```
3. Configure `/etc/prometheus/prometheus.yml`:
   ```yaml
   global:
     scrape_interval: 15s
     evaluation_interval: 15s

   alerting:
     alertmanagers:
       - static_configs:
           - targets: ["127.0.0.1:9093"]

   rule_files:
     - /etc/prometheus/rules/*.yml

   scrape_configs:
     - job_name: "prometheus"
       static_configs:
         - targets: ["127.0.0.1:9090"]

     - job_name: "sea_nodes"
       static_configs:
         - targets:
             - "10.20.10.50:9100"
             - "10.20.10.41:9100"
   ```
4. Validate with `promtool` before restarting:
   ```bash
   promtool check config /etc/prometheus/prometheus.yml
   promtool check rules /etc/prometheus/rules/node-alerts.yml
   sudo systemctl restart prometheus prometheus-alertmanager
   ```

### Task 3: Deploy Grafana on `mon01.sea.lab`

1. Install Grafana from the official Grafana APT repository (or binary package):
   ```bash
   sudo apt-get install -y apt-transport-https software-properties-common wget
   sudo mkdir -p /etc/apt/keyrings/
   wget -q -O - https://apt.grafana.com/gpg.key | gpg --dearmor | sudo tee /etc/apt/keyrings/grafana.gpg >/dev/null
   echo "deb [signed-by=/etc/apt/keyrings/grafana.gpg] https://apt.grafana.com stable main" | sudo tee /etc/apt/sources.list.d/grafana.list
   sudo apt-get update && sudo apt-get install -y grafana
   sudo systemctl enable --now grafana-server
   ```
2. Provision Prometheus as a data source via `/etc/grafana/provisioning/datasources/prometheus.yml`:
   ```yaml
   apiVersion: 1
   datasources:
     - name: Prometheus
       type: prometheus
       access: proxy
       url: http://127.0.0.1:9090
       isDefault: true
   ```
   Restart Grafana: `sudo systemctl restart grafana-server`.

### Task 4: Configure Centralized `rsyslog` (`mon01` Server + `web01` Client)

1. **On `mon01.sea.lab`**, create `/etc/rsyslog.d/10-central-server.conf`:
   ```rsyslog
   module(load="imtcp")
   input(type="imtcp" port="514")

   template(name="RemoteHostLogs" type="string"
            string="/var/log/remote/%HOSTNAME%/%PROGRAMNAME%.log")

   if ($fromhost-ip != "127.0.0.1") then {
       action(type="omfile" dynaFile="RemoteHostLogs")
       stop
   }
   ```
   Create `/var/log/remote` and restart `rsyslog`:
   ```bash
   sudo mkdir -p /var/log/remote
   sudo chown syslog:adm /var/log/remote || sudo chown root:adm /var/log/remote
   sudo rsyslogd -N1
   sudo systemctl restart rsyslog
   ```
2. **On `web01.sea.lab`**, create `/etc/rsyslog.d/90-forward-to-mon01.conf` with a disk-assisted queue so logs buffer locally if `mon01` is temporarily unreachable:
   ```rsyslog
   action(
     type="omfwd"
     target="10.20.10.50"
     port="514"
     protocol="tcp"
     queue.type="LinkedList"
     queue.filename="fwdRule1"
     queue.maxdiskspace="100m"
     queue.saveonshutdown="on"
     action.resumeRetryCount="-1"
   )
   ```
   Validate and restart:
   ```bash
   sudo rsyslogd -N1
   sudo systemctl restart rsyslog
   ```

---

## 9. Expected Behavior

- Prometheus targets page (`http://10.20.10.50:9090/targets`) shows both `10.20.10.50:9100` and `10.20.10.41:9100` in state `UP`.
- Grafana (`http://10.20.10.50:3000`) queries Prometheus successfully and renders `node_exporter` metrics (e.g., `100 - (avg by(instance)(rate(node_cpu_seconds_total{mode="idle"}[5m])) * 100)`).
- `logger -t lab11test "hello central syslog"` on `web01.sea.lab` appears within 1 second in `/var/log/remote/web01/lab11test.log` on `mon01.sea.lab`.

---

## 10. Verification Procedure

1. **Verify Prometheus scrape targets via API**:
   ```bash
   curl -s http://127.0.0.1:9090/api/v1/targets | jq '.data.activeTargets[] | {job: .labels.job, instance: .labels.instance, health: .health}'
   ```
   Expected: `"health": "up"` for all targets.
2. **Verify PromQL CPU & memory query**:
   ```bash
   curl -s 'http://127.0.0.1:9090/api/v1/query?query=up' | jq '.data.result'
   ```
3. **Verify Alertmanager API**:
   ```bash
   curl -s http://127.0.0.1:9093/api/v2/status | jq '.cluster.status'
   # Expected: "ready"
   ```
4. **Verify Centralized `rsyslog`**:
   On `web01.sea.lab`: `logger -t sea_verify "Lab 11 syslog test"`
   On `mon01.sea.lab`: `sudo tail -n 5 /var/log/remote/web01*/sea_verify.log`

---

## 11. Deliberate Failure Scenarios

### Failure 1: Scrape Target Down & Alert Firing (`InstanceDown`)
- **Injection**: Stop `prometheus-node-exporter` on `web01.sea.lab` (`sudo systemctl stop prometheus-node-exporter`).
- **Symptom**: Within 15s, Prometheus marks `10.20.10.41:9100` `DOWN` (`Get "http://10.20.10.41:9100/metrics": dial tcp 10.20.10.41:9100: connect: connection refused`). After 30s (`for: 30s`), `InstanceDown` transitions from `PENDING` to `FIRING` and appears in Alertmanager (`curl -s http://127.0.0.1:9093/api/v2/alerts`).
- **Diagnostic Workflow**:
  1. Query `/api/v1/targets` on Prometheus to read `lastError`.
  2. Test TCP connectivity from `mon01` to `web01:9100` (`curl -v http://10.20.10.41:9100/metrics`).
  3. On `web01`, check `systemctl status prometheus-node-exporter` and `ss -tlnp | grep 9100`.
  4. Start `prometheus-node-exporter` and confirm `InstanceDown` resolves.

### Failure 2: Misconfigured Alertmanager Target / Broken Rule Evaluation
- **Injection**: Change Alertmanager target in `/etc/prometheus/prometheus.yml` to `127.0.0.1:9999` and reload Prometheus.
- **Symptom**: Alerts fire inside Prometheus UI (`/alerts`), but Alertmanager (`/api/v2/alerts`) receives nothing. `prometheus_notifications_errors_total` counter increments.
- **Diagnostic Workflow**:
  1. Check `journalctl -u prometheus -n 50` for `Error sending alert` (`connection refused`).
  2. Query `prometheus_notifications_errors_total` in Prometheus.
  3. Fix port `9093` in `prometheus.yml`, validate with `promtool check config`, and reload Prometheus.

### Failure 3: Centralized `rsyslog` TCP/514 Blocked or Syntax Error
- **Injection**: Add a firewall drop rule on `mon01` for `514/tcp` OR corrupt `dynaFile` directory permissions (`/var/log/remote` owned by `root:root` `0700` while `rsyslog` drops privileges to `syslog`).
- **Symptom**: `logger` messages on `web01` never appear on `mon01`; queue files accumulate in `/var/spool/rsyslog/` on `web01`, or `mon01` logs `Permission denied` in `journalctl -u rsyslog`.
- **Diagnostic Workflow**:
  1. Run `sudo rsyslogd -N1` on both nodes.
  2. Check `ss -tlnp | grep 514` on `mon01` and `nc -zv 10.20.10.50 514` from `web01`.
  3. Inspect `journalctl -u rsyslog` on both nodes for `omfwd` or `omfile` errors.

---

## 12. Troubleshooting

1. **Prometheus**: `promtool check config /etc/prometheus/prometheus.yml`, `journalctl -u prometheus -f`, `curl -s http://localhost:9090/api/v1/targets`.
2. **Alertmanager**: `amtool check-config /etc/prometheus/alertmanager.yml`, `curl -s http://localhost:9093/api/v2/alerts`.
3. **Grafana**: `journalctl -u grafana-server -f`, `/var/log/grafana/grafana.log`.
4. **Rsyslog**: `sudo rsyslogd -N1`, `journalctl -u rsyslog -f`.

---

## 13. Cleanup and Reset

- **On `mon01.sea.lab`**:
  ```bash
  sudo systemctl stop prometheus prometheus-alertmanager grafana-server rsyslog
  sudo apt-get purge -y prometheus prometheus-alertmanager grafana
  sudo rm -rf /var/log/remote /etc/rsyslog.d/10-central-server.conf /etc/prometheus/rules
  ```
- **On `web01.sea.lab`**:
  ```bash
  sudo systemctl stop prometheus-node-exporter
  sudo apt-get purge -y prometheus-node-exporter
  sudo rm -f /etc/rsyslog.d/90-forward-to-mon01.conf && sudo systemctl restart rsyslog
  ```

---

## 14. Extension Challenges

1. **TLS for `rsyslog`**: Enable `gtls` driver (`imtcp` / `omfwd` with `StreamDriver="gtls"`) using the internal CA so syslog traffic is encrypted in transit.
2. **Prometheus Blackbox Exporter**: Deploy `prometheus-blackbox-exporter` (`9115/tcp`) on `mon01` to probe `https://app.sea.lab` (from Lab 09) for HTTP status codes and TLS certificate expiration (`probe_ssl_earliest_cert_expiry`).
3. **Grafana Dashboard as Code**: Export a `Node Exporter Full` dashboard JSON and provision it automatically via `/etc/grafana/provisioning/dashboards/`.
