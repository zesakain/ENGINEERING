# F1: Domain Name System (DNS) and BIND9

**Domain:** F — DNS, DHCP, Time Sync, Cryptography & PKI  
**Status:** Complete  
**Prerequisites:** Network addressing (IPv4/IPv6), UDP/TCP transport, systemd service management.

---

## 1. The Engineering Challenge: Enterprise Naming Indirection

In an enterprise network, services cannot rely on raw IP addresses. If your database server moves from `10.0.1.10` to `10.0.1.50`, hardcoded IP addresses across hundreds of configuration files break simultaneously.

The **Domain Name System (DNS)** solves this by providing a resilient, hierarchical naming layer. Instead of connecting to raw IPs, applications connect to hostnames such as `int-mail.nusantara.id`. The DNS server resolves the hostname to the current IP address.

Our operational mission in this lesson:
- Build an enterprise DNS server on Debian 12 at `10.0.1.10`.
- Provide authoritative forward resolution for the domain `nusantara.id`.
- Provide authoritative reverse resolution for the subnet `10.0.1.0/24`.
- Provide secure recursive resolution strictly for authorized internal subnets (`127.0.0.0/8`, `10.0.1.0/24`, `10.0.2.0/24`).
- Prevent open recursion to block DNS amplification attacks.

---

## 2. Step 1: Install BIND9 and Diagnostic Utilities

Log in to the server `10.0.1.10` and install BIND9:

```bash
sudo apt-get update && sudo apt-get install -y bind9 bind9utils dnsutils
```

### Understand the command and packages

- `sudo`: Executes the package manager with root privileges required to write to `/etc/bind` and install systemd unit files.
- `apt-get update`: Downloads the latest package indices from Debian repositories so the system retrieves verified package versions.
- `apt-get install -y`: Installs the specified packages without prompting interactively on stdin (`-y`).
- `bind9`: The core daemon package providing the `named` binary, default configuration templates, and `/lib/systemd/system/named.service`.
- `bind9utils`: Administrative utilities, specifically the syntax validators `named-checkconf` and `named-checkzone`.
- `dnsutils`: Client diagnostic tools, primarily `dig` (Domain Information Groper), `nslookup`, and `delv`.

Verify the daemon is running in its default unconfigured state:

```bash
systemctl is-active bind9
```

`is-active` queries systemd and prints `active` if the unit is running, exiting with return code 0.

---

## 3. Step 2: Configure Global Daemon Options (/etc/bind/named.conf.options)

We will configure our DNS server at `10.0.1.10`.

Open `/etc/bind/named.conf.options` in your text editor:

```bash
sudo nano /etc/bind/named.conf.options
```

Put this exact configuration into the file:

```conf
acl "internal-networks" {
    127.0.0.0/8;
    10.0.1.0/24;
    10.0.2.0/24;
};

options {
    directory "/var/cache/bind";

    listen-on port 53 {
        127.0.0.1;
        10.0.1.10;
    };

    listen-on-v6 { none; };

    recursion yes;

    allow-query {
        internal-networks;
    };

    allow-recursion {
        internal-networks;
    };

    allow-transfer { none; };

    dnssec-validation auto;
};
```

### Understand what you just configured

**First: the Access Control List (ACL)**

```conf
acl "internal-networks" {
    127.0.0.0/8;
    10.0.1.0/24;
    10.0.2.0/24;
};
```

- `acl`: Keyword declaring an Access Control List.
- `"internal-networks"`: The user-defined symbolic name given to this address collection. We reference this identifier later in our access rules.
- `{` and `}`: Delimit the list of IP networks.
- `127.0.0.0/8;`: Represents the local loopback range.
- `10.0.1.0/24;`: Represents our internal LAN (`INT`).
- `10.0.2.0/24;`: Represents our DMZ network.
- `;`: Semicolons terminate each statement and also terminate the entire block after the closing brace.
- **Key principle:** An ACL does not grant any permission by itself. It merely creates an address group that other directives reference.

**Second: the global options block**

```conf
options {
    directory "/var/cache/bind";
```

- `options`: Introduces BIND's daemon-wide operational parameters.
- `directory`: Specifies the working directory for `named`. Relative paths in zone declarations (such as slave zone dump files or secondary transfer journals) are resolved relative to this path.

**Third: listening sockets**

```conf
    listen-on port 53 {
        127.0.0.1;
        10.0.1.10;
    };

    listen-on-v6 { none; };
```

- `listen-on`: Instructs BIND which local IPv4 interface addresses should bind UDP and TCP sockets on port 53.
- `port 53`: The standard IANA port for DNS queries and zone transfers.
- `127.0.0.1;`: Binds loopback so local processes can resolve names.
- `10.0.1.10;`: Binds the server's internal network interface so LAN and DMZ hosts can reach DNS.
- `listen-on-v6 { none; };`: Disables IPv6 socket binding when the environment is pure IPv4, preventing unnecessary socket creation and error logging.

**Fourth: recursive resolution control**

```conf
    recursion yes;

    allow-recursion {
        internal-networks;
    };
```

- `recursion yes;`: Enables recursive lookup capability. When a client asks for an external domain (e.g. `debian.org`) that this server does not authoritatively host, BIND performs iterative lookups on the client's behalf.
- `allow-recursion`: Restricts who can request recursive resolution.
- `internal-networks;`: References our ACL.
- **The DNS Amplification Vulnerability:** If you set `recursion yes;` but allow any client on the Internet to recurse (`allow-recursion { any; };`), attackers send spoofed 60-byte UDP queries to your server, which returns 3,000-byte responses to the victim, turning your server into an active DDoS weapon! Restricting recursion strictly to `internal-networks` eliminates this risk.

**Fifth: query permissions**

```conf
    allow-query {
        internal-networks;
    };
```

- `allow-query`: Determines which clients are permitted to send queries to this server.
- **Distinct from recursion:** `allow-query` governs access to all records (including authoritative zones). If you host a public authoritative domain, `allow-query` would be `{ any; };` while `allow-recursion` remains restricted to `{ internal-networks; };`.

**Sixth: zone transfer security**

```conf
    allow-transfer { none; };
```

- `allow-transfer`: Controls which hosts can execute an `AXFR` (Full Zone Transfer) to download the entire contents of a DNS zone.
- `none;`: Disables zone transfers globally by default. If a secondary DNS server is added later, we grant explicit transfer rights per-zone using TSIG keys.
- **Risk of open transfer:** An unrestricted zone transfer allows anyone to dump every hostname, IP address, and internal service name in your organization.

**Seventh: DNSSEC validation**

```conf
    dnssec-validation auto;
```

- `dnssec-validation auto;`: Directs BIND to validate cryptographic signatures on external records using the built-in ICANN Root Trust Anchor (`bind.keys`), protecting internal clients against DNS cache poisoning and spoofed responses.

---

## 4. Step 3: Declare Authoritative Zones (/etc/bind/named.conf.local)

BIND must know which zones it authoritatively owns.

Open `/etc/bind/named.conf.local`:

```bash
sudo nano /etc/bind/named.conf.local
```

Put this configuration into the file:

```conf
// Forward authoritative zone for nusantara.id
zone "nusantara.id" IN {
    type primary;
    file "/etc/bind/zones/db.nusantara.id";
    allow-transfer { none; };
};

// Reverse authoritative zone for 10.0.1.0/24
zone "1.0.10.in-addr.arpa" IN {
    type primary;
    file "/etc/bind/zones/db.10.0.1";
    allow-transfer { none; };
};
```

### Understand what you just configured

- `zone "nusantara.id" IN`: Declares an authoritative domain namespace in the Internet (`IN`) class.
- `type primary;`: Declares that this nameserver is the authoritative source of truth for this zone (holds the master copy of the zone file). In older BIND configs, `type master;` was used as a synonym.
- `file "/etc/bind/zones/db.nusantara.id";`: The absolute filesystem path to the zone definition file.
- `zone "1.0.10.in-addr.arpa" IN`: Declares the reverse DNS mapping zone.
- **The Octet Reversal Rule:** In IPv4, subnet prefixes go from left to right (`10.0.1.x`), but DNS domain hierarchies go from right to left (`host.domain.tld`). To map IP addresses hierarchically, RFC 1035 reverses the octets: `10.0.1.x` becomes `1.0.10.in-addr.arpa`.

---

## 5. Step 4: Author the RFC 1035 Zone Records

Create the zone storage directory:

```bash
sudo mkdir -p /etc/bind/zones
```

Create the forward zone file `/etc/bind/zones/db.nusantara.id`:

```bash
sudo nano /etc/bind/zones/db.nusantara.id
```

Write the following records:

```dns
$TTL 300
$ORIGIN nusantara.id.
@       IN SOA  int-mail.nusantara.id. hostmaster.nusantara.id. (
                2026113001 ; Serial (YYYYMMDDnn)
                3600       ; Refresh (1 hour)
                900        ; Retry (15 minutes)
                604800     ; Expire (1 week)
                300 )      ; Minimum / Negative cache TTL (5 minutes)

; Authoritative Nameservers
        IN NS   int-mail.nusantara.id.

; Infrastructure Core A Records
int-mail    IN A    10.0.1.10
fw          IN A    10.0.1.254
web-lb      IN A    10.0.2.10
web-01      IN A    10.0.2.11
web-02      IN A    10.0.2.12
client      IN A    200.200.200.100

; Service Aliases & Endpoints
ns1         IN A    10.0.1.10
mail        IN A    10.0.1.10
www         IN A    10.0.2.10

; Mail Exchanger
@           IN MX   10 int-mail.nusantara.id.
```

Now create the reverse zone file `/etc/bind/zones/db.10.0.1`:

```bash
sudo nano /etc/bind/zones/db.10.0.1
```

Write the reverse mapping records:

```dns
$TTL 300
$ORIGIN 1.0.10.in-addr.arpa.
@       IN SOA  int-mail.nusantara.id. hostmaster.nusantara.id. (
                2026113001 ; Serial
                3600       ; Refresh
                900        ; Retry
                604800     ; Expire
                300 )      ; Minimum

; Authoritative Nameserver for reverse lookup
        IN NS   int-mail.nusantara.id.

; PTR Records (IP host octet -> FQDN)
10      IN PTR  int-mail.nusantara.id.
254     IN PTR  fw.nusantara.id.
```

### Understand what you just configured

- `$TTL 300`: Default Time To Live (5 minutes) for all records lacking an explicit TTL. Resolvers cache responses for 300 seconds before re-querying.
- `$ORIGIN nusantara.id.`: Sets the base domain appended to all unqualified names.
- **The Trailing Dot Rule:** Any domain name ending with a dot (`int-mail.nusantara.id.`) is a Fully Qualified Domain Name (FQDN). Any name without a trailing dot has `$ORIGIN` automatically appended. If you write `int-mail.nusantara.id` (no trailing dot), BIND expands it to `int-mail.nusantara.id.nusantara.id.`, causing DNS resolution failures!
- `@`: Symbol representing the current `$ORIGIN` (`nusantara.id.`).
- `SOA` (Start of Authority):
  - `int-mail.nusantara.id.`: Primary master nameserver for the zone.
  - `hostmaster.nusantara.id.`: Technical administrator email (the first `.` represents `@`, meaning `hostmaster@nusantara.id`).
  - `2026113001`: Serial number formatted as `YYYYMMDDnn`. Must be incremented whenever the zone file is edited so secondary servers detect changes.
  - `3600` (Refresh): How frequently secondary servers query the primary SOA.
  - `900` (Retry): Retry interval if primary is unresponsive.
  - `604800` (Expire): Period after which a secondary stops answering queries if primary remains unreachable.
  - `300` (Minimum): Negative caching duration (RFC 2308). Resolvers cache `NXDOMAIN` (non-existent domain) responses for 300 seconds.
- `NS`: Identifies the authoritative nameserver for the zone.
- `A`: 32-bit IPv4 address mapping.
- `PTR`: Pointer record mapping an IP octet back to its canonical FQDN.
- `MX 10`: Mail Exchanger record. Priority `10` specifies delivery preference (lower values have higher priority).

---

## 6. Step 5: Validate Configuration Before Reloading

Never restart or reload a production DNS server without validating syntax first!

### Check configuration syntax

```bash
sudo named-checkconf
```

- `sudo named-checkconf`: Parses `/etc/bind/named.conf` and all included `.options` and `.local` files.
- **Expected result:** Silent exit with status code 0. If there is a missing semicolon or unmatched brace, it prints the exact filename and line number.

### Check configuration AND zone files

```bash
sudo named-checkconf -z
```

- `-z`: Instructs `named-checkconf` to load and validate all primary zones declared in the configuration.
- **Expected output:**
  ```text
  zone nusantara.id/IN: loaded serial 2026113001
  zone 1.0.10.in-addr.arpa/IN: loaded serial 2026113001
  ```

### Verify individual zone integrity

```bash
sudo named-checkzone -i full -D nusantara.id /etc/bind/zones/db.nusantara.id
```

- `-i full`: Runs semantic integrity checks (e.g. verifying MX and NS targets have valid matching A records).
- `-D`: Dumps the canonical zone with all names fully expanded, exposing any accidental missing trailing dots.
- **Expected result:** Prints `OK` with the serial number at the end of output.

---

## 7. Step 6: Apply Configuration and Inspect Sockets

Reload the running daemon:

```bash
sudo systemctl reload bind9
```

- `systemctl reload bind9`: Sends `SIGHUP` to the running BIND master process. BIND re-reads configuration and zone files without terminating active worker threads or dropping query packets.

Verify unit status:

```bash
systemctl status bind9 --no-pager
```

Inspect active listening sockets:

```bash
sudo ss -lntup | grep ':53'
```

- `ss`: Socket statistics utility.
- `-l`: Show listening sockets only.
- `-n`: Numeric output (show port `53`, do not translate to `"domain"`).
- `-t`: Show TCP sockets.
- `-u`: Show UDP sockets.
- `-p`: Show process name and PID owning each socket.
- **Expected output:** Sockets listening on `127.0.0.1:53` and `10.0.1.10:53` for both `udp` and `tcp` under process `named`.

---

## 8. Step 7: Test Operational Behavior with dig

Run real functional queries against our nameserver at `10.0.1.10`.

### 1. Test SOA and Authoritative Flag

```bash
dig @10.0.1.10 nusantara.id SOA
```

Inspect the response:
- Verify `status: NOERROR`.
- Look for the `aa` flag in the header flags line: `flags: qr aa rd ra`. The `aa` flag proves this server is **authoritative** for `nusantara.id`.

### 2. Test Forward Host Resolution

```bash
dig @10.0.1.10 web-lb.nusantara.id A +short
```

- `+short`: Suppresses comments and header sections, printing only the answer data.
- **Expected output:** `10.0.2.10`.

### 3. Test Reverse DNS Resolution

```bash
dig @10.0.1.10 -x 10.0.1.10 +short
```

- `-x 10.0.1.10`: Automatically reverses the IPv4 address to `10.1.0.10.in-addr.arpa` and sets query type to `PTR`.
- **Expected output:** `int-mail.nusantara.id.`.

### 4. Test Recursive Resolution for External Domains

```bash
dig @10.0.1.10 example.com A
```

- Verify `status: NOERROR` and an answer section containing public IP addresses.
- Because our query originated from an authorized IP in the `internal-networks` ACL, BIND performed recursive resolution on our behalf.

---

## 9. Step 8: Break It, Diagnose It, Fix It (Failure Engineering)

To master DNS engineering, you must be able to diagnose failures under pressure.

### Failure 1: The Missing Trailing Dot Trap

**Inject the fault:** Edit `/etc/bind/zones/db.nusantara.id` and remove the trailing dot from `int-mail.nusantara.id.` on the NS record line:

```dns
        IN NS   int-mail.nusantara.id
```

**Reload and observe:**
```bash
sudo systemctl reload bind9
dig @10.0.1.10 nusantara.id NS
```

**Observable Symptom:** The NS record returns as `int-mail.nusantara.id.nusantara.id.`. External resolvers cannot reach the nameserver because the duplicate domain name does not exist.

**Diagnostic command:**
```bash
sudo named-checkzone -D nusantara.id /etc/bind/zones/db.nusantara.id | grep NS
```
The `-D` dump immediately exposes the concatenated duplicate domain.

**Fix:** Restore the trailing dot `int-mail.nusantara.id.` and reload BIND.

---

### Failure 2: Syntax Error (Missing Semicolon)

**Inject the fault:** In `/etc/bind/named.conf.options`, remove the semicolon after `recursion yes`:

```conf
    recursion yes
```

**Diagnose:**
```bash
sudo named-checkconf
```

**Observable Output:**
```text
/etc/bind/named.conf.options:15: missing ';' before 'allow-query'
```
Notice that the parser flags line 15 (the next directive) because statement termination was omitted on line 14.

**Fix:** Add the trailing semicolon `;` and verify with `named-checkconf`.

---

### Failure 3: Unauthorized Query Refusal

**Test the ACL:** Query the server specifying an unpermitted client source IP or querying from an external network outside `internal-networks`:

```bash
dig @10.0.1.10 example.com A
```

If querying from an unauthorized subnet (e.g. WAN `200.200.200.100`), BIND responds with:

```text
;; ->>HEADER<<- opcode: QUERY, status: REFUSED, id: 18294
```

**Root cause:** The client IP does not match the `allow-query` or `allow-recursion` ACL. The server refuses to recurse, protecting against open recursion.

---

## 10. Practical Mastery Challenge & Acceptance Criteria

To complete this subject, implement the following requirements independently:

1. Add a mail exchanger backup record pointing to `mail-backup.nusantara.id` with priority `20` and IP `10.0.1.20`.
2. Configure reverse DNS for `10.0.1.20` mapping to `mail-backup.nusantara.id.`.
3. Add a TXT record for SPF email authentication at zone apex:
   `"v=spf1 mx ip4:10.0.1.10 -all"`
4. Verify with `named-checkconf -z` and query with `dig @10.0.1.10 nusantara.id TXT +short`.

**Acceptance Test:**
- `named-checkconf -z` exits with status 0 and reports all zones loaded.
- `ss -lntup | grep :53` shows `named` listening strictly on `127.0.0.1` and `10.0.1.10`.
- `dig @10.0.1.10 nusantara.id SOA` returns `flags: qr aa rd ra`.
- Querying an external domain returns `NOERROR` for internal clients and `REFUSED` for unauthorized clients.
