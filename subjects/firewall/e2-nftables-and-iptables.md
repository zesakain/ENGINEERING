# E2: nftables and iptables Architecture, Semantics, and Migration

> **Module Metadata**  
> **Domain**: E — Linux Firewall and Packet Processing  
> **Prerequisites**: E1 (Netfilter Framework and Connection Tracking)  
> **Target Systems**: Linux Kernel 5.15+ / 6.x; Debian 12/13, Ubuntu 22.04/24.04, RHEL 9 / Rocky Linux 9  
> **Status**: Complete

---

## 1. Introduction and Problem Definition

Netfilter (E1) provides the kernel's five packet-interception hooks, but hooks alone do nothing until a policy engine registers callbacks to evaluate packets. For over two decades, **`iptables`** (alongside its sibling binaries `ip6tables`, `arptables`, and `ebtables`) served as Linux's primary firewall interface. However, as networks scaled to dual-stack IPv4/IPv6, multi-gigabit interfaces, and automated orchestration, `iptables` hit four structural architectural walls:

1. **Protocol duplication**: Separate user-space binaries and separate kernel subsystems (`ip_tables`, `ip6_tables`, `arp_tables`, `ebtables`) forced administrators to maintain duplicate rulesets for IPv4 and IPv6, inviting policy drift.
2. **Non-atomic ruleset replacement**: `iptables-restore` serialized the entire table as a binary blob, acquired a global kernel lock, and swapped it in—even inserting a single rule via `iptables -A` copied the entire table out of the kernel, appended one struct, and pushed the entire blob back in.
3. **Linear $O(N)$ rule traversal**: Every rule in a chain was evaluated sequentially. Matching 5,000 blocked IPs required 5,000 rule comparisons per packet unless administratorsbolted on an external `ipset` subsystem.
4. **Rigid built-in tables**: Fixed tables (`raw`, `mangle`, `nat`, `filter`) registered callbacks at fixed hooks even when empty, incurring unnecessary Netfilter hook traversal overhead.

**`nftables`** (introduced in Linux 3.13, 2014) replaces `x_tables` with a unified in-kernel **register-based bytecode virtual machine (`nf_tables`)**, an atomic Netlink batch transaction API, native dual-stack (`inet`) tables, and built-in $O(1)$ / $O(\log N)$ sets, dictionaries (maps), and verdict maps (`vmap`).

---

## 2. History and Terminology

- **`x_tables` (`iptables-legacy`)**: The classic Netfilter packet-matching engine using `setsockopt()`/`getsockopt()` binary blob transfers and compiled C match/target kernel modules (`xt_conntrack`, `xt_tcpudp`, `xt_multiport`).
- **`nf_tables` (`nftables`)**: The modern Netfilter engine using `nfnetlink` (`NETLINK_NETFILTER`) to load compact register-based bytecode expressions into a kernel VM—new protocol matches can be added in user space (`nft`) without recompiling kernel modules for every header field.
- **`iptables-nft` (`xtables-nft-multi`)**: A compatibility translation layer that accepts classic `iptables` CLI syntax but compiles rules into `nf_tables` Netlink bytecode in the kernel.
- **Family**: The protocol domain of an `nftables` table (`inet`, `ip`, `ip6`, `arp`, `bridge`, `netdev`).
- **Base Chain vs. Regular Chain**: A *base chain* attaches directly to a Netfilter hook with a `type`, `hook`, `priority`, and default `policy`. A *regular chain* has no hook and is reached only when another chain invokes it via `jump` or `goto`.
- **Set / Map / Verdict Map (`vmap`)**: Native `nf_tables` hash, red-black tree, or bitmap data structures enabling $O(1)$ or $O(\log N)$ lookups directly inside rules.
- **Handle**: A unique 64-bit integer assigned by the kernel to every table, chain, rule, and set element (`# handle 7`), used to delete or replace specific rules atomically without line-number race conditions.

---

## 3. Fundamentals

### 3.1 `nftables` Families and Data Model

Unlike `iptables` (which pre-creates `filter`, `nat`, `mangle`, and `raw` tables), `nftables` starts **completely empty**. Nothing is filtered until you create a table and attach a base chain to a hook.

| Family | Scope | Available Hooks |
| :--- | :--- | :--- |
| **`inet`** | Dual-stack IPv4 **and** IPv6 in one table | `prerouting`, `input`, `forward`, `output`, `postrouting` |
| **`ip`** | IPv4 only | `prerouting`, `input`, `forward`, `output`, `postrouting` |
| **`ip6`** | IPv6 only | `prerouting`, `input`, `forward`, `output`, `postrouting` |
| **`arp`** | ARP frames (L2/L3 boundary) | `input`, `output` |
| **`bridge`** | L2 bridged frames | `prerouting`, `input`, `forward`, `output`, `postrouting` |
| **`netdev`** | Per-NIC early ingress/egress (before `ip_rcv`) | `ingress` (Linux 4.2+), `egress` (Linux 5.16+) |

### 3.2 Chain Types, Priorities, and Conjunctive Hook Semantics

A base chain requires four properties: `type`, `hook`, `priority`, and `policy`:
- **Chain Types**:
  - `filter`: Standard packet filtering (`accept`, `drop`, `reject`). Valid across all families.
  - `nat`: Network Address Translation (`ip`, `ip6`, and `inet` since Linux 5.2). Only the **first packet** (`ct state new`) traverses `nat` chains; subsequent packets use the `nf_conntrack` translation binding.
  - `route`: Re-runs `ip_route_output` if `ip daddr`, `meta mark`, or `tos` is modified (valid only on `output`).
- **Standard Priority Aliases** (lower numeric value executes earlier):
  - `raw` (`-300`) → `conntrack` (`-200`, internal `nf_conntrack`) → `mangle` (`-150`) → `dstnat` (`-100`) → `filter` (`0`) → `security` (`50`) → `srcnat` (`100`).
  - Arithmetic offsets are valid: `priority filter + 10;` (`10`) or `priority -10;`.

**Critical Rule — Conjunctive Evaluation Across Base Chains**:  
If two separate base chains attach to the **same hook** (e.g., `table inet a` with `priority -10` and `table inet b` with `priority 0`), `accept` in the `-10` chain only exits *that* chain—Netfilter still passes the packet to the `0` chain! A packet must be accepted by **every** base chain registered at a hook to survive. Conversely, a `drop` in *any* base chain immediately destroys the packet.

### 3.3 Sets, Maps, and Verdict Maps (`vmap`)

- **Anonymous Set**: Inline, immutable, scoped to a single rule, automatically freed when the rule is deleted:
  ```nft
  tcp dport { 22, 80, 443 } accept
  ```
- **Named Set**: Table-scoped, mutable at runtime (`nft add element ...`), supports `flags interval;` (CIDR ranges), `flags timeout;` (auto-expiring dynamic banlists), and per-element `counter`:
  ```nft
  set blocklist {
      type ipv4_addr
      flags interval, timeout
  }
  ```
- **Verdict Map (`vmap`)**: Maps a packet key directly to a verdict (`accept`, `drop`, `jump <chain>`), replacing dozens of sequential `if/else` rules with a single $O(1)$ hash lookup:
  ```nft
  tcp dport vmap { 22 : jump ssh_rules, 80 : accept, 443 : accept }
  ```

### 3.4 Verdicts: `accept`, `drop`, `reject`, `jump`, `goto`, `return`

- **`accept` / `drop` / `reject`**: Terminal verdicts for the current base chain (`reject` sends an ICMP unreachable or TCP RST before dropping).
- **`jump <chain>`**: Pushes a return pointer onto the internal call stack. If `<chain>` finishes or hits `return`, execution resumes at the **next rule** in the calling chain.
- **`goto <chain>`**: Transfers control **without** pushing a return pointer. If `<chain>` finishes or hits `return`, it skips the caller's remaining rules and returns to the *caller's* caller (or applies the base chain `policy`).

---

## 4. Architecture

### 4.1 `nftables` vs. `iptables` Architecture

```mermaid
flowchart LR
    subgraph "User Space"
        NFT_CLI["nft CLI / libnftables"]
        IPT_NFT["iptables-nft CLI<br/>(xtables-nft-multi)"]
        IPT_LEG["iptables-legacy CLI<br/>(xtables-legacy-multi)"]
    end

    subgraph "Kernel Space (Netfilter)"
        NL["nfnetlink (NETLINK_NETFILTER)"]
        VM["nf_tables Bytecode VM<br/>(Registers, Sets, Maps)"]
        XT["x_tables (ip_tables / ip6_tables)<br/>(Blob + C Match/Target Modules)"]
        HOOKS["Netfilter Hooks<br/>(PRE_ROUTING, LOCAL_IN, FORWARD, LOCAL_OUT, POST_ROUTING)"]
    end

    NFT_CLI -->|"Netlink Atomic Batch"| NL
    IPT_NFT -->|"Translated Netlink"| NL
    NL --> VM
    VM --> HOOKS
    IPT_LEG -->|"setsockopt() Blob"| XT
    XT --> HOOKS
```

### 4.2 `iptables` Table and Chain Matrix

In `iptables`, four primary tables map to fixed hooks:

| Table | Purpose | `PREROUTING` | `INPUT` | `FORWARD` | `OUTPUT` | `POSTROUTING` |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **`raw`** | Exempt packets from conntrack (`-j CT --notrack`) | ✓ | — | — | ✓ | — |
| **`mangle`** | Alter packet headers (`TOS`, `TTL`, `MARK`) | ✓ | ✓ | ✓ | ✓ | ✓ |
| **`nat`** | Address/port translation (`DNAT`, `SNAT`, `MASQUERADE`) | ✓ | ✓ | — | ✓ | ✓ |
| **`filter`** | Accept, drop, or reject packets (default table) | — | ✓ | ✓ | ✓ | — |

*(Note: `iptables` also includes a `security` table for SELinux/AppArmor `SECMARK` running after `filter`.)*

---

## 5. Internal Mechanisms

### 5.1 `nf_tables` Bytecode VM and Netlink Transactions

When `nft -f /etc/nftables.conf` executes:
1. **`libnftables` Compilation**: The user-space library lexes and parses the configuration into an Abstract Syntax Tree (AST), resolves `define` macros, and compiles each rule into a linear sequence of **expressions** (e.g., `meta load l4proto`, `cmp eq 6`, `payload load transport 2 bytes @2`, `lookup set`, `immediate verdict accept`).
2. **Register Model**: In-kernel expressions operate on a small array of 32-bit/128-bit registers (`NFT_REG32_00`..`NFT_REG32_15` and `NFT_REG_VERDICT`) inside `nft_do_chain()`. You can inspect the exact VM instructions generated for any rule using `nft --debug=netlink add rule ...`.
3. **Atomic Netlink Batching**: `libmnl` wraps all table, chain, set, and rule operations inside a single `NFNL_MSG_BATCH_BEGIN` ... `NFNL_MSG_BATCH_END` Netlink transaction.
4. **All-or-Nothing Commit**: The kernel validates every expression, set type, and hook attachment before swapping the generation pointer. If any single line fails validation, the entire batch rolls back—never leaving a half-loaded firewall.

### 5.2 `iptables-nft` vs. `iptables-legacy` Coexistence Hazard

On Debian 10+, Ubuntu 20.04+, and RHEL 8+, `/usr/sbin/iptables` is a symlink (managed via `update-alternatives` on Debian/Ubuntu) to `xtables-nft-multi` (`iptables-nft`), which stores rules inside `nf_tables` (typically creating `table ip filter`, `table ip nat`, etc.).
- **Hazard**: If one tool (e.g., an older container runtime script) invokes `iptables-legacy` while the host administrator uses `nft` or `iptables-nft`, **both** `x_tables` and `nf_tables` register callbacks at the same Netfilter hooks. A packet accepted by `iptables-legacy` can still be silently dropped by an `nftables` base chain with `policy drop` at the same hook, and `nft list ruleset` will not show the `iptables-legacy` rules!

---

## 6. Dependencies

| Component | Package (Debian/Ubuntu) | Package (RHEL 9) | Purpose |
| :--- | :--- | :--- | :--- |
| **`nftables`** | `nftables` | `nftables` | `nft` CLI, `libnftables`, `nftables.service` |
| **`iptables`** | `iptables` | `iptables-nft` | `iptables-nft`, `iptables-translate`, `xtables-nft-multi` |
| **Kernel Modules** | `nf_tables`, `nft_ct`, `nft_nat`, `nft_reject_inet` | Same | In-kernel VM and expression modules (auto-loaded on demand) |
| **Capabilities** | `CAP_NET_ADMIN` | `CAP_NET_ADMIN` | Required to read/write Netfilter tables via Netlink |

---

## 7. Command-Line Interface

### 7.1 `nft` — 13-Dimension Quick Reference

1. **Binary identity**: `/usr/sbin/nft`, from the `nftables` package (linked to `libnftables`).
2. **Purpose & problem solved**: Unified CLI for inspecting, loading, tracing, and atomically modifying `nf_tables` tables, chains, sets, maps, flowtables, and rules.
3. **Syntax grammar**: `nft [OPTIONS] <COMMAND> <OBJECT> [SPECIFICATION]` (`list`, `add`, `insert`, `replace`, `delete`, `flush`, `create`, `monitor`).
4. **Options & modifiers**: `-f <file>` (atomic file load), `-c` (`--check` dry-run), `-a` (`--handle` show handles), `-n` (`--numeric`), `-j` (`--json`), `-s` (`--stateless`).
5. **Input**: CLI arguments, `-f <file>`, or `stdin` (`nft -f -`).
6. **Output**: `stdout` in canonical `nftables` syntax or JSON (`-j`); errors on `stderr` with caret (`^`) highlighting.
7. **Side effects**: Immediately mutates live kernel `nf_tables` state; does **not** persist to disk unless written to `/etc/nftables.conf`.
8. **Permissions**: Requires `CAP_NET_ADMIN` (`root` or `sudo`).
9. **Exit status**: `0` success; `1` syntax/semantic/Netlink error; `2` invalid CLI option.
10. **Verification**: `sudo nft list ruleset -a`.
11. **Error diagnosis**: `Operation not supported` (missing kernel module or invalid hook/family); `No such file or directory` (missing table/chain/set).
12. **Discovery**: `man 8 nft`, `nft --help`, `nft describe <expr>`.
13. **Distribution/version notes**: `inet` NAT requires Linux 5.2+; `netdev` egress requires Linux 5.16+.

### 7.2 `nft` — Full 10-Part Command Pedagogy

#### A. Problem & Motivation
Managing separate `iptables`, `ip6tables`, `arptables`, `ebtables`, and `ipset` tools created fragmented, non-atomic state. `nft` unifies all six Netfilter families, native sets/maps, and atomic file loading into a single binary backed by `libnftables`.

#### B. Command Identity
`/usr/sbin/nft` (package `nftables`) parses human-readable policy into `nf_tables` VM bytecode and transmits it over `NETLINK_NETFILTER`.

#### C. Syntax Grammar
```text
nft [ -c | -n | -a | -s | -j ] [ -f <filename> ]
nft <verb> <object> [family] <table> [<chain>] [<spec>]

Verbs:    add (append) | insert (prepend) | replace | delete | flush | list | create | monitor
Objects:  ruleset | table | chain | rule | set | map | element | flowtable
```

#### D. Token-by-Token Explanation

**Example 1 — Appending a stateful fast-path rule:**
```bash
sudo nft add rule inet filter input ct state established,related accept
```
- `sudo`: Grants `CAP_NET_ADMIN`.
- `nft`: Invokes the `nftables` CLI.
- `add`: Verb — **appends** the rule to the end of the chain (use `insert` to prepend at index 0).
- `rule`: Object type being created.
- `inet`: Table **family** (dual-stack IPv4 + IPv6).
- `filter`: Target **table** name (arbitrary user-chosen name, unlike `iptables`).
- `input`: Target **chain** name inside `inet filter`.
- `ct state`: Expression — queries `nf_conntrack` (`skb->_nfct`) for the packet's tracking state.
- `established,related`: Bitmask set of states (`ESTABLISHED | RELATED`). Note there is **no space** after the comma.
- `accept`: Terminal **verdict** for this chain.

**Example 2 — Creating a base chain from the shell (shell-escaping `{` and `;`):**
```bash
sudo nft add chain inet filter input '{ type filter hook input priority filter; policy drop; }'
```
- Single quotes `'...'` prevent `bash` from interpreting `;` as a command separator or `{ ... }` as brace expansion. Without quotes, you must escape `\;` (`priority filter \; policy drop \;`).

**Example 3 — Deleting a rule safely by kernel handle:**
```bash
sudo nft -a list chain inet filter input
# ... ct state established,related accept # handle 4
sudo nft delete rule inet filter input handle 4
```
- `-a` displays kernel-assigned `# handle <N>`. Deleting by `handle` avoids off-by-one race conditions when multiple scripts edit a chain.

#### E. Engineering Decision Analysis: `nftables` vs. `iptables` vs. `firewalld`

| Criterion | Native `nftables` (`nft`) | `iptables` (`iptables-nft`) | `firewalld` (`firewall-cmd`) |
| :--- | :--- | :--- | :--- |
| **Dual-Stack (`IPv4+IPv6`)** | Native single `inet` table | Separate `iptables` + `ip6tables` | Native via `nftables` backend |
| **Performance at Scale** | $O(1)$ sets & `vmap` built-in | $O(N)$ linear rules (needs `ipset`) | Uses `nftables` sets under the hood |
| **Atomicity** | Full atomic `nft -f` batches | Per-command or `iptables-restore` | Dynamic D-Bus reload without dropping conntrack |
| **Best Use Case** | Routers, gateways, high-throughput servers, IaC | Legacy scripts, third-party tools expecting `iptables` | RHEL/Fedora hosts with dynamic zones/services |

#### F. Input/Output Semantics
`nft list ruleset` emits valid `nftables` configuration syntax on `stdout`—meaning `sudo nft list ruleset > /etc/nftables.conf` produces a directly loadable file. Errors are printed to `stderr` with exact line/column caret pointers (`^^^`).

#### G. Reproducible Execution & Observation
```bash
sudo nft -c -f /etc/nftables.conf          # Dry-run validate (exit 0 = valid)
sudo nft --debug=netlink add rule inet filter input tcp dport 22 accept
```
`--debug=netlink` prints the exact register-level VM instructions (`[ payload load 2b @ transport header + 2 => reg 1 ]`, `[ cmp eq reg 1 0x00001600 ]`, `[ immediate reg 0 accept ]`).

#### H. Variations & Counterexamples
- **Counterexample 1 (Forgetting quotes in `bash`)**: `nft add rule inet filter input tcp dport { 80, 443 } accept` fails in `bash` if spaces are missing or braces are unquoted in some contexts; quoting `'tcp dport { 80, 443 } accept'` is always safer.
- **Counterexample 2 (`add` vs `insert`)**: Appending `ct state established,related accept` with `add` *after* a `counter drop` rule means it is never reached! Use `insert` (or `position <handle>`) when placing rules above a catch-all `drop`.

#### I. Verification & Troubleshooting
Always verify live kernel state with `sudo nft list ruleset -a`. If a rule appears in `nft list ruleset` with `packets 0 bytes 0` while traffic is flowing, an earlier rule or higher-priority base chain intercepted the packet first—use `meta nftrace set 1` + `sudo nft monitor trace` to pinpoint it.

#### J. Discovery & Transfer
Use `man 8 nft` and `nft describe <expression>` (e.g., `nft describe tcp flags` or `nft describe ct state`) to discover exact field types and valid keywords locally without internet access.

---

### 7.3 `iptables` — 13-Dimension Quick Reference

1. **Binary identity**: `/usr/sbin/iptables` (symlink to `xtables-nft-multi` or `xtables-legacy-multi`), package `iptables` / `iptables-nft`.
2. **Purpose & problem solved**: Manages IPv4 `x_tables` (or translated `nf_tables`) filtering, NAT, and mangling rules.
3. **Syntax grammar**: `iptables [-t <table>] <COMMAND> <chain> [rule-num] <match-specs> -j <TARGET> [target-opts]` (`-A`, `-I`, `-D`, `-R`, `-L`, `-S`, `-F`, `-P`, `-N`, `-X`, `-Z`).
4. **Options & modifiers**: `-v` (counters/interfaces), `-n` (numeric), `--line-numbers`, `-m <ext>` (`conntrack`, `multiport`, `limit`), `-w [sec]` (xtables lock wait).
5. **Input**: CLI arguments (`iptables-restore` reads `stdin`/file).
6. **Output**: `stdout` tabular (`-L -v -n`) or rule-spec (`-S`).
7. **Side effects**: Mutates live kernel rules immediately; non-persistent unless saved.
8. **Permissions**: `CAP_NET_ADMIN` (`root`).
9. **Exit status**: `0` success; `1` kernel/general error; `2` syntax error; `4` lock contention.
10. **Verification**: `sudo iptables -S` or `sudo iptables -L -v -n --line-numbers`.
11. **Error diagnosis**: `Another app is currently holding the xtables lock` → pass `-w 5`; `iptables v1.8.x (nf_tables)` confirms `iptables-nft` backend.
12. **Discovery**: `man 8 iptables`, `man 8 iptables-extensions`, `iptables -m conntrack --help`.
13. **Distribution/version notes**: Debian/Ubuntu switchable via `update-alternatives --config iptables`; RHEL 9 removed `iptables-legacy` kernel support entirely.

### 7.4 `iptables` — Full 10-Part Command Pedagogy

#### A. Problem & Motivation
While `nftables` is standard on modern Linux, countless legacy scripts, Kubernetes CNI plugins, Docker daemons, and third-party appliances still invoke `iptables`. Engineers must be able to read, debug, and translate `iptables` rules cleanly.

#### B. Command Identity
`/usr/sbin/iptables` is a multi-call binary symlink. Check `iptables -V` to see whether it is `(nf_tables)` (translating to `nf_tables`) or `(legacy)` (`setsockopt` to `ip_tables`).

#### C. Syntax Grammar
```text
iptables [-t raw|mangle|nat|filter] <-A|-I|-D> <CHAIN> [matches...] -j <TARGET>
```

#### D. Token-by-Token Explanation
```bash
sudo iptables -t filter -A INPUT -p tcp --dport 22 -m conntrack --ctstate NEW -j ACCEPT
```
- `-t filter`: Selects the `filter` table (default if `-t` is omitted).
- `-A INPUT`: **Appends** the rule to the `INPUT` chain (`NF_INET_LOCAL_IN`).
- `-p tcp`: Matches IPv4 protocol `6` (TCP) and implicitly loads the `tcp` match extension.
- `--dport 22`: Matches TCP destination port `22` (provided by the `tcp` extension).
- `-m conntrack`: Explicitly loads the `xt_conntrack` match module.
- `--ctstate NEW`: Matches packets initiating a new connection.
- `-j ACCEPT`: **Jumps** to the built-in `ACCEPT` target.

#### E. Engineering Decision Analysis
Always prefer native `nft` for new deployments. If forced to use `iptables` (e.g., for legacy tooling compatibility), ensure **all** tools on the host use `iptables-nft` (`(nf_tables)`) rather than mixing `iptables-legacy` with `nft`.

#### F. Input/Output Semantics
`iptables -L -v -n --line-numbers` outputs human-readable columns (`pkts`, `bytes`, `target`, `prot`, `opt`, `in`, `out`, `source`, `destination`), whereas `iptables -S` outputs exact CLI-replayable rule specifications.

#### G. Reproducible Execution & Observation
```bash
sudo iptables -V                          # Confirm (nf_tables) vs (legacy)
sudo iptables -S INPUT                    # Inspect exact rules
sudo iptables-translate -A INPUT -p tcp --dport 22 -m conntrack --ctstate NEW -j ACCEPT
# Output: nft 'add rule ip filter INPUT tcp dport 22 ct state new counter accept'
```

#### H. Variations & Counterexamples
- **Counterexample (`-L` without `-n`)**: Running `iptables -L` without `-n` triggers slow reverse-DNS lookups for every IP and `/etc/services` lookups for every port, often hanging for seconds on broken DNS.
- **Counterexample (Missing `-w`)**: Concurrent scripts calling `iptables-legacy` without `-w 5` fail with exit code `4` (`xtables lock`).

#### I. Verification & Troubleshooting
Use `iptables -L -v -n` to watch `pkts`/`bytes` counters increment, and compare `iptables -S` against `nft list ruleset` to verify whether `iptables-nft` rules are visible inside `nf_tables`.

#### J. Discovery & Transfer
Use `man 8 iptables-extensions` for module flags and `iptables-translate` / `iptables-restore-translate` to migrate directly to `nftables`.

---

## 8. Configuration Language: `/etc/nftables.conf`

`/etc/nftables.conf` is not a flat INI file—it is a **declarative, statically typed policy language** compiled by `libnftables` into kernel VM bytecode and executed atomically via `nfnetlink`.

### 8.1 Character-Level & Lexical Anatomy

Every punctuation character in `/etc/nftables.conf` carries exact syntactic meaning:

| Token / Character | Lexical Role | Example & Explanation |
| :--- | :--- | :--- |
| **`#`** | Single-line comment | `# Allow SSH` — ignored to end of line. `#!/usr/sbin/nft -f` at line 1 is the shebang making `/etc/nftables.conf` directly executable. |
| **`{` and `}`** | Block delimiter **and** anonymous set/map delimiter | In `table inet filter { ... }` and `chain input { ... }`, braces open/close lexical blocks. Inside a rule (`tcp dport { 80, 443 }`), braces construct an **anonymous set** compiled into an in-kernel hash/rbtree lookup. |
| **`;`** | Statement terminator | Optional at the end of a line, **mandatory** when multiple statements share one line—most notably in the base chain header: `type filter hook input priority filter; policy drop;` |
| **`,`** | List / flag / bitmask separator | Separates elements inside sets (`{ 22, 80, 443 }`), set flags (`flags interval, timeout`), and state bitmasks (`established,related`). |
| **`.`** | Concatenation operator | Joins multiple header fields into a composite lookup key: `ip saddr . tcp dport { 10.10.0.5 . 22 }` looks up `(IP, Port)` tuples in a single hash table. |
| **`@`** | Named object dereference | References a table-scoped named `set`, `map`, or `flowtable`: `tcp dport @allowed_tcp` or `flow add @f`. |
| **`$`** | Compile-time variable dereference | Expands a `define` macro at parse time: `ip saddr $ADMIN_NET`. |
| **`:`** | Key-to-value / verdict separator | Maps a key to a verdict in `vmap` (`22 : jump ssh_rules`) or a value in `map` (`10.0.0.1 : 203.0.113.10`). |
| **`define`** | Compile-time constant macro | `define LAN_IF = "eth1"` or `define ADMIN_NET = { 10.10.0.0/24, 192.168.50.10 }`. Substituted textually by `libnftables` before bytecode generation. |
| **`type ... hook ... priority ...; policy ...;`** | Base chain header signature | Binds the chain to a Netfilter hook (`input`, `forward`, `output`, `prerouting`, `postrouting`), sets its numeric execution order, and defines the default verdict if no rule terminates the packet (`accept` or `drop`). |

### 8.2 Annotated Reference Configuration

```nft
#!/usr/sbin/nft -f
flush ruleset

define WAN_IF = "eth0"
define ADMIN_NET = { 10.10.0.0/24, 192.168.50.10 }

table inet filter {
    set allowed_tcp {
        type inet_service
        elements = { 22, 80, 443 }
    }

    chain ssh_rules {
        ip saddr $ADMIN_NET accept
        drop
    }

    chain input {
        type filter hook input priority filter; policy drop;

        iif "lo" accept
        ct state invalid drop
        ct state established,related accept

        # Mandatory IPv6 Neighbor Discovery & PMTUD (RFC 4890)
        ip6 nexthdr icmpv6 icmpv6 type { nd-router-solicit, nd-router-advert, nd-neighbor-solicit, nd-neighbor-advert } ip6 hoplimit 255 accept
        ip6 nexthdr icmpv6 icmpv6 type { destination-unreachable, packet-too-big, time-exceeded, parameter-problem } accept

        # Verdict map: $O(1)$ dispatch by destination port
        tcp dport vmap { 22 : jump ssh_rules, 80 : accept, 443 : accept }

        counter drop
    }
}
```

### 8.3 Semantic-Level Guarantees

1. **Atomic Netlink Transactions (`NFNL_MSG_BATCH_BEGIN/END`)**: `nft -f` sends the entire file—including `flush ruleset` and every table/chain/set/rule—inside a single kernel Netlink transaction. There is **zero** intermediate moment where the firewall is empty or half-configured. If line 42 has a typo, the kernel aborts the batch and preserves the previous live ruleset untouched.
2. **Why `flush ruleset` at the Top Matters**: Unlike `iptables-restore` (which replaces tables by default), `nft -f` is **incremental** if `flush ruleset` is omitted! Reloading a file without `flush ruleset` either appends duplicate rules to existing chains or fails with `Error: Could not process rule: File exists` on set elements/conflicting definitions. Putting `flush ruleset` at line 2 makes `nft -f /etc/nftables.conf` **100% idempotent** and atomic.
3. **Priority Ordering vs. `nf_conntrack` (`-200`)**:
   - `raw` (`-300`) runs *before* `nf_conntrack` (`-200`), which is why `notrack` must live at `-300`.
   - `dstnat` (`-100`) and `filter` (`0`) run *after* `nf_conntrack` (`-200`), which is why `ct state` is already populated when `chain input` evaluates `ct state established,related accept`.
   - `nf_conntrack_confirm()` runs at `INT_MAX`, so any packet dropped by `policy drop;` never enters the conntrack table.
4. **Why ICMPv6 NDP Must Not Be Dropped in `inet` Tables**: Because `table inet filter` governs **both** IPv4 and IPv6, setting `policy drop;` on `input` drops IPv6 Neighbor Discovery (`nd-neighbor-solicit`, `nd-neighbor-advert`, `nd-router-advert`) unless explicitly permitted. Unlike IPv4 ARP (which operates at L2 and bypasses `inet`), IPv6 relies on ICMPv6 for L2 MAC resolution—dropping it silently blackholes all IPv6 connectivity.

### 8.4 Data Types, Scope, and Validation
- **Data Types**: `ipv4_addr`, `ipv6_addr`, `ether_addr`, `inet_proto`, `inet_service` (TCP/UDP ports), `ifname`, `mark`, `verdict`.
- **Scope**: `define` variables are file/include-scoped (`include "/etc/nftables.d/*.nft"` uses lexicographical globbing); `set` and `map` objects are table-scoped (`@set_name`).
- **Validation**: `sudo nft -c -f /etc/nftables.conf` runs the full lexer, type-checker, and kernel Netlink dry-run with **zero** live side effects.

---

## 9. Installation and Implementation

### Debian 12/13 & Ubuntu 22.04/24.04
```bash
sudo apt update && sudo apt install -y nftables
sudo systemctl enable --now nftables
# Verify iptables backend is nft (not legacy):
update-alternatives --display iptables
```

### RHEL 9 / Rocky Linux 9
```bash
sudo dnf install -y nftables
# Note: RHEL 9 enables firewalld by default (which wraps nftables).
# Never run firewalld.service and nftables.service simultaneously!
sudo systemctl disable --now firewalld
sudo systemctl enable --now nftables
# RHEL 9 reads /etc/sysconfig/nftables.conf (which includes /etc/nftables/*.nft)
```

### Migrating `iptables` to `nftables`
```bash
sudo iptables-save > /tmp/rules.v4
iptables-restore-translate -f /tmp/rules.v4 > /tmp/ruleset.nft
sudo nft -c -f /tmp/ruleset.nft
```
*(Always refactor translated output to merge `ip` and `ip6` into a single `inet` table and replace linear rules with sets/`vmap`.)*

---

## 10. Verification

1. **Dry-run syntax and kernel compatibility**:
   ```bash
   sudo nft -c -f /etc/nftables.conf
   ```
   *Expected*: Exit code `0`, no output.
2. **Inspect live ruleset, handles, and packet counters**:
   ```bash
   sudo nft list ruleset -a
   ```
3. **Confirm no `iptables-legacy` conflict**:
   ```bash
   lsmod | grep -E 'ip_tables|ip6_tables' || echo "Clean: no legacy x_tables loaded"
   ```
4. **Live packet tracing**:
   ```bash
   sudo nft add rule inet filter input tcp dport 8080 meta nftrace set 1
   sudo nft monitor trace
   ```

---

## 11. Troubleshooting

### Structured 10-Step Diagnostic Method (Ruleset & Backend)
1. Validate `/etc/nftables.conf` with `nft -c -f`.
2. Inspect all active tables and base chains (`sudo nft list chains`)—look for *other* tables (e.g., Docker, Libvirt, `firewalld`) attached to the same hook.
3. Check `iptables -V` and `lsmod | grep ip_tables` to rule out `iptables-legacy` running in parallel.
4. Verify chain priorities (`raw -300` < `dstnat -100` < `filter 0` < `srcnat 100`).
5. Inspect rule order and counters (`sudo nft list ruleset`).
6. Check for missing `iif "lo" accept` or blocked ICMPv6 NDP in `inet` tables.
7. Enable `meta nftrace set 1` on a matching rule and watch `sudo nft monitor trace`.
8. Check `dmesg` / `journalctl -u nftables` for boot-time `iif` interface-not-found errors.
9. Verify `nftables.service` vs `firewalld.service` mutual exclusion.
10. Test with `tcpdump -ni <iface>` to confirm packets arrive at the NIC.

### Common Failure Modes
- **Symptom: Rule added with `accept`, but traffic still dropped**: Another base chain at the same hook (e.g., a second table with `policy drop`) is dropping the packet. Remember: `accept` in one base chain does **not** skip another base chain on the same hook.
- **Symptom: `nft -f` fails with `Could not process rule: File exists`**: Missing `flush ruleset` at the top of the file, or attempting to redefine a chain's `type`/`hook`/`priority` without flushing.
- **Symptom: `iptables` rules do not appear in `nft list ruleset`**: `iptables` is symlinked to `iptables-legacy` instead of `iptables-nft`.

---

## 12. Security

- **Default-Drop Policy**: Always set `policy drop;` on `input` and `forward` base chains so an empty chain fails closed.
- **Atomic Updates Only**: Never run `nft flush ruleset` as a standalone command followed by separate `nft add` commands over SSH—if the script aborts or SSH drops mid-run, the host is either wide open or locked out. Always use `nft -f` with `flush ruleset` inside the atomic file.
- **Audit Legacy Mixing**: Ensure `ip_tables` (`iptables-legacy`) is not loaded alongside `nf_tables` so all policy is visible in a single `nft list ruleset` audit.

---

## 13. Advanced Engineering

- **`flowtable` Hardware/Software Offload**: For high-throughput routers, `nftables` supports `flowtable` fast-path offloading, bypassing `NF_INET_FORWARD` and full Netfilter traversal for `ESTABLISHED` flows:
  ```nft
  flowtable f {
      hook ingress priority 0; devices = { eth0, eth1 };
  }
  chain forward {
      type filter hook forward priority filter; policy drop;
      ip protocol { tcp, udp } flow add @f
      ct state established,related accept
  }
  ```
- **JSON API (`libnftables` / `nft -j`)**: Automation engines can parse and emit deterministic JSON ASTs via `sudo nft -j list ruleset`.

---

## 14. Laboratory: `nftables` Sets, `vmap`, and Multi-Chain Priority Conflicts

1. **Learning objective**: Build an `inet` `nftables` ruleset using named sets and `vmap`, translate an `iptables` rule, and diagnose a multi-chain priority conflict.
2. **Required knowledge**: E1, `ip netns`, `nft` CLI.
3. **Required environment**: Linux host with `nftables`, `iptables`, `iptables-translate`, `python3`, `curl`.
4. **Topology**: Host (`10.20.0.1/24` on `veth_h`) ↔ `ns_fw` (`10.20.0.2/24` on `veth_n`).
5. **Addressing**: Host `10.20.0.1/24`, `ns_fw` `10.20.0.2/24`.
6. **Initial conditions**: Empty ruleset inside `ns_fw`.
7. **Tasks**:
   ```bash
   ip netns add ns_fw && ip netns exec ns_fw ip link set lo up
   ip link add veth_h type veth peer name veth_n
   ip link set veth_n netns ns_fw
   ip addr add 10.20.0.1/24 dev veth_h && ip link set veth_h up
   ip netns exec ns_fw ip addr add 10.20.0.2/24 dev veth_n && ip netns exec ns_fw ip link set veth_n up

   ip netns exec ns_fw nft -f - << 'EOF'
   flush ruleset
   table inet filter {
       set web_ports {
           type inet_service
           elements = { 80, 443, 8080 }
       }
       chain web_accept {
           counter accept
       }
       chain input {
           type filter hook input priority filter; policy drop;
           iif "lo" accept
           ct state established,related accept
           tcp dport vmap { 80 : jump web_accept, 443 : jump web_accept, 8080 : jump web_accept }
           counter drop
       }
   }
   EOF

   ip netns exec ns_fw python3 -m http.server 8080 &
   curl -s http://10.20.0.2:8080 >/dev/null && echo "HTTP OK"
   iptables-translate -A INPUT -p tcp -m multiport --dports 80,443 -m conntrack --ctstate NEW -j ACCEPT
   ```
8. **Expected behavior**: `curl` succeeds; `iptables-translate` emits valid `nft` syntax using `{ 80, 443 }`.
9. **Verification**: `ip netns exec ns_fw nft list ruleset` shows `web_accept` counter > 0.
10. **Failure Scenarios (Fault Injection)**:
    - **Fault A (Conjunctive Base Chain Conflict)**: Add a second table in `ns_fw`:
      `ip netns exec ns_fw nft 'add table inet extra; add chain inet extra input { type filter hook input priority 10; policy drop; }'`
      Re-run `curl`—observe it **hang/drop** even though `inet filter input` (`priority 0`) still accepts it!
    - **Fault B (Missing `flush ruleset`)**: Attempt to reload the ruleset without `flush ruleset` after modifying a chain policy, observing `File exists` / non-idempotent behavior.
11. **Troubleshooting guide**: Inspect all base chains with `ip netns exec ns_fw nft list chains` and trace with `meta nftrace set 1`.
12. **Cleanup**: `pkill -f "http.server 8080"; ip netns del ns_fw`.
13. **Further experiments**: Add `flags timeout` to a dynamic set and auto-ban IPs exceeding a rate limit (`add @blocklist { ip saddr timeout 60s }`).

---

## 15. Assessment

- **Level 1 (Recall)**: List the six `nftables` families and state which family handles both IPv4 and IPv6.
- **Level 2 (Comprehension)**: Explain why `accept` in a priority `-10` `input` chain does not prevent a priority `0` `input` chain from dropping the packet.
- **Level 3 (Application)**: Translate `iptables -A FORWARD -i eth0 -o eth1 -p tcp --dport 443 -m conntrack --ctstate NEW -j ACCEPT` into `nftables` syntax.
- **Level 4 (Analysis)**: Compare the algorithmic time complexity and kernel memory model of 500 sequential `iptables` rules versus a single `nftables` named set + `vmap`.
- **Level 5 (Synthesis)**: Design an atomic `nftables` migration plan for a production RHEL 9 server currently running `iptables-nft` rules without dropping active SSH or database connections.

---

## 16. References

1. Netfilter Project — *nftables Wiki*: https://wiki.nftables.org/
2. `nft(8)` Linux Programmer's Manual (`man 8 nft`)
3. `iptables(8)` and `iptables-translate(8)` Linux Programmer's Manuals
4. Linux Kernel Source: `net/netfilter/nf_tables_api.c` & `Documentation/networking/nf_tables.rst`
5. Red Hat Enterprise Linux 9 Documentation — *Configuring and Managing Networking: Using nftables*
