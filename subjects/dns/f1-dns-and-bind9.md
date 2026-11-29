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
1. **Topology coupling:** Renumbering a host's IP address breaks every client configuration, firewall rule, or application string referencing that IP.
2. **Cognitive limits:** Humans cannot reliably memorize, type, or audit hundreds of 128-bit IPv6 addresses.
3. **Administrative contention:** Centralizing all host-to-IP mappings in a single flat file (`/etc/hosts`) fails at scale due to update contention, distribution latency, and lack of delegated ownership across independent organizations.

### Why Alternatives Fail at Scale
- **Flat `HOSTS.TXT` file (ARPANET era):** Required a central authority (SRI-NIC) to maintain a single text file downloaded periodically by every host via FTP. Bandwidth, file size, and administrative bottlenecks made it unworkable once ARPANET exceeded a few thousand hosts.
- **Broadcast name resolution (NetBIOS/mDNS/LLMNR):** Only operates within a single Layer 2 broadcast domain (`224.0.0.251` / `ff02::fb` for mDNS); routers drop link-local multicast/broadcast packets, so it cannot resolve names across enterprise WANs or the internet.
- **Centralized relational database:** Introduces a single point of failure, cannot tolerate internet-scale query rates (billions of queries per second) without massive edge caching, and lacks delegated administrative boundaries.

---

## 2. History and Terminology

### Historical Evolution
- **1970s–1983 (`HOSTS.TXT`):** Maintained by Elizabeth Feinler's team at Stanford Research Institute (SRI-NIC). Every host pulled updates via FTP.
- **1983 (RFC 882 & RFC 883):** Paul Mockapetris designed DNS to replace `HOSTS.TXT` with a distributed tree of delegated zones and TTL-based caching.
- **1987 (RFC 1034 & RFC 1035):** Refined and standardized DNS concepts, message formats, and resource records—still the core specification today.
- **1984–Present (BIND):** Originally written by four UC Berkeley graduate students (Douglas Terry, Mark Painter, David Riggle, Songnian Zhou) as the *Berkeley Internet Name Domain* daemon. Now maintained by the Internet Systems Consortium (ISC) as **BIND 9**.
- **1997–2005 (DNSSEC, RFC 2065 → RFC 4033/4034/4035):** Added cryptographic origin authentication and data integrity to counter cache poisoning.

### DNS Architecture and Namespace Delegation Mechanics

Rather than memorizing isolated acronyms, investigate how the Domain Name System organizes global identity into a decentralized, fault-tolerant tree:
- **The Inverted Namespace Tree & `FQDN`**: The DNS namespace begins at the unnamed root zone denoted by a trailing dot (`.`). A Fully Qualified Domain Name (`FQDN`, e.g., `www.example.com.`) unambiguously specifies the complete path from leaf to root, preventing local search-domain ambiguity.
- **The Resolution Triangle (Stub, Recursive, Authoritative)**: A **stub resolver** (like `glibc` `libresolv` or `systemd-resolved`) sends recursive queries with the Recursion Desired bit set (`RD=1`) to an upstream **recursive resolver**. The recursive resolver traverses the hierarchy iteratively (`RD=0`), querying the root hints, Top-Level Domain (TLD) servers, and finally the **authoritative nameservers** that set the Authoritative Answer bit (`AA=1`).
- **Zones and Delegation**: A zone is a contiguous subtree of the domain space administered by a single organization. Authority is transferred to subdomains through Nameserver (`NS`) delegation records.
- **Breaking Circularity via Glue Records**: When a child zone's nameserver hostname resides inside that child zone itself (for example, nameserver `ns1.example.com` serving zone `example.com`), a recursive resolver cannot resolve the nameserver's IP without already knowing its IP! To break this fatal chicken-and-egg cycle, the parent zone (`.com`) must provide **glue records**—auxiliary `A` or `AAAA` records directly providing the IP of `ns1.example.com`.
- **Resource Records and Atomic Sets (`RR` & `RRset`)**: DNS data is stored in Resource Records (`RR`). All records sharing identical owner names, classes, and types form an atomic Resource Record Set (`RRset`). Caching is governed by Time To Live (`TTL`) counters in seconds.
- **Replication and Transport Integrity (`AXFR`, `IXFR`, `TSIG`, `EDNS0`)**: Primary and secondary nameservers synchronize zone states via Full Zone Transfers (`AXFR`, RFC 5936) or Incremental Zone Transfers (`IXFR`, RFC 1995), authenticated and tamper-proofed with shared HMAC cryptographic keys (`TSIG`, RFC 8945). Extension Mechanisms for DNS (`EDNS0`, RFC 6891) expand UDP buffer sizes beyond 512 bytes to facilitate cryptographic DNSSEC responses.

---

## 3. Fundamentals

### 3.1 The Hierarchical Namespace & Wire Encoding
DNS forms an inverted tree rooted at the nameless root label `.` (encoded as a zero-length byte `0x00` on the wire). Each node has a label up to **63 octets**, and the full domain name in wire format (including length-prefix bytes and the trailing `0x00`) cannot exceed **255 octets**.

On the wire, `www.example.com.` is not stored with ASCII dots; it is encoded as length-prefixed labels:
`[3]www[7]example[3]com[0]`

```
                      . (Root)
          /-----------+-----------\
        com          org          arpa
         |            |            |
      example       iana        in-addr
       /   \                       |
     www   mail                   192 (192.0.2.x -> 2.0.192.in-addr.arpa.)
```

### 3.2 Root Servers and TLDs
- **Root Servers:** 13 logical root server identities (`a.root-servers.net` through `m.root-servers.net`)—limited to 13 historically so the root priming response fits inside a single 512-byte UDP DNS packet. Today they are globally distributed via **IP Anycast** across hundreds of physical instances. A recursive resolver bootstraps using a **root hints** file (`named.ca` / `db.root`).
- **Top-Level Domains (TLDs):** Directly below root: generic TLDs (`.com`, `.org`, `.net`), country-code TLDs (`.uk`, `.jp`, `.id`), and infrastructure TLDs (`.arpa`).

### 3.3 Delegation and Glue Records (In-Bailiwick vs. Out-of-Bailiwick)
When `com.` delegates `example.com.` to `ns1.example.com.`, a resolver asking `com.` for `www.example.com.` receives a **referral** (`NS example.com. -> ns1.example.com.`). Because `ns1.example.com.` is **in-bailiwick** (its name lies inside `example.com.`), the resolver cannot resolve `ns1.example.com.` without already knowing its IP—a circular dependency. The `com.` zone therefore includes a **glue record** (`ns1.example.com. IN A 192.0.2.53`) in the `ADDITIONAL` section of the referral. If `example.com.` instead used `ns1.cloudflare.net.` (**out-of-bailiwick**), no glue is needed in `.com` because the resolver can resolve `.net` independently.

### 3.4 Forward vs. Reverse Zones
- **Forward Zones:** Map names to addresses/metadata (e.g., `example.com.`).
- **Reverse Zones:** Map IP addresses back to names using `PTR` records:
  - **IPv4 (`in-addr.arpa`):** Octets are reversed so network hierarchy goes from least-specific (left of `.in-addr.arpa`) to most-specific. `192.0.2.10` becomes `10.2.0.192.in-addr.arpa.`.
  - **IPv6 (`ip6.arpa`, RFC 3596):** Nibbles (4-bit hex digits) of the full 128-bit expanded address are reversed. `2001:db8::1` (`2001:0db8:0000:0000:0000:0000:0000:0001`) becomes `1.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.8.b.d.0.1.0.0.2.ip6.arpa.`.

### 3.5 Core Resource Records (RRs)
Every RR has the tuple `(Owner Name, TTL, Class, Type, RDATA)`. Class is almost universally `IN` (Internet).

| Type | Code | Purpose & Wire Semantics |
| :--- | :--- | :--- |
| **SOA** | 6 | Start of Authority: primary NS (`MNAME`), contact email (`RNAME` where first `.` = `@`), `serial`, `refresh`, `retry`, `expire`, `minimum` (negative cache TTL). |
| **NS** | 2 | Authoritative nameserver hostname for a zone or delegation point. |
| **A** | 1 | 32-bit IPv4 address. |
| **AAAA** | 28 | 128-bit IPv6 address. |
| **PTR** | 12 | Pointer to canonical hostname (used in reverse DNS). |
| **CNAME** | 5 | Canonical Name alias. **Strict Rule (RFC 1034 §3.6.2):** A `CNAME` owner name cannot coexist with any other RRset (except DNSSEC `RRSIG`/`NSEC`) at the same node. Therefore, you cannot put a `CNAME` at the zone apex (`example.com.`), because the apex always has `SOA` and `NS` records. |
| **MX** | 15 | Mail Exchanger: 16-bit preference (lower = higher priority) + target hostname (must point to `A`/`AAAA`, never `CNAME`). |
| **TXT** | 16 | Arbitrary text strings (SPF, DKIM, DMARC, domain verification). Strings >255 bytes are split into multiple quoted chunks concatenated by the receiver. |
| **SRV** | 33 | Service locator (RFC 2782): `_service._proto.name` -> `priority weight port target`. |

### 3.6 Caching, TTL, and Negative Caching
- **Positive Caching:** Resolvers cache returned RRsets for `TTL` seconds, decrementing the TTL on each subsequent response to clients until it hits `0` and is evicted.
- **Negative Caching (RFC 2308):** `NXDOMAIN` (non-existent domain) and `NODATA` (name exists, requested type does not) are cached using the **minimum** of the zone SOA's `MINIMUM` field and the SOA record's own TTL. Without negative caching, typos or misconfigured apps would flood root and TLD servers with uncacheable queries.

---

## 4. Architecture

### 4.1 Resolution Flow: Stub vs. Recursive vs. Authoritative
Notice the **Recursion Desired (`RD`)** bit in the diagram below: the stub sends `RD=1` (asking the recursive server to do all the work), whereas the recursive server sends `RD=0` (iterative queries) to Root, TLD, and Authoritative servers.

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
BIND9 runs as a single multi-threaded daemon (`named`) with four primary subsystems:
- **Network Manager (`isc_nm`):** Asynchronous event-driven UDP/TCP/DoT/DoH socket I/O using worker threads pinned per CPU core (`-n` threads).
- **Task & Query Engine:** State machine managing recursive resolution, forwarding, QNAME minimization, and authoritative lookups.
- **Zone Database (`dns_db`):** In-memory red-black tree (RBT) storing loaded authoritative zones and the resolver cache, enabling $O(\log N)$ longest-prefix/exact-label lookups.
- **Control Channel (`rndc`):** Authenticated TCP (`127.0.0.1:953`) management interface using HMAC-SHA256 for reloading zones, flushing cache, toggling query logging, and dumping stats without restarting `named`.

### 4.3 Forwarding vs. Recursion
- **Full Recursion:** `named` queries Root -> TLD -> Authoritative directly. Best for independence and DNSSEC accuracy, provided outbound UDP/TCP 53 is open.
- **Forwarding (`forwarders`):** `named` delegates resolution to upstream recursive resolvers (e.g., corporate DNS or `9.9.9.9`):
  - `forward first` (default): Tries forwarders; falls back to iterative recursion if they fail or time out.
  - `forward only`: Fails immediately (`SERVFAIL`) if forwarders do not respond—required in air-gapped DMZs where direct root access is firewalled.

### 4.4 Split-Horizon DNS (Views)
BIND9 `view` blocks present different zone data for the same domain depending on `match-clients` ACLs (e.g., returning RFC 1918 private IPs `10.10.2.10` to internal subnets and public IPs `203.0.113.10` to external clients). **Architectural constraint:** Once any `view` is defined in `named.conf`, *every* `zone` statement must reside inside a `view` (including root hints and localhost zones), and `view` blocks are evaluated top-to-bottom (first match wins).

---

## 5. Internal Mechanisms

### 5.1 DNS Packet Format (RFC 1035 Section 4.1)
DNS uses UDP port 53 (standard queries; 512-byte limit without EDNS0) and falls back to TCP port 53 when the `TC` (Truncated) bit is set, or for zone transfers (`AXFR`/`IXFR`).

```
 0  1  2  3  4  5  6  7  8  9 10 11 12 13 14 15
+--+--+--+--+--+--+--+--+--+--+--+--+--+--+--+--+
|                      ID                       |  Transaction ID (16-bit)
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

- **Key Flags:** `QR` (0=Query, 1=Response), `AA` (Authoritative Answer), `TC` (Truncated — client must retry over TCP), `RD` (Recursion Desired), `RA` (Recursion Available), `AD` (Authentic Data — DNSSEC validated by resolver), `CD` (Checking Disabled — bypass DNSSEC validation).
- **Key RCODEs:** `0` (`NOERROR`), `1` (`FORMERR` — malformed packet), `2` (`SERVFAIL` — upstream/DNSSEC/lame failure), `3` (`NXDOMAIN` — name does not exist), `5` (`REFUSED` — policy/ACL block).

### 5.2 Zone Transfers (AXFR / IXFR) and NOTIFY
1. When a primary updates a zone, it increments the SOA `serial` (conventionally `YYYYMMDDnn`, e.g., `2026112901`) and sends a `DNS NOTIFY` (RFC 1996) UDP packet to secondaries.
2. Secondaries check the SOA serial. If the primary's serial is strictly greater (using RFC 1982 serial number arithmetic), they initiate a TCP/53 connection:
   - **IXFR (RFC 1995):** Requests only deltas since the secondary's current serial (requires journal `.jnl` files on the primary).
   - **AXFR (RFC 5936):** Transfers the entire zone if IXFR is unsupported or serial history is unavailable.
3. **TSIG (RFC 8945):** Appends a `TSIG` pseudo-RR in the `ADDITIONAL` section containing an HMAC-SHA256 digest over the message + timestamp (±300s replay window), authenticating both primary and secondary.

### 5.3 DNSSEC Chain of Trust
DNSSEC provides **origin authentication** and **data integrity** (not confidentiality) using public-key signatures:
- **RRSIG:** Cryptographic signature over an RRset, carrying inception and expiration timestamps.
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
- **Stub resolution on Linux:** Applications call `getaddrinfo()` in `glibc`, which reads `/etc/nsswitch.conf` (`hosts: files dns ...`). If `dns` is reached, `libresolv` reads `/etc/resolv.conf` (`nameserver` directives) or queries `systemd-resolved` (`127.0.0.53`). Note that `glibc` `libresolv` only reads `/etc/resolv.conf` up to 3 `nameserver` lines and defaults to 5-second timeouts per server.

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

## 7. Command-Line Interface

### Quick Reference (13-Dimension Summary)

#### `dig` (Domain Information Groper)
1. **Binary identity:** `/usr/bin/dig` — package `dnsutils` / `bind9-dnsutils` (Debian/Ubuntu), `bind-utils` (RHEL-family).
2. **Purpose & problem solved:** Constructs raw DNS queries, sends them to specified nameservers, and displays complete protocol sections (`HEADER`, `OPT PSEUDOSECTION`, `QUESTION`, `ANSWER`, `AUTHORITY`, `ADDITIONAL`) for debugging.
3. **Syntax grammar:** `dig [@server] [-b address] [-p port] [-t type] [-x addr] [+queryopt...] [name] [type] [class]`
4. **Options & modifiers:** `@server`, `+trace`, `+dnssec`, `+short`, `+tcp` / `+notcp`, `-x <ip>`.
5. **Input:** CLI arguments, `/etc/resolv.conf` (if `@server` omitted), `~/.digrc` (default flags).
6. **Output:** `stdout` formatted DNS message dump; `stderr` for network/socket errors.
7. **Side effects:** Stateless; sends network packets only (no local state mutation).
8. **Permissions:** Unprivileged user (uses ephemeral source port).
9. **Exit status:** `0` = query completed (even if `NXDOMAIN` or `SERVFAIL`!); `1` = usage error; `8` = couldn't open batch file; `9` = no reply from server; `10` = internal error.
10. **Verification:** Cross-check with `tcpdump -ni any port 53` to verify exact wire packets.
11. **Error diagnosis:** `connection timed out` -> firewall/daemon down; `SERVFAIL` -> broken DNSSEC/upstream; `NXDOMAIN` -> missing record.
12. **Discovery:** `man 1 dig`, `dig -h`, `apropos dns`.
13. **Distribution/version notes:** BIND 9.16+ defaults to EDNS0 buffer size 1232 bytes (`+bufsize=1232`) to avoid IPv6/UDP fragmentation (DNS Flag Day 2020).

#### `named-checkconf` & `named-checkzone`
1. **Binary identity:** `/usr/sbin/named-checkconf` & `/usr/sbin/named-checkzone` (or `/usr/bin/`) — `bind9-utils` (Debian), `bind-utils` (RHEL).
2. **Purpose & problem solved:** Validate `named.conf` syntax/semantics (`named-checkconf`) and RFC 1035 zone file records/semantics (`named-checkzone`) offline before reloading `named`.
3. **Syntax grammar:** `named-checkconf [-chjlvz] [-t dir] [file]` | `named-checkzone [-dq] [-i mode] [-D] zonename filename`
4. **Options & modifiers:** `-z` (check primary zones), `-p` (print canonical config), `-x` (obscure TSIG secrets), `-D` (dump canonical zone), `-i full` (deep integrity checks).
5. **Input:** `/etc/bind/named.conf` (Debian) or `/etc/named.conf` (RHEL), or explicit file paths.
6. **Output:** Silent on success (`named-checkconf`) or `OK` with serial (`named-checkzone`); `filename:line:` diagnostics on error.
7. **Side effects:** Read-only.
8. **Permissions:** Read access to configs, keys, and zone files.
9. **Exit status:** `0` = valid; `1` = syntax or semantic error.
10. **Verification:** Run before every `rndc reload` or `systemctl restart named`.
11. **Error diagnosis:** `missing ';' before '}'` -> missing statement terminator; `out of zone data` -> wrong `$ORIGIN` or missing trailing dot.
12. **Discovery:** `man 8 named-checkconf`, `man 8 named-checkzone`.
13. **Distribution/version notes:** Default `named.conf` path differs between Debian (`/etc/bind/named.conf`) and RHEL (`/etc/named.conf`).

---

### Deep Command Pedagogy (10-Part Analysis)

#### 7.1 `dig` — Protocol-Level DNS Query & Diagnostic Tool

**A. Problem & Motivation**  
High-level tools like `ping` or `curl` hide DNS resolution behind `glibc`'s `getaddrinfo()`, which collapses all failures into `Name or service not known`, hides TTLs, masks which nameserver answered, and conceals DNSSEC/referral metadata. When diagnosing whether a failure is due to a stale cache, a missing glue record, a firewall blocking UDP/53, or a broken DNSSEC signature, engineers need a tool that speaks raw DNS wire protocol and prints every header flag and section verbatim.

**B. Command Identity**  
`/usr/bin/dig` (part of ISC BIND utilities: `bind9-dnsutils` on Debian/Ubuntu, `bind-utils` on RHEL/Rocky/AlmaLinux).

**C. Syntax Grammar**  
```
dig [@server] [-b address] [-p port] [-k keyfile] [-x addr] [+queryopt...] [name] [type] [class]
```

**D. Token-by-Token Explanation**  
Consider the diagnostic command:
```bash
dig @10.0.1.10 +dnssec +tcp www.nusantara.id A
```
- `dig`: Invokes the DNS query client.
- `@10.0.1.10`: **Target nameserver.** Directs the query to `10.0.1.10` instead of reading `/etc/resolv.conf`. *If omitted:* `dig` queries the first reachable `nameserver` in `/etc/resolv.conf` (often `127.0.0.53` on systemd-resolved hosts), which prevents you from testing a specific authoritative or remote resolver directly.
- `+dnssec`: **EDNS0 `DO` (DNSSEC OK) bit.** Instructs `dig` to include an `OPT` pseudo-record with `DO=1`, asking the server to return `RRSIG` and `NSEC`/`NSEC3` records alongside the answer, and allowing a validating resolver to set the `AD` (Authentic Data) flag. *If omitted:* The server strips DNSSEC records from the response (even if the zone is signed), making it impossible to see `RRSIG` timestamps or diagnose validation.
- `+tcp`: **Transport override.** Forces the query over TCP port 53 instead of UDP port 53. *If omitted:* `dig` uses UDP port 53 by default and only retries over TCP if the server sets the `TC=1` (Truncated) flag. Use `+tcp` to isolate UDP fragmentation/firewall issues or test `AXFR`.
- `www.nusantara.id`: **QNAME (Query Name).** The domain name being queried. Note that `dig` automatically appends the root `.` if omitted (unless `+search` is specified).
- `A`: **QTYPE (Query Type).** Requests the IPv4 address record. *If omitted:* `dig` defaults to `A` (unless `-x` is used, which defaults to `PTR`).

**E. Engineering Decision Analysis: Authoritative vs. Recursive Probing**  
- **Querying an Authoritative Server (`dig @ns1.example.com www.example.com A`):** Use when you need to verify the *canonical source of truth* (look for `aa` in `flags:`). Notice `ra` (Recursion Available) will usually be absent.
- **Querying a Recursive Resolver (`dig @10.0.1.10 www.example.com A`):** Use when testing what *clients actually experience* (caching, TTL countdown, DNSSEC validation `ad` flag).
- **`+trace` vs. direct `@server`:** `+trace` forces `dig` itself to act as an iterative resolver starting from your local root hints, printing every referral hop (`Root -> TLD -> Auth`). Use `+trace` to find *where* in the delegation chain a referral or DS record breaks.

**F. Input/Output Semantics**  
- **Input:** CLI arguments, `~/.digrc` (persistent default options), `/etc/resolv.conf` (fallback server list).
- **Output (`stdout`):**
  - `HEADER`: `opcode`, `status` (`NOERROR`, `NXDOMAIN`, `SERVFAIL`, `REFUSED`), `id`, `flags` (`qr aa tc rd ra ad cd`).
  - `OPT PSEUDOSECTION`: EDNS version, `flags: do`, UDP payload size (`udp: 1232`).
  - `ANSWER` / `AUTHORITY` / `ADDITIONAL` sections.
  - Footer: `Query time`, `SERVER` IP#port, `MSG SIZE rcvd`.
- **Exit Codes:** `0` means a DNS reply was received—**even if `status: SERVFAIL` or `NXDOMAIN`!** Scripts must parse output rather than relying solely on `$? == 0`. `9` indicates no reply (timeout/network unreachable).

**G. Reproducible Execution & Observation**  
```bash
$ dig @1.1.1.1 +dnssec +tcp iana.org A
; <<>> DiG 9.18.28 <<>> @1.1.1.1 +dnssec +tcp iana.org A
;; ->>HEADER<<- opcode: QUERY, status: NOERROR, id: 48210
;; flags: qr rd ra ad; QUERY: 1, ANSWER: 2, AUTHORITY: 0, ADDITIONAL: 1

;; OPT PSEUDOSECTION:
; EDNS: version: 0, flags: do; udp: 1232
;; QUESTION SECTION:
;iana.org.                      IN      A

;; ANSWER SECTION:
iana.org.               300     IN      A       192.0.43.8
iana.org.               300     IN      RRSIG   A 13 2 300 20261215000000 ...
```
Observe `flags: qr rd ra ad` (`ad` confirms DNSSEC validated) and the `RRSIG` record returned because `+dnssec` set `flags: do`.

**H. Variations & Counterexamples**  
- **Scripting:** `dig +short www.nusantara.id A` (prints only the IP; omit headers).
- **Reverse lookup:** `dig -x 192.0.43.8 +short` (automatically reverses octets to `8.43.0.192.in-addr.arpa.` and sets QTYPE=`PTR`).
- **Bypassing DNSSEC to prove a DNSSEC fault:** `dig @10.0.1.10 broken-dnssec.example A +cd`. If `+cd` returns `NOERROR` while normal query returns `SERVFAIL`, the failure is 100% a DNSSEC validation error.
- **Counterexample (common mistake):** `dig @10.0.1.10 www.nusantara.id +short` when debugging—`+short` hides `SERVFAIL`/`NXDOMAIN` and `AA`/`AD` flags, making an empty output ambiguous!

**I. Verification & Troubleshooting**  
If `dig` returns `;; connection timed out; no servers could be reached` (exit `9`), verify with `ss -tulnp | grep :53` on the server and `tcpdump -ni any port 53` to see if UDP/53 packets arrive or are dropped by `nftables`.

**J. Discovery & Transfer**  
`man 1 dig` | `dig -h` (lists all `+` query options). The same flag philosophy (`@server`, `+short`) transfers to `kdig` (Knot DNS) and `drill` (ldns).

---

#### 7.2 `named-checkconf` — BIND9 Configuration Validator

**A. Problem & Motivation**  
A single missing semicolon `;` or misplaced brace `}` in `named.conf` or any of its `include`d files will cause `named` to abort on startup—taking down DNS for the entire subnet. `named-checkconf` runs BIND9's exact internal parser offline so operators catch errors before touching the running daemon.

**B. Command Identity**  
`/usr/sbin/named-checkconf` (or `/usr/bin/named-checkconf`), part of `bind9-utils` (Debian) / `bind-utils` (RHEL).

**C. Syntax Grammar**  
```
named-checkconf [-chjlvxz] [-t directory] [filename]
```

**D. Token-by-Token Explanation**  
```bash
named-checkconf -z -p -x /etc/bind/named.conf
```
- `named-checkconf`: Invokes the configuration parser.
- `-z`: **Zone loading check.** Without `-z`, `named-checkconf` *only* validates `named.conf` syntax and completely ignores errors inside your zone files! With `-z`, it loads and validates every `primary`/`master` zone referenced in `named.conf`.
- `-p`: **Print canonical configuration.** Dumps the flattened configuration (including all `include`d files) to `stdout` with comments stripped. *If omitted:* The command is completely silent on success (exit `0`).
- `-x`: **Obscure secrets.** Replaces TSIG `secret "..."` strings with `"?"` when used with `-p`, safe for sharing configs in bug reports or tickets.
- `/etc/bind/named.conf`: Explicit config path. *If omitted:* Uses the distro-compiled default (`/etc/bind/named.conf` on Debian, `/etc/named.conf` on RHEL).

**E. Engineering Decision Analysis**  
Always run `named-checkconf -z` before `systemctl restart named` or `rndc reload`. While `rndc reload` protects a running daemon by keeping the old config in memory on syntax error, a subsequent reboot or `systemctl restart` will fail-closed if a broken file was left on disk.

**F. Input/Output Semantics**  
- **Output:** Silent on success (unless `-p` is given); prints `filename:line: error` to `stdout`/`stderr` on failure.
- **Exit Codes:** `0` = valid; `1` = syntax or semantic error.

**G. Reproducible Execution & Observation**  
```bash
$ sudo named-checkconf -z /etc/bind/named.conf
zone example.internal/IN: loaded serial 2026112901
```

**H. Variations & Counterexamples**  
- `named-checkconf -t /var/named/chroot /etc/named.conf` (validates inside a chroot jail).
- **Counterexample:** Running `named-checkconf` *without* `-z`, seeing exit code `0`, restarting `named`, and having a zone fail to load due to a bad SOA record in the zone file.

**I. Verification & Troubleshooting**  
`missing ';' before '}'` almost always means the *previous* line or closing brace is missing its trailing `;`.

**J. Discovery & Transfer**  
`man 8 named-checkconf`. Equivalent pre-flight validators in other daemons: `nginx -t`, `sshd -t`, `kea-dhcp4 -t`.

---

#### 7.3 `named-checkzone` — RFC 1035 Zone File Validator

**A. Problem & Motivation**  
Zone files have subtle semantic traps—missing trailing dots, `CNAME` coexisting with `MX`, or `MX` pointing to a `CNAME`—that `named-checkconf` without `-z` cannot see, and that may only affect one zone. `named-checkzone` validates a single zone file in isolation before you even reference it in `named.conf`.

**B. Command Identity**  
`/usr/sbin/named-checkzone` (or `/usr/bin/named-checkzone`), part of `bind9-utils` / `bind-utils`.

**C. Syntax Grammar**  
```
named-checkzone [-d] [-D] [-i mode] [-k mode] [-m mode] [-n mode] zonename filename
```

**D. Token-by-Token Explanation**  
```bash
named-checkzone -i full -D example.internal /etc/bind/zones/db.example.internal
```
- `-i full`: **Integrity check mode.** Performs post-load cross-record checks (e.g., verifying that every `NS` and `MX` target inside the zone actually has a corresponding `A`/`AAAA` record, and not a `CNAME`). *If omitted:* Defaults to `full` in modern BIND, or `local` in older versions.
- `-D`: **Dump canonical zone.** Prints the fully expanded zone (with `$ORIGIN` appended to every relative name!) to `stdout`. This is the single best way to spot a missing trailing dot! *If omitted:* Only prints `OK` and the SOA serial.
- `example.internal`: **Zone name (`$ORIGIN` seed).** Mandatory positional argument because zone files often use `@` and relative names; `named-checkzone` needs to know what `$ORIGIN` to substitute.
- `/etc/bind/zones/db.example.internal`: Path to the zone file on disk.

**E. Engineering Decision Analysis**  
Use `named-checkzone -D` whenever authoring a new zone or editing `PTR` records. Seeing `web01.example.internal.example.internal.` in the `-D` dump immediately reveals a missing trailing dot before it ever reaches production.

**F. Input/Output Semantics**  
- **Output:** `zone example.internal/IN: loaded serial 2026112901` + `OK` on `stdout` (plus expanded records if `-D`).
- **Exit Codes:** `0` = valid; `1` = error.

**G. Reproducible Execution & Observation**  
```bash
$ named-checkzone example.internal /etc/bind/zones/db.example.internal
zone example.internal/IN: loaded serial 2026112901
OK
```

**H. Variations & Counterexamples**  
- `named-checkzone -i none ...` skips `NS`/`MX` target existence checks (useful for partial/split-horizon zones where targets live elsewhere).

**I. Verification & Troubleshooting**  
`dns_master_load: ... ignoring out-of-zone data (foo.other.com)` -> you specified the wrong `zonename` argument or forgot `$ORIGIN`.

**J. Discovery & Transfer**  
`man 8 named-checkzone` (symlinked as `named-compilezone` when converting between text and raw binary zone formats).

---

## 8. Configuration Language

BIND9 uses **two completely distinct configuration languages**: `named.conf` (daemon policy) and RFC 1035 Master Zone Files (DNS data). Confusing their comment characters or terminators is a classic beginner error.

### 8.1 `named.conf` Grammar (Character & Semantic Level)
- **Parser & Reload:** `named` reads `/etc/bind/named.conf` (Debian) or `/etc/named.conf` (RHEL) at startup and on `rndc reload` / `SIGHUP`.
- **Character-Level Lexical Rules:**
  - `{` and `}`: Delimit block scopes (`options { ... };`, `acl "name" { ... };`, `zone "name" IN { ... };`).
  - `;`: **Mandatory statement terminator.** Every directive *and* every closing brace `}` must be followed by `;`. Omitting `;` after `}` is the #1 syntax error.
  - Comments: Supports three styles: `// C++ single-line`, `# shell single-line`, and `/* C multi-line */`. (**Never** use `;` for comments in `named.conf`!)
  - Data types: Quoted strings (`"/var/cache/bind"`), IPv4/IPv6 addresses, CIDR prefixes (`10.10.0.0/16`), booleans (`yes`/`no`, `true`/`false`), durations (`1h`, `300`), built-in ACLs (`any`, `none`, `localhost`, `localnets`).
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

#### Semantic Deep Dive: `recursion yes;`, Amplification Risk, and ACL Interaction
1. **What `recursion yes;` actually does:** It enables `named`'s iterative query engine and cache for clients. If `recursion no;` is set, `named` behaves purely as an authoritative server: for any non-local domain, it refuses to recurse and either returns `REFUSED` or a root referral.
2. **Why open recursion is a DDoS amplification risk:** If `recursion yes;` is combined with `allow-recursion { any; };` (or omitted `allow-recursion`, which defaults to `{ localnets; localhost; }` in modern BIND, though older configs had `{ any; }`) on an internet-facing host, any attacker can send a small 60-byte UDP query (`ANY` or `DNSKEY`) with a **spoofed source IP** (the victim's IP). Your server dutifully resolves it and blasts a 1,200–4,000 byte response at the victim (20x–60x amplification).
3. **How ACLs interact (`allow-query` vs. `allow-recursion` vs. `allow-query-cache`):**
   - `allow-query`: Controls who can ask *anything* (both authoritative zones and cached/recursive data).
   - `allow-recursion`: Controls who can trigger iterative resolution.
   - `allow-query-cache`: Controls who can read the resolver's cache. By default in BIND 9, `allow-query-cache` inherits from `allow-recursion` if set. If you host public authoritative zones *and* internal recursion on the same server, set `allow-query { any; };` globally (or per-zone) and `allow-recursion { internal-nets; };` so external clients can query your authoritative zones without being able to abuse your recursive cache.

### 8.2 RFC 1035 Master Zone File Format (Character & Semantic Level)
- **Character-Level Lexical Rules:**
  - `;` (Semicolon): **Comment character** to end of line (opposite of `named.conf`!).
  - `.` (Trailing dot): Marks an **absolute FQDN**. Any domain name *without* a trailing dot is **relative**—BIND automatically appends the current `$ORIGIN`! (e.g., `ns1` becomes `ns1.example.internal.`, while `ns1.example.internal` without a trailing dot becomes `ns1.example.internal.example.internal.`!).
  - `@` (At-sign): Expands literally to the current `$ORIGIN` (e.g., `example.internal.`).
  - `(` and `)`: **Parentheses** allow a single Resource Record (most commonly `SOA` or long `TXT`/`DNSKEY`) to span multiple lines; newlines inside `(...)` are treated as whitespace.
  - **Leading whitespace** (space or tab) at the start of a record line: Inherits the **owner name** from the previous record line.
  - `$TTL <seconds>`: Sets the default TTL for all subsequent records that omit an explicit TTL.
  - `$ORIGIN <fqdn>`: Sets the base domain appended to relative names and substituted for `@`. Defaults to the zone name in `named.conf` if omitted.

```dns
$TTL 300
$ORIGIN example.internal.
@       IN SOA  ns1.example.internal. hostmaster.example.internal. (
                2026112901 ; Serial (YYYYMMDDnn) — must increment on every edit!
                3600       ; Refresh (how often secondary polls SOA)
                900        ; Retry (retry interval if refresh fails)
                604800     ; Expire (secondary stops answering if primary unreachable)
                300 )      ; Minimum (RFC 2308 negative cache TTL)

        IN NS   ns1.example.internal.   ; Leading whitespace inherits '@'
        IN NS   ns2.example.internal.
ns1     IN A    10.10.1.53              ; Relative name -> ns1.example.internal.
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
   - Debian: `mkdir -p /etc/bind/zones && chown root:bind /etc/bind/zones && chmod 750 /etc/bind/zones` (Note: AppArmor permits reading `/etc/bind/**` and writing `/var/cache/bind/**`).
   - RHEL: Place zones in `/var/named/` with `chown root:named` and `chmod 640`, ensuring SELinux context `named_zone_t` (`restorecon -Rv /var/named`). If `named` acts as a secondary writing zone files, verify `setsebool -P named_write_master_zones 1` if needed or place secondary zones in `/var/named/slaves/` (`named_cache_t`).
3. **Author `named.conf` and zone files**, ensuring `dnssec-validation auto;` and explicit `allow-recursion` ACLs.
4. **Validate before starting:**
   ```bash
   named-checkconf -z
   named-checkzone example.internal /etc/bind/zones/db.example.internal
   ```
5. **Open firewall:**
   ```bash
   nft add rule inet filter input udp dport 53 accept
   nft add rule inet filter input tcp dport 53 accept
   ```
6. **Enable and start:** `systemctl enable --now named`.

---

## 10. Verification

1. **Service health:** `systemctl status named` and `journalctl -u named -n 50 --no-pager` (confirm `running` and `all zones loaded`).
2. **Socket binding:** `ss -tulnp | grep :53` (confirm both `udp` and `tcp` listeners on expected interfaces, not just `127.0.0.1` if serving LAN).
3. **Authoritative resolution:** `dig @127.0.0.1 app01.example.internal A` -> verify `flags: qr aa rd ra`, `status: NOERROR`, and `10.10.2.10` in `ANSWER SECTION`.
4. **Reverse resolution:** `dig @127.0.0.1 -x 10.10.2.10` -> verify `PTR` record returns `app01.example.internal.`.
5. **DNSSEC validation:**
   - `dig @127.0.0.1 dnssec-failed.org A` -> must return `status: SERVFAIL` (proves broken signatures are rejected).
   - `dig @127.0.0.1 iana.org A +dnssec` -> must show `ad` in `flags:` (proves valid signatures are authenticated).
6. **Control channel:** `rndc status` -> shows running version, number of zones loaded, and active recursive clients.

---

## 11. Troubleshooting

### 10-Step Engineering Diagnostic Method
1. **Verify local stub configuration:** Inspect `/etc/resolv.conf` and `/etc/nsswitch.conf` (`hosts: files dns`).
2. **Verify daemon liveness:** `systemctl is-active named` and `journalctl -u named -n 50`.
3. **Verify socket & port binding:** `ss -tulnp | grep :53` (check if `systemd-resolved` on `127.0.0.53` is conflicting or if `listen-on` missed the NIC IP).
4. **Test loopback directly:** `dig @127.0.0.1 <name>` (isolates network/firewall from daemon).
5. **Test network reachability & firewall:** From client, `dig @<server-ip> <name>`; inspect `tcpdump -ni any port 53` on server to confirm packets arrive and replies leave.
6. **Inspect RCODE & flags:** Distinguish `REFUSED` (ACL blocked), `NXDOMAIN` (missing record/wrong `$ORIGIN`), `SERVFAIL` (DNSSEC/upstream/lame delegation).
7. **Validate config & zone syntax:** `named-checkconf -z` and `named-checkzone -D <zone> <file>`.
8. **Verify zone transfer & serials:** Compare `dig @primary <zone> SOA +short` vs `dig @secondary <zone> SOA +short`.
9. **Check system clock:** `timedatectl status` (clock skew >300s breaks TSIG; larger skew breaks DNSSEC `RRSIG`).
10. **Check MAC logs:** `aa-status` / `dmesg | grep apparmor` (Debian) or `ausearch -m avc -ts recent` (RHEL).

### Common Failure Modes
- **Missing trailing dot in zone file:** Writing `ns1.example.internal` without `.` causes BIND to append `$ORIGIN`, producing `ns1.example.internal.example.internal.`.
- **Forgotten SOA serial increment:** Secondary never pulls updated records until serial is strictly greater than its current serial.
- **AppArmor/SELinux denial:** Placing zone files in non-standard paths (e.g., `/etc/bind/custom/` or `/opt/zones/`) triggers `permission denied` in `journalctl` despite `chmod 644`.

---

## 12. Security

- **Prevent Open Resolvers (DNS Amplification):** Never allow `recursion yes;` with `allow-recursion { any; };` on internet-facing servers. Restrict recursion strictly to trusted internal ACLs, or separate authoritative and recursive roles onto distinct servers/IPs.
- **Restrict Zone Transfers:** Set `allow-transfer { none; };` globally in `options {}` and permit only explicit secondary IPs authenticated via **TSIG (`hmac-sha256`)** per zone.
- **Disable Version Disclosure:** Set `version "not disclosed";` in `options {}` to prevent fingerprinting via `dig @server version.bind CHAOS TXT`.
- **Rate Limiting (RRL):** Configure `rate-limit { responses-per-second 10; };` on authoritative servers to mitigate reflection DDoS.
- **Least Privilege & Isolation:** Run as unprivileged `bind`/`named` user; enforce AppArmor/SELinux profiles; restrict `rndc` to `127.0.0.1` with a 256-bit HMAC key (`chmod 640 /etc/bind/rndc.key`).
- **DNSSEC:** Enable `dnssec-validation auto;` on resolvers and `dnssec-policy default;` on authoritative zones.

---

## 13. Advanced Engineering

- **High Availability:**
  - **Authoritative:** Hidden primary + multiple public secondaries behind **IP Anycast** (BGP/OSPF ECMP), using `IXFR` + `NOTIFY` for sub-second convergence.
  - **Recursive:** Active-active resolver pairs announced via Anycast VIP or VRRP (`keepalived`), avoiding stateful load balancers that exhaust conntrack tables under high-rate UDP.
- **Performance Tuning:**
  - `max-cache-size` (default 90% of RAM on dedicated hosts; tune down e.g. `512M` on shared hosts to prevent OOM).
  - `prefetch 2 9;` refreshes hot cache entries when remaining TTL drops below 10% (for TTLs >= 9s), eliminating cache-miss tail-latency spikes.
  - **Response Policy Zones (RPZ):** Enforce threat-intelligence DNS sinkholing (`CNAME .` for `NXDOMAIN` or redirect to a walled garden) directly inside `named` without external proxies.

---

## 14. Practical Laboratory (Fault-Injected)

1. **Learning Objective:** Deploy a primary and secondary BIND9 authoritative pair with forward/reverse zones, TSIG-authenticated AXFR/IXFR, and diagnose injected faults.
2. **Required Knowledge:** Linux networking, `systemd`, `ss`, `dig`, RFC 1035 zone syntax.
3. **Required Environment:** Two Debian 12 or Rocky 9 VMs/containers (`ns1`: `10.10.1.53/24`, `ns2`: `10.10.1.54/24`) plus a client (`10.10.1.10/24`).
4. **Topology:**
   ```
   [Client 10.10.1.10] --- (10.10.1.0/24) --- [ns1 10.10.1.53 (Primary)]
                                                  | (AXFR/IXFR + TSIG)
                                              [ns2 10.10.1.54 (Secondary)]
   ```
5. **Addressing & Naming Plan:** Domain `lab.internal.`, reverse `1.10.10.in-addr.arpa.`.
6. **Initial Conditions:** Both hosts have `bind9`/`bind` installed, firewall allows TCP/UDP 53, clocks synchronized (`chronyc tracking`).
7. **Tasks:**
   - Generate TSIG key on `ns1`: `tsig-keygen -a hmac-sha256 xfer-key > /etc/bind/xfer.key` (copy securely to `ns2`).
   - Configure `ns1` as `primary` for `lab.internal` and `1.10.10.in-addr.arpa` with `allow-transfer { key "xfer-key"; };` and `also-notify { 10.10.1.54 key "xfer-key"; };`.
   - Configure `ns2` as `secondary` with `primaries { 10.10.1.53 key "xfer-key"; };`.
   - Add `web01 IN A 10.10.1.20` and `20 IN PTR web01.lab.internal.`, increment SOA serial, validate with `named-checkconf -z`, and run `rndc reload`.
8. **Expected Behavior:** `ns2` receives `NOTIFY`, pulls the zone via IXFR/AXFR, writes the secondary file, and answers `dig @10.10.1.54 web01.lab.internal` with `flags: qr aa`.
9. **Verification Commands:**
   - `dig @10.10.1.53 lab.internal AXFR -k /etc/bind/xfer.key` (returns full zone).
   - `dig @10.10.1.54 -x 10.10.1.20 +short` -> `web01.lab.internal.`.
10. **Failure Scenarios (Fault Injection):**
    - *Fault A:* Edit `web01` IP on `ns1` without incrementing SOA serial, then `rndc reload`.
    - *Fault B:* Omit trailing dot on `web01.lab.internal` in the `PTR` record (`20 IN PTR web01.lab.internal`).
    - *Fault C:* Corrupt one character in the TSIG secret on `ns2`.
11. **Systematic Troubleshooting Guide:**
    - Check `journalctl -u named -n 30` on `ns2` for `TSIG` verification errors (`BADSIG` -> Fault C).
    - Compare `dig @10.10.1.53 lab.internal SOA +short` vs `dig @10.10.1.54 lab.internal SOA +short` (identical serials despite edit -> Fault A).
    - Run `dig @10.10.1.54 -x 10.10.1.20 +short` and observe `web01.lab.internal.1.10.10.in-addr.arpa.` (doubled `$ORIGIN` -> Fault B).
12. **Cleanup & Recovery:** Restore valid serial, trailing dot, and matching TSIG key; run `named-checkconf -z && rndc reload` on both nodes.
13. **Further Experiments:** Configure a `view` separating `10.10.1.10` from `10.10.2.0/24`, and enable `dnssec-policy default;` on `lab.internal`.

---

## 15. Assessment

| Level | Assessment Task |
| :--- | :--- |
| **Level 1 (Recall)** | Explain the difference between `AA`, `RD`, and `RA` flags, and why `CNAME` cannot coexist with `MX` at the zone apex. |
| **Level 2 (Comprehension)** | Trace an iterative lookup for `mail.example.org` from `.` to authoritative server, identifying where glue records are required. |
| **Level 3 (Application)** | Write a valid `named.conf` snippet defining a split-horizon `view` and a TSIG-authenticated primary/secondary zone, and validate it with `named-checkconf`. |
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
