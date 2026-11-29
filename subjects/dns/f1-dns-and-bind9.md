# F1: Domain Name System (DNS) and BIND9

**Domain:** F — DNS, DHCP, Time Sync, Cryptography & PKI  
**Status:** Complete  
**Prerequisites:** Network addressing (IPv4/IPv6), UDP/TCP transport, systemd service management, basic Linux firewalling (`nftables`).

---

## 1. Introduction and Problem Definition

### What DNS Is
The **Domain Name System (DNS)** is a hierarchical, distributed, eventually consistent key-value database that maps human-readable domain names (such as `db01.prod.example.com`) to machine-routable network identifiers (IPv4/IPv6 addresses) and service metadata (mail exchangers, service endpoints, cryptographic keys, and policy records).

### The Problem It Solves
IP networks route packets using fixed-length numerical addresses (`192.0.2.10`, `2001:db8::10`), which are opaque to human operators and tightly coupled to network topology. Without a naming indirection layer:
1. Renumbering a host's IP address breaks every client configuration referencing that host.
2. Humans cannot reliably memorize or audit hundreds of IPv6 addresses.
3. Centralizing all host-to-IP mappings in a single flat file (`/etc/hosts`) fails at scale due to update contention, distribution latency, and lack of delegated ownership.

### Why Alternatives Fail at Scale
- **Flat `HOSTS.TXT` file (ARPANET era):** Required a central authority (SRI-NIC) to maintain a single file downloaded periodically by every host. Bandwidth, file size, and administrative bottlenecks made it unworkable once ARPANET exceeded a few thousand hosts.
- **Broadcast name resolution (NetBIOS/mDNS/LLMNR):** Only operates within a single Layer 2 broadcast domain; cannot traverse routers across the internet or enterprise WANs.
- **Centralized relational database:** Introduces a single point of failure, cannot tolerate internet-scale query rates without massive edge caching, and lacks delegated administrative boundaries.

---

## 2. History and Terminology

### Historical Evolution
- **1970s–1983 (`HOSTS.TXT`):** Maintained by Elizabeth Feinler's team at Stanford Research Institute (SRI-NIC). Every host pulled updates via FTP.
- **1983 (RFC 882 & RFC 883):** Paul Mockapetris designed DNS to replace `HOSTS.TXT` with a distributed tree of delegated zones and TTL-based caching.
- **1987 (RFC 1034 & RFC 1035):** Refined and standardized DNS concepts, message formats, and resource records—still the core specification today.
- **1984–Present (BIND):** Originally written by four UC Berkeley graduate students (Douglas Terry, Mark Painter, David Riggle, Songnian Zhou) as the *Berkeley Internet Name Domain* daemon. Now maintained by the Internet Systems Consortium (ISC) as **BIND 9**.
- **1997–2005 (DNSSEC, RFC 2065 → RFC 4033/4034/4035):** Added cryptographic origin authentication and data integrity to counter cache poisoning.

### Canonical Vocabulary
| Term | Expansion / Definition |
| :--- | :--- |
| **DNS** | Domain Name System |
| **FQDN** | Fully Qualified Domain Name — an unambiguous name ending in the root label `.` (e.g., `www.example.com.`). |
| **Stub Resolver** | Minimal client library (e.g., `glibc` `libresolv`, `systemd-resolved`) that sends recursive queries to a configured recursive resolver. |
| **Recursive Resolver** | Server that accepts a client's query and performs iterative lookups from the root down to the authoritative server, caching the result. |
| **Authoritative Server** | Server that holds the canonical zone data (primary or secondary) and sets the `AA` (Authoritative Answer) bit. |
| **Zone** | A contiguous portion of the DNS namespace for which a specific organization holds administrative responsibility. |
| **Delegation** | Assigning authority for a subdomain to another set of nameservers via `NS` records (and glue records if needed). |
| **Glue Record** | An `A` or `AAAA` record in a parent zone providing the IP of a child zone's nameserver when that nameserver's name lies inside the child zone itself (breaking circular dependency). |
| **RR / RRset** | Resource Record / Resource Record Set (all records sharing the same owner name, class, and type). |
| **TTL** | Time To Live (32-bit unsigned integer in seconds) governing how long a resolver may cache an RRset. |
| **AXFR / IXFR** | Full Zone Transfer (RFC 5936) / Incremental Zone Transfer (RFC 1995). |
| **TSIG** | Transaction Signature (RFC 8945) — symmetric HMAC authentication for zone transfers and dynamic updates. |
| **EDNS(0)** | Extension Mechanisms for DNS (RFC 6891), allowing UDP payloads > 512 bytes and additional flags (e.g., `DO` for DNSSEC). |

---

## 3. Fundamentals

### 3.1 The Hierarchical Namespace
DNS forms an inverted tree rooted at the nameless root label `.`. Each node has a label up to 63 octets, and the full domain name (wire format) cannot exceed 255 octets.

```
                      . (Root)
          /-----------+-----------\
        com          org          arpa
         |            |            |
      example       iana        in-addr
       /   \                       |
     www   mail                   192 (192.0.2.x -> 2.0.192.in-addr.arpa)
```

### 3.2 Root Servers and TLDs
- **Root Servers:** 13 logical root server identities (`a.root-servers.net` through `m.root-servers.net`), globally distributed via **IP Anycast** across hundreds of physical instances. A resolver bootstraps using a **root hints** file (`named.ca` / `db.root`).
- **Top-Level Domains (TLDs):** Directly below root: generic TLDs (`.com`, `.org`, `.net`), country-code TLDs (`.uk`, `.jp`, `.de`), and infrastructure TLDs (`.arpa`).

### 3.3 Delegation and Glue Records
When `com.` delegates `example.com.` to `ns1.example.com.`, a resolver asking `com.` for `www.example.com.` receives a referral (`NS example.com. -> ns1.example.com.`). Because `ns1.example.com.` is **in-bailiwick** (inside `example.com.`), the resolver cannot resolve `ns1.example.com.` without already knowing its IP. The `com.` zone therefore includes a **glue record** (`ns1.example.com. IN A 192.0.2.53`) in the `ADDITIONAL` section of the referral.

### 3.4 Forward vs. Reverse Zones
- **Forward Zones:** Map names to addresses/metadata (e.g., `example.com.`).
- **Reverse Zones:** Map IP addresses back to names using `PTR` records:
  - **IPv4 (`in-addr.arpa`):** Octets are reversed. `192.0.2.10` becomes `10.2.0.192.in-addr.arpa.`.
  - **IPv6 (`ip6.arpa`, RFC 3596):** Nibbles (4-bit hex digits) of the full 128-bit expanded address are reversed. `2001:db8::1` (`2001:0db8:0000:0000:0000:0000:0000:0001`) becomes `1.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.8.b.d.0.1.0.0.2.ip6.arpa.`.

### 3.5 Core Resource Records (RRs)
| Type | Code | Purpose & Wire Semantics |
| :--- | :--- | :--- |
| **SOA** | 6 | Start of Authority: primary NS (`MNAME`), contact email (`RNAME` where first `.` = `@`), `serial`, `refresh`, `retry`, `expire`, `minimum` (negative cache TTL). |
| **NS** | 2 | Authoritative nameserver hostname for a zone or delegation point. |
| **A** | 1 | 32-bit IPv4 address. |
| **AAAA** | 28 | 128-bit IPv6 address. |
| **PTR** | 12 | Pointer to canonical hostname (used in reverse DNS). |
| **CNAME** | 5 | Canonical Name alias. **Rule:** A `CNAME` owner name cannot coexist with any other RRset (except DNSSEC `RRSIG`/`NSEC`) at the same node. |
| **MX** | 15 | Mail Exchanger: 16-bit preference (lower = higher priority) + target hostname (must point to `A`/`AAAA`, never `CNAME`). |
| **TXT** | 16 | Arbitrary text strings (SPF, DKIM, DMARC, domain verification). |
| **SRV** | 33 | Service locator (RFC 2782): `_service._proto.name` -> `priority weight port target`. |

### 3.6 Caching, TTL, and Negative Caching
- **Positive Caching:** Resolvers cache returned RRsets for `TTL` seconds, decrementing the TTL on each subsequent response to clients.
- **Negative Caching (RFC 2308):** `NXDOMAIN` (non-existent domain) and `NODATA` (name exists, requested type does not) are cached using the **minimum** of the zone SOA's `MINIMUM` field and the SOA record's own TTL, preventing repeated queries for non-existent names.

---

## 4. Architecture

### 4.1 Resolution Flow: Stub vs. Recursive vs. Authoritative

```mermaid
sequenceDiagram
    participant Stub as Stub Resolver (Client)
    participant Rec as Recursive Resolver (BIND9)
    participant Root as Root NS (.)
    participant TLD as TLD NS (.com)
    participant Auth as Auth NS (example.com)

    Stub->>Rec: Query: www.example.com A? (RD=1)
    Note over Rec: Cache miss
    Rec->>Root: Query: www.example.com A? (RD=0)
    Root-->>Rec: Referral: NS a.gtld-servers.net + Glue
    Rec->>TLD: Query: www.example.com A? (RD=0)
    TLD-->>Rec: Referral: NS ns1.example.com + Glue
    Rec->>Auth: Query: www.example.com A? (RD=0)
    Auth-->>Rec: Answer: 192.0.2.10 (AA=1, TTL=300)
    Note over Rec: Cache RRset for 300s
    Rec-->>Stub: Answer: 192.0.2.10 (RA=1)
```

### 4.2 BIND9 (`named`) Internal Architecture
BIND9 runs as a single multi-threaded daemon (`named`) with:
- **Network Manager (`isc_nm`):** Asynchronous event-driven UDP/TCP/DoT/DoH socket I/O using worker threads pinned per CPU core.
- **Task & Query Engine:** State machine managing recursive resolution, forwarding, and authoritative lookups.
- **Zone Database (`dns_db`):** In-memory red-black tree (RBT) storing loaded zones and the resolver cache.
- **Control Channel (`rndc`):** Authenticated TCP (`127.0.0.1:953`) management interface for reloading zones, flushing cache, and dumping stats.

### 4.3 Forwarding vs. Recursion
- **Full Recursion:** `named` queries Root -> TLD -> Authoritative directly.
- **Forwarding (`forwarders`):** `named` delegates resolution to upstream recursive resolvers:
  - `forward first` (default): Tries forwarders; falls back to iterative recursion if they fail.
  - `forward only`: Fails immediately if forwarders do not respond.

### 4.4 Split-Horizon DNS (Views)
BIND9 `view` blocks present different zone data for the same domain depending on `match-clients` ACLs (e.g., returning RFC 1918 private IPs to internal subnets and public IPs to external clients). Every zone in `named.conf` must reside inside a `view` once any `view` is defined.

---

## 5. Internal Mechanisms

### 5.1 DNS Packet Format (RFC 1035 Section 4.1)
DNS uses UDP port 53 (standard queries; 512-byte limit without EDNS0) and falls back to TCP port 53 when the `TC` (Truncated) bit is set, or for zone transfers (`AXFR`/`IXFR`).

```
 0  1  2  3  4  5  6  7  8  9 10 11 12 13 14 15
+--+--+--+--+--+--+--+--+--+--+--+--+--+--+--+--+
|                      ID                       |  Transaction ID
+--+--+--+--+--+--+--+--+--+--+--+--+--+--+--+--+
|QR|   Opcode  |AA|TC|RD|RA| Z|AD|CD|   RCODE   |  Flags
+--+--+--+--+--+--+--+--+--+--+--+--+--+--+--+--+
|                    QDCOUNT                    |  Questions
+--+--+--+--+--+--+--+--+--+--+--+--+--+--+--+--+
|                    ANCOUNT                    |  Answer RRs
+--+--+--+--+--+--+--+--+--+--+--+--+--+--+--+--+
|                    NSCOUNT                    |  Authority RRs
+--+--+--+--+--+--+--+--+--+--+--+--+--+--+--+--+
|                    ARCOUNT                    |  Additional RRs
+--+--+--+--+--+--+--+--+--+--+--+--+--+--+--+--+
```

- **Key Flags:** `QR` (0=Query, 1=Response), `AA` (Authoritative Answer), `TC` (Truncated), `RD` (Recursion Desired), `RA` (Recursion Available), `AD` (Authentic Data — DNSSEC validated), `CD` (Checking Disabled).
- **Key RCODEs:** `0` (`NOERROR`), `1` (`FORMERR`), `2` (`SERVFAIL`), `3` (`NXDOMAIN`), `5` (`REFUSED`).

### 5.2 Zone Transfers (AXFR / IXFR) and NOTIFY
1. When a primary updates a zone, it increments the SOA `serial` (conventionally `YYYYMMDDnn`) and sends a `DNS NOTIFY` (RFC 1996) UDP packet to secondaries.
2. Secondaries check the SOA serial. If higher, they initiate a TCP/53 connection:
   - **IXFR (RFC 1995):** Requests only deltas since the secondary's current serial (requires journal `.jnl` files on the primary).
   - **AXFR (RFC 5936):** Transfers the entire zone if IXFR is unsupported or serial history is unavailable.
3. **TSIG (RFC 8945):** Appends a `TSIG` pseudo-RR in the `ADDITIONAL` section containing an HMAC-SHA256 digest over the message + timestamp, authenticating both primary and secondary.

### 5.3 DNSSEC Chain of Trust
DNSSEC provides **origin authentication** and **data integrity** (not confidentiality) using public-key signatures:
- **RRSIG:** Cryptographic signature over an RRset.
- **DNSKEY:** Public key(s) of the zone — typically split into **ZSK** (Zone Signing Key, signs RRsets) and **KSK** (Key Signing Key, signs the `DNSKEY` RRset).
- **DS (Delegation Signer):** Placed in the **parent** zone; contains a cryptographic hash (SHA-256) of the child's KSK `DNSKEY`.
- **NSEC / NSEC3:** Authenticated denial of existence (proves `NXDOMAIN` or `NODATA` cryptographically; `NSEC3` hashes owner names to mitigate zone enumeration).

```mermaid
flowchart TD
    RootAnchor["Root Trust Anchor (KSK Hash hardcoded in resolver)"] --> RootDNSKEY["Root DNSKEY RRset (signed by Root KSK)"]
    RootDNSKEY --> ComDS["DS record for .com in Root zone (signed by Root ZSK)"]
    ComDS --> ComDNSKEY[".com DNSKEY RRset (KSK matches DS)"]
    ComDNSKEY --> ExDS["DS record for example.com in .com zone"]
    ExDS --> ExDNSKEY["example.com DNSKEY RRset"]
    ExDNSKEY --> ExA["www.example.com A record + RRSIG"]
```

### 5.4 Linux Kernel & OS Interactions
- **Socket binding:** Binding UDP/TCP port 53 (< 1024) requires `CAP_NET_BIND_SERVICE` (granted via systemd `AmbientCapabilities=CAP_NET_BIND_SERVICE` or initial root bind before dropping privileges to `bind`/`named` user).
- **Stub resolution on Linux:** Applications call `getaddrinfo()` in `glibc`, which reads `/etc/nsswitch.conf` (`hosts: files dns ...`). If `dns` is reached, `libresolv` reads `/etc/resolv.conf` (`nameserver` directives) or queries `systemd-resolved` (`127.0.0.53`).

---

## 6. Dependencies

| Dependency | Reason Required |
| :--- | :--- |
| **Network stack (UDP/TCP 53, TCP 953)** | Standard DNS transport and `rndc` local control channel. |
| **System time synchronization (Chrony/NTP)** | DNSSEC `RRSIG` inception/expiration timestamps and TSIG replay-window checks (±300s) fail if system clock drifts. |
| **Root hints (`named.ca` / `db.root`)** | Required by recursive resolvers to bootstrap iterative queries from `.`. |
| **Filesystem permissions** | `named` must read config/zone files and write `.jnl` / secondary zone files and PID/socket files. |
| **Cryptographic libraries (`OpenSSL`)** | Required by BIND9 for DNSSEC signing/validation and TSIG HMAC operations. |

---

## 7. Command-Line Interface (13-Dimension Analysis)

### 7.1 `dig` (Domain Information Groper)
1. **Binary identity:** `/usr/bin/dig` — package `dnsutils` / `bind9-dnsutils` (Debian/Ubuntu), `bind-utils` (RHEL-family).
2. **Purpose & problem solved:** Constructs raw DNS queries, sends them to specified nameservers, and displays complete protocol sections (`HEADER`, `OPT PSEUDOSECTION`, `QUESTION`, `ANSWER`, `AUTHORITY`, `ADDITIONAL`) for debugging.
3. **Syntax grammar:** `dig [@server] [-b address] [-p port] [-t type] [-x addr] [+queryopt...] [name] [type] [class]`
4. **Options & modifiers:**
   - `@192.0.2.53`: Target specific nameserver (bypasses `/etc/resolv.conf`).
   - `+trace`: Performs iterative resolution locally from root servers down, printing each referral.
   - `+dnssec`: Sets the EDNS0 `DO` bit to request `RRSIG`/`NSEC` records.
   - `+short`: Prints only the answer RDATA (ideal for scripting).
   - `+tcp` / `+notcp`: Forces TCP or UDP.
   - `-x 192.0.2.10`: Shorthand for `PTR` query on `10.2.0.192.in-addr.arpa.`.
5. **Input:** CLI arguments, `/etc/resolv.conf` (if `@server` omitted), `~/.digrc` (default flags).
6. **Output:** `stdout` formatted DNS message dump; `stderr` for network/socket errors.
7. **Side effects:** Stateless; sends network packets only (no local state mutation).
8. **Permissions:** Unprivileged user (uses ephemeral source port).
9. **Exit status:** `0` = query completed (even if `NXDOMAIN` or `SERVFAIL`!); `1` = usage error; `8` = couldn't open batch file; `9` = no reply from server; `10` = internal error.
10. **Verification:** Cross-check with `tcpdump -ni any port 53` to verify exact wire packets.
11. **Error diagnosis:** `connection timed out; no servers could be reached` -> firewall blocking UDP/53 or daemon down. `status: SERVFAIL` -> broken DNSSEC validation or upstream unreachable. `status: NXDOMAIN` -> name does not exist.
12. **Discovery:** `man 1 dig`, `dig -h`, `apropos dns`.
13. **Distribution/version notes:** BIND 9.16+ defaults to EDNS0 buffer size 1232 bytes (`+bufsize=1232`) to avoid IPv6/UDP fragmentation (DNS Flag Day 2020).

### 7.2 `named-checkconf`
1. **Binary identity:** `/usr/sbin/named-checkconf` (or `/usr/bin/named-checkconf`) — package `bind9` / `bind9-utils` (Debian), `bind` / `bind-utils` (RHEL).
2. **Purpose & problem solved:** Parses `named.conf` and all `include`d files using BIND9's actual config parser to catch syntax/semantic errors before restarting `named`.
3. **Syntax grammar:** `named-checkconf [-chjlvz] [-t directory] [filename]`
4. **Options & modifiers:**
   - `-z`: Also loads and checks all primary (`master`) zone files referenced in `named.conf`.
   - `-p`: Prints the canonical parsed configuration (stripping comments; `-x` obscures TSIG keys).
   - `-t /var/named/chroot`: Evaluates paths relative to a chroot jail.
5. **Input:** `/etc/bind/named.conf` (Debian) or `/etc/named.conf` (RHEL) unless another path is specified.
6. **Output:** Silent on success; `stdout`/`stderr` diagnostic with exact `filename:line:` on error.
7. **Side effects:** Read-only.
8. **Permissions:** Must have read permission on `named.conf`, included key files, and (with `-z`) zone files.
9. **Exit status:** `0` = valid; `1` = syntax or semantic error.
10. **Verification:** Always run `named-checkconf -z` before `systemctl reload named`.
11. **Error diagnosis:** `missing ';' before '}'` -> missing statement terminator; `unknown option` -> directive placed in wrong block scope.
12. **Discovery:** `man 8 named-checkconf`.
13. **Distribution/version notes:** Default path compiled into binary differs: `/etc/bind/named.conf` on Debian vs. `/etc/named.conf` on RHEL.

*(Related tool: `named-checkzone <zone-name> <zone-file>` validates individual zone files independently.)*

---

## 8. Configuration Language

### 8.1 `named.conf` Grammar
- **Parser:** `named` reads `named.conf` at startup and on `rndc reload` / `SIGHUP`.
- **Lexical Structure:** C-like block syntax. Every statement and closing brace `}` **must** end with a semicolon `;`.
- **Comments:** `// single-line`, `# single-line`, `/* multi-line */`.
- **Data Types:** Quoted strings (`"..."`), IPv4/IPv6 addresses, CIDR prefixes (`10.0.0.0/8`), booleans (`yes`/`no`, `true`/`false`), durations (`1h`, `300`), ACL names (`any`, `none`, `localhost`, `localnets`).
- **Scope & Precedence:** `options {}` sets global defaults; `view {}` overrides `options` for matching clients; `zone {}` overrides `view`/`options` for that specific zone.
- **Error Behavior:** Fail-closed on startup (`named` refuses to start if `named.conf` has syntax errors). On `rndc reload`, syntax errors abort the reload and keep the previous running config in memory, logging to syslog/journald.

```hcl
acl "internal-nets" {
    127.0.0.0/8;
    10.10.0.0/16;
};

options {
    directory "/var/cache/bind";          // Debian; RHEL uses "/var/named"
    listen-on port 53 { 127.0.0.1; 10.10.1.53; };
    listen-on-v6 { ::1; };
    recursion yes;
    allow-recursion { internal-nets; };
    allow-query { internal-nets; };
    dnssec-validation auto;
    forwarders { 9.9.9.9; 1.1.1.1; };
    forward first;
};

key "tsig-prod" {
    algorithm hmac-sha256;
    secret "base64encodedkey==";
};

zone "example.internal" IN {
    type primary;                         // "master" is legacy synonym
    file "/etc/bind/zones/db.example.internal";
    allow-transfer { key "tsig-prod"; };
    also-notify { 10.10.1.54 key "tsig-prod"; };
};
```

### 8.2 Master Zone File Format (RFC 1035)
- **Comments:** Semicolon `;` to end of line.
- **Directives:** `$TTL 300`, `$ORIGIN example.internal.`.
- **Special Tokens:** `@` expands to `$ORIGIN`; any name without a trailing dot `.` has `$ORIGIN` appended automatically!

```dns
$TTL 300
$ORIGIN example.internal.
@       IN SOA  ns1.example.internal. hostmaster.example.internal. (
                2026112901 ; Serial (YYYYMMDDnn)
                3600       ; Refresh
                900        ; Retry
                604800     ; Expire
                300 )      ; Negative Cache TTL

        IN NS   ns1.example.internal.
        IN NS   ns2.example.internal.
ns1     IN A    10.10.1.53
ns2     IN A    10.10.1.54
app01   IN A    10.10.2.10
```

---

## 9. Installation and Implementation

### Debian / Ubuntu vs. RHEL-Family Comparison
| Aspect | Debian / Ubuntu | RHEL / Rocky / AlmaLinux |
| :--- | :--- | :--- |
| **Packages** | `bind9`, `bind9-utils`, `bind9-dnsutils` | `bind`, `bind-utils` |
| **Systemd Unit** | `named.service` (alias `bind9.service`) | `named.service` |
| **Service User** | `bind` | `named` |
| **Main Config** | `/etc/bind/named.conf` (includes `.options`, `.local`, `.default-zones`) | `/etc/named.conf` |
| **Zone / Working Dir** | `/var/cache/bind` (and `/etc/bind/zones`) | `/var/named` |
| **MAC Framework** | AppArmor (`/etc/apparmor.d/usr.sbin.named`) | SELinux (`named_t`, `named_zone_t`, `named_cache_t`) |

### Manual Deployment Steps (Primary Authoritative + Recursive Server)
1. **Install packages:**
   - Debian: `apt update && apt install -y bind9 bind9-utils bind9-dnsutils`
   - RHEL: `dnf install -y bind bind-utils`
2. **Create zone directory & set ownership:**
   - Debian: `mkdir -p /etc/bind/zones && chown root:bind /etc/bind/zones && chmod 750 /etc/bind/zones`
   - RHEL: Place zones in `/var/named/` with `chown root:named` and `chmod 640`, ensuring SELinux context `named_zone_t` (`restorecon -Rv /var/named`).
3. **Author `named.conf` and zone files**, ensuring `dnssec-validation auto;` and explicit `allow-recursion` ACLs.
4. **Validate before starting:** `named-checkconf -z` and `named-checkzone example.internal /path/to/zone`.
5. **Open firewall:** `nft add rule inet filter input udp dport 53 accept` (and `tcp dport 53`).
6. **Enable and start:** `systemctl enable --now named`.

---

## 10. Verification

- **Service health:** `systemctl status named` and `journalctl -u named -n 50 --no-pager`.
- **Socket binding:** `ss -tulnp | grep :53` (confirm UDP and TCP listening on expected interfaces).
- **Authoritative resolution:** `dig @127.0.0.1 app01.example.internal A` -> verify `flags: qr aa rd ra`, `status: NOERROR`, and expected `ANSWER SECTION`.
- **Reverse resolution:** `dig @127.0.0.1 -x 10.10.2.10` -> verify `PTR`.
- **DNSSEC validation:** `dig @127.0.0.1 dnssec-failed.org A` -> must return `status: SERVFAIL`; `dig @127.0.0.1 iana.org A +dnssec` -> must show `ad` flag.
- **Control channel:** `rndc status` -> shows running version, zones loaded, and recursive clients.

---

## 11. Troubleshooting

### 10-Step Engineering Diagnostic Method
1. **Verify local stub configuration:** Inspect `/etc/resolv.conf` and `/etc/nsswitch.conf`.
2. **Verify daemon liveness:** `systemctl is-active named` and `journalctl -u named`.
3. **Verify socket & port binding:** `ss -tulnp | grep 53`.
4. **Test loopback directly:** `dig @127.0.0.1 <name>` (isolates network/firewall from daemon).
5. **Test network reachability & firewall:** From client, `dig @<server-ip> <name>`; inspect `tcpdump -ni any port 53` on server.
6. **Inspect RCODE & flags:** Distinguish `REFUSED` (ACL), `NXDOMAIN` (missing record/wrong `$ORIGIN`), `SERVFAIL` (DNSSEC/upstream/lame delegation).
7. **Validate config & zone syntax:** `named-checkconf -z` and `named-checkzone`.
8. **Verify zone transfer & serials:** Compare `dig @primary <zone> SOA +short` vs `dig @secondary <zone> SOA +short`.
9. **Check system clock:** `timedatectl status` (clock skew breaks DNSSEC and TSIG).
10. **Check MAC logs:** `aa-status` / `dmesg` (AppArmor on Debian) or `ausearch -m avc -ts recent` (SELinux on RHEL).

### Common Failure Modes
- **Missing trailing dot in zone file:** Writing `ns1.example.internal` without `.` causes BIND to append `$ORIGIN`, producing `ns1.example.internal.example.internal.`.
- **Forgotten SOA serial increment:** Secondary never pulls updated records until serial is strictly greater.
- **AppArmor/SELinux denial:** Placing zone files in non-standard paths (e.g., `/etc/bind/custom/` on Debian or `/opt/zones/` on RHEL) triggers `permission denied` despite `chmod 644`.

---

## 12. Security

- **Prevent Open Resolvers (DNS Amplification):** Never allow `recursion yes;` with `allow-recursion { any; };` on internet-facing servers. Restrict recursion strictly to trusted internal ACLs.
- **Restrict Zone Transfers:** Set `allow-transfer { none; };` globally and permit only explicit secondary IPs authenticated via **TSIG (`hmac-sha256`)**.
- **Disable Version Disclosure:** Set `version "not disclosed";` in `options {}`.
- **Rate Limiting (RRL):** Configure `rate-limit { responses-per-second 10; };` on authoritative servers to mitigate reflection DDoS.
- **Least Privilege & Isolation:** Run as unprivileged `bind`/`named` user; enforce AppArmor/SELinux profiles; restrict `rndc` to `127.0.0.1` with a 256-bit HMAC key.
- **DNSSEC:** Enable `dnssec-validation auto;` on resolvers and `dnssec-policy default;` on authoritative zones.

---

## 13. Advanced Engineering

- **High Availability:**
  - **Authoritative:** Multi-primary or primary + multiple secondaries behind IP Anycast (BGP/OSPF ECMP), using `IXFR` + `NOTIFY` for sub-second convergence.
  - **Recursive:** Active-active resolver pairs announced via Anycast VIP or VRRP (`keepalived`), avoiding stateful load balancers that struggle with high-rate UDP.
- **Performance Tuning:**
  - `max-cache-size` (default 90% of RAM on dedicated hosts; tune down on shared hosts).
  - `prefetch 2 9;` refreshes hot cache entries just before TTL expiry, eliminating cache-miss latency spikes.
  - Response Policy Zones (**RPZ**) for threat-intelligence DNS sinkholing directly inside `named`.

---

## 14. Practical Laboratory (Fault-Injected)

1. **Learning Objective:** Deploy a primary and secondary BIND9 authoritative pair with forward/reverse zones, TSIG-authenticated AXFR/IXFR, and diagnose injected faults.
2. **Required Knowledge:** Linux networking, `systemd`, `ss`, `dig`.
3. **Required Environment:** Two Debian 12 or Rocky 9 VMs/containers (`ns1`: `10.10.1.53/24`, `ns2`: `10.10.1.54/24`).
4. **Topology:**
   ```
   [Client 10.10.1.10] --- (10.10.1.0/24) --- [ns1 10.10.1.53 (Primary)]
                                                  | (AXFR/IXFR + TSIG)
                                              [ns2 10.10.1.54 (Secondary)]
   ```
5. **Addressing & Naming Plan:** Domain `lab.internal.`, reverse `1.10.10.in-addr.arpa.`.
6. **Initial Conditions:** Both hosts have `bind9`/`bind` installed, firewall allows TCP/UDP 53, clocks synchronized.
7. **Tasks:**
   - Generate TSIG key (`tsig-keygen -a hmac-sha256 xfer-key`).
   - Configure `ns1` as `primary` for `lab.internal` and `1.10.10.in-addr.arpa` with `allow-transfer { key "xfer-key"; };`.
   - Configure `ns2` as `secondary` with `primaries { 10.10.1.53 key "xfer-key"; };`.
   - Add `web01 IN A 10.10.1.20` and corresponding `PTR`, increment serial, and `rndc reload`.
8. **Expected Behavior:** `ns2` receives `NOTIFY`, pulls zone via IXFR/AXFR, and answers `dig @10.10.1.54 web01.lab.internal` with `AA=1`.
9. **Verification Commands:**
   - `dig @10.10.1.53 lab.internal AXFR -k /etc/bind/xfer.key`
   - `dig @10.10.1.54 -x 10.10.1.20 +short` -> `web01.lab.internal.`
10. **Failure Scenarios (Fault Injection):**
    - *Fault A:* Edit `web01` IP on `ns1` without incrementing SOA serial.
    - *Fault B:* Omit trailing dot on `web01.lab.internal` in the `PTR` record (`20 IN PTR web01.lab.internal`).
    - *Fault C:* Mismatch TSIG secret on `ns2`.
11. **Systematic Troubleshooting Guide:** Check `journalctl -u named` on `ns2` for `TSIG` verification errors (`BADSIG`), compare `SOA` serials on `ns1` vs `ns2`, and inspect `dig -x` output for doubled `$ORIGIN`.
12. **Cleanup & Recovery:** Restore valid serial, trailing dot, and matching TSIG key; run `named-checkconf -z && rndc reload`.
13. **Further Experiments:** Configure a `view` separating `10.10.1.10` from `10.10.2.0/24`, and enable `dnssec-policy default;` on `lab.internal`.

---

## 15. Assessment

| Level | Assessment Task |
| :--- | :--- |
| **Level 1 (Recall)** | Explain the difference between `AA`, `RD`, and `RA` flags, and why `CNAME` cannot coexist with `MX` at the zone apex. |
| **Level 2 (Comprehension)** | Trace an iterative lookup for `mail.example.org` from `.` to authoritative server, identifying where glue records are required. |
| **Level 3 (Application)** | Write a valid `named.conf` snippet defining a split-horizon `view` and a TSIG-authenticated primary/secondary zone. |
| **Level 4 (Analysis)** | Given `dig` returning `SERVFAIL` with `+dnssec` and `NOERROR` with `+cd`, diagnose the root cause and verify the DS/DNSKEY chain. |
| **Level 5 (Synthesis)** | Design a multi-region Anycast authoritative + recursive DNS architecture with RPZ filtering, automated DNSSEC key rollover, and zero-downtime zone updates. |

---

## 16. References

- Mockapetris, P., **RFC 1034**: *Domain Names - Concepts and Facilities*, IETF, 1987.
- Mockapetris, P., **RFC 1035**: *Domain Names - Implementation and Specification*, IETF, 1987.
- Ohta, M., **RFC 1995**: *Incremental Zone Transfer in DNS*, IETF, 1996.
- Vixie, P., **RFC 1996**: *A Mechanism for Prompt Notification of Zone Changes (DNS NOTIFY)*, IETF, 1996.
- Andrews, M., **RFC 2308**: *Negative Caching of DNS Queries (DNS NCACHE)*, IETF, 1998.
- Arends, R., et al., **RFC 4033 / 4034 / 4035**: *DNS Security Introduction, Resource Records, and Protocol Modifications*, IETF, 2005.
- Andrews, M., **RFC 5936**: *DNS Zone Transfer Protocol (AXFR)*, IETF, 2010.
- Dupont, F., et al., **RFC 8945**: *Secret Key Transaction Authentication for DNS (TSIG)*, IETF, 2020.
- ISC BIND 9 Administrator Reference Manual: `https://bind9.readthedocs.io/`
- Linux man-pages: `dig(1)`, `named(8)`, `named.conf(5)`, `named-checkconf(8)`, `named-checkzone(8)`, `rndc(8)`.
