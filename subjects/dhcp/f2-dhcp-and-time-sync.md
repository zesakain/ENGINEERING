# F2: Dynamic Host Configuration Protocol (DHCP) and Time Synchronization (NTP / Chrony)

**Domain:** F — DNS, DHCP, Time Sync, Cryptography & PKI  
**Status:** Complete  
**Prerequisites:** Ethernet/MAC addressing, IPv4/IPv6 subnetting, UDP broadcast/unicast, systemd services.

---

## 1. Introduction and Problem Definition

### What DHCP and Time Synchronization Are
1. **DHCP (Dynamic Host Configuration Protocol):** An automated network-bootstrap protocol that dynamically assigns IPv4/IPv6 addresses, subnet masks, default gateways, DNS resolvers, and boot parameters to hosts joining a network.
2. **Time Synchronization (NTP / Chrony):** A distributed protocol suite that synchronizes operating system clocks across networked hosts to Coordinated Universal Time (UTC) within milliseconds (LAN) or sub-microseconds (PTP/hardware timestamping).

### The Problems They Solve
- **Without DHCP:** Every host requires manual static IP configuration. Moving a laptop between VLANs, scaling ephemeral VMs/containers, or renumbering a subnet becomes operationally infeasible, and human typos cause IP address conflicts.
- **Without Time Sync:** Free-running quartz crystal oscillators on server motherboards drift by 10–100 parts per million (ppm)—roughly 1 to 9 seconds per day. Unsynchronized clocks break:
  - **Cryptography & Auth:** Kerberos (max 5-minute skew), TLS/X.509 validity windows, DNSSEC `RRSIG` checks, TOTP/MFA.
  - **Distributed Systems:** Raft/Paxos lease timers, database MVCC timestamps, distributed tracing, and security log correlation across SIEMs.

### Alternatives and Historical Motivation
- **RARP (RFC 903) & BOOTP (RFC 951):** RARP operated at Layer 2 only (no subnet mask or gateway); BOOTP added UDP/IP transport and gateway fields (`giaddr`) but lacked dynamic address pools and lease expiration. DHCPv4 (RFC 2131) extended BOOTP with leases and extensible options.
- **IPv6 SLAAC (RFC 4862):** Allows stateless autoconfiguration via Router Advertisements (RAs), but cannot provide full enterprise options or centralized address tracking without **DHCPv6** (RFC 8415).
- **legacy `ntpd` vs. `chronyd`:** `ntpd` was the reference NTPv4 implementation for decades, but `chronyd` (now default on RHEL 8/9 and modern Debian/Ubuntu) converges faster, handles intermittent networks/VMs better, and supports Network Time Security (NTS, RFC 8915).

---

## 2. History and Terminology

### Historical Evolution
- **1985 (NTPv0, RFC 958) → 2010 (NTPv4, RFC 5905):** David L. Mills designed NTP to discipline local oscillators using statistical filtering of network round-trip delays.
- **1993 (RFC 1531) → 1997 (RFC 2131):** Ralph Droms standardized DHCPv4.
- **2003 (RFC 3315) → 2018 (RFC 8415):** DHCPv6 standardized and consolidated.
- **2022 (ISC DHCP EOL):** ISC ended maintenance for `isc-dhcp-server` (`dhcpd`), designating **ISC Kea** as its modern replacement.

### Canonical Vocabulary
| Term | Definition |
| :--- | :--- |
| **DORA** | **D**iscover, **O**ffer, **R**equest, **A**cknowledge — the 4-message DHCPv4 handshake. |
| **SARR** | **S**olicit, **A**dvertise, **R**equest, **R**eply — the 4-message stateful DHCPv6 handshake. |
| **GIADDR** | Gateway IP Address field in a DHCP packet populated by a DHCP Relay Agent to identify the client's subnet. |
| **Lease** | Time-bounded grant of an IP address (`T1` = 50% renewal timer, `T2` = 87.5% rebinding timer). |
| **Stratum** | Hierarchical distance from a reference clock (Stratum 0 = atomic/GPS hardware; Stratum 1 = server directly attached to Stratum 0; Stratum 2 = synced from Stratum 1; max 15, 16 = unsynchronized). |
| **Clock Drift (Skew)** | Rate at which a local oscillator gains or loses time relative to UTC, measured in ppm. |
| **Slew vs. Step** | **Slewing:** Gradually speeding up or slowing down the clock frequency (monotonically safe). **Stepping:** Jumping the system clock instantaneously (can break databases/timers). |
| **DUID / IAID** | DHCP Unique Identifier / Identity Association Identifier used in DHCPv6 instead of raw MAC addresses. |

---

## 3. Fundamentals

### 3.1 DHCPv4 DORA Lifecycle & Timers
1. **DISCOVER (Broadcast `0.0.0.0:68 -> 255.255.255.255:67`):** Client seeks any DHCP server.
2. **OFFER (Unicast/Broadcast `Server:67 -> Client:68`):** Server proposes an available IP (`yiaddr`) and lease options.
3. **REQUEST (Broadcast `0.0.0.0:68 -> 255.255.255.255:67`):** Client selects one server's offer (identified via Option 54 Server Identifier), implicitly declining others.
4. **ACK (Server -> Client):** Server commits the lease to persistent storage and confirms options.

**Lease Renewal Lifecycle:**
- **0% – 50% (`BOUND`):** Client uses IP normally.
- **50% (`T1`, `RENEWING`):** Client sends **unicast** `DHCPREQUEST` directly to the issuing server.
- **87.5% (`T2`, `REBINDING`):** If `T1` fails, client **broadcasts** `DHCPREQUEST` to any DHCP server.
- **100% (Expiry):** Client must deconfigure the IP and restart `DORA`.

### 3.2 DHCPv6: Stateless vs. Stateful (RFC 8415)
Router Advertisements (ICMPv6 Type 134) control client behavior via two flags:
- **Stateless DHCPv6 (`M=0, O=1`):** Host generates its own IPv6 address via SLAAC, then sends `INFORMATION-REQUEST` to `ff02::1:2` (UDP/547) to fetch DNS/NTP options only.
- **Stateful DHCPv6 (`M=1`):** Host runs full **SARR** (`SOLICIT` -> `ADVERTISE` -> `REQUEST` -> `REPLY`) using UDP ports 546 (client) and 547 (server) to receive an IPv6 address (`IA_NA`) or prefix delegation (`IA_PD`).

### 3.3 NTP Stratum & Clock Discipline Mathematics
NTP exchanges 4 timestamps per poll: $T_1$ (client TX), $T_2$ (server RX), $T_3$ (server TX), $T_4$ (client RX).
- **Round-trip delay:** $\delta = (T_4 - T_1) - (T_3 - T_2)$
- **Clock offset:** $\theta = \frac{(T_2 - T_1) + (T_3 - T_4)}{2}$

`chronyd` applies regression filtering across samples to estimate offset and frequency drift, then calls Linux `adjtimex()` to **slew** the kernel clock smoothly (or **step** if offset exceeds `makestep` threshold).

---

## 4. Architecture

### 4.1 DHCP Relay Architecture (Cross-Subnet)
Broadcasts (`255.255.255.255`) do not cross Layer 3 routers. A **DHCP Relay Agent** (`dhcrelay` / router `ip helper-address`) listens on client VLANs, sets `giaddr` to its own interface IP on that VLAN, increments `hops`, and forwards the packet via **unicast** to the central DHCP server. The server uses `giaddr` to select the matching subnet pool.

```mermaid
sequenceDiagram
    participant C as Client (VLAN 20)
    participant R as Relay Agent (10.20.0.1)
    participant S as DHCP Server (10.10.0.50)

    C->>R: DHCPDISCOVER (Broadcast, giaddr=0.0.0.0)
    R->>S: DHCPDISCOVER (Unicast, giaddr=10.20.0.1)
    S->>R: DHCPOFFER (Unicast to 10.20.0.1, yiaddr=10.20.0.100)
    R->>C: DHCPOFFER (to Client MAC, yiaddr=10.20.0.100)
```

### 4.2 Chrony Architecture
- **`chronyd`:** Privileged/sandboxed daemon managing NTP UDP/123 client/server sockets, NTS-KE (TCP/4460), and kernel clock discipline.
- **`chronyc`:** CLI control client communicating with `chronyd` over a local Unix domain socket (`/run/chrony/chronyd.sock`) or UDP/323 (`127.0.0.1`).

---

## 5. Internal Mechanisms

### 5.1 DHCPv4 Packet Structure (RFC 2131 / RFC 2132)
```
 0                   1                   2                   3
 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|     op (1)    |   htype (1)   |   hlen (1)    |   hops (1)    |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                            xid (4)                            |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|           secs (2)            |           flags (2)           |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                          ciaddr (4)                           |  Client IP (if renewing)
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                          yiaddr (4)                           |  'Your' (offered) IP
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                          siaddr (4)                           |  Next server (PXE/TFTP)
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                          giaddr (4)                           |  Relay Agent IP
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                          chaddr (16)                          |  Client MAC address
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                    sname (64) & file (128)                    |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                    options (variable, TLV)                    |  Magic Cookie 0x63825363
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
```
- **Key Options:** `1` (Subnet Mask), `3` (Router), `6` (DNS), `15` (Domain Name), `42` (NTP Servers), `51` (Lease Time), `53` (Message Type), `54` (Server ID), `82` (Relay Agent Information — Circuit ID / Remote ID).

### 5.2 Linux Kernel Interactions
- **DHCP:** Clients (`dhclient`, `systemd-networkd`, `NetworkManager`) open `AF_PACKET` (`SOCK_RAW`) sockets to send/receive broadcasts before the interface has an IP address. Servers require `CAP_NET_BIND_SERVICE` for UDP/67 and `CAP_NET_RAW` for raw ARP/ICMP conflict checks.
- **Chrony:** Uses `adjtimex(2)` / `clock_adjtime(2)` syscalls to adjust kernel `tick` and `freq` (requires `CAP_SYS_TIME`), dropping root privileges to `_chrony` (Debian) or `chrony` (RHEL).

---

## 6. Dependencies

| Dependency | Reason Required |
| :--- | :--- |
| **UDP Ports 67/68 (DHCPv4), 546/547 (DHCPv6)** | Protocol transport; firewall must permit broadcast `0.0.0.0 -> 255.255.255.255` on UDP/67. |
| **UDP Port 123 (NTP) & TCP Port 4460 (NTS-KE)** | Time sync exchange and TLS-based NTS key establishment. |
| **Persistent Storage (`/var/lib/kea/` or `/var/lib/dhcp/`, `/var/lib/chrony/`)** | Stores lease databases (survives server reboot without duplicate IPs) and `chrony.drift` (oscillator frequency file). |
| **RTC (`/dev/rtc0`)** | Hardware Real-Time Clock seeded by `rtcsync` so boots start near UTC. |

---

## 7. Command-Line Interface (13-Dimension Analysis)

### 7.1 `chronyc`
1. **Binary identity:** `/usr/bin/chronyc` — package `chrony` (Debian/Ubuntu and RHEL-family).
2. **Purpose & problem solved:** Inspects `chronyd` synchronization state, NTP sources, drift tracking, and issues runtime administrative commands.
3. **Syntax grammar:** `chronyc [-h host] [-p port] [-n] [-c] [-m] [command...]`
4. **Options & modifiers:**
   - `-n`: Suppress DNS reverse lookups (faster, avoids DNS deadlock when time is wrong).
   - `-c`: CSV machine-readable output.
   - Key subcommands: `tracking`, `sources -v`, `sourcestats -v`, `makestep`, `ntsdata`, `clients`.
5. **Input:** CLI subcommands or interactive stdin; connects to `/run/chrony/chronyd.sock` (local root) or `127.0.0.1:323`.
6. **Output:** Tabular `stdout` (e.g., `^*` = current best synced source, `^+` = combined, `^-` = excluded, `^?` = unreachable); `stderr` for socket/auth errors.
7. **Side effects:** Read-only for query subcommands (`tracking`, `sources`); mutates kernel clock for `makestep` or `burst`.
8. **Permissions:** Unprivileged users can run read-only queries over UDP/323; state-mutating commands require root via Unix socket.
9. **Exit status:** `0` = success; `1` = command failed or `chronyd` unreachable.
10. **Verification:** `chronyc tracking` -> check `Leap status : Normal`, `Stratum`, and `System time : ... fast/slow of NTP time`.
11. **Error diagnosis:** `506 Cannot talk to daemon` -> `chronyd` stopped or Unix socket permissions; `^?` on all sources -> UDP/123 blocked or DNS failing (test with `chronyc -n sources`).
12. **Discovery:** `man 1 chronyc`, `chronyc help`.
13. **Distribution/version notes:** Identical upstream CLI across Debian and RHEL; Debian runs daemon as `_chrony`, RHEL as `chrony`.

### 7.2 `kea-dhcp4` / `dhcpd` Validation & Control
- **ISC Kea (`kea-dhcp4`):**
  1. **Binary identity:** `/usr/sbin/kea-dhcp4` (`kea-dhcp4-server` on Debian, `kea` on RHEL).
  2. **Syntax & Validation:** `kea-dhcp4 -t /etc/kea/kea-dhcp4.conf` validates JSON configuration without starting the daemon (Exit `0` = valid, non-zero = syntax/schema error).
  3. **Runtime Control:** `keactrl status` / `kea-shell` (via `kea-ctrl-agent` REST API) reloads configs (`config-reload`) and inspects leases (`lease4-get`).
- **Legacy ISC DHCP (`dhcpd`):**
  - `dhcpd -t -cf /etc/dhcp/dhcpd.conf` (syntax check); leases stored in `/var/lib/dhcp/dhcpd.leases` (Debian) or `/var/lib/dhcpd/dhcpd.leases` (RHEL).

---

## 8. Configuration Language

### 8.1 `chrony.conf` Grammar
- **Parser:** `chronyd` reads `/etc/chrony/chrony.conf` (Debian) or `/etc/chrony.conf` (RHEL) at startup.
- **Lexical Structure:** Line-oriented directives, whitespace-separated tokens, `#` or `!` comments, `confdir` / `sourcedir` includes.
- **Error Behavior:** Fail-closed on invalid directives at startup.

```ini
# Upstream NTP pools (iburst sends 4-8 rapid packets at startup for fast sync)
pool 2.pool.ntp.org iburst maxsources 4
server 10.10.1.10 iburst nts

# Drift file & hardware RTC sync
driftfile /var/lib/chrony/chrony.drift
rtcsync

# Step clock if offset > 1.0s during first 3 updates; otherwise slew
makestep 1.0 3

# Act as NTP server for internal LAN
allow 10.10.0.0/16
local stratum 10
```

### 8.2 ISC Kea (`kea-dhcp4.conf`) vs. Legacy `dhcpd.conf`
- **Kea (`kea-dhcp4.conf`):** Strict JSON (supports `//` and `#` comments in Kea's parser). Top-level `Dhcp4` object containing `interfaces-config`, `lease-database`, `option-data`, and `subnet4` (with `pools` and `reservations`).
- **Legacy (`dhcpd.conf`):** C-like brace `{}` and semicolon `;` grammar (`subnet ... netmask ... { range ...; option routers ...; }`).

```json
{
  "Dhcp4": {
    "interfaces-config": { "interfaces": [ "eth0" ] },
    "lease-database": {
      "type": "memfile",
      "persist": true,
      "name": "/var/lib/kea/kea-leases4.csv"
    },
    "valid-lifetime": 3600,
    "renew-timer": 900,
    "rebind-timer": 1800,
    "option-data": [
      { "name": "domain-name-servers", "data": "10.10.1.53" },
      { "name": "domain-name", "data": "lab.internal" }
    ],
    "subnet4": [
      {
        "id": 1,
        "subnet": "10.10.1.0/24",
        "pools": [ { "pool": "10.10.1.100 - 10.10.1.200" } ],
        "option-data": [ { "name": "routers", "data": "10.10.1.1" } ],
        "reservations": [
          { "hw-address": "52:54:00:12:34:56", "ip-address": "10.10.1.50", "hostname": "db01" }
        ]
      }
    ]
  }
}
```

---

## 9. Installation and Implementation

### Debian / Ubuntu vs. RHEL-Family Comparison
| Component | Debian / Ubuntu | RHEL / Rocky / AlmaLinux |
| :--- | :--- | :--- |
| **Chrony Package & Unit** | `chrony` / `chrony.service` | `chrony` / `chronyd.service` |
| **Chrony Config & User** | `/etc/chrony/chrony.conf` (`_chrony`) | `/etc/chrony.conf` (`chrony`) |
| **Kea Package & Unit** | `kea-dhcp4-server` / `kea-dhcp4-server.service` | `kea` / `kea-dhcp4.service` |
| **Kea Config & User** | `/etc/kea/kea-dhcp4.conf` (`_kea`) | `/etc/kea/kea-dhcp4.conf` (`kea`) |

### Manual Deployment Steps
1. **Install:** `apt install -y chrony kea-dhcp4-server` (Debian) or `dnf install -y chrony kea` (RHEL).
2. **Configure Chrony:** Edit `chrony.conf`, add `pool` / `server` + `allow` if serving LAN, restart `chrony`/`chronyd`.
3. **Configure Kea:** Author `/etc/kea/kea-dhcp4.conf`, validate with `kea-dhcp4 -t /etc/kea/kea-dhcp4.conf`.
4. **Firewall:** Allow UDP/67 (DHCP) and UDP/123 (NTP if acting as server).
5. **Enable & Start:** `systemctl enable --now kea-dhcp4-server` (or `kea-dhcp4`).

---

## 10. Verification

- **Chrony:**
  - `chronyc tracking` -> `System time` within milliseconds, `Stratum` < 16, `Leap status : Normal`.
  - `chronyc sources -v` -> At least one source marked `^*` with reachability `377` (octal = last 8 polls succeeded).
  - `timedatectl status` -> `System clock synchronized: yes`, `NTP service: active`.
- **DHCP:**
  - `ss -ulnp | grep -E '67|547'` -> Confirm `kea-dhcp4` bound to UDP/67.
  - Inspect `/var/lib/kea/kea-leases4.csv` after client `dhclient -v eth0` or `nmcli con up`.
  - Packet capture: `tcpdump -ni eth0 port 67 or port 68 -vv` showing complete `Discover -> Offer -> Request -> ACK`.

---

## 11. Troubleshooting

### 10-Step Diagnostic Method
1. Verify physical/VLAN link (`ip link show`).
2. Verify daemon status (`systemctl status kea-dhcp4-server` / `chronyd`).
3. Verify UDP socket binding (`ss -ulnp`).
4. Check configuration syntax (`kea-dhcp4 -t`, `chronyd -p`).
5. Capture wire traffic (`tcpdump -ni any port 67 or port 68` / `port 123`).
6. For cross-subnet DHCP, verify `giaddr` is non-zero in incoming `DISCOVER`.
7. Check lease pool exhaustion (`kea-leases4.csv`).
8. For Chrony, run `chronyc -n sources` to check `Reach` (`0` = network/firewall block; `377` = healthy).
9. Check for competing time daemons (`systemd-timesyncd` vs `chronyd`—only one may manage the clock).
10. Inspect AppArmor/SELinux logs if lease/drift files fail to write.

### Common Failure Modes
- **Rogue DHCP server on L2 segment:** Clients receive wrong gateway/DNS; `tcpdump` shows two different `Server-ID` (Option 54) `DHCPOFFER`s.
- **Pool exhaustion:** Server logs `ALLOC_ENGINE_V4_ALLOC_FAIL`; short lease times or leaked reservations consume the range.
- **Chrony `Reach = 0`:** Outbound UDP/123 blocked by stateful firewall or upstream ISP.

---

## 12. Security

- **DHCP Snooping (Switch Layer 2):** Configure switches to trust DHCP server responses (`Offer`/`ACK`) **only** on designated uplink ports; drop server messages from untrusted access ports to block rogue DHCP servers and MITM gateway injection.
- **Dynamic ARP Inspection (DAI) & IP Source Guard:** Pair DHCP snooping binding tables with DAI to prevent ARP spoofing.
- **DHCP Option 82 Validation:** Authenticate relay agent metadata so spoofed `giaddr` packets cannot exhaust remote pools.
- **NTP Amplification Mitigation:** Never expose an open NTP server to the internet (`deny all` or `allow <internal-CIDR>` only; `chronyd` disables legacy `monlist` by default).
- **Network Time Security (NTS, RFC 8915):** Use `server <host> iburst nts` in `chrony.conf` to authenticate NTP responses with TLS 1.3 + AEAD cookies, preventing off-path time-shifting attacks against Kerberos/DNSSEC/TLS.

---

## 13. Advanced Engineering

- **DHCP High Availability (Kea HA):** Run active-passive (`hot-standby`) or active-active (`load-balancing`) pairs over Kea's `libdhcp_ha.so` hook, synchronizing leases in real time via HTTPS/TLS REST API (`kea-ctrl-agent`).
- **Large-Scale Time Sync:** Deploy local Stratum 1 appliances (GPS/GNSS + PPS hardware) inside each datacenter, peered with internal Stratum 2 `chronyd` servers, and use **PTP (IEEE 1588)** with NIC hardware timestamping when sub-microsecond accuracy is required (HFT, distributed storage).

---

## 14. Practical Laboratory (Fault-Injected)

1. **Learning Objective:** Deploy Kea DHCPv4 with a dynamic pool + MAC reservation and Chrony with NTS/pool sync, then diagnose injected faults.
2. **Required Knowledge:** Subnetting, `tcpdump`, `systemd`, JSON syntax.
3. **Required Environment:** Two VMs/containers on an isolated bridge (`10.10.1.0/24`): `srv01` (`10.10.1.50`) and `client01` (DHCP).
4. **Topology:** `[srv01: 10.10.1.50 (Kea + Chrony)] <--- L2 Bridge ---> [client01 (DHCP + Chrony client)]`
5. **Addressing Plan:** Pool `10.10.1.100–10.10.1.150`, gateway `10.10.1.1`, DNS `10.10.1.53`.
6. **Initial Conditions:** Disable any hypervisor/libvirt default `dnsmasq` DHCP on the bridge so it does not race `srv01`.
7. **Tasks:**
   - Configure `kea-dhcp4.conf` with the pool and a static reservation for `client01`'s MAC (`10.10.1.75`).
   - Configure `chrony.conf` on `srv01` to allow `10.10.1.0/24` and point `client01` to `server 10.10.1.50 iburst`.
8. **Verification:** On `client01`: `ip addr show` confirms `10.10.1.75/24`; `chronyc sources` shows `^* 10.10.1.50`.
9. **Failure Scenarios (Fault Injection):**
   - *Fault A:* Re-enable a second rogue `dnsmasq` DHCP server on the same bridge.
   - *Fault B:* Block UDP/123 on `srv01` with `nftables`.
10. **Systematic Troubleshooting:** Use `tcpdump -ni any port 67 or port 68` to observe competing `DHCPOFFER`s (identifying rogue Option 54 IP), and `chronyc -n sources` to detect `Reach = 0` on UDP/123.
11. **Cleanup & Recovery:** Stop rogue `dnsmasq`, remove UDP/123 drop rule, renew lease, verify `chronyc tracking`.

---

## 15. Assessment

| Level | Assessment Task |
| :--- | :--- |
| **Level 1 (Recall)** | List the 4 DORA messages and state which are broadcast vs. unicast during initial acquisition and `T1` renewal. |
| **Level 2 (Comprehension)** | Explain why `chronyd` prefers slewing over stepping, and when `makestep` is safe. |
| **Level 3 (Application)** | Write a `kea-dhcp4.conf` snippet defining a `/24` subnet, pool, gateway option, and one MAC reservation, then validate it. |
| **Level 4 (Analysis)** | Given a `tcpdump` capture where `giaddr` is `0.0.0.0` for a remote VLAN client, explain why the server drops or misallocates the request. |
| **Level 5 (Synthesis)** | Architect a multi-VLAN DHCPv4/v6 HA deployment with Option 82 snooping and NTS-authenticated Stratum 1/2 time hierarchy. |

---

## 16. References

- Droms, R., **RFC 2131**: *Dynamic Host Configuration Protocol*, IETF, 1997.
- Alexander, S., & Droms, R., **RFC 2132**: *DHCP Options and BOOTP Vendor Extensions*, IETF, 1997.
- Patrick, M., **RFC 3046**: *DHCP Relay Agent Information Option*, IETF, 2001.
- Mrugalski, T., et al., **RFC 8415**: *Dynamic Host Configuration Protocol for IPv6 (DHCPv6)*, IETF, 2018.
- Mills, D., et al., **RFC 5905**: *Network Time Protocol Version 4: Protocol and Algorithms Specification*, IETF, 2010.
- Franke, D., et al., **RFC 8915**: *Network Time Security for the Network Time Protocol*, IETF, 2020.
- ISC Kea Administrator Reference Manual: `https://kea.readthedocs.io/`
- Chrony Documentation & man-pages: `chronyd(8)`, `chronyc(1)`, `chrony.conf(5)`.
