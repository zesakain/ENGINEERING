# Milestone 04: Authoritative & Recursive DNS with BIND 9 (`bind9`)

**Target Host**: `int-mail.nusantara.id` (`10.0.1.10/24`, `NET-INT` `vmbr3`)  
**Primary OS**: Debian 12 (Bookworm) — with RHEL 9 / Rocky 9 equivalents noted  
**Service**: `named` (`bind9` package) on `UDP/TCP 53` and `TCP 953` (`rndc`)

---

## A. Learning Objective

By the end of this milestone, you will be able to architect, deploy, validate, and troubleshoot an authoritative and recursive-forwarding **BIND 9** DNS server on Debian 12 (`int-mail.nusantara.id`, `10.0.1.10/24`) for the `nusantara.id` domain and its corresponding IPv4 reverse zones (`1.0.10.in-addr.arpa` and `2.0.10.in-addr.arpa`). You will master RFC 1035 zone file grammar, `named.conf` C-style block syntax, `named-checkconf` and `named-checkzone` pre-flight validation, `dig` wire-level query analysis, and structured failure diagnosis.

---

## B. Prerequisites & Topology Context

### Prerequisites
- Completed **Milestones 00–03**: Multi-homed routing on `fw.nusantara.id` (`vmbr1`–`vmbr4`), Linux networking (`ip`, `ss`), and inter-zone reachability across `NET-INT`, `NET-DMZ`, and `NET-WAN`.
- Understanding of IPv4 CIDR subnetting (`/24`), UDP vs. TCP transport semantics, and `/etc/resolv.conf` / `/etc/nsswitch.conf` resolution order.

### LKS 2026 Network & DNS Topology

```text
                   [ NET-WAN (vmbr2: 200.200.200.0/24) ]
                    client (200.200.200.100)  |  fw WAN (200.200.200.254 = www.nusantara.id)
                                              |
                                       +------+------+
                                       |     fw      | (VM 100)
                                       +------+------+
             +--------------------------------+--------------------------------+
             | NET-INT (vmbr3: 10.0.1.0/24)                                    | NET-DMZ (vmbr4: 10.0.2.0/24)
             | gw: 10.0.1.254                                                  | gw: 10.0.2.254
   +---------+---------+                                             +---------+---------+
   | int-mail (VM 101) |                                             | web-lb (VM 102)   | 10.0.2.10
   | 10.0.1.10         |                                             +-------------------+
   | Roles:            |                                             | web-01 (VM 103)   | 10.0.2.11
   | - BIND9 (DNS)     |                                             +-------------------+
   | - OpenLDAP        |                                             | web-02 (VM 104)   | 10.0.2.12
   | - Root CA         |                                             +-------------------+
   | - Postfix/Dovecot |
   +-------------------+
```

All internal hosts in `NET-INT` (`10.0.1.0/24`) and `NET-DMZ` (`10.0.2.0/24`) query `10.0.1.10` (`int-mail.nusantara.id`) for authoritative resolution of `nusantara.id` and reverse lookups.

---

## C. History, Terminology & Standards

### Brief History
The Domain Name System (DNS) was designed by Paul Mockapetris in 1983 (RFC 882, RFC 883) and standardized in 1987 in **RFC 1034** (concepts/facilities) and **RFC 1035** (implementation/specification) to replace the monolithic, centrally distributed `HOSTS.TXT` file maintained by SRI-NIC. **BIND** (Berkeley Internet Name Domain) originated at UC Berkeley in the early 1980s and is now maintained by the Internet Systems Consortium (ISC). BIND 9 (released in 2000) was a complete architectural rewrite supporting DNSSEC, IPv6, views, and multithreaded I/O.

### Architectural Primitives and Hierarchy
Resolving network identities reliably requires understanding how BIND 9 navigates the global distributed DNS namespace:
- **Delegated Authority (`Zone`)**: An administratively bounded branch of the global domain tree whose records are authoritatively stored and managed on designated primary and secondary nameservers.
- **Fully Qualified Domain Names (`FQDN`)**: Unambiguous domain identifiers terminating with a trailing root dot (`int-mail.nusantara.id.`). The trailing dot instructs resolvers that the query is absolute, bypassing local resolver search lists (`/etc/resolv.conf`).
- **Resource Records (`RR`)**: The atomic data tuples of the DNS database, strictly formatted as: `owner TTL class type RDATA`.
- **Authoritative Answer Flag (`aa`)**: A binary flag returned in the DNS response header confirming that the answering nameserver directly hosts the zone file rather than returning cached or guessed responses.
- **Recursive vs. Iterative Query Modes**: In **Recursive** mode (`rd` flag), a stub client delegates full resolution responsibility to a local caching resolver. In **Iterative** mode, the resolver queries root, TLD, and authoritative nameservers step-by-step, following delegation referrals (`NS` records) until reaching an authoritative answer.
- **Glue Records**: Essential bootstrap `A` or `AAAA` address records for nameservers that reside within the exact domain zone they administer, preventing unresolvable circular dependency loops during delegation lookups.
- **Reverse Mapping Hierarchy (`in-addr.arpa`)**: A specialized domain tree reversing IPv4 octets (`10.1.0.10.in-addr.arpa`) to map raw network addresses back to FQDN hostnames via `PTR` records.
- **Negative Caching (`RFC 2308`)**: The caching of negative resolution failures (`NXDOMAIN` or `NODATA`) by resolvers for the interval dictated by the zone SOA record's minimum TTL field.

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

Every primary command in this milestone is analyzed across the **10-Part Command Pedagogy (A–J)**.

### Command 1: `named-checkconf` (BIND 9 Configuration & Zone-Load Validator)

#### A. Problem & Motivation
Restarting or reloading `named` with a missing semicolon (`;`) or unclosed brace (`}`) in `named.conf` causes the daemon to abort startup or reject the reload—taking down DNS resolution for the entire `NET-INT` and `NET-DMZ` infrastructure. `named-checkconf` runs BIND's own parser *before* touching the live daemon.

#### B. Command Identity
- **Binary**: `/usr/sbin/named-checkconf` (part of `bind9-utils` / `bind9` on Debian; `bind` on RHEL).
- **Mechanism**: Links against `libisc` / `libisccfg` / `libdns`—the exact same parser and zone-compiler libraries used by `named` itself.
- **Privilege**: Requires read permission on `/etc/bind/named.conf` and (when `-z` is used) on all zone files (`root` or `bind` group).

#### C. Syntax Grammar
```text
named-checkconf [-h] [-j] [-p] [-t DIRECTORY] [-v] [-z] [filename]
```

#### D. Token-by-Token Explanation
```bash
sudo named-checkconf -z /etc/bind/named.conf
```

| Token / Character | Category | Meaning & Shell / Kernel Effect |
| :--- | :--- | :--- |
| `sudo` | Privilege Wrapper | Ensures read access to `root:bind` `0640` zone files. |
| `named-checkconf` | Binary | Invokes `/usr/sbin/named-checkconf`. |
| `-z` | Zone-Load Flag | Forces `named-checkconf` to also parse and compile every `type primary` (`master`) zone file referenced in `named.conf`. Without `-z`, only `named.conf` syntax is checked! |
| `/etc/bind/named.conf` | File Path Arg | Root configuration file (`/` separates directories). Defaults to `/etc/bind/named.conf` on Debian (`/etc/named.conf` on RHEL) if omitted. |

#### E. Engineering Decision Analysis
- **Why `-z` is non-negotiable**: A `named.conf` file can be 100% syntactically valid while pointing to a missing or broken zone file (`db.nusantara.id`). Without `-z`, `named-checkconf` exits `0`, and `named` still fails to serve the zone.

#### F. I/O Semantics
- **Stdout**: Silent on success without `-z`; with `-z`, prints `zone nusantara.id/IN: loaded serial 2026010101` for each loaded zone.
- **Stderr**: Exact `filename:line: error` diagnostics (e.g., `/etc/bind/named.conf.local:12: missing ';' before '}'`).
- **Exit Codes**: `0` = valid config (and all zones loaded cleanly if `-z`); `1` = syntax, file-not-found, or zone load error.

#### G. Reproducible Execution & Observation
```bash
sudo named-checkconf -z /etc/bind/named.conf
```
Expected: Three `loaded serial` lines for `nusantara.id`, `1.0.10.in-addr.arpa`, and `2.0.10.in-addr.arpa` (plus default zones) and exit code `0`.

#### H. Variations & Counterexamples
- **Dump effective merged config**: `sudo named-checkconf -p` (prints the entire `include`-expanded configuration with comments stripped—great for auditing).
- **Counterexample**: Running `named-checkconf` *without* `-z` after editing `db.nusantara.id` will exit `0` even if `db.nusantara.id` has a fatal `CNAME` collision.

#### I. Verification & Troubleshooting
- Always run `sudo named-checkconf -z` before `sudo rndc reload` or `sudo systemctl reload named`.

#### J. Discovery & Transfer
- `man named-checkconf`, `named-checkconf -h`

---

### Command 2: `named-checkzone` (RFC 1035 Zone File Semantic Validator)

#### A. Problem & Motivation
Zone files contain subtle semantic traps—missing trailing dots (`.`), `CNAME` + `A` collisions, invalid characters (`_`) in hostnames, or `MX` records pointing to IPs—that violate RFC 1035/1912/2181. `named-checkzone` validates a single zone file in isolation with strict RFC enforcement before `named` loads it.

#### B. Command Identity
- **Binary**: `/usr/sbin/named-checkzone` (part of `bind9-utils` on Debian; `bind` on RHEL).
- **Mechanism**: Compiles the ASCII zone file into an in-memory `dns_db` Red-Black Tree using the supplied `$ORIGIN` and runs semantic checks.

#### C. Syntax Grammar
```text
named-checkzone [-d] [-k fail|warn|ignore] [-m fail|warn|ignore] [-n fail|warn|ignore] <zonename> <filename>
```

#### D. Token-by-Token Explanation
```bash
sudo named-checkzone -k fail -m fail nusantara.id /etc/bind/zones/db.nusantara.id
```

| Token / Character | Category | Meaning & Shell / Kernel Effect |
| :--- | :--- | :--- |
| `named-checkzone` | Binary | Invokes `/usr/sbin/named-checkzone`. |
| `-k fail` | Check-Names Flag | Enforces RFC 1123 hostname character rules (`[a-zA-Z0-9-]`) on `A`/`AAAA`/`MX` owner names; `fail` turns violations (like underscores) into exit code `1` instead of a warning. |
| `-m fail` | Check-MX Flag | Verifies `MX` targets are valid hostnames (not raw IPs); `fail` aborts with exit `1` on violation. |
| `nusantara.id` | Positional Arg 1 | The `zonename` (`$ORIGIN`) used to expand `@` and relative names. **Must match `zone "..."` in `named.conf`.** |
| `/etc/bind/zones/db.nusantara.id` | Positional Arg 2 | Path to the master zone file on disk. |

#### E. Engineering Decision Analysis
- **Why `-k fail -m fail`?**: By default, `named-checkzone` only *warns* on certain `check-names` / `MX` issues. Turning warnings into hard failures (`fail`) catches broken mail/TLS hostnames in CI/CD or pre-reload checks.

#### F. I/O Semantics
- **Stdout**: `zone nusantara.id/IN: loaded serial 2026010101` followed by `OK`.
- **Stderr / Stdout Errors**: `dns_master_load: ...: CNAME and other data` or `has no address records (A or AAAA)`.
- **Exit Codes**: `0` = valid zone; `1` = syntax or semantic error.

#### G. Reproducible Execution & Observation
```bash
sudo named-checkzone -k fail -m fail nusantara.id /etc/bind/zones/db.nusantara.id
```
Expected: `OK` and exit code `0`.

#### H. Variations & Counterexamples
- **Reverse zone check**: `sudo named-checkzone 1.0.10.in-addr.arpa /etc/bind/zones/db.10.0.1`
- **Counterexample**: Passing `int-mail.nusantara.id` instead of `nusantara.id` as `<zonename>` causes `@` to expand to `int-mail.nusantara.id.`, producing false out-of-zone errors for `web-lb`.

#### I. Verification & Troubleshooting
- If `named-checkzone` reports `NS '...' has no address records (A or AAAA)`, check for a missing trailing `.` on the `NS` target or missing `A` record.

#### J. Discovery & Transfer
- `man named-checkzone`, `named-checkzone -h`

---

### Command 3: `dig` (Domain Information Groper)

#### A. Problem & Motivation
Tools like `ping` or `curl` use `glibc`'s `/etc/nsswitch.conf` (`hosts: files dns`), which hides whether an answer came from `/etc/hosts`, a stale cache, or BIND 9—and hides DNS header flags (`aa`, `rd`, `ra`), `RCODE` (`NXDOMAIN` vs `REFUSED` vs `SERVFAIL`), and `AUTHORITY`/`ADDITIONAL` sections. `dig` bypasses `nsswitch.conf` and decodes the raw DNS wire packet.

#### B. Command Identity
- **Binary**: `/usr/bin/dig` (part of `bind9-dnsutils` on Debian; `bind-utils` on RHEL).
- **Mechanism**: Constructs raw DNS wire queries (`RFC 1035` + `EDNS0`), sends them over `UDP/53` (or `TCP/53` with `+tcp`), and parses the binary response.
- **Privilege**: Unprivileged.

#### C. Syntax Grammar
```text
dig [@server] [name] [type] [+queryopt...] [-x addr]
```

#### D. Token-by-Token Explanation
```bash
dig @10.0.1.10 www.int.nusantara.id A +noall +answer +authority
```

| Token / Character | Category | Meaning & Shell / Kernel Effect |
| :--- | :--- | :--- |
| `dig` | Binary | Invokes `/usr/bin/dig`. |
| `@10.0.1.10` | Target Server (`@`) | `@` overrides `/etc/resolv.conf` and sends the query directly to `10.0.1.10:53`. |
| `www.int.nusantara.id` | `QNAME` | The domain name being queried. |
| `A` | `QTYPE` | Requests IPv4 `A` records (also `NS`, `MX`, `CNAME`, `PTR`, `SOA`, `TXT`). |
| `+noall` | Display Modifier (`+`) | Suppresses all output sections (`HEADER`, `QUESTION`, `ANSWER`, `AUTHORITY`, `ADDITIONAL`, `STATS`). |
| `+answer` | Display Modifier | Re-enables only the `ANSWER SECTION`. |
| `+authority` | Display Modifier | Re-enables the `AUTHORITY SECTION` (reveals `NS` or `SOA` on `NXDOMAIN`). |

#### E. Engineering Decision Analysis
- **Why `dig` instead of `nslookup` or `host`?**: `dig` exposes exact DNS header flags (`qr aa rd ra`), `EDNS0` UDP buffer size, `RCODE`, and `AUTHORITY` SOA records, making it the industry standard for root-cause DNS debugging.
- **Why `@10.0.1.10`?**: Proves the BIND 9 server itself works independently of `/etc/resolv.conf` on the client.

#### F. I/O Semantics
- **Stdout**: Formatted DNS packet sections (or raw `RDATA` with `+short`).
- **Stderr**: Network/socket errors (`;; connection timed out; no servers could be reached`).
- **Exit Codes**: `0` = DNS response received (**even if `RCODE` is `NXDOMAIN`, `SERVFAIL`, or `REFUSED`!**); `1` = usage error; `9` = no reply / network timeout; `10` = internal error.

#### G. Reproducible Execution & Observation
```bash
dig @10.0.1.10 www.int.nusantara.id A +noall +answer +authority
```
Expected: `www.int.nusantara.id. 3600 IN CNAME web-lb.nusantara.id.` followed by `web-lb.nusantara.id. 3600 IN A 10.0.2.10`.

#### H. Variations & Counterexamples
- **Reverse lookup**: `dig @10.0.1.10 -x 10.0.2.10 +short` (rewrites IP to `10.2.0.10.in-addr.arpa` `PTR`).
- **Force TCP/53**: `dig @10.0.1.10 nusantara.id AXFR +tcp`
- **Counterexample**: Checking `$? -eq 0` in a script after `dig` does **not** prove the domain resolved—`dig` exits `0` on `NXDOMAIN` and `REFUSED`! Use `dig +short` and check non-empty output.

#### I. Verification & Troubleshooting
- Always inspect `flags:` (`aa` = authoritative) and `status:` (`NOERROR`, `NXDOMAIN`, `REFUSED`, `SERVFAIL`).

#### J. Discovery & Transfer
- `man dig`, `dig -h`

---

## H. Configuration Anatomy

### 1. `named.conf` Grammar (C-Style Block Syntax)

#### Character-Level Anatomy
BIND 9 uses a semicolon-terminated, brace-delimited C-style grammar:
- `{` and `}`: Enclose block statements (`options { ... };`, `acl "name" { ... };`, `zone "name" { ... };`).
- `;` (semicolon): **Mandatory** terminator after **every** statement, every element inside a list `{ 127.0.0.1; 10.0.1.0/24; }`, **and** after every closing brace `};`. Forgetting `;` after `}` is the #1 syntax error!
- `"..."` (double quotes): Enclose strings containing dots, slashes, or spaces (`"nusantara.id"`, `"/etc/bind/zones/db.nusantara.id"`).
- `//`, `#`, `/* ... */`: All three comment styles are valid (`//` and `#` to end of line; `/* ... */` multi-line).
- `/` in `10.0.1.0/24`: CIDR prefix delimiter inside `acl` and `allow-*` address match lists.

#### Semantic-Level Anatomy
- **Parser Lifecycle**: `named` reads `/etc/bind/named.conf` and recursively processes `include` directives at startup and on `rndc reload` / `SIGHUP`.
- **Scope & Precedence**: Top-level `acl` blocks define named IP lists usable anywhere below them. `options { ... };` sets global defaults; individual `zone "..." { ... };` blocks inherit global options and can override them locally (e.g., `allow-query { any; };` on `nusantara.id` overrides `allow-query { internal-nets; };` in `options`).
- **Validation & Security**: Validate with `named-checkconf -z`. Restricting `allow-recursion { internal-nets; };` prevents open-resolver amplification attacks, and `allow-transfer { none; };` prevents unauthorized `AXFR` zone dumping.

#### `/etc/bind/named.conf.options` (Annotated)
```bind
acl "internal-nets" {
    127.0.0.0/8;
    10.0.1.0/24;    // NET-INT (vmbr3)
    10.0.2.0/24;    // NET-DMZ (vmbr4)
};

options {
    directory "/var/cache/bind";

    // Bind to localhost and NET-INT interface IP
    listen-on port 53 { 127.0.0.1; 10.0.1.10; };
    listen-on-v6 { none; };

    // Permit queries and recursion only from trusted internal subnets
    allow-query { internal-nets; };
    recursion yes;
    allow-recursion { internal-nets; };

    // Disable zone transfers by default (least privilege)
    allow-transfer { none; };

    // Upstream forwarder (fw WAN or lab upstream DNS)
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

### 2. RFC 1035 Zone File Grammar (`db.nusantara.id`, `db.10.0.1`, `db.10.0.2`)

#### Character-Level Anatomy
| Character / Token | Lexical Role | Exact Rule & Pitfall |
| :--- | :--- | :--- |
| `$` (`$TTL`, `$ORIGIN`) | Directive Prefix | Begins zone-file parser directives (must start in column 1). |
| `@` | Origin Macro | Expands to the current `$ORIGIN` (e.g., `nusantara.id.`). |
| `.` (trailing dot) | Root Zone Anchor | Marks a name as **absolute (FQDN)**. **Critical trap**: Omitting the trailing `.` on `int-mail.nusantara.id` inside `nusantara.id` causes BIND to append `$ORIGIN`, producing `int-mail.nusantara.id.nusantara.id.`! |
| Leading whitespace (` ` / `\t`) | Owner Inheritance | A record starting with space/tab inherits the owner name from the previous RR. |
| `;` | Comment | **Unlike `named.conf`**, in zone files `;` begins a comment to end of line! |
| `(` and `)` | Multi-Line Grouping | Allows an `SOA` (or `TXT`) record to span multiple lines until the closing `)`. |

#### Semantic-Level Anatomy
- **Parser Lifecycle**: Loaded into an in-memory Red-Black Tree at startup or `rndc reload`.
- **SOA Record Fields**:
  ```bind
  @   IN  SOA int-mail.nusantara.id. hostmaster.nusantara.id. (
              2026010101  ; Serial (YYYYMMDDnn — MUST increment on every edit)
              3600        ; Refresh (how often secondaries poll)
              900         ; Retry (wait after failed refresh)
              604800      ; Expire (secondary stops serving if primary unreachable)
              300 )       ; Minimum / Negative Cache TTL (RFC 2308)
  ```
  *(Note: In `RNAME`, `hostmaster.nusantara.id.` represents `hostmaster@nusantara.id` because `@` is reserved for `$ORIGIN`.)*
- **Runtime Reload Behavior**: Editing a zone file on disk has **zero effect** until `sudo rndc reload` (or `sudo systemctl reload named`) is executed **and** the SOA `Serial` is incremented for cache/secondary consistency.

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
Ensure `/etc/resolv.conf` (or `/etc/network/interfaces` `dns-nameservers 10.0.1.10` + `dns-search nusantara.id`) on `int-mail` and all internal hosts uses `nameserver 10.0.1.10` and `search nusantara.id`.

---

## J. Verification & Validation

Run all checks from `int-mail` and from a `NET-DMZ` host (e.g., `web-01`):

1. **Socket Binding**:
   ```bash
   sudo ss -tulnp | grep :53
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
3. **Validate Config & Zones**: `sudo named-checkconf -z /etc/bind/named.conf`.
4. **Verify Socket Listener**: `sudo ss -tulnp | grep :53` (ensure `named` is bound to `10.0.1.10`, not only `127.0.0.1`).
5. **Test Localhost Loopback**: `dig @127.0.0.1 nusantara.id SOA`.
6. **Test Interface IP Locally**: `dig @10.0.1.10 nusantara.id SOA`.
7. **Test from Remote Subnet**: `dig @10.0.1.10 nusantara.id SOA` from `NET-DMZ` (`10.0.2.11`).
8. **Inspect Firewall / ACLs**: `sudo nft list ruleset` (ensure `UDP/53` and `TCP/53` allowed) and `allow-query` in `named.conf.options`.
9. **Check AppArmor / File Permissions**: `dmesg | grep -i apparmor` or `sudo aa-status`, plus `ls -l /etc/bind/zones/`.
10. **Capture Wire Traffic**: `sudo tcpdump -ni ens19 port 53` to confirm packets arrive and responses leave.

---

## M. Knowledge Check

1. *(Level 1 — Recall)* Which DNS record type maps an IPv4 address in `in-addr.arpa` back to a hostname?
2. *(Level 2 — Comprehension)* Why does BIND 9 require a trailing dot (`.`) on `int-mail.nusantara.id.` inside `/etc/bind/zones/db.nusantara.id`?
3. *(Level 3 — Application)* Write the exact `dig` command to query `10.0.1.10` for the `MX` record of `nusantara.id` over TCP, displaying only the answer section.
4. *(Level 4 — Analysis)* `dig @10.0.1.10 web-01.nusantara.id` succeeds from `int-mail` (`10.0.1.10`), but returns `status: REFUSED` from `web-01` (`10.0.2.11`). What is the exact root cause?
5. *(Level 5 — Synthesis)* Explain why `ldap IN CNAME int-mail.nusantara.id.` and `ldap IN TXT "service=ldap"` cannot coexist at the same owner node, and how RFC 2181 defines this constraint.

---

## N. Practical Challenge

**Scenario**: A new `NET-DMZ` monitoring host `monitor.nusantara.id` is deployed at `10.0.2.20`, and an alias `prom.nusantara.id` must point to `monitor.nusantara.id`.
1. Add the `A`, `CNAME`, and `PTR` records to the appropriate zone files.
2. Increment the SOA serials properly (`YYYYMMDDnn`).
3. Validate with `named-checkconf -z` and `named-checkzone`, reload `named` without restarting the daemon (`sudo rndc reload`), and verify both forward and reverse resolution with `dig`.

---

## O. Acceptance Criteria

- [ ] `named.service` is `active (running)` and enabled at boot on `int-mail.nusantara.id`.
- [ ] `named-checkconf -z /etc/bind/named.conf` exits `0` with all 3 zones (`nusantara.id`, `1.0.10.in-addr.arpa`, `2.0.10.in-addr.arpa`) loaded.
- [ ] All 6 `A` records, `NS`, `MX`, 2 `CNAME` records, and 4 `PTR` records resolve accurately with the `aa` (authoritative) flag set.
- [ ] Queries from both `NET-INT` (`10.0.1.0/24`) and `NET-DMZ` (`10.0.2.0/24`) succeed over UDP and TCP port 53.

---

## P. Further Reading

- **RFC 1034** — *Domain Names - Concepts and Facilities* (Mockapetris, 1987)
- **RFC 1035** — *Domain Names - Implementation and Specification* (Mockapetris, 1987)
- **RFC 1912** — *Common DNS Operational and Configuration Errors* (Barr, 1996)
- **RFC 2181** — *Clarifications to the DNS Specification* (Elz & Bush, 1997)
- **RFC 2308** — *Negative Caching of DNS Queries (DNS NCACHE)* (Andrews, 1998)
- **BIND 9 Administrator Reference Manual** — ISC Official Documentation (`https://bind9.readthedocs.io/`)
- **Linux Man-Pages**: `named(8)`, `named.conf(5)`, `named-checkconf(8)`, `named-checkzone(8)`, `dig(1)`, `rndc(8)`
