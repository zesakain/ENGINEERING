# Milestone 04: Authoritative & Recursive DNS with BIND 9 (`bind9`)

**Target Host**: `int-mail.nusantara.id` (`10.0.1.10/24`, INT VLAN)  
**Primary OS**: Debian 12 (Bookworm) — with RHEL 9 / Rocky 9 equivalents noted  
**Service**: `named` (`bind9` package) on `UDP/TCP 53` and `TCP 953` (`rndc`)

---

## A. Learning Objective

By the end of this milestone, you will be able to architect, deploy, validate, and troubleshoot an authoritative and recursive-forwarding **BIND 9** DNS server on Debian 12 (`int-mail.nusantara.id`, `10.0.1.10/24`) for the `nusantara.id` domain and its corresponding IPv4 reverse zones (`1.0.10.in-addr.arpa` and `2.0.10.in-addr.arpa`). You will master RFC 1035 zone file grammar, `named.conf` C-style block syntax, `named-checkconf` and `named-checkzone` pre-flight validation, `dig` wire-level query analysis, and structured failure diagnosis.

---

## B. Prerequisites & Topology Context

### Prerequisites
- Completed **Milestone 01–03**: Linux networking (`ip`, `ss`), firewalling (`nftables`), and inter-VLAN routing across the LKS 2026 topology.
- Understanding of IPv4 CIDR subnetting (`/24`), UDP vs. TCP transport semantics, and `/etc/resolv.conf` / `systemd-resolved` stub resolution.

### LKS 2026 Network & DNS Topology

```
                   [ WAN / Internet ]
                    200.200.200.254 (www.nusantara.id)
                           |
                    +------+------+
                    |  gw / router |
                    +------+------+
             +-------------+-------------+
             | INT (10.0.1.0/24)         | DMZ (10.0.2.0/24)
             |                           |
   +---------+---------+       +---------+---------+
   | int-mail          |       | web-lb            | 10.0.2.10
   | 10.0.1.10         |       +-------------------+
   | Roles:            |       | web-01            | 10.0.2.11
   | - BIND9 (DNS)     |       +-------------------+
   | - OpenLDAP        |       | web-02 / ansible  | 10.0.2.12
   | - Root CA         |       +-------------------+
   | - Postfix/Dovecot |
   +-------------------+
```

All internal hosts in the INT (`10.0.1.0/24`) and DMZ (`10.0.2.0/24`) segments query `10.0.1.10` (`int-mail.nusantara.id`) for authoritative resolution of `nusantara.id` and reverse lookups.

---

## C. History, Terminology & Standards

### Brief History
The Domain Name System (DNS) was designed by Paul Mockapetris in 1983 (RFC 882, RFC 883) and standardized in 1987 in **RFC 1034** (concepts/facilities) and **RFC 1035** (implementation/specification) to replace the monolithic, centrally distributed `HOSTS.TXT` file maintained by SRI-NIC. **BIND** (Berkeley Internet Name Domain) originated at UC Berkeley in the early 1980s and is now maintained by the Internet Systems Consortium (ISC). BIND 9 (released in 2000) was a complete architectural rewrite supporting DNSSEC, IPv6, views, and multithreaded I/O.

### Essential Terminology
| Term | Definition |
| :--- | :--- |
| **Zone** | An administrative portion of the DNS namespace delegated to an authoritative nameserver, stored in a zone file. |
| **FQDN** | Fully Qualified Domain Name ending with an implicit or explicit root dot (`.`), e.g., `int-mail.nusantara.id.`. |
| **RR (Resource Record)** | A single DNS database entry with structure: `owner TTL class type RDATA`. |
| **Authoritative Answer (`aa`)** | A response from a server that holds the zone data directly, rather than from a cache. |
| **Recursive Query (`rd`)** | A query where the client asks the server to do all the work and return a final answer or error. |
| **Iterative Query** | A query between resolvers/nameservers where the server returns the best referral (`NS` + glue) it knows. |
| **Glue Record** | An `A`/`AAAA` record for a nameserver that resides inside the very zone it serves (prevents circular dependency). |
| **Reverse DNS (`in-addr.arpa`)** | Special hierarchy mapping IPv4 octets in reverse order (`10.1.0.10.in-addr.arpa`) to hostnames via `PTR` records. |
| **Negative Caching** | Caching of `NXDOMAIN` or `NODATA` responses for the duration specified by the SOA `MINIMUM` field (RFC 2308). |

### Governing Standards
- **RFC 1034 / RFC 1035**: Core DNS architecture, wire format, and master zone file format.
- **RFC 1912**: Common DNS Operational and Configuration Errors (SOA timers, `CNAME` rules, `PTR` conventions).
- **RFC 2181**: Clarifications to the DNS Specification (label rules, `CNAME` exclusivity).
- **RFC 2308**: Negative Caching of DNS Queries (redefines SOA last field as negative cache TTL).

---

## D. Core Concepts & Fundamentals

### 1. The DNS Namespace Tree
DNS is an inverted tree rooted at `.` (the root zone). Each label is up to 63 octets, and the full domain name is up to 255 octets.
- Forward hierarchy: `.` → `id.` → `nusantara.id.` → `int-mail.nusantara.id.`
- Reverse IPv4 hierarchy: `.` → `arpa.` → `in-addr.arpa.` → `10.in-addr.arpa.` → `1.0.10.in-addr.arpa.` → `10.1.0.10.in-addr.arpa.`

### 2. Resource Record (RR) Types Used in LKS 2026
| Type | Purpose | Key Rules |
| :--- | :--- | :--- |
| **`SOA`** | Start of Authority | Exactly one per zone, always first RR. Defines primary NS, admin email, serial, and timers. |
| **`NS`** | Name Server | Delegates or declares authoritative nameservers for the zone. Target **must** be an `A`/`AAAA` hostname, never an IP or `CNAME`. |
| **`A`** | IPv4 Address | Maps a hostname to a 32-bit IPv4 address. |
| **`CNAME`** | Canonical Name | Creates an alias pointing to another domain name. **RFC 1912 / 2181 rule**: A `CNAME` owner name cannot coexist with any other RR type (except DNSSEC `RRSIG`/`NSEC`) at the same node. |
| **`MX`** | Mail Exchanger | Specifies mail server priority (lower integer = higher preference) and target hostname (must resolve to `A`/`AAAA`, never a `CNAME`). |
| **`PTR`** | Pointer | Maps a reverse-DNS name (`<octet>.<zone>.in-addr.arpa.`) back to a canonical FQDN. |

### 3. UDP vs. TCP on Port 53
- **UDP/53**: Default for standard queries and responses up to 512 bytes (RFC 1035) or larger with **EDNS0** (`OPT` pseudo-RR, RFC 6891, typically 1232 bytes in modern BIND 9 to avoid IP fragmentation).
- **TCP/53**: Used automatically when a response sets the **TC (Truncated)** bit, and mandatory for zone transfers (`AXFR`/`IXFR`). Firewalls must permit **both** `UDP/53` and `TCP/53`.

---

## E. System Architecture & Data Flow

### BIND 9 (`named`) Internal Flow

```mermaid
flowchart LR
    Client["Client (dig / stub resolver)"] -->|"1. Query: A www.int.nusantara.id (UDP/53)"| Socket["named Socket Listener (10.0.1.10:53)"]
    Socket --> ACL{"2. allow-query / allow-recursion ACL"}
    ACL -->|"Denied"| Refused["Return REFUSED"]
    ACL -->|"Allowed"| ZoneCheck{"3. Local Authoritative Zone?"}
    ZoneCheck -->|"Yes: nusantara.id"| ZoneDB["In-Memory Red-Black Tree (Zone RRs)"]
    ZoneDB -->|"CNAME www.int -> web-lb"| Chase["Internal CNAME Chase"]
    Chase -->|"Return CNAME + A 10.0.2.10 (aa=1)"| Client
    ZoneCheck -->|"No (External Domain)"| Cache{"4. Cache Hit?"}
    Cache -->|"Yes"| Client
    Cache -->|"No"| Forwarder["Forwarders / Root Hints"]
    Forwarder -->|"Iterative Lookup"| Client
```

### Zone & File Layout on Debian 12
On Debian 12 (`bind9`), configuration is modularized under `/etc/bind/`:
- `/etc/bind/named.conf` — Top-level entry point; `include`s the three files below.
- `/etc/bind/named.conf.options` — Global `options { ... };` block (listen addresses, ACLs, recursion, forwarders, DNSSEC).
- `/etc/bind/named.conf.local` — Local authoritative `zone "..." { ... };` declarations (`nusantara.id`, `1.0.10.in-addr.arpa`, `2.0.10.in-addr.arpa`).
- `/etc/bind/named.conf.default-zones` — Built-in RFC 1918 / localhost / root hints zones.
- `/etc/bind/zones/` (or `/var/lib/bind/`) — Zone master files (`db.nusantara.id`, `db.10.0.1`, `db.10.0.2`).

> [!NOTE]
> **Debian vs. RHEL-family**: Debian uses `/etc/bind/named.conf`, runs as user `bind`, and AppArmor confines `named` to reading `/etc/bind/**` and writing `/var/cache/bind/**` and `/var/lib/bind/**`. RHEL 9 / Rocky 9 uses `/etc/named.conf`, stores zone files in `/var/named/`, runs as user `named`, and enforces SELinux (`named_t`, `named_zone_t`).

---

## F. Internal Mechanisms & Kernel/Daemon Interaction

1. **Process & Privilege Drop**: `systemd` starts `/usr/sbin/named -f -u bind` (foreground mode `-f` with `Type=exec` or `notify`). `named` binds privileged ports `53` and `127.0.0.1:953` as `root` (or via `CAP_NET_BIND_SERVICE`), then drops privileges to UID/GID `bind`.
2. **Multithreaded Worker Model**: `named` spawns one UDP/TCP socket listener/worker thread per CPU core (`-n` / `nproc`) using `epoll` on Linux and `SO_REUSEPORT` so multiple threads accept queries concurrently without lock contention.
3. **In-Memory RBT (Red-Black Tree)**: At startup or reload, `named` parses ASCII zone files into an in-memory Red-Black Tree for $O(\log n)$ label lookups. Zone files on disk are **never** consulted per query.
4. **AppArmor / Kernel Socket Buffers**: On Debian 12, `/etc/apparmor.d/usr.sbin.named` restricts filesystem access. Placing custom zone files in `/etc/bind/zones/` (read-only) works out of the box; placing them in arbitrary paths like `/opt/` will fail with `permission denied` even if UNIX `chmod` is `777`.

---

## G. Command Anatomy

Every operational command below is dissected token-by-token.

### 1. `named-checkconf`
Validates the syntax and semantic integrity of `named.conf` and all `include`d files.

```bash
named-checkconf -z /etc/bind/named.conf
```

| Token | Role | Mechanics & Details |
| :--- | :--- | :--- |
| `named-checkconf` | Binary (`/usr/sbin/named-checkconf`) | Part of `bind9-utils` / `bind9`; uses the exact same configuration parser library (`libisc`/`libdns`) as `named`. |
| `-z` | Option flag (load zones) | Instructs `named-checkconf` to also parse and validate every `type primary` (`master`) zone file referenced in `named.conf`. Without `-z`, only `named.conf` syntax is checked. |
| `/etc/bind/named.conf` | Positional argument (file path) | Explicit path to the root configuration file. Defaults to `/etc/bind/named.conf` on Debian if omitted. |

- **Input/Output**: Reads `named.conf` and included files; outputs nothing on success (unless `-z` prints `zone <name>/IN: loaded serial <N>`), or prints `file:line: error` to `stderr`.
- **Exit Codes**: `0` = valid config (and all zones loaded cleanly if `-z` used); `1` = syntax, file-not-found, or zone load error.
- **Permissions**: Read access to `/etc/bind/named.conf` and zone files (typically `root` or `bind` group).
- **Discovery**: `man named-checkconf`, `named-checkconf -h`.

### 2. `named-checkzone`
Validates a single zone file against RFC 1035 and BIND 9 semantic rules (e.g., `CNAME` conflicts, out-of-zone records, missing trailing dots, SOA sanity).

```bash
named-checkzone -k fail -m fail nusantara.id /etc/bind/zones/db.nusantara.id
```

| Token | Role | Mechanics & Details |
| :--- | :--- | :--- |
| `named-checkzone` | Binary (`/usr/sbin/named-checkzone`) | Standalone zone file compiler/validator. |
| `-k fail` | Option + argument (`check-names`) | Enforces RFC hostname character rules (`[a-zA-Z0-9-]`); `fail` turns invalid hostnames (like underscores in `A` records) into fatal errors rather than warnings. |
| `-m fail` | Option + argument (`check-mx`) | Verifies that `MX` targets are valid hostnames (and not IP addresses); `fail` aborts with exit code `1` if violated. |
| `nusantara.id` | Positional arg 1 (`zonename`) | The zone origin (`$ORIGIN`) to assume when parsing relative names and `@` in the file. **Must** match the `zone "..."` name in `named.conf`. |
| `/etc/bind/zones/db.nusantara.id` | Positional arg 2 (`filename`) | Path to the master zone file on disk. |

- **Output**: Prints `zone nusantara.id/IN: loaded serial 2026010101` followed by `OK` on `stdout`.
- **Exit Codes**: `0` = zone is valid; `1` = syntax or semantic error.
- **Discovery**: `man named-checkzone`.

### 3. `dig` (Domain Information Groper)
Sends raw DNS queries over UDP/TCP and decodes the full DNS wire message (Header, Question, Answer, Authority, Additional).

```bash
dig @10.0.1.10 www.int.nusantara.id A +noall +answer +authority
```

| Token | Role | Mechanics & Details |
| :--- | :--- | :--- |
| `dig` | Binary (`/usr/bin/dig`) | From `bind9-dnsutils` (Debian) / `bind-utils` (RHEL). |
| `@10.0.1.10` | Target nameserver | Overrides `/etc/resolv.conf` and sends the query directly to `10.0.1.10:53`. |
| `www.int.nusantara.id` | `QNAME` (Query Name) | The domain name being queried. |
| `A` | `QTYPE` (Query Type) | Requests IPv4 `A` records (other types: `NS`, `MX`, `CNAME`, `PTR`, `SOA`, `ANY`). |
| `+noall` | Display modifier | Suppresses all output sections (`HEADER`, `QUESTION`, `ANSWER`, `AUTHORITY`, `ADDITIONAL`, `STATS`). |
| `+answer` | Display modifier | Re-enables only the `ANSWER SECTION`. |
| `+authority` | Display modifier | Re-enables the `AUTHORITY SECTION` (useful to inspect `NS` or `SOA` on `NXDOMAIN`). |

Key additional `dig` flags:
- `-x 10.0.2.10`: Shorthand for reverse lookup; `dig` automatically rewrites `10.0.2.10` to `10.2.0.10.in-addr.arpa` with `QTYPE=PTR`.
- `+short`: Prints only the `RDATA` values (ideal for shell scripts).
- `+tcp`: Forces `TCP/53` instead of `UDP/53`.
- `+trace`: Performs an iterative trace starting from the root servers (`.`).

- **Exit Codes**: `0` = query succeeded (even if DNS `RCODE` is `NXDOMAIN` or `SERVFAIL`!); `1` = usage error; `9` = no reply / network timeout (`connection timed out; no servers could be reached`); `10` = internal error.
- **Discovery**: `man dig`, `dig -h`.

---

## H. Configuration Anatomy

### 1. `named.conf` Grammar (C-Style Block Syntax)
BIND 9 uses a semicolon-terminated, brace-delimited grammar:
- **Comments**: `// line comment`, `# shell comment`, `/* block comment */`.
- **Statements**: Always end with `;`, including after closing braces: `options { ... };`.
- **ACL & List Syntax**: Semicolon-separated elements inside braces: `{ 127.0.0.1; 10.0.1.0/24; 10.0.2.0/24; };`.
- **Scope & Precedence**: `options` sets global defaults; individual `zone` blocks override global settings (e.g., `allow-query`) for that specific zone.

#### `/etc/bind/named.conf.options` (Annotated)
```bind
acl "internal-nets" {
    127.0.0.0/8;
    10.0.1.0/24;    // INT VLAN
    10.0.2.0/24;    // DMZ VLAN
};

options {
    directory "/var/cache/bind";

    // Bind to localhost and INT interface IP
    listen-on port 53 { 127.0.0.1; 10.0.1.10; };
    listen-on-v6 { none; };

    // Permit queries and recursion only from trusted internal subnets
    allow-query { internal-nets; };
    recursion yes;
    allow-recursion { internal-nets; };

    // Disable zone transfers by default (least privilege)
    allow-transfer { none; };

    // Upstream forwarder (e.g. gateway or lab upstream DNS)
    forwarders {
        200.200.200.254;
    };

    dnssec-validation auto;
    version "not disclosed";
};
```

#### `/etc/bind/named.conf.local` (Annotated)
```bind
zone "nusantara.id" {
    type primary;
    file "/etc/bind/zones/db.nusantara.id";
    allow-query { any; };
};

zone "1.0.10.in-addr.arpa" {
    type primary;
    file "/etc/bind/zones/db.10.0.1";
    allow-query { internal-nets; };
};

zone "2.0.10.in-addr.arpa" {
    type primary;
    file "/etc/bind/zones/db.10.0.2";
    allow-query { internal-nets; };
};
```
*(Note: In BIND 9.16+, `type primary;` is the modern alias for `type master;`.)*

### 2. RFC 1035 Zone File Grammar

Every master zone file follows strict RFC 1035 rules:
1. **Directives**:
   - `$TTL <seconds>`: Default Time-To-Live for all subsequent RRs that omit an explicit TTL.
   - `$ORIGIN <fqdn>`: Sets the domain suffix appended to any **relative** name (a name *without* a trailing dot `.`). If omitted, BIND sets `$ORIGIN` to the `zone "..."` name from `named.conf`.
2. **Special Symbols**:
   - `@`: Expands to the current `$ORIGIN`.
   - `.` (trailing dot): Marks a name as **absolute (FQDN)**. **Critical trap**: Omitting the trailing dot on `int-mail.nusantara.id` inside `nusantara.id` causes BIND to append `$ORIGIN`, producing `int-mail.nusantara.id.nusantara.id.`!
   - Leading whitespace (space/tab) in column 1: Inherits the owner name from the previous RR.
   - `;`: Begins a comment to end of line.
3. **SOA Record Fields**:
   ```bind
   @   IN  SOA int-mail.nusantara.id. hostmaster.nusantara.id. (
               2026010101  ; Serial (YYYYMMDDnn — MUST increment on every edit)
               3600        ; Refresh (how often secondaries poll)
               900         ; Retry (wait after failed refresh)
               604800      ; Expire (secondary stops serving if primary unreachable)
               300 )       ; Minimum / Negative Cache TTL (RFC 2308)
   ```
   *(Note: In `RNAME`, `hostmaster.nusantara.id.` represents `hostmaster@nusantara.id` because `@` is reserved for `$ORIGIN`.)*

4. **Runtime Reload Behavior**:
   - Editing a zone file does **not** take effect until `rndc reload` (or `systemctl reload named`) is executed **and** the SOA `Serial` is incremented (for secondaries/cache consistency).

---

## I. Guided Implementation

Execute these progressive lessons on `int-mail.nusantara.id` (`10.0.1.10`).

### Lesson 1: Install BIND 9 and Utilities
```bash
sudo apt-get update
sudo apt-get install -y bind9 bind9-utils bind9-dnsutils
```
*(RHEL 9 equivalent: `sudo dnf install -y bind bind-utils`)*

### Lesson 2: Configure `named.conf.options` and `named.conf.local`
Create `/etc/bind/named.conf.options` and `/etc/bind/named.conf.local` using the exact configurations from **Section H**. Create the zones directory:
```bash
sudo mkdir -p /etc/bind/zones
```

### Lesson 3: Author the Forward Zone (`/etc/bind/zones/db.nusantara.id`)
```bind
$TTL 3600
@   IN  SOA int-mail.nusantara.id. hostmaster.nusantara.id. (
            2026010101  ; Serial
            3600        ; Refresh
            900         ; Retry
            604800      ; Expire
            300 )       ; Negative Cache TTL

; Name Server & Mail Exchanger
@           IN  NS      int-mail.nusantara.id.
@           IN  MX  10  int-mail.nusantara.id.

; A Records
www         IN  A       200.200.200.254
int-mail    IN  A       10.0.1.10
web-lb      IN  A       10.0.2.10
web-01      IN  A       10.0.2.11
web-02      IN  A       10.0.2.12
ansible     IN  A       10.0.2.12

; CNAME Aliases
ldap        IN  CNAME   int-mail.nusantara.id.
www.int     IN  CNAME   web-lb.nusantara.id.
```

### Lesson 4: Author the Reverse Zones (`db.10.0.1` and `db.10.0.2`)

`/etc/bind/zones/db.10.0.1` (for `1.0.10.in-addr.arpa`):
```bind
$TTL 3600
@   IN  SOA int-mail.nusantara.id. hostmaster.nusantara.id. (
            2026010101  ; Serial
            3600        ; Refresh
            900         ; Retry
            604800      ; Expire
            300 )       ; Negative Cache TTL

@   IN  NS  int-mail.nusantara.id.

10  IN  PTR int-mail.nusantara.id.
```

`/etc/bind/zones/db.10.0.2` (for `2.0.10.in-addr.arpa`):
```bind
$TTL 3600
@   IN  SOA int-mail.nusantara.id. hostmaster.nusantara.id. (
            2026010101  ; Serial
            3600        ; Refresh
            900         ; Retry
            604800      ; Expire
            300 )       ; Negative Cache TTL

@   IN  NS  int-mail.nusantara.id.

10  IN  PTR web-lb.nusantara.id.
11  IN  PTR web-01.nusantara.id.
12  IN  PTR web-02.nusantara.id.
```

### Lesson 5: Validate, Set Permissions, and Start `named`
```bash
sudo chown -R root:bind /etc/bind/zones
sudo chmod 640 /etc/bind/zones/db.*
sudo named-checkconf -z /etc/bind/named.conf
sudo named-checkzone -k fail -m fail nusantara.id /etc/bind/zones/db.nusantara.id
sudo named-checkzone 1.0.10.in-addr.arpa /etc/bind/zones/db.10.0.1
sudo named-checkzone 2.0.10.in-addr.arpa /etc/bind/zones/db.10.0.2
sudo systemctl enable --now named
sudo systemctl status named --no-pager
```

### Lesson 6: Point Local Resolver to `10.0.1.10`
Ensure `/etc/resolv.conf` (or Netplan/NetworkManager/ifupdown) on `int-mail` and all internal hosts uses `nameserver 10.0.1.10` and `search nusantara.id`.

---

## J. Verification & Validation

Run all checks from `int-mail` and from a DMZ host (e.g., `web-01`):

1. **Socket Binding**:
   ```bash
   ss -tulnp | grep :53
   ```
   Expected: `named` listening on `10.0.1.10:53` and `127.0.0.1:53` for both `udp` and `tcp`.

2. **Forward `A` and `CNAME` Lookups**:
   ```bash
   dig @10.0.1.10 www.nusantara.id A +short          # 200.200.200.254
   dig @10.0.1.10 int-mail.nusantara.id A +short     # 10.0.1.10
   dig @10.0.1.10 web-lb.nusantara.id A +short       # 10.0.2.10
   dig @10.0.1.10 web-01.nusantara.id A +short       # 10.0.2.11
   dig @10.0.1.10 web-02.nusantara.id A +short       # 10.0.2.12
   dig @10.0.1.10 ansible.nusantara.id A +short      # 10.0.2.12
   dig @10.0.1.10 ldap.nusantara.id +noall +answer    # CNAME int-mail.nusantara.id. + A 10.0.1.10
   dig @10.0.1.10 www.int.nusantara.id +noall +answer # CNAME web-lb.nusantara.id. + A 10.0.2.10
   ```

3. **`NS` and `MX` Lookups**:
   ```bash
   dig @10.0.1.10 nusantara.id NS +short             # int-mail.nusantara.id.
   dig @10.0.1.10 nusantara.id MX +short             # 10 int-mail.nusantara.id.
   ```

4. **Reverse `PTR` Lookups**:
   ```bash
   dig @10.0.1.10 -x 10.0.1.10 +short                # int-mail.nusantara.id.
   dig @10.0.1.10 -x 10.0.2.10 +short                # web-lb.nusantara.id.
   dig @10.0.1.10 -x 10.0.2.11 +short                # web-01.nusantara.id.
   dig @10.0.1.10 -x 10.0.2.12 +short                # web-02.nusantara.id.
   ```

5. **Authoritative Flag Check**:
   Confirm `flags: qr aa rd ra;` appears in `dig @10.0.1.10 nusantara.id SOA` (`aa` = authoritative answer).

---

## K. Failure Injection

Practice diagnosing these realistic faults in a controlled lab:

1. **Fault 1 — Missing Trailing Dot**: Remove the trailing `.` on `int-mail.nusantara.id` in the `NS` record of `db.nusantara.id` and reload. Observe `dig @10.0.1.10 nusantara.id NS` returning `int-mail.nusantara.id.nusantara.id.`.
2. **Fault 2 — CNAME + A Collision**: Add `ldap IN A 10.0.1.10` alongside `ldap IN CNAME int-mail.nusantara.id.`. Run `named-checkzone` and observe the `CNAME and other data` fatal error.
3. **Fault 3 — ACL Lockout**: Remove `10.0.2.0/24;` from `acl "internal-nets"` and reload. Query from `web-01` (`10.0.2.11`) and observe `status: REFUSED` in `dig`.

---

## L. Troubleshooting

### 10-Step Structured Engineering Diagnostic Method
1. **Define the Symptom**: Distinguish between timeout (network/firewall), `REFUSED` (ACL), `SERVFAIL` (broken zone/DNSSEC/forwarder), and `NXDOMAIN` (missing record).
2. **Verify Process State**: `systemctl status named` and `journalctl -u named -n 50 --no-pager`.
3. **Validate Config & Zones**: `named-checkconf -z /etc/bind/named.conf`.
4. **Verify Socket Listener**: `ss -tulnp | grep :53` (ensure `named` is bound to `10.0.1.10`, not only `127.0.0.1`).
5. **Test Localhost Loopback**: `dig @127.0.0.1 nusantara.id SOA`.
6. **Test Interface IP Locally**: `dig @10.0.1.10 nusantara.id SOA`.
7. **Test from Remote Subnet**: `dig @10.0.1.10 nusantara.id SOA` from DMZ (`10.0.2.11`).
8. **Inspect Firewall / ACLs**: `nft list ruleset` (ensure `UDP/53` and `TCP/53` allowed) and `allow-query` in `named.conf.options`.
9. **Check AppArmor / File Permissions**: `dmesg | grep -i apparmor` or `aa-status`, plus `ls -l /etc/bind/zones/`.
10. **Capture Wire Traffic**: `tcpdump -ni eth0 port 53` to confirm packets arrive and responses leave.

---

## M. Knowledge Check

1. *(Level 1 — Recall)* Which DNS record type maps an IPv4 address in `in-addr.arpa` back to a hostname?
2. *(Level 2 — Comprehension)* Why does BIND 9 require a trailing dot (`.`) on `int-mail.nusantara.id.` inside `/etc/bind/zones/db.nusantara.id`?
3. *(Level 3 — Application)* Write the exact `dig` command to query `10.0.1.10` for the `MX` record of `nusantara.id` over TCP, displaying only the answer section.
4. *(Level 4 — Analysis)* `dig @10.0.1.10 web-01.nusantara.id` succeeds from `int-mail` (`10.0.1.10`), but returns `status: REFUSED` from `web-01` (`10.0.2.11`). What is the exact root cause?
5. *(Level 5 — Synthesis)* Explain why `ldap IN CNAME int-mail.nusantara.id.` and `ldap IN TXT "service=ldap"` cannot coexist at the same owner node, and how RFC 2181 defines this constraint.

---

## N. Practical Challenge

**Scenario**: A new DMZ monitoring host `monitor.nusantara.id` is deployed at `10.0.2.20`, and an alias `prom.nusantara.id` must point to `monitor.nusantara.id`.
1. Add the `A`, `CNAME`, and `PTR` records to the appropriate zone files.
2. Increment the SOA serials properly (`YYYYMMDDnn`).
3. Validate with `named-checkconf -z` and `named-checkzone`, reload `named` without restarting the daemon (`rndc reload`), and verify both forward and reverse resolution with `dig`.

---

## O. Acceptance Criteria

- [ ] `named.service` is `active (running)` and enabled at boot on `int-mail.nusantara.id`.
- [ ] `named-checkconf -z /etc/bind/named.conf` exits `0` with all 3 zones (`nusantara.id`, `1.0.10.in-addr.arpa`, `2.0.10.in-addr.arpa`) loaded.
- [ ] All 6 `A` records, `NS`, `MX`, 2 `CNAME` records, and 4 `PTR` records resolve accurately with the `aa` (authoritative) flag set.
- [ ] Queries from both INT (`10.0.1.0/24`) and DMZ (`10.0.2.0/24`) succeed over UDP and TCP port 53.

---

## P. Further Reading

- **RFC 1034** — *Domain Names - Concepts and Facilities* (Mockapetris, 1987)
- **RFC 1035** — *Domain Names - Implementation and Specification* (Mockapetris, 1987)
- **RFC 1912** — *Common DNS Operational and Configuration Errors* (Barr, 1996)
- **RFC 2181** — *Clarifications to the DNS Specification* (Elz & Bush, 1997)
- **RFC 2308** — *Negative Caching of DNS Queries (DNS NCACHE)* (Andrews, 1998)
- **BIND 9 Administrator Reference Manual** — ISC Official Documentation (`https://bind9.readthedocs.io/`)
- **Linux Man-Pages**: `named(8)`, `named.conf(5)`, `named-checkconf(8)`, `named-checkzone(8)`, `dig(1)`, `rndc(8)`
