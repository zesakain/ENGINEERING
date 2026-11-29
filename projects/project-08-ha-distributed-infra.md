# Project 08: High Availability and Distributed Infrastructure

**Stage**: Stage 6–7 — Reliability Engineering & Distributed Systems  
**Prerequisites**: `I2`, `K2`, `L1`, Projects 03, 05, 07  
**Target Competency Levels**: Levels 4–5 (Redundancy, Consensus/Replication, & Disaster Recovery)

---

## 1. Requirements

### 1.1 Functional Requirements
- **FR-1 (Load Balancer HA — Keepalived VRRP)**:
  - Deploy a second load balancer `lb-02` (`10.20.1.131` in `VLAN 30 DMZ`) alongside `lb-01` (`10.20.1.130`).
  - Configure `keepalived` VRRP managing a floating Virtual IP (`VIP`: `10.20.1.129/27`) with `vrrp_script chk_haproxy` (`killall -0 haproxy` or `pidof haproxy`) so VIP fails over automatically if either `lb-01` or its `haproxy` process dies.
  - Update `gw-edge-01` DNAT rule (TCP/443) to target the VIP `10.20.1.129`.
- **FR-2 (Authoritative DNS HA — BIND9 Primary/Secondary)**:
  - Deploy `ns2.corp.example.internal` (`10.20.1.12` in `VLAN 10 MGMT`) as a BIND9 secondary nameserver.
  - Configure `AXFR`/`IXFR` zone transfers from `ns1` to `ns2` authenticated with **TSIG** (`HMAC-SHA256`) and `also-notify` for immediate propagation.
  - Advertise both `10.20.1.10` and `10.20.1.12` to all clients.
- **FR-3 (Identity HA — OpenLDAP `syncrepl` Multi-Provider / MirrorMode)**:
  - Deploy `ldap2.corp.example.internal` (`10.20.1.13` in `VLAN 10 MGMT`).
  - Configure OpenLDAP `syncprov` overlay and `olcSyncrepl` over LDAPS (`tls_reqcert=demand`) for continuous real-time directory replication.
  - Configure `sssd` on clients with failover URI list (`ldaps://ldap.corp.example.internal,ldaps://ldap2.corp.example.internal`).
- **FR-4 (Database HA — PostgreSQL Streaming Replication)**:
  - Deploy PostgreSQL primary `db-01` (`10.20.1.66` in `VLAN 40 DATA`) and standby `db-02` (`10.20.1.67` in `VLAN 40 DATA`).
  - Configure physical **WAL streaming replication** using a dedicated `replicator` role, `pg_hba.conf` `scram-sha-256` + `hostssl`, and replication slots (`pg_create_physical_replication_slot`).
- **FR-5 (Disaster Recovery Failover Drill)**:
  - Execute a documented DR failover drill: simulate `db-01` total loss, promote `db-02` (`pg_ctl promote`), verify application writes succeed, and measure actual **RTO** and **RPO**.

### 1.2 Non-Functional Requirements
- **NFR-1 (RTO/RPO Targets)**:
  - Edge LB (`VIP`) failover RTO: $\le 5\text{ seconds}$.
  - DNS & LDAP read availability during single-node loss: $0\text{ seconds}$ downtime.
  - PostgreSQL manual/scripted promotion RTO: $\le 120\text{ seconds}$; RPO: $< 1\text{ second}$ (async streaming) or $0$ (sync).
- **NFR-2 (Split-Brain Prevention)**: VRRP must use `unicast_peer` if multicast is restricted, and `nftables` must explicitly permit VRRP (IP protocol `112`) between `lb-01` and `lb-02`.

---

## 2. Constraints

- **No Plaintext Zone Transfers or Replication**: BIND9 `allow-transfer` must require a TSIG key; PostgreSQL replication must require `hostssl` + `scram-sha-256`.
- **No Unmonitored Replication Lag**: Prometheus/PostgreSQL exporter or `pg_stat_replication` must be checked as part of health verification.

---

## 3. Architecture

```mermaid
flowchart TB
    GW["gw-edge-01 (DNAT :443 -> VIP 10.20.1.129)"] --> VIP["Floating VIP: 10.20.1.129<br/>(Keepalived VRRP)"]

    subgraph DMZ["VLAN 30 DMZ"]
        VIP --- LB1["lb-01 (MASTER, .130)<br/>HAProxy + Keepalived"]
        VIP -.->|Failover| LB2["lb-02 (BACKUP, .131)<br/>HAProxy + Keepalived"]
        LB1 --> WEB["web-01 / web-02"]
        LB2 --> WEB
    end

    subgraph MGMT["VLAN 10 MGMT"]
        NS1["ns1 (.10) Primary"] -->|TSIG AXFR/NOTIFY| NS2["ns2 (.12) Secondary"]
        LDAP1["ldap1 (.11) Provider"] <-->|syncrepl LDAPS| LDAP2["ldap2 (.13) Consumer/Mirror"]
    end

    subgraph DATA["VLAN 40 DATA"]
        DB1["db-01 (.66) Primary"] -->|WAL Streaming + Slot| DB2["db-02 (.67) Standby"]
    end

    WEB -->|TCP :5432| DB1
```

---

## 4. Dependency Analysis

| Component | Upstream Dependencies | Downstream Dependents | Failure Impact |
| :--- | :--- | :--- | :--- |
| **Keepalived VRRP** | IP proto `112` allowed in `nftables`, `net.ipv4.ip_nonlocal_bind=1` | Inbound HTTPS traffic to `VIP` | Split-brain (both claim VIP) if proto `112` is blocked |
| **BIND9 TSIG `AXFR`** | Matching TSIG key + `chronyd` time sync (`< 300s` skew) | `ns2` zone freshness | `ns2` serves stale records until SOA `expire` |
| **OpenLDAP `syncrepl`** | `syncprov` module, LDAPS trust chain | `ldap2` directory state | New users/passwords not replicated to `ldap2` |
| **PostgreSQL Streaming** | `db-01` WAL retention (`wal_keep_size` / slot), `hostssl` | `db-02` standby currency | If slot orphaned and `db-02` down long-term, `pg_wal` fills `db-01` disk |

---

## 5. Implementation Guidelines

### 5.1 Keepalived VRRP (`lb-01` & `lb-02`)
Set `net.ipv4.ip_nonlocal_bind = 1` in `/etc/sysctl.d/99-vip.conf` so HAProxy can bind to `10.20.1.129` even on the `BACKUP` node.
`/etc/keepalived/keepalived.conf` on `lb-01` (`MASTER`, `priority 100`; on `lb-02`: `BACKUP`, `priority 90`):
```ini
vrrp_script chk_haproxy {
    script "/usr/bin/killall -0 haproxy"
    interval 2
    weight -20
}

vrrp_instance VI_WEB {
    state MASTER
    interface eth0
    virtual_router_id 51
    priority 100
    advert_int 1
    authentication {
        auth_type PASS
        auth_pass StrongVrrpPass
    }
    virtual_ipaddress {
        10.20.1.129/27
    }
    track_script {
        chk_haproxy
    }
}
```

### 5.2 BIND9 Primary/Secondary with TSIG
Generate key on `ns1`: `tsig-keygen -a hmac-sha256 ns1-ns2-key > /etc/bind/tsig.key`.
On `ns1`: `allow-transfer { key "ns1-ns2-key"; }; also-notify { 10.20.1.12; };`
On `ns2`: `type secondary; primaries { 10.20.1.10 key "ns1-ns2-key"; };`

### 5.3 OpenLDAP `syncrepl`
Load `syncprov` module, configure `olcOverlay=syncprov` on `olcDatabase={1}mdb,cn=config`, and configure `olcSyncrepl` on `ldap2` with `provider=ldaps://ldap.corp.example.internal:636`, `type=refreshAndPersist`, `tls_reqcert=demand`.

### 5.4 PostgreSQL Streaming Replication
On `db-01` (`postgresql.conf`):
```ini
listen_addresses = '10.20.1.66,127.0.0.1'
wal_level = replica
max_wal_senders = 5
max_replication_slots = 5
ssl = on
```
Create replication user & slot on `db-01`:
```sql
CREATE ROLE replicator WITH REPLICATION LOGIN PASSWORD '<strong_pw>';
SELECT pg_create_physical_replication_slot('standby_db02');
```
Bootstrap `db-02` via `pg_basebackup -h 10.20.1.66 -D /var/lib/postgresql/data -U replicator -P -v -R -X stream -S standby_db02`.

---

## 6. Security Design

- **Authenticated Replication**: TSIG (`HMAC-SHA256`) for DNS, LDAPS `tls_reqcert=demand` for OpenLDAP, and `hostssl` + `scram-sha-256` for PostgreSQL.
- **VRRP Isolation**: Firewall `gw-edge-01` and host firewalls permit VRRP (`ip protocol 112`) only between `10.20.1.130` and `10.20.1.131`.

---

## 7. Verification Plan

| Test ID | Target | Command / Method | Expected Pass Criteria |
| :--- | :--- | :--- | :--- |
| **V-01** | Keepalived VIP | `ip addr show` on `lb-01` and `lb-02` | `10.20.1.129/27` active on `lb-01` only |
| **V-02** | BIND9 Transfer | Increment SOA serial on `ns1`, reload, query `dig @10.20.1.12 SOA corp.example.internal` | `ns2` reflects new serial within seconds |
| **V-03** | OpenLDAP Sync | Add test user on `ldap1`; query `ldapsearch -H ldaps://ldap2...` | User appears immediately on `ldap2` |
| **V-04** | PostgreSQL Sync | `SELECT client_addr, state, sync_state FROM pg_stat_replication;` on `db-01` | `10.20.1.67`, `streaming`, `async` (or `sync`) |

---

## 8. Failure Testing

### Fault 1: `lb-01` HAProxy Process Crash
- **Injection**: `systemctl stop haproxy` on `lb-01` while running `while true; do curl -sk https://www.example.com/healthz; sleep 0.5; done`.
- **Expected Result**: `chk_haproxy` drops `lb-01` priority by 20 (`80 < 90`), `lb-02` assumes `MASTER` and claims `10.20.1.129` within ~3 seconds.

### Fault 2: VRRP Split-Brain Simulation
- **Injection**: Block IP protocol `112` on `lb-02`'s local firewall.
- **Diagnostic**: Both `lb-01` and `lb-02` hold `10.20.1.129` (`ip addr`), causing ARP flapping -> `tcpdump -i eth0 proto 112` reveals missing advertisements -> restore firewall rule.

### Fault 3: Full PostgreSQL DR Failover Drill
- **Injection**: `systemctl stop postgresql` on `db-01` (simulating hardware loss).
- **Recovery**: Promote `db-02` (`pg_ctlcluster ... promote` on Debian or `pg_ctl promote` on RHEL), verify `SELECT pg_is_in_recovery();` returns `f`, insert a test row, and record RTO/RPO.

---

## 9. Documentation Requirements

1. **HA Failover Matrix**: Every single point of failure (SPOF) eliminated and remaining SPOFs documented.
2. **DR Runbook (PostgreSQL Promotion)**: Exact step-by-step promotion and post-failover re-synchronization (`pg_rewind` / `pg_basebackup`) procedure.
3. **Measured RTO/RPO Report**: Timestamps from fault injection to service restoration.

---

## 10. Evaluation Criteria

| Criterion | Weight | Assessment Level | Pass Standard |
| :--- | :--- | :--- | :--- |
| Keepalived VRRP + HAProxy VIP Failover | 25% | Level 4 | Automatic VIP migration $\le 5\text{s}$ on HAProxy stop |
| BIND9 TSIG Primary/Secondary & OpenLDAP `syncrepl` | 25% | Level 4 | Live updates propagate automatically over authenticated channels |
| PostgreSQL Streaming Replication & Slot | 25% | Level 4–5 | `pg_stat_replication` healthy; `hostssl` enforced |
| DR Failover Drill & Split-Brain Diagnosis | 25% | Level 5 | Clean `db-02` promotion with measured RTO/RPO |
