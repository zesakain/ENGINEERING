# F2: Dynamic Host Configuration Protocol (DHCP) and Time Synchronization (NTP / Chrony)

**Domain:** F — DNS, DHCP, Time Sync, Cryptography & PKI  
**Status:** Complete  
**Prerequisites:** Ethernet/MAC addressing, IPv4/IPv6 subnetting, UDP broadcast/unicast, systemd services.

---

## 1. Introduction and Problem Definition

### What DHCP and Time Synchronization Are
1. **DHCP (Dynamic Host Configuration Protocol):** An automated network-bootstrap protocol that dynamically assigns IPv4/IPv6 addresses, subnet masks, default gateways, DNS resolvers, and boot parameters (such as PXE/TFTP servers) to hosts joining a network.
2. **Time Synchronization (NTP / Chrony):** A distributed protocol suite that synchronizes operating system clocks across networked hosts to Coordinated Universal Time (UTC) within milliseconds (LAN/WAN) or sub-microseconds (PTP/hardware timestamping).

### The Problems They Solve
- **Without DHCP:** Every host requires manual static IP configuration. Moving a laptop between VLANs, scaling ephemeral VMs/containers, or renumbering a subnet becomes operationally infeasible, and human typos cause silent IP address conflicts.
- **Without Time Sync:** Free-running quartz crystal oscillators on server motherboards drift by 10–100 parts per million (ppm)—roughly 1 to 9 seconds per day. Unsynchronized clocks break:
  - **Cryptography & Auth:** Kerberos (hard 5-minute skew limit), TLS/X.509 `notBefore`/`notAfter` validity windows, DNSSEC `RRSIG` checks, and TOTP/MFA.
  - **Distributed Systems:** Raft/Paxos lease timers, database MVCC transaction ordering (e.g., CockroachDB/Spanner), distributed tracing, and security log correlation across SIEMs.

### Alternatives and Historical Motivation
- **RARP (RFC 903) & BOOTP (RFC 951):** RARP operated at Layer 2 only (could not cross routers or supply subnet masks/gateways); BOOTP added UDP/IP transport and gateway fields (`giaddr`) but lacked dynamic address pools and lease expiration. DHCPv4 (RFC 2131) extended BOOTP with time-bounded leases and extensible TLV options.
- **IPv6 SLAAC (RFC 4862):** Allows stateless autoconfiguration via Router Advertisements (RAs), but cannot provide full enterprise options (DNS search domains, NTP servers, PXE) or centralized address tracking without **DHCPv6** (RFC 8415).
- **Legacy `ntpd` vs. `chronyd`:** `ntpd` was the reference NTPv4 implementation for decades, but `chronyd` (now default on RHEL 8/9 and modern Debian/Ubuntu) converges in seconds instead of minutes, handles intermittent networks and VM suspend/resume gracefully, and supports **Network Time Security (NTS, RFC 8915)**.

---

## 2. History and Terminology

### Historical Evolution
- **1985 (NTPv0, RFC 958) → 2010 (NTPv4, RFC 5905):** David L. Mills designed NTP to discipline local oscillators using statistical filtering of network round-trip delays.
- **1993 (RFC 1531) → 1997 (RFC 2131):** Ralph Droms standardized DHCPv4.
- **2003 (RFC 3315) → 2018 (RFC 8415):** DHCPv6 standardized and consolidated.
- **2022 (ISC DHCP EOL):** ISC ended maintenance for `isc-dhcp-server` (`dhcpd`), designating **ISC Kea** as its modern, modular replacement.

### Dynamic Configuration and Clock Discipline Mechanics

Rather than memorizing isolated acronyms, investigate how host identity and temporal coordination are maintained across enterprise networks:
- **The DHCPv4 Handshake (`DORA`)**: When an unconfigured host boots, it broadcasts a DHCP Discover packet from `0.0.0.0:68` to `255.255.255.255:67`. Servers respond with an Offer; the client broadcasts a formal Request committing to one offer; and the chosen server concludes the exchange with an Acknowledge (`ACK`).
- **Relay Agents and Cross-Subnet Forwarding (`GIADDR`)**: Because routers drop broadcast packets by default, clients on remote subnets cannot reach a central DHCP server directly. A DHCP Relay Agent on the local router intercepts Discover broadcasts, populates the Gateway IP Address (`GIADDR`) field with its own interface IP on that subnet, and unicasts the packet to the DHCP server so the server knows which subnet pool to draw from.
- **The Lease Lifecycle (`T1` & `T2`)**: Leases represent time-bounded grants. At 50% of the lease time (`T1`), the client attempts to renew directly with the issuing server via unicast Request. If that server is unresponsive, the client enters rebinding at 87.5% (`T2`), broadcasting a Request to any available DHCP server before the lease expires.
- **Stateful DHCPv6 (`SARR`) & DUID**: In IPv6 environments requiring stateful assignment, hosts use Solicit, Advertise, Request, Reply (`SARR`) over UDP ports 546/547, referencing DHCP Unique Identifiers (`DUID`) and Identity Association Identifiers (`IAID`) rather than raw MAC addresses.
- **Hierarchical Clock Strata**: Network Time Protocol (`NTPv4`, RFC 5905) synchronizes local quartz oscillators across an inverted hierarchy: Stratum 0 devices (atomic cesium clocks, GPS receivers); Stratum 1 primary servers directly attached to Stratum 0 hardware; and Stratum 2–4 enterprise servers synchronizing over network links.
- **Clock Disciplining: Slewing vs. Stepping**: When local clock drift occurs, the operating system kernel prefers **Slewing** (gradually warping tick frequency via `adjtimex` or `chronyd`) so time advances monotonically without backward jumps that corrupt database transactions. Instantaneous clock jumps (**Stepping**) are permitted only during initial boot when the offset exceeds several seconds.

---

## 3. Fundamentals

### 3.1 DHCPv4 DORA Lifecycle & Timers
Because a booting client has no IP address yet, initial acquisition uses Layer 2/Layer 3 broadcasts (`255.255.255.255`):
1. **DISCOVER (`0.0.0.0:68 -> 255.255.255.255:67`):** Client broadcasts a discovery packet with a random 32-bit Transaction ID (`xid`) and its MAC address (`chaddr`).
2. **OFFER (`Server:67 -> Client:68`):** One or more DHCP servers propose an available IP (`yiaddr`), subnet mask, gateway, DNS, and lease duration.
3. **REQUEST (`0.0.0.0:68 -> 255.255.255.255:67`):** Client **broadcasts** its acceptance of *one* server's offer (identified via Option 54 Server Identifier), implicitly declining all other servers' offers so they return their IPs to their pools.
4. **ACK (`Server:67 -> Client:68`):** Server commits the lease to persistent storage and confirms options. Client performs a gratuitous ARP check (DAD) before configuring the interface.

**Lease Renewal Lifecycle:**
- **0% – 50% (`BOUND`):** Client uses IP normally.
- **50% (`T1`, `RENEWING`):** Client sends **unicast** `DHCPREQUEST` directly to the issuing server (`ciaddr` = current IP).
- **87.5% (`T2`, `REBINDING`):** If `T1` receives no `DHCPACK` (e.g., primary server is down), client **broadcasts** `DHCPREQUEST` to any DHCP server on the segment.
- **100% (Expiry):** Client must deconfigure the IP immediately and restart `DORA`.

### 3.2 DHCPv6: Stateless vs. Stateful (RFC 8415)
Router Advertisements (ICMPv6 Type 134) sent by the subnet's IPv6 router control client behavior via two flags:
- **Stateless DHCPv6 (`M=0, O=1`):** Host generates its own IPv6 address via SLAAC (using the RA prefix + EUI-64/privacy suffix), then sends `INFORMATION-REQUEST` to multicast `ff02::1:2` (UDP/547) to fetch DNS/NTP options only.
- **Stateful DHCPv6 (`M=1`):** Host runs full **SARR** (`SOLICIT` -> `ADVERTISE` -> `REQUEST` -> `REPLY`) using UDP ports 546 (client) and 547 (server) to receive an IPv6 address (`IA_NA`) or prefix delegation (`IA_PD`).

### 3.3 NTP Stratum & Clock Discipline Mathematics
NTP exchanges 4 timestamps per poll: $T_1$ (client TX), $T_2$ (server RX), $T_3$ (server TX), $T_4$ (client RX).
- **Round-trip delay:** $\delta = (T_4 - T_1) - (T_3 - T_2)$
- **Clock offset:** $\theta = \frac{(T_2 - T_1) + (T_3 - T_4)}{2}$

Notice that NTP assumes **symmetric network paths** (outbound delay $\approx$ return delay). `chronyd` applies linear regression across recent samples to estimate both offset $\theta$ and oscillator frequency drift (ppm), then calls Linux `adjtimex(2)` to **slew** the kernel clock smoothly (or **step** if offset exceeds the `makestep` threshold).

---

## 4. Architecture

### 4.1 DHCP Relay Architecture (Cross-Subnet)
Broadcasts (`255.255.255.255`) do not cross Layer 3 routers. Rather than deploying a separate DHCP server inside every VLAN, enterprise networks use a **DHCP Relay Agent** (`dhcrelay` / router `ip helper-address`):
1. The relay listens for `DHCPDISCOVER` broadcasts on client VLAN interfaces.
2. It populates the `giaddr` (Gateway IP Address) field with its own IP on that client VLAN, increments `hops`, and forwards the packet via **unicast** to the central DHCP server.
3. The DHCP server inspects `giaddr` to match the correct `subnet4` pool, and unicasts `DHCPOFFER` back to `giaddr` (UDP/67), which the relay delivers to the client on Layer 2.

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
- **`chronyc`:** CLI control client communicating with `chronyd` over a local Unix domain socket (`/run/chrony/chronyd.sock`, root-only for mutating commands) or UDP/323 (`127.0.0.1`, read-only queries).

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
- **DHCP:** Clients (`dhclient`, `systemd-networkd`, `NetworkManager`) open `AF_PACKET` (`SOCK_RAW`) sockets to send/receive Ethernet frames before the interface has an IP address. Servers require `CAP_NET_BIND_SERVICE` for UDP/67 and `CAP_NET_RAW` for raw ARP/ICMP conflict checks.
- **Chrony:** Uses `adjtimex(2)` / `clock_adjtime(2)` syscalls to adjust kernel `tick` and `freq` (requires `CAP_SYS_TIME`), dropping root privileges to `_chrony` (Debian) or `chrony` (RHEL).

---

## 6. Dependencies

| Dependency | Reason Required |
| :--- | :--- |
| **UDP Ports 67/68 (DHCPv4), 546/547 (DHCPv6)** | Protocol transport; firewall must permit broadcast `0.0.0.0 -> 255.255.255.255` on UDP/67. |
| **UDP Port 123 (NTP) & TCP Port 4460 (NTS-KE)** | Time sync exchange and TLS-based NTS key establishment. |
| **Persistent Storage (`/var/lib/kea/`, `/var/lib/chrony/`)** | Stores lease databases (survives server reboot without issuing duplicate IPs) and `chrony.drift` (oscillator frequency file). |
| **RTC (`/dev/rtc0`)** | Hardware Real-Time Clock seeded by `rtcsync` so boots start near UTC. |

---

## 7. Command-Line Interface

### Quick Reference (13-Dimension Summary)

#### `chronyc`
1. **Binary identity:** `/usr/bin/chronyc` — package `chrony` (Debian/Ubuntu and RHEL-family).
2. **Purpose & problem solved:** Inspects `chronyd` synchronization state, NTP sources, drift tracking, and issues runtime administrative commands.
3. **Syntax grammar:** `chronyc [-h host] [-p port] [-n] [-c] [-m] [command...]`
4. **Options & modifiers:** `-n` (no DNS reverse lookup), `-c` (CSV output), subcommands: `tracking`, `sources -v`, `sourcestats -v`, `makestep`, `ntsdata`, `clients`.
5. **Input:** CLI subcommands or interactive `stdin`; connects to `/run/chrony/chronyd.sock` (local root) or `127.0.0.1:323`.
6. **Output:** Tabular `stdout` (`^*` = synced, `^+` = combined, `^-` = excluded, `^?` = unreachable); `stderr` for socket/auth errors.
7. **Side effects:** Read-only for query subcommands; mutates kernel clock for `makestep` or `burst`.
8. **Permissions:** Unprivileged users can run read-only queries over UDP/323; state-mutating commands require root via Unix socket.
9. **Exit status:** `0` = success; `1` = command failed or `chronyd` unreachable.
10. **Verification:** `chronyc tracking` -> check `Leap status : Normal`, `Stratum`, and `System time`.
11. **Error diagnosis:** `506 Cannot talk to daemon` -> `chronyd` stopped; `^?` on all sources -> UDP/123 blocked or DNS failing.
12. **Discovery:** `man 1 chronyc`, `chronyc help`.
13. **Distribution/version notes:** Identical upstream CLI across Debian and RHEL; Debian runs daemon as `_chrony`, RHEL as `chrony`.

#### `kea-dhcp4`
1. **Binary identity:** `/usr/sbin/kea-dhcp4` — package `kea-dhcp4-server` (Debian/Ubuntu), `kea` (RHEL-family).
2. **Purpose & problem solved:** ISC Kea IPv4 DHCP server daemon and offline JSON configuration validator.
3. **Syntax grammar:** `kea-dhcp4 [-c config_file] [-t config_file] [-d] [-v] [-V]`
4. **Options & modifiers:** `-t <file>` (test config syntax/schema and exit), `-c <file>` (run with config), `-d` (verbose debug logging to stdout).
5. **Input:** JSON configuration (`/etc/kea/kea-dhcp4.conf`), lease CSV/database (`/var/lib/kea/kea-leases4.csv`).
6. **Output:** Validation diagnostics or daemon logs to `stdout`/`stderr`/syslog.
7. **Side effects:** `-t` is strictly read-only; running daemon binds UDP/67 and writes lease files.
8. **Permissions:** `-t` requires read access to config; daemon requires `CAP_NET_BIND_SERVICE` + `CAP_NET_RAW` (or root) and write access to `/var/lib/kea/`.
9. **Exit status:** `0` = valid config / clean exit; non-zero = JSON syntax, schema, or socket error.
10. **Verification:** `kea-dhcp4 -t /etc/kea/kea-dhcp4.conf` and `ss -ulnp | grep :67`.
11. **Error diagnosis:** `Syntax check failed` -> invalid JSON (often trailing comma) or unknown Kea parameter.
12. **Discovery:** `man 8 kea-dhcp4`, `kea-dhcp4 -h`.
13. **Distribution/version notes:** Debian service is `kea-dhcp4-server.service` (user `_kea`); RHEL service is `kea-dhcp4.service` (user `kea`).

---

### Deep Command Pedagogy (10-Part Analysis)

#### 7.1 `chronyc` — Chrony Runtime Inspection & Control

**A. Problem & Motivation**  
A system clock can silently drift or lose its upstream NTP peers without crashing any application—until Kerberos tickets fail or TLS handshakes reject valid certificates. `timedatectl` only reports a boolean `synchronized: yes/no`. Engineers need `chronyc` to inspect *which* NTP servers are reachable, *how* much offset/jitter exists, *what* the oscillator drift rate is, and to force an immediate clock correction when recovering from a large VM snapshot jump.

**B. Command Identity**  
`/usr/bin/chronyc` — part of the `chrony` package on both Debian/Ubuntu and RHEL-family distributions.

**C. Syntax Grammar**  
```
chronyc [-4|-6] [-n] [-c] [-d] [-h host] [-p port] [-m] [command...]
```

**D. Token-by-Token Explanation**  
Consider the primary diagnostic command:
```bash
chronyc -n sources -v
```
- `chronyc`: Invokes the Chrony control client.
- `-n`: **Numeric IP output (disable reverse DNS).** *If omitted:* `chronyc` attempts PTR lookups for every NTP server IP. If your system clock is badly wrong and DNSSEC validation is active, DNS queries will `SERVFAIL` and `chronyc sources` will hang for 15–30 seconds! Always use `-n` during outages.
- `sources`: **Subcommand.** Queries `chronyd` for all configured NTP peers/pools and their synchronization state.
- `-v`: **Verbose header legend.** Prints a legend explaining every column (`M`, `S`, `Name/IP address`, `Stratum`, `Poll`, `Reach`, `LastRx`, `Last sample`). *If omitted:* Prints the table without the legend.

And consider the corrective command:
```bash
sudo chronyc makestep
```
- `makestep`: Forces `chronyd` to immediately **step** (jump) the system clock to match the current best offset, instead of waiting hours to **slew** a multi-second offset. Requires `sudo` because it connects to `/run/chrony/chronyd.sock` to mutate kernel time.

**E. Engineering Decision Analysis: Chrony Slew vs. Step**  
- **Slewing (Default):** `chronyd` adjusts the clock frequency by up to ~8.3% (typically much less, e.g., 500 ppm) so time never moves backward and never jumps forward. **Why:** Databases (PostgreSQL, MySQL, Etcd), `make` build systems, cron jobs, and TLS session caches rely on monotonic time; a backward step can corrupt transaction ordering or skip/duplicate scheduled jobs.
- **Stepping (`makestep 1.0 3` or `chronyc makestep`):** Jumps the clock instantaneously. **When safe:** Only during early boot (the first 3 updates in `makestep 1.0 3`, before application databases start) or during emergency maintenance when a VM resumes from a hours-old snapshot and is >1 second off.

**F. Input/Output Semantics**  
- **Output symbols in `sources`:**
  - `^*`: Current best synchronized source (primary reference).
  - `^+`: Combined source (included in the weighted average).
  - `^-`: Excluded by the combining algorithm (outlier/high jitter).
  - `^?`: Unreachable or not yet synchronized (`Reach = 0`).
  - `Reach` column: 8-bit octal shift register of the last 8 polls. `377` ($11111111_2$) = all 8 succeeded; `0` = all failed.

**G. Reproducible Execution & Observation**  
```bash
$ chronyc -n sources -v
MS Name/IP address         Stratum Poll Reach LastRx Last sample
===============================================================================
^* 10.10.1.10                    2   6   377    24   -112us[ -145us] +/-   12ms
^+ 162.159.200.1                 3   6   377    25   +410us[ +410us] +/-   18ms
```
`^* 10.10.1.10` with `Reach 377` and `-112us` offset confirms healthy synchronization.

**H. Variations & Counterexamples**  
- `chronyc tracking`: Shows local `Stratum`, `System time` offset, `Frequency` (ppm drift), and `Leap status`.
- `chronyc -N ntsdata`: Displays active NTS cookies and TLS cipher suite if using RFC 8915 NTS.
- **Counterexample:** Running `chronyc makestep` as an unprivileged user -> fails with `501 Not authorised` because UDP/323 does not permit state-mutating commands.

**I. Verification & Troubleshooting**  
`506 Cannot talk to daemon` -> `systemctl status chronyd` (or `chrony` on Debian) is stopped. `Reach = 0` with `^?` -> UDP/123 outbound is blocked by `nftables` or ISP.

**J. Discovery & Transfer**  
`man 1 chronyc`, `chronyc help`.

---

#### 7.2 `kea-dhcp4` — ISC Kea IPv4 DHCP Validator & Daemon

**A. Problem & Motivation**  
Unlike `dhcpd`, ISC Kea uses strict JSON configuration. A single stray comma after the last element of an array or a misspelled key like `"subnets4"` instead of `"subnet4"` will prevent `kea-dhcp4` from starting, stranding every client on the network when leases expire. `kea-dhcp4 -t` runs Kea's full JSON parser and schema validator offline before restarting the service.

**B. Command Identity**  
`/usr/sbin/kea-dhcp4` (`kea-dhcp4-server` on Debian/Ubuntu, `kea` on RHEL-family).

**C. Syntax Grammar**  
```
kea-dhcp4 [-c config_file] [-t config_file] [-d] [-v] [-V]
```

**D. Token-by-Token Explanation**  
```bash
sudo kea-dhcp4 -t /etc/kea/kea-dhcp4.conf
```
- `kea-dhcp4`: Invokes the Kea IPv4 DHCP binary.
- `-t`: **Test mode.** Parses the JSON file, validates all `Dhcp4` schema keys, CIDR subnets, and pool ranges, then exits immediately without binding UDP/67 or modifying leases. *If omitted:* You must pass `-c <file>` to actually start the daemon in the foreground.
- `/etc/kea/kea-dhcp4.conf`: Path to the JSON configuration file.

**E. Engineering Decision Analysis**  
- **Pre-flight `-t` + `systemctl reload/restart` vs. `kea-ctrl-agent`:** In single-server setups, always run `kea-dhcp4 -t` before `systemctl restart kea-dhcp4-server`. In HA production setups, use `kea-ctrl-agent`'s REST API (`config-test` followed by `config-reload`) for zero-downtime reloads.
- **Lease backend (`memfile` vs. PostgreSQL/MySQL):** `memfile` (in-memory hash table backed by `/var/lib/kea/kea-leases4.csv`) is fast, zero-dependency, and sufficient for <100k leases. SQL backends are only needed for centralized multi-region reporting.

**F. Input/Output Semantics**  
- **Output:** Prints `INFO  KEA_CONFIG_OK` / `Syntax check successful` (or exact `line:column` JSON/schema error) to `stdout`/`stderr`.
- **Exit Codes:** `0` = valid; non-zero = syntax or schema error.

**G. Reproducible Execution & Observation**  
```bash
$ sudo kea-dhcp4 -t /etc/kea/kea-dhcp4.conf
2026-11-29 10:00:00.123 INFO  [kea-dhcp4.dhcp4/1234] DHCP4_CONFIG_COMPLETE ...
```
Exit code `0` confirms the configuration is safe to load.

**H. Variations & Counterexamples**  
- `sudo kea-dhcp4 -d -c /etc/kea/kea-dhcp4.conf` (runs in foreground with full debug logs—stop systemd unit first).
- **Counterexample:** Omitting `-t` when testing a file (`kea-dhcp4 /etc/kea/kea-dhcp4.conf`) -> fails with `missing -c` or usage error.

**I. Verification & Troubleshooting**  
If `-t` passes but `systemctl start` fails, check `ss -ulnp | grep :67` for a conflicting `dnsmasq` or `dhcpd`, and check `/var/lib/kea/` ownership (`_kea:_kea` on Debian, `kea:kea` on RHEL).

**J. Discovery & Transfer**  
`man 8 kea-dhcp4`, `man 8 keactrl`, `man 8 kea-dhcp6`.

---

## 8. Configuration Language

### 8.1 `chrony.conf` Grammar (Character & Semantic Level)
- **Parser:** `chronyd` reads `/etc/chrony/chrony.conf` (Debian) or `/etc/chrony.conf` (RHEL) at startup.
- **Character-Level Lexical Rules:**
  - Line-oriented directives with whitespace-separated tokens (`pool 2.pool.ntp.org iburst maxsources 4`).
  - Comments start with `#`, `!`, `;`, or `%` at the start of a line (`#` is canonical).
  - `confdir /etc/chrony/conf.d` and `sourcedir /etc/chrony/sources.d` include modular `.conf`/`.sources` drop-in files.
  - **Error Behavior:** Fail-closed on invalid directives at startup (`chronyd` refuses to start).

```ini
# Upstream NTP pools
# iburst: sends 4-8 rapid packets (2s apart) at startup for fast initial sync
pool 2.pool.ntp.org iburst maxsources 4
server 10.10.1.10 iburst nts

# Drift file (records oscillator ppm error across reboots) & hardware RTC sync
driftfile /var/lib/chrony/chrony.drift
rtcsync

# Step clock if offset > 1.0s during first 3 updates; otherwise slew smoothly
makestep 1.0 3

# Act as NTP server for internal LAN only
allow 10.10.0.0/16
local stratum 10
```

#### Semantic Deep Dive: `chrony.conf` Directives
- **`makestep 1.0 3`:** The first number (`1.0`) is the offset threshold in seconds; the second (`3`) is the number of clock updates from startup during which stepping is permitted. After 3 updates, `chronyd` **never** steps the clock—it only slews, protecting running databases from time jumps.
- **`allow 10.10.0.0/16`:** By default, `chronyd` is a **client-only** daemon (it does not answer incoming NTP queries). Adding `allow <CIDR>` opens UDP/123 to that subnet. Never write `allow all` on a public-facing host (NTP amplification risk).
- **`local stratum 10`:** Allows `chronyd` to continue serving time to `allow`ed LAN clients at Stratum 10 even if all upstream internet NTP servers become unreachable, keeping internal cluster nodes synchronized *to each other*.

---

### 8.2 `kea-dhcp4.conf` JSON Grammar (Character & Semantic Level)
- **Parser:** `kea-dhcp4` reads `/etc/kea/kea-dhcp4.conf` at startup.
- **Character-Level Lexical Rules:**
  - Strict **JSON** (`{ ... }` objects, `[ ... ]` arrays, `"key": value` pairs, `true`/`false` booleans, integers without quotes, strings in double quotes `"..."`).
  - **Trailing comma trap:** Standard JSON **forbids** a trailing comma `,` after the last item in an object or array (`"eth0", ]` is a fatal syntax error).
  - **Kea comment extension:** Unlike standard JSON, Kea's parser permits `#` and `//` single-line comments and `/* ... */` multi-line comments.
- **Scope & Inheritance:** Global settings under `Dhcp4` (e.g., `valid-lifetime`, `option-data`) are inherited by every object in `subnet4[]`, and overridden if redefined inside a specific `subnet4` or `reservations` entry.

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

#### Semantic Deep Dive: `kea-dhcp4.conf`
- **`renew-timer` (T1) & `rebind-timer` (T2) vs. `valid-lifetime`:** If omitted, clients default to 50% and 87.5% of `valid-lifetime`. Setting them explicitly (here `900s` and `1800s` on a `3600s` lease) forces clients to renew more aggressively.
- **`reservations` vs. `pools`:** A reserved `ip-address` (`10.10.1.50`) should sit **outside** the dynamic `pools` range (`10.10.1.100 - 10.10.1.200`) to avoid unnecessary conflict checks, though Kea 2.x handles in-pool reservations safely by skipping reserved IPs during dynamic allocation.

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
1. **Install packages:**
   - Debian: `apt update && apt install -y chrony kea-dhcp4-server`
   - RHEL: `dnf install -y chrony kea`
2. **Configure Chrony:** Edit `chrony.conf`, add `pool` / `server` + `allow <LAN-CIDR>` if serving LAN, then `systemctl enable --now chronyd` (or `chrony`).
3. **Configure Kea:** Author `/etc/kea/kea-dhcp4.conf`, set ownership (`chown root:_kea /etc/kea/kea-dhcp4.conf && chmod 640 /etc/kea/kea-dhcp4.conf` on Debian), and validate with `kea-dhcp4 -t /etc/kea/kea-dhcp4.conf`.
4. **Firewall:** Allow UDP/67 (DHCP) and UDP/123 (NTP if acting as server):
   ```bash
   nft add rule inet filter input udp dport { 67, 123 } accept
   ```
5. **Enable & Start:** `systemctl enable --now kea-dhcp4-server` (Debian) or `kea-dhcp4` (RHEL).

---

## 10. Verification

- **Chrony:**
  - `chronyc tracking` -> `System time : 0.000123 seconds fast of NTP time`, `Stratum : 3`, `Leap status : Normal`.
  - `chronyc -n sources -v` -> At least one source marked `^*` with `Reach = 377`.
  - `timedatectl status` -> `System clock synchronized: yes`, `NTP service: active`.
- **DHCP:**
  - `ss -ulnp | grep -E '67|547'` -> Confirm `kea-dhcp4` bound to UDP/67.
  - Inspect `/var/lib/kea/kea-leases4.csv` after client `dhclient -v eth0` or `nmcli con up` to verify `address,hwaddr,client_id,valid_lifetime,expire,subnet_id`.
  - Packet capture: `tcpdump -ni eth0 port 67 or port 68 -vv` showing complete `Discover -> Offer -> Request -> ACK`.

---

## 11. Troubleshooting

### 10-Step Diagnostic Method
1. Verify physical/VLAN link (`ip link show`).
2. Verify daemon status (`systemctl status kea-dhcp4-server` / `chronyd`).
3. Verify UDP socket binding (`ss -ulnp | grep -E '67|123'`).
4. Check configuration syntax (`kea-dhcp4 -t /etc/kea/kea-dhcp4.conf`, `chronyd -p`).
5. Capture wire traffic (`tcpdump -ni any port 67 or port 68` / `port 123`).
6. For cross-subnet DHCP, verify `giaddr` is non-zero in incoming `DISCOVER` (if `0.0.0.0`, the relay agent is missing or misconfigured).
7. Check lease pool exhaustion (`/var/lib/kea/kea-leases4.csv` and `journalctl -u kea-dhcp4-server`).
8. For Chrony, run `chronyc -n sources` to check `Reach` (`0` = network/firewall block; `377` = healthy).
9. Check for competing time daemons (`systemctl status systemd-timesyncd` — only one daemon may discipline the kernel clock).
10. Inspect AppArmor/SELinux logs if lease/drift files fail to write (`ausearch -m avc -ts recent`).

### Common Failure Modes
- **Rogue DHCP server on L2 segment:** Clients receive wrong gateway/DNS; `tcpdump` shows two different `Server-ID` (Option 54) `DHCPOFFER`s.
- **Pool exhaustion:** Server logs `ALLOC_ENGINE_V4_ALLOC_FAIL`; overly long `valid-lifetime` in high-churn Wi-Fi/container networks exhausts the range.
- **Chrony `Reach = 0`:** Outbound UDP/123 blocked by stateful firewall or upstream ISP.

---

## 12. Security

- **DHCP Snooping (Switch Layer 2):** Configure switches to trust DHCP server responses (`Offer`/`ACK`) **only** on designated uplink ports; drop server messages from untrusted access ports to block rogue DHCP servers and MITM gateway injection.
- **Dynamic ARP Inspection (DAI) & IP Source Guard:** Pair DHCP snooping binding tables with DAI to prevent ARP spoofing and static IP hijacking.
- **DHCP Option 82 Validation:** Authenticate relay agent metadata so spoofed `giaddr` packets cannot exhaust remote pools.
- **NTP Amplification Mitigation:** Never expose an open NTP server to the internet (`deny all` or `allow <internal-CIDR>` only; `chronyd` disables legacy `monlist` by default).
- **Network Time Security (NTS, RFC 8915):** Use `server <host> iburst nts` in `chrony.conf` to authenticate NTP responses with TLS 1.3 + AEAD cookies, preventing off-path time-shifting attacks against Kerberos/DNSSEC/TLS.

---

## 13. Advanced Engineering

- **DHCP High Availability (Kea HA):** Run active-passive (`hot-standby`) or active-active (`load-balancing`) pairs over Kea's `libdhcp_ha.so` hook, synchronizing leases in real time via HTTPS/TLS REST API (`kea-ctrl-agent`).
- **Large-Scale Time Sync:** Deploy local Stratum 1 appliances (GPS/GNSS + PPS hardware) inside each datacenter, peered with internal Stratum 2 `chronyd` servers, and use **PTP (IEEE 1588)** with NIC hardware timestamping when sub-microsecond accuracy is required (HFT, distributed storage).

---

## 14. Practical Laboratory (Fault-Injected)

1. **Learning Objective:** Deploy Kea DHCPv4 with a dynamic pool + MAC reservation and Chrony with internal LAN serving, then diagnose injected faults.
2. **Required Knowledge:** Subnetting, `tcpdump`, `systemd`, JSON syntax, `chronyc`.
3. **Required Environment:** Two VMs/containers on an isolated bridge (`10.10.1.0/24`): `srv01` (`10.10.1.50/24`) and `client01` (DHCP client).
4. **Topology:**
   ```
   [srv01: 10.10.1.50 (Kea + Chrony)] <--- L2 Bridge ---> [client01 (DHCP + Chrony client)]
   ```
5. **Addressing & Naming Plan:** Subnet `10.10.1.0/24`, pool `10.10.1.100–10.10.1.150`, reservation `10.10.1.75` for `client01`, gateway `10.10.1.1`, DNS `10.10.1.53`.
6. **Initial Conditions:** Disable any hypervisor/libvirt default `dnsmasq` DHCP on the bridge so it does not race `srv01`.
7. **Tasks:**
   - Configure `/etc/kea/kea-dhcp4.conf` with the pool and a static reservation for `client01`'s MAC (`10.10.1.75`), validate with `kea-dhcp4 -t /etc/kea/kea-dhcp4.conf`, and start `kea-dhcp4-server`.
   - Configure `chrony.conf` on `srv01` with `allow 10.10.1.0/24` and `local stratum 10`; point `client01` to `server 10.10.1.50 iburst`.
8. **Expected Behavior:** `client01` acquires `10.10.1.75/24` via DORA and synchronizes time to `srv01`.
9. **Verification Commands:**
   - On `client01`: `ip -4 addr show eth0` confirms `10.10.1.75/24`; `chronyc -n sources` shows `^* 10.10.1.50` with `Reach 377`.
   - On `srv01`: `cat /var/lib/kea/kea-leases4.csv` shows `client01`'s lease.
10. **Failure Scenarios (Fault Injection):**
    - *Fault A:* Start a second rogue `dnsmasq --interface=eth0 --dhcp-range=10.10.1.200,10.10.1.220` on the same bridge.
    - *Fault B:* Block UDP/123 on `srv01` with `nft add rule inet filter input udp dport 123 drop`.
11. **Systematic Troubleshooting Guide:**
    - Run `tcpdump -ni any port 67 or port 68 -vv` during `dhclient -r && dhclient` to observe competing `DHCPOFFER`s and identify the rogue Option 54 `Server-ID` (Fault A).
    - Run `chronyc -n sources` on `client01` to observe `^? 10.10.1.50` with `Reach = 0` (Fault B).
12. **Cleanup & Recovery:** Kill rogue `dnsmasq`, flush the UDP/123 drop rule, renew lease, and verify `chronyc tracking`.
13. **Further Experiments:** Add `nts` to an upstream public NTS server (e.g., `time.cloudflare.com iburst nts`) and inspect `chronyc -N ntsdata`; configure Kea `high-availability` hook between two servers.

---

## 15. Assessment

| Level | Assessment Task |
| :--- | :--- |
| **Level 1 (Recall)** | List the 4 DORA messages and state which are broadcast vs. unicast during initial acquisition and `T1` renewal. |
| **Level 2 (Comprehension)** | Explain why `chronyd` prefers slewing over stepping, and when `makestep` is safe. |
| **Level 3 (Application)** | Write a `kea-dhcp4.conf` snippet defining a `/24` subnet, pool, gateway option, and one MAC reservation, then validate it with `kea-dhcp4 -t`. |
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
