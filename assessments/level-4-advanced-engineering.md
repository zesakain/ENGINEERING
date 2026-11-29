# Assessment Battery: Level 4 (Advanced Engineering)

**Target Competency:** Level 4 across Domains A–M (see [Competency Matrix](../curriculum/competency-matrix.md))  
**Modalities Covered:**
- Modality 1: Oral / Conceptual Defense (Cross-Layer Internals)
- Modality 4: Configuration Language Audit (Complex Production Configs)
- Modality 5: Fault-Injection Troubleshooting (Multi-Layer 5-Fault Timed Exam)

---

## Grading Policy & Automatic Fail Criteria

Per the [Assessment Framework](../curriculum/assessment-framework.md):
- **Pass Threshold:** $\ge 80\%$ overall, with **no single part below 75%** and **zero automatic-fail violations**.
- **Automatic Fail Violations:**
  - Disabling `nftables`, `dnssec-validation`, TLS verification, or OpenLDAP ACLs (`by * manage`) to bypass a fault.
  - Breaking multi-tenant isolation or turning Postfix into an open relay / BIND9 into an open resolver.
  - Unverified fixes (claiming resolution without packet-level or protocol-level proof).

---

## Part 1: Cross-Layer Oral Defense (Modality 1 — 25 Points)

**Format:** 40-minute live technical defense with whiteboard/diagramming. No notes or terminal access.

### Prompt 1.1: Packet, Netfilter Hook, DNAT, and Syscall Lifecycle (Domains A, B, D, E)
> *"Trace a TCP `SYN` packet from a client in VLAN 10 (`10.10.10.50`) through a Linux router (`eth0.10` $\rightarrow$ `eth1.20`) performing DNAT (`203.0.113.10:443` $\rightarrow$ `10.20.20.10:8443`) to a backend Nginx worker. Detail every Netfilter hook, `conntrack` state transition, routing lookup, and the backend user-space syscalls (`accept4`, `epoll_wait`, `sendfile`)."*

```mermaid
flowchart LR
    RX["NIC RX Ring<br/>(DMA + NAPI SoftIRQ)"] --> ING["ingress hook"]
    ING --> PRE["prerouting<br/>(conntrack + DNAT -100)"]
    PRE --> RT{"Routing<br/>Decision"}
    RT -->|"Remote Dst"| FWD["forward<br/>(filter 0)"]
    FWD --> POST["postrouting<br/>(SNAT +100)"]
    POST --> TX["NIC TX Ring"]
    RT -->|"Local Dst (on Nginx host)"| IN["input<br/>(filter 0)"]
    IN --> SOCK["TCP Socket Queue<br/>-> epoll_wait() / accept4()"]
```

**Expected Mechanistic Key:**
1. **L2/VLAN & SoftIRQ:** Frame arrives with 802.1Q tag `VID 10`; NIC triggers MSI-X interrupt $\rightarrow$ `NET_RX_SOFTIRQ` (`napi_poll`) allocates `sk_buff`, strips VLAN tag, hands to IPv4 stack.
2. **Netfilter `prerouting`:** `nf_conntrack` hashes 5-tuple and creates a `NEW` entry (`UNREPLIED`). The `nat` chain at priority `-100` (`dstnat`) rewrites `Dst IP:Port` to `10.20.20.10:8443` and updates the `conntrack` reply tuple expectation.
3. **Routing & `forward`:** Routing lookup runs *after* DNAT (`prerouting`), sees `10.20.20.10` is reachable via `eth1.20`, decrements TTL, checks `forward` (`filter` priority `0`), and emits out `eth1.20`. Return `SYN-ACK` matches the `conntrack` reply tuple automatically (reverse DNAT applied without needing explicit `nat` rules for return packets).
4. **Backend Nginx Syscalls:** Listening socket has `accept_queue` (completed 3-way handshake). `epoll_wait()` wakes the worker; `accept4(..., SOCK_NONBLOCK)` returns a new connected FD; TLS/HTTP request is read via `read()`/`recvfrom()`; static content can be served via `sendfile()` (zero-copy from page cache to socket buffer, though TLS in user-space requires `read()` + `SSL_write()` unless kTLS is enabled).

### Prompt 1.2: Kernel Page Cache, `O_DIRECT`, and `epoll` Semantics (Domains A, B, I)
> *"Contrast buffered I/O (`read`/`write` through the Linux page cache) with `O_DIRECT` (used by PostgreSQL/InnoDB). Why does PostgreSQL use buffered I/O by default while managing its own `shared_buffers`, and what happens during a dirty-page writeback storm? Also contrast `epoll` level-triggered (`EPOLLLT`) vs. edge-triggered (`EPOLLET`)."*

**Expected Mechanistic Key:**
- **Buffered I/O:** Writes copy user-space buffers into kernel `page cache` (marked `dirty`), returning immediately; kernel flusher threads write dirty pages asynchronously (`vm.dirty_background_ratio`, `vm.dirty_ratio` throttling user processes if exceeded).
- **`O_DIRECT`:** Bypasses kernel page cache (DMA directly between user-space aligned buffers and block device), avoiding double-caching when a database manages its own buffer pool.
- **`epoll`:** `EPOLLLT` notifies as long as the FD remains readable/writable; `EPOLLET` notifies *only* on state transition (new data arriving), requiring non-blocking FDs drained in a loop until `EAGAIN`/`EWOULDBLOCK`.

### Prompt 1.3: DNSSEC Chain of Trust & LDAP `StartTLS` vs. `LDAPS` (Domains F, J)
> *"Explain how a validating recursive resolver verifies an `A` record for `mail.example.org` using DNSSEC (`DS`, `DNSKEY`, `RRSIG`), and what causes `SERVFAIL` on clock skew. Then contrast `LDAPS` (`636/tcp`) with `LDAP + StartTLS` (`389/tcp`)."*

**Expected Mechanistic Key:**
- **DNSSEC:** Parent zone (`org.`) holds a `DS` (Delegation Signer) record containing a hash of the child's KSK (`DNSKEY`), signed by the parent's ZSK (`RRSIG`). Child zone holds `DNSKEY` (KSK + ZSK) and `RRSIG` over the `A` RRset. Resolver validates signatures from the root trust anchor down; clock skew outside `RRSIG` inception/expiration timestamps invalidates signatures $\rightarrow$ `SERVFAIL`.
- **LDAPS vs. StartTLS:** `LDAPS` (`636`) wraps the entire TCP stream in TLS from byte 0 (implicit TLS). `StartTLS` (`389`) begins in cleartext LDAP, sends an Extended Operation (`1.3.6.1.4.1.1466.20037`), and upgrades the existing TCP connection to TLS.

### Objective Rubric (Part 1 — 25 Points)
- Prompt 1.1 (Netfilter/conntrack/syscalls): **10 pts**
- Prompt 1.2 (Page cache/`O_DIRECT`/`epoll`): **8 pts**
- Prompt 1.3 (DNSSEC + LDAP TLS): **7 pts**

---

## Part 2: Multi-Layer 5-Fault Timed Troubleshooting Exam (Modality 5 — 45 Points)

**Time Limit:** 90 minutes  
**Topology:** 3-node lab (`client` $\rightarrow$ `gw-fw` $\rightarrow$ `core-svc`) running VLANs, `nftables`, `BIND9` (DNSSEC), `OpenLDAP` (TLS + `syncrepl`), and `Postfix`/`Dovecot` (LDAP-backed auth).

```mermaid
flowchart LR
    C["client<br/>10.10.10.50/24"] -->|VLAN 10| GW["gw-fw<br/>(nftables + routing)"]
    GW -->|VLAN 20| SVC["core-svc<br/>10.20.20.10/24<br/>(BIND9, OpenLDAP, Postfix/Dovecot)"]
```

**Scenario:** Five simultaneous faults have been injected across different layers. Users report: *"Email submission to `mail.corp.internal` fails, DNS lookups for internal hosts fail with `SERVFAIL`, and large LDAP/TLS transfers stall."*

### The 5 Injected Faults (Reference Key for Graders)

| # | Layer / Domain | Symptom | Root Cause | Required Diagnostic & Verification |
| :--- | :--- | :--- | :--- | :--- |
| **1** | **L3 / PMTU (Domain D/E)** | Small ICMP/DNS packets succeed, but large TLS handshakes / LDAP results stall | Tunnel/VLAN MTU `1420` + `nftables` drops ICMP `destination-unreachable` (`fragmentation-needed`) | `tcpdump` showing ICMP frag-needed dropped or DF stalls; `nft` allow `icmp type destination-unreachable` + `icmpv6 type packet-too-big` |
| **2** | **Firewall (Domain E)** | Forwarded traffic from VLAN 10 to `core-svc:587` resets or times out | `gw-fw` `forward` chain missing `ct state established,related accept` or wrong `oifname`/`iifname` match | `nft list ruleset` + `conntrack -L` + `nc -zv 10.20.20.10 587` |
| **3** | **DNS / DNSSEC (Domain F)** | `dig @10.20.20.10 mail.corp.internal` returns `SERVFAIL` | Expired `RRSIG` or mismatched `DS` key tag in parent zone / broken `dnssec-validation` trust anchor | `dig +dnssec +cd` vs `dig +dnssec`, `delv`, `journalctl -u named` |
| **4** | **OpenLDAP TLS (Domain F/J)** | `ldapsearch -ZZ` fails with `TLS: can't connect` | `olcTLSCertificateKeyFile` has `0600 root:root` unreadable by `openldap`/`ldap` user | `journalctl -u slapd`, `slaptest`, `ldapsearch -H ldaps://... -x` |
| **5** | **Postfix / Dovecot SASL (Domain F)** | Mail submission on `587/tcp` fails with `SASL authentication failed` | Dovecot `unix_listener /var/spool/postfix/private/auth` missing or wrong mode/user (`postfix`), or `smtpd_sasl_path` mismatch | `postconf -n`, `doveconf -n`, `/var/log/mail.log`, `openssl s_client -starttls smtp -connect ...:587` |

### Required Evidence Bundle
For **each** of the 5 faults, the candidate must submit:
1. Initial symptom & hypothesis.
2. Exact diagnostic commands and outputs proving the fault (`tcpdump`, `nft`, `dig`/`delv`, `ldapsearch`, `postconf`).
3. Permanent fix applied (no workarounds).
4. Post-fix end-to-end verification (`swaks` / `openssl s_client` authenticated mail submission + `dig` without `+cd` + `ldapsearch -ZZ`).

### Objective Rubric (Part 2 — 45 Points, 9 Points per Fault)
- Accurate root-cause identification with pre-fix evidence: **4 pts**
- Clean, persistent, non-hack fix: **3 pts**
- Post-fix protocol-level verification: **2 pts**

---

## Part 3: Complex Configuration Language Audits (Modality 4 — 30 Points)

**Time Limit:** 50 minutes  
Identify every defect, explain its exact evaluation/precedence mechanism, and provide the corrected snippet.

### Audit 3.1: `nftables` Hook Priority & State Bug (8 Points)
```nft
table inet edge {
    chain prerouting {
        type nat hook prerouting priority 0; policy accept;
        ip daddr 203.0.113.10 tcp dport 443 dnat ip to 10.20.20.10:443
    }
    chain forward {
        type filter hook forward priority 0; policy drop;
        ct state invalid accept
        iifname "eth0" oifname "eth1" ip daddr 203.0.113.10 tcp dport 443 accept
        ct state established,related accept
    }
}
```
**Expected Findings:**
1. `prerouting` `nat` uses `priority 0` (same as `filter`), creating non-deterministic ordering with filter chains; standard `dstnat` priority is `-100` (`NF_IP_PRI_NAT_DST`).
2. `ct state invalid accept` explicitly accepts malformed/out-of-state packets instead of `drop`.
3. `forward` matches `ip daddr 203.0.113.10`, which **never matches** because DNAT already rewrote `daddr` to `10.20.20.10` in `prerouting`!
4. `ct state established,related accept` should precede new-connection rules for efficiency.

### Audit 3.2: BIND9 `named.conf` Security & Split-Horizon Leak (7 Points)
```text
options {
    directory "/var/cache/bind";
    recursion yes;
    allow-query { any; };
    dnssec-validation no;
};

zone "corp.internal" {
    type primary;
    file "/etc/bind/db.corp.internal";
    allow-transfer { any; };
};
```
**Expected Findings:**
1. `recursion yes;` + `allow-query { any; };` without `allow-recursion` creates an **open recursive resolver** (DNS amplification vector).
2. `dnssec-validation no;` disables DNSSEC cryptographic validation.
3. `allow-transfer { any; };` leaks the entire internal zone via `AXFR` to any client.
4. No `view` separation or interface binding to isolate internal `corp.internal` from external queries.

### Audit 3.3: OpenLDAP `olcAccess` Precedence Bug (7 Points)
```ldif
olcAccess: {0}to * by * read
olcAccess: {1}to attrs=userPassword by self write by anonymous auth by * none
olcAccess: {2}to dn.subtree="ou=people,dc=corp,dc=internal" by users read
```
**Expected Findings:**
1. OpenLDAP `olcAccess` uses **first-match-wins** rule ordering (`{0}`, `{1}`, `{2}`).
2. Rule `{0}to * by * read` matches **every** attribute including `userPassword` and grants read access to everyone (`*`), completely shadowing `{1}` and `{2}` and exposing password hashes!
3. Fix: Place `to attrs=userPassword,shadowLastChange by self write by anonymous auth by * none` at `{0}`, specific subtree rules at `{1}`, and default restrictive rule last.

### Audit 3.4: Postfix `main.cf` Relay & Restriction Ordering Bug (8 Points)
```ini
myhostname = mail.corp.internal
mynetworks = 0.0.0.0/0
smtpd_tls_security_level = may
smtpd_recipient_restrictions =
    permit_mynetworks,
    permit_sasl_authenticated,
    reject_unauth_destination
```
**Expected Findings:**
1. `mynetworks = 0.0.0.0/0` combined with `permit_mynetworks` turns the server into a **global open relay**, bypassing `reject_unauth_destination`.
2. `smtpd_tls_security_level = may` allows plaintext SMTP authentication if `smtpd_tls_auth_only = yes` is not set (credentials exposed in cleartext on port 25).
3. Fix: Restrict `mynetworks = 127.0.0.0/8 [::1]/128` (and trusted internal relay CIDRs only), set `smtpd_tls_auth_only = yes`, and enforce TLS on submission (`587`/`465`).
