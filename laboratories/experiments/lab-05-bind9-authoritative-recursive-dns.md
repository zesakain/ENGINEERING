# Lab 05: BIND9 Authoritative and Recursive DNS

## 1. Objective

Deploy BIND9 (`named`) as both an authoritative DNS server (serving forward and reverse zones for `sea.lab.` and `10.50.0.0/24`, plus subzone delegation for `sub.sea.lab.`) and a split-horizon recursive resolver using `view` blocks; verify resolution, delegation, and zone transfers with `dig`; and diagnose deliberate glue-record and ACL/recursion faults.

---

## 2. Required Knowledge

- DNS hierarchy (Root `.`, TLD, authoritative zones, delegation via `NS` + glue `A` records)
- Resource Record types (`SOA`, `NS`, `A`, `AAAA`, `PTR`, `CNAME`, `MX`, `TXT`)
- Recursive vs. authoritative resolution, split-horizon DNS (`view`s), and AXFR/IXFR
- BIND9 configuration grammar (`options`, `acl`, `view`, `zone`) and validation (`named-checkconf`, `named-checkzone`)

---

## 3. Prerequisites

- Completed [Lab Environment Setup](../environment/lab-environment-setup.md)
- A KVM/libvirt VM (`lab-05-dns`) or two namespaces/containers
- Packages installed: `bind9`, `bind9-utils` / `dnsutils` (Debian/Ubuntu) or `bind`, `bind-utils` (RHEL/Rocky)

```bash
# Debian/Ubuntu
sudo apt-get update && sudo apt-get install -y bind9 bind9-utils dnsutils

# RHEL/Rocky
sudo dnf install -y bind bind-utils
```

---

## 4. Environment

- **Platform**: Single KVM/libvirt VM (`lab-05-dns`, `10.50.0.10/24`)
- **Service**: `named` (`bind9` on Debian/Ubuntu, `named` on RHEL/Rocky)
- **Paths**:
  - Debian/Ubuntu: `/etc/bind/named.conf`, `/etc/bind/named.conf.local`, `/var/cache/bind/`
  - RHEL/Rocky: `/etc/named.conf`, `/var/named/`

---

## 5. Network and System Topology

```mermaid
flowchart TB
    Internal["Internal Client\n10.50.0.0/24 (10.50.0.50)"] -->|Query: app.sea.lab| BIND["BIND9 (named) @ 10.50.0.10:53\nSplit-Horizon Views"]
    External["External Client\n(Simulated via 127.0.0.1 or secondary IP)"] -->|Query: app.sea.lab| BIND
    BIND -->|view: internal\nrecursion yes| IntZone["db.sea.lab.internal\napp.sea.lab -> 10.50.0.20"]
    BIND -->|view: external\nrecursion no| ExtZone["db.sea.lab.external\napp.sea.lab -> 203.0.113.20"]
    IntZone -->|Delegation: NS ns1.sub.sea.lab\n+ Glue A 10.50.0.11| SubZone["Subzone: sub.sea.lab."]
```

---

## 6. IP Addressing and Naming Plan

| Host / Record | View | Type | Value |
| :--- | :--- | :--- | :--- |
| `ns1.sea.lab.` | Both | `A` | `10.50.0.10` |
| `app.sea.lab.` | `internal` | `A` | `10.50.0.20` |
| `app.sea.lab.` | `external` | `A` | `203.0.113.20` |
| `20.0.50.10.in-addr.arpa.` | `internal` | `PTR` | `app.sea.lab.` |
| `sub.sea.lab.` | `internal` | `NS` | `ns1.sub.sea.lab.` (glue `10.50.0.10` for local test) |
| `api.sub.sea.lab.` | `internal` (delegated zone) | `A` | `10.50.1.50` |

---

## 7. Initial System State

1. Clean VM with `10.50.0.10/24` configured on a secondary interface or loopback alias (`sudo ip addr add 10.50.0.10/24 dev lo`).
2. Take a `libvirt` snapshot (`clean-baseline`).

---

## 8. Implementation Tasks

*(Commands below use Debian/Ubuntu `/etc/bind` paths; on RHEL/Rocky use `/etc/named.conf` and `/var/named` with `named:named` ownership.)*

### Task 1: Configure `named.conf.options` and Split-Horizon `view`s

Back up `/etc/bind/named.conf.local` and create `/etc/bind/named.conf.options`:

```conf
acl "internal_nets" {
    10.50.0.0/24;
    ::1;
};

options {
    directory "/var/cache/bind";
    listen-on { 127.0.0.1; 10.50.0.10; };
    listen-on-v6 { ::1; };

    recursion no;              // Disabled globally; enabled per-view
    allow-transfer { none; };
    dnssec-validation auto;
};
```

Configure `/etc/bind/named.conf.local` with `internal` and `external` views:

```conf
view "internal" {
    match-clients { internal_nets; };
    recursion yes;
    allow-recursion { internal_nets; };

    zone "sea.lab" {
        type primary;
        file "/etc/bind/db.sea.lab.internal";
    };

    zone "0.50.10.in-addr.arpa" {
        type primary;
        file "/etc/bind/db.10.50.0";
    };

    zone "sub.sea.lab" {
        type primary;
        file "/etc/bind/db.sub.sea.lab";
    };
};

view "external" {
    match-clients { any; };
    recursion no;

    zone "sea.lab" {
        type primary;
        file "/etc/bind/db.sea.lab.external";
    };
};
```

> [!IMPORTANT]
> When `view` statements are used in BIND9, **every** zone (including root hints or default zones in `/etc/bind/named.conf.default-zones`) must be placed inside a `view`. Move or include `named.conf.default-zones` inside the `internal` view, or comment its global `include` out of `/etc/bind/named.conf`.

### Task 2: Create Forward, Reverse, and Delegated Zone Files

Create `/etc/bind/db.sea.lab.internal`:

```dns
$TTL 300
@       IN SOA  ns1.sea.lab. hostmaster.sea.lab. (
                2026112901 ; Serial
                3600       ; Refresh
                900        ; Retry
                604800     ; Expire
                300 )      ; Negative Cache TTL

@       IN NS   ns1.sea.lab.
ns1     IN A    10.50.0.10
app     IN A    10.50.0.20
web     IN CNAME app.sea.lab.

; Subzone delegation with in-bailiwick glue record
sub     IN NS   ns1.sub.sea.lab.
ns1.sub IN A    10.50.0.10
```

Create `/etc/bind/db.sea.lab.external`:

```dns
$TTL 300
@       IN SOA  ns1.sea.lab. hostmaster.sea.lab. (
                2026112901 3600 900 604800 300 )
@       IN NS   ns1.sea.lab.
ns1     IN A    203.0.113.10
app     IN A    203.0.113.20
```

Create `/etc/bind/db.10.50.0`:

```dns
$TTL 300
@       IN SOA  ns1.sea.lab. hostmaster.sea.lab. (
                2026112901 3600 900 604800 300 )
@       IN NS   ns1.sea.lab.
10      IN PTR  ns1.sea.lab.
20      IN PTR  app.sea.lab.
```

Create `/etc/bind/db.sub.sea.lab`:

```dns
$TTL 300
@       IN SOA  ns1.sub.sea.lab. hostmaster.sea.lab. (
                2026112901 3600 900 604800 300 )
@       IN NS   ns1.sub.sea.lab.
ns1     IN A    10.50.0.10
api     IN A    10.50.1.50
```

### Task 3: Validate and Start BIND9

```bash
sudo named-checkconf
sudo named-checkzone sea.lab /etc/bind/db.sea.lab.internal
sudo named-checkzone sea.lab /etc/bind/db.sea.lab.external
sudo named-checkzone 0.50.10.in-addr.arpa /etc/bind/db.10.50.0
sudo named-checkzone sub.sea.lab /etc/bind/db.sub.sea.lab
sudo systemctl restart bind9   # or 'named' on RHEL
```

---

## 9. Expected Behavior

1. Querying `app.sea.lab` from `10.50.0.10` (`-b 10.50.0.10`) matches the `internal` view and returns `10.50.0.20` with the `aa` (authoritative answer) and `ra` (recursion available) flags.
2. Querying `app.sea.lab` from `127.0.0.1` (`-b 127.0.0.1`) matches the `external` view and returns `203.0.113.20` with `aa` set and `ra` **unset**.
3. Reverse lookup `-x 10.50.0.20` from `10.50.0.10` returns `app.sea.lab.`.

---

## 10. Verification Procedure

```bash
# 1. Internal view forward lookup
dig @10.50.0.10 -b 10.50.0.10 app.sea.lab A +noall +answer +comments

# 2. External view forward lookup
dig @10.50.0.10 -b 127.0.0.1 app.sea.lab A +noall +answer +comments

# 3. Reverse PTR lookup
dig @10.50.0.10 -b 10.50.0.10 -x 10.50.0.20 +short

# 4. Subzone record
dig @10.50.0.10 -b 10.50.0.10 api.sub.sea.lab A +short

# 5. Negative test: recursion refused for external client
dig @10.50.0.10 -b 127.0.0.1 example.com A
# Expected: status: REFUSED (or non-authoritative referral without recursion)
```

---

## 11. Deliberate Failure Scenarios

### Failure Scenario A: Missing In-Bailiwick Glue Record

1. Remove `ns1.sub IN A 10.50.0.10` from `/etc/bind/db.sea.lab.internal`, increment the SOA serial, and reload (`sudo rndc reload`).
2. Run `named-checkzone -i full sea.lab /etc/bind/db.sea.lab.internal`.
3. **Symptom**: `named-checkzone` warns `sub.sea.lab/NS 'ns1.sub.sea.lab' has no address records (A or AAAA)` — an external resolver following the delegation cannot resolve `ns1.sub.sea.lab` because it lives inside the delegated zone itself (circular dependency).

### Failure Scenario B: Recursion ACL Misconfiguration (`REFUSED`)

1. Change `allow-recursion { internal_nets; };` in the `internal` view to `allow-recursion { 192.0.2.0/24; };` and reload (`sudo rndc reload`).
2. Query an external domain (`dig @10.50.0.10 -b 10.50.0.10 example.com A`).
3. **Symptom**: `status: REFUSED`, `WARNING: recursion requested but not available`.

---

## 12. Troubleshooting

1. **Config & Zone Syntax**: `sudo named-checkconf -z` (checks both `named.conf` and every referenced zone file).
2. **Service & Query Logs**: `sudo journalctl -u bind9 -n 50 --no-pager` (look for `loading from master file ... failed` or `permission denied`).
3. **Runtime View/Zone State**: `sudo rndc status`, `sudo rndc dumpdb -zones`.
4. **Packet-Level DNS Inspection**: `sudo tcpdump -i any -n port 53` to verify which source IP hits `named` and which view it matches.

---

## 13. Cleanup and Reset

```bash
sudo systemctl stop bind9
sudo rm -f /etc/bind/db.sea.lab.{internal,external} /etc/bind/db.10.50.0 /etc/bind/db.sub.sea.lab
# Restore original /etc/bind/named.conf* or revert VM snapshot:
virsh -c qemu:///system snapshot-revert lab-05-dns clean-baseline
```

---

## 14. Extension Challenges

1. **TSIG-Authenticated Zone Transfer (`AXFR`)**: Generate a `tsig-keygen` HMAC-SHA256 key, configure `allow-transfer { key "sea-axfr"; };`, and test `dig @10.50.0.10 sea.lab AXFR -y hmac-sha256:sea-axfr:<secret>`.
2. **DNSSEC Signing**: Sign `sea.lab` using `dnssec-policy default;` in `named.conf.local`, inspect `RRSIG` and `DNSKEY` records with `dig +dnssec`, and verify the DS record.
3. **Response Policy Zones (RPZ)**: Add a `response-policy { zone "rpz.sea.lab"; };` block to sinkhole a test malware domain to `NXDOMAIN`.
