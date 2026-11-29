# E2: nftables and iptables Architecture, Semantics, and Migration

> **Module Metadata**  
> **Domain**: E — Linux Firewall and Packet Processing  
> **Prerequisites**: E1 (Netfilter Framework and Connection Tracking)  
> **Target Systems**: Linux Kernel 5.15+ / 6.x; Debian 12/13, Ubuntu 22.04/24.04, RHEL 9 / Rocky Linux 9  
> **Status**: Complete

---

## 1. Introduction and Problem Definition

Netfilter provides the kernel's packet-interception hooks, but administrators need a programmable policy engine to express filtering, NAT, and packet-mangling rules. For over two decades, **`iptables`** (along with `ip6tables`, `arptables`, and `ebtables`) served this role. However, `iptables` suffered from severe architectural limitations:

1. **Protocol duplication**: Separate binaries and kernel subsystems (`iptables`, `ip6tables`, `arptables`, `ebtables`) forced administrators to maintain duplicate rulesets for dual-stack IPv4/IPv6 networks.
2. **Non-atomic ruleset replacement**: `iptables-restore` had to serialize the entire table blob from user space, lock the kernel table, and replace it—individual rule insertions required copying the entire table.
3. **Linear rule evaluation**: Every rule in a chain was evaluated sequentially ($O(N)$), requiring external `ipset` tooling to achieve $O(1)$ IP/port lookups.
4. **Rigid built-in tables**: Fixed tables (`raw`, `mangle`, `nat`, `filter`) and fixed hook-to-table mappings caused unnecessary hook traversals even when unused.

**`nftables`** (introduced in Linux 3.13, 2014) replaces `x_tables` with a unified in-kernel **bytecode virtual machine (`nf_tables`)**, an atomic Netlink transaction API, native multi-family tables (`inet` for IPv4+IPv6), and built-in sets, dictionaries (maps), and verdict maps (`vmap`).

---

## 2. History and Terminology

- **`x_tables` (`iptables-legacy`)**: The classic Netfilter packet-matching engine using `setsockopt()`/`getsockopt()` (and later `ip_tables`/`ip6_tables` kernel modules) with compiled C match/target extensions (`xt_conntrack`, `xt_tcpudp`, etc.).
- **`nf_tables` (`nftables`)**: The modern Netfilter subsystem using `nfnetlink` (`NETLINK_NETFILTER`) to load compact register-based expressions into a kernel VM.
- **`iptables-nft` (`xtables-nft-multi`)**: A compatibility translation layer that accepts classic `iptables` CLI syntax but compiles rules into `nf_tables` Netlink bytecode in the kernel.
- **Family**: The protocol domain of an `nftables` table (`ip`, `ip6`, `inet`, `arp`, `bridge`, `netdev`).
- **Base Chain vs. Regular Chain**: A *base chain* attaches to a Netfilter hook with a `type`, `hook`, `priority`, and default `policy`. A *regular chain* has no hook and is reached only via `jump` or `goto`.
- **Set / Map / Verdict Map (`vmap`)**: Native `nf_tables` hash/rbtree/bitmap data structures enabling $O(1)$ or $O(\log N)$ lookups directly inside rules.

---

## 3. Fundamentals

### 3.1 `nftables` Families and Data Model

Unlike `iptables`, `nftables` starts with an **empty** ruleset—no tables or chains exist until explicitly created.

| Family | Scope | Typical Hooks |
| :--- | :--- | :--- |
| **`inet`** | Dual-stack IPv4 **and** IPv6 | `prerouting`, `input`, `forward`, `output`, `postrouting` |
| **`ip`** | IPv4 only | `prerouting`, `input`, `forward`, `output`, `postrouting` |
| **`ip6`** | IPv6 only | `prerouting`, `input`, `forward`, `output`, `postrouting` |
| **`arp`** | ARP frames (L2/L3 boundary) | `input`, `output` |
| **`bridge`** | L2 bridged frames | `prerouting`, `input`, `forward`, `output`, `postrouting` |
| **`netdev`** | Per-NIC early ingress/egress | `ingress` (Linux 4.2+), `egress` (Linux 5.16+) |

### 3.2 Chain Types, Priorities, and Policies

A base chain declaration requires `{ type <type> hook <hook> priority <prio>; policy <accept|drop>; }`:
- **Chain Types**:
  - `filter`: Standard packet filtering (all families).
  - `nat`: Network Address Translation (`ip`, `ip6`, and `inet` since Linux 5.2). Only the *first* packet of a flow traverses `nat` chains; subsequent packets use the conntrack NAT binding.
  - `route`: Re-routes packets if `ip daddr`, `meta mark`, or `tos` is modified (only valid on `output` hook).
- **Standard Priorities** (lower numeric value executes first):
  - `raw` (`-300`) → `conntrack` (`-200`, internal) → `mangle` (`-150`) → `dstnat` (`-100`) → `filter` (`0`) → `security` (`50`) → `srcnat` (`100`).
  - Arithmetic offsets are valid: `priority filter + 10;` or `priority -10;`.

### 3.3 Sets, Maps, and Verdict Maps (`vmap`)

- **Anonymous Set**: Inline, immutable, auto-cleaned with the rule:
  ```nft
  tcp dport { 22, 80, 443 } accept
  ```
- **Named Set**: Mutable at runtime (`nft add element ...`), supports `flags interval;` (CIDR ranges), `flags timeout;` (auto-expiring banlists), and `counter`:
  ```nft
  set blocklist {
      type ipv4_addr
      flags interval, timeout
  }
  ```
- **Verdict Map (`vmap`)**: Maps a packet key directly to a verdict (`accept`, `drop`, `jump <chain>`), replacing dozens of sequential rules with a single hash lookup:
  ```nft
  tcp dport vmap { 22 : jump ssh_rules, 80 : accept, 443 : accept }
  ```

### 3.4 Verdicts: `accept`, `drop`, `reject`, `jump`, `goto`, `return`

- **`accept` / `drop` / `reject`**: Terminal verdicts for the current hook (note: `accept` in one base chain still passes the packet to higher-priority base chains at the *same* or *later* hooks!).
- **`jump <chain>`**: Pushes return address onto call stack; if `<chain>` ends or hits `return`, execution resumes at the next rule in the calling chain.
- **`goto <chain>`**: Transfers control without pushing a return address; `return` inside `<chain>` returns to the *caller's* caller (or evaluates base chain policy).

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

*(Note: `iptables` also has a `security` table for SELinux/AppArmor `SECMARK` running after `filter`.)*

---

## 5. Internal Mechanisms

### 5.1 `nf_tables` Bytecode VM and Netlink Transactions

When `nft -f /etc/nftables.conf` runs:
1. `libnftables` lexes and parses the configuration into an AST and compiles each rule into a sequence of **expressions** (e.g., `meta load l4proto`, `cmp eq 6`, `payload load transport 2 bytes @2`, `lookup set`, `immediate verdict accept`).
2. Expressions operate on a small array of 32-bit/128-bit **registers** (`NFT_REG32_00`..`NFT_REG32_15` and `NFT_REG_VERDICT`).
3. `libmnl` sends all table, chain, set, and rule operations inside a single `NFNL_MSG_BATCH_BEGIN` ... `NFNL_MSG_BATCH_END` Netlink transaction.
4. The kernel validates the entire batch atomically. If any rule has an error, the entire batch is rolled back—preventing half-loaded, broken firewalls.

### 5.2 `iptables-nft` vs. `iptables-legacy` Coexistence Hazard

On Debian 10+, Ubuntu 20.04+, and RHEL 8+, `/usr/sbin/iptables` is a symlink (managed by `update-alternatives` on Debian) to `xtables-nft-multi` (`iptables-nft`), which stores rules inside `nf_tables` (typically in tables named `ip filter`, `ip nat`, etc.).
- **Hazard**: If one tool (e.g., Docker or a legacy script) calls `iptables-legacy` while another uses `nft` or `iptables-nft`, **both** engines register callbacks at the same Netfilter hooks! A packet accepted by `iptables-legacy` can still be dropped by an `nftables` base chain with `policy drop` at the same hook, creating baffling silent drops.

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

### 7.1 `nft` (13-Dimension Analysis)

1. **Binary identity**: `/usr/sbin/nft`, from the `nftables` package (uses `libnftables`).
2. **Purpose & problem solved**: Unified CLI for inspecting, loading, and atomically modifying `nf_tables` tables, chains, sets, maps, flowtables, and rules.
3. **Syntax grammar**: `nft [OPTIONS] <COMMAND> <OBJECT> [SPECIFICATION]`
   - Commands: `list`, `add`, `insert`, `replace`, `delete`, `flush`, `create`, `monitor`.
   - Objects: `ruleset`, `table`, `chain`, `rule`, `set`, `map`, `element`, `flowtable`.
4. **Options & modifiers**:
   - `-f <file>`: Load ruleset atomically from file.
   - `-c` (`--check`): Dry-run validate syntax and kernel compatibility without committing.
   - `-a` (`--handle`): Print rule/chain/set numeric handles (required for `delete rule ... handle <N>`).
   - `-n` (`--numeric`): Disable DNS/service name resolution.
   - `-j` (`--json`): Output or accept JSON format.
   - `-s` (`--stateless`): Omit dynamic elements/counters when listing.
5. **Input**: CLI arguments, `-f <file>`, or `stdin` (`nft -f -`).
6. **Output**: `stdout` in canonical `nftables` syntax (can be redirected directly to `/etc/nftables.conf`) or JSON (`-j`). Errors go to `stderr` with caret (`^`) highlighting.
7. **Side effects**: Immediately mutates live kernel `nf_tables` state; does **not** persist to disk automatically.
8. **Permissions**: Requires `CAP_NET_ADMIN` (`root` or `sudo`).
9. **Exit status**: `0` on success; `1` on syntax/semantic/Netlink error; `2` on invalid CLI option.
10. **Verification**: `sudo nft list ruleset -a` (shows live kernel state and handles).
11. **Error diagnosis**:
    - `Error: Could not process rule: Operation not supported`: Missing kernel module (e.g., `nft_nat`) or unsupported hook/family combination.
    - `Error: Could not process rule: No such file or directory`: Referenced table, chain, or set does not exist.
12. **Discovery**: `man 8 nft`, `nft --help`, `nft describe <expr>` (e.g., `nft describe ct state`).
13. **Distribution/version notes**: `inet` NAT requires Linux 5.2+; `netdev` egress hook requires Linux 5.16+.

### 7.2 `iptables` (13-Dimension Analysis)

1. **Binary identity**: `/usr/sbin/iptables` (symlink to `xtables-nft-multi` or `xtables-legacy-multi`), package `iptables` / `iptables-nft`.
2. **Purpose & problem solved**: Manages IPv4 `x_tables` (or translated `nf_tables`) filtering, NAT, and mangling rules.
3. **Syntax grammar**: `iptables [-t <table>] <COMMAND> <chain> [rule-num] <match-specs> -j <TARGET> [target-opts]`
   - Commands: `-A` (append), `-I` (insert), `-D` (delete), `-R` (replace), `-L` (list), `-S` (save-format list), `-F` (flush), `-P` (policy), `-N` (new chain), `-X` (delete chain), `-Z` (zero counters).
4. **Options & modifiers**: `-v` (verbose: packet/byte counters, interfaces), `-n` (numeric), `--line-numbers`, `-m <ext>` (load match extension like `conntrack`, `multiport`, `limit`).
5. **Input**: CLI arguments (`iptables-restore` reads `stdin`/file).
6. **Output**: `stdout` tabular (`-L -v -n`) or rule-spec (`-S`).
7. **Side effects**: Mutates live kernel rules immediately; non-persistent across reboots unless saved.
8. **Permissions**: `CAP_NET_ADMIN` (`root`).
9. **Exit status**: `0` success; `1` general/kernel error; `2` invalid CLI syntax; `4` resource/lock error (with `-w`).
10. **Verification**: `sudo iptables -S` or `sudo iptables -L -v -n --line-numbers`; `iptables-save`.
11. **Error diagnosis**:
    - `Another app is currently holding the xtables lock`: Legacy lock contention; pass `-w 5` to wait.
    - `iptables v1.8.x (nf_tables): ...`: Confirms you are running `iptables-nft`.
12. **Discovery**: `man 8 iptables`, `man 8 iptables-extensions`, `iptables -m conntrack --help`.
13. **Distribution/version notes**: Debian/Ubuntu switchable via `update-alternatives --config iptables`; RHEL 9 removed `iptables-legacy` kernel support entirely (only `iptables-nft` is supported).

---

## 8. Configuration Language: `nftables.conf`

`/etc/nftables.conf` is parsed by `nft -f` (via `libnftables`) at boot (`nftables.service`) or manual reload.

### 8.1 Lexical & Syntactic Structure
- **Comments**: `#` to end of line.
- **Statements**: Terminated by newline or semicolon `;`. Blocks enclosed in `{ ... }`.
- **Variables**: `define LAN_IF = "eth1"` (referenced as `$LAN_IF`).
- **Includes**: `include "/etc/nftables.d/*.nft"` (lexicographical globbing).
- **Idempotency**: Always begin `/etc/nftables.conf` with `flush ruleset` (or `table ...; delete table ...`) so reloads do not duplicate rules:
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

      chain input {
          type filter hook input priority filter; policy drop;
          iif "lo" accept
          ct state invalid drop
          ct state established,related accept
          ip saddr $ADMIN_NET tcp dport @allowed_tcp accept
          counter drop
      }
  }
  ```

### 8.2 Data Types, Scope, and Validation
- **Types**: `ipv4_addr`, `ipv6_addr`, `ether_addr`, `inet_proto`, `inet_service` (ports), `ifname`, `mark`, `verdict`.
- **Scope**: `define` variables are file/include-scoped; `set` and `map` objects are table-scoped (`@set_name`).
- **Validation**: `sudo nft -c -f /etc/nftables.conf` checks syntax and kernel compatibility with **zero** side effects.
- **Error Behavior**: **Fail-closed / atomic**. If `nft -f` fails on any line, the entire transaction aborts and the existing kernel ruleset remains untouched.

---

## 9. Installation and Implementation

**Debian / Ubuntu**:
```bash
sudo apt update && sudo apt install -y nftables
sudo systemctl enable --now nftables
# Check iptables backend:
update-alternatives --display iptables
```
**RHEL 9 / Rocky Linux 9**:
```bash
sudo dnf install -y nftables
sudo systemctl enable --now nftables
# Note: On RHEL 9, firewalld uses nftables by default; do not run both nftables.service and firewalld simultaneously.
```

### Migrating `iptables` to `nftables`
Use `iptables-translate` (single rule) or `iptables-restore-translate` (full dump):
```bash
iptables-save > /tmp/rules.v4
iptables-restore-translate -f /tmp/rules.v4 > /tmp/ruleset.nft
sudo nft -c -f /tmp/ruleset.nft
```
*(Always refactor translated output to merge `ip` and `ip6` into a single `inet` table and replace linear rules with sets/`vmap`.)*

---

## 10. Verification

1. **Syntax check**: `sudo nft -c -f /etc/nftables.conf` (exit `0`, no output).
2. **Inspect live ruleset with counters**: `sudo nft list ruleset`.
3. **Verify no `iptables-legacy` conflict**:
   ```bash
   sudo iptables-legacy -L -n 2>/dev/null || echo "No legacy rules"
   ```
4. **Live packet tracing**:
   ```bash
   sudo nft add rule inet filter input tcp dport 8080 meta nftrace set 1
   sudo nft monitor trace
   ```

---

## 11. Troubleshooting

- **Symptom: Rule added, but traffic still dropped**:
  - Check *all* base chains attached to the hook (`nft list chains`). Another table (e.g., Docker's `ip filter` via `iptables-nft` or a higher-priority chain) may be dropping the packet.
  - Remember: `accept` in one base chain does **not** bypass another base chain at the same hook!
- **Symptom: `nft -f` fails with `Could not process rule: File exists`**:
  - Missing `flush ruleset` at top of file, or conflicting chain priority/type redefinition.
- **Symptom: `iptables` rules not visible in `nft list ruleset`**:
  - `iptables` is pointing to `iptables-legacy` instead of `iptables-nft`. Check `iptables -V`.

---

## 12. Security

- **Default-Drop Policy**: Always set `policy drop;` on `input` and `forward` base chains so an empty or flushed chain fails closed.
- **Atomic Updates Only**: Never run `nft flush ruleset` followed by separate `nft add` commands on a live remote host—there is a brief window with no rules (or worse, if `ssh` drops mid-script). Always load via `nft -f` with `flush ruleset` inside the same file.
- **Beware of `iptables` + `nft` Mixing**: Audit `lsmod | grep ip_tables` to ensure legacy `x_tables` is not silently running alongside `nf_tables`.

---

## 13. Advanced Engineering

- **`flowtable` Hardware/Software Offload**: For high-throughput routers, `nftables` supports `flowtable` fast-path offloading, bypassing `NF_INET_FORWARD` and full Netfilter traversal for `ESTABLISHED` flows:
  ```nft
  flowtable f {
      hook ingress priority 0; devices = { eth0, eth1 };
  }
  chain forward {
      type filter hook forward priority 0; policy drop;
      ip protocol { tcp, udp } flow add @f
      ct state established,related accept
  }
  ```
- **JSON API (`libnftables` / `nft -j`)**: Automation tools can consume and emit deterministic JSON ASTs via `nft -j list ruleset`.

---

## 14. Laboratory: `nftables` Sets, `vmap`, and `iptables` Migration

1. **Learning objective**: Build an `inet` `nftables` ruleset using named sets and verdict maps, translate an `iptables` ruleset, and diagnose a multi-chain priority/backend conflict.
2. **Required knowledge**: E1, `ip netns`, `nft` CLI.
3. **Required environment**: Linux host with `nftables`, `iptables`, `iptables-translate`.
4. **Topology**: Single network namespace `ns_fw` with `lo` and a `veth` pair (`10.20.0.1/24` ↔ `10.20.0.2/24`).
5. **Addressing**: Host `10.20.0.1/24`, `ns_fw` `10.20.0.2/24`.
6. **Initial conditions**: Empty ruleset inside `ns_fw`.
7. **Tasks**:
   - Create `ns_fw`, attach `veth`, and load an `inet` table with a named set `web_ports { type inet_service; elements = { 80, 443 }; }` and a `vmap` dispatching `22`, `80`, `443` to chains/verdicts.
   - Translate `iptables -A INPUT -p tcp -m multiport --dports 80,443 -m conntrack --ctstate NEW -j ACCEPT` using `iptables-translate`.
8. **Expected behavior**: `nft -c -f` validates cleanly; traffic to `80`/`443` increments counters.
9. **Verification**: `ip netns exec ns_fw nft list ruleset` shows counters incrementing on `@web_ports`.
10. **Fault Injection**:
    - **Fault A**: Add a second `table inet extra` with `chain input { type filter hook input priority 10; policy drop; }` (no `accept` rules). Observe that traffic accepted by priority `0` is still dropped by priority `10`.
    - **Fault B**: Insert a rule using `iptables-legacy` (if available) and verify it does not appear in `nft list ruleset`.
11. **Troubleshooting guide**: Inspect all base chains with `nft list ruleset` and trace with `meta nftrace set 1`.
12. **Cleanup**: `ip netns del ns_fw`.
13. **Further experiments**: Add `flags timeout` to a dynamic set and auto-populate IPs exceeding a rate limit (`add @blocklist { ip saddr timeout 60s }`).

---

## 15. Assessment

- **Level 1**: List the six `nftables` families and state which family handles both IPv4 and IPv6.
- **Level 2**: Explain why `accept` in a priority `-10` `input` chain does not prevent a priority `0` `input` chain from dropping the packet.
- **Level 3**: Translate `iptables -A FORWARD -i eth0 -o eth1 -p tcp --dport 443 -m conntrack --ctstate NEW -j ACCEPT` into `nftables` syntax.
- **Level 4**: Compare the algorithmic time complexity and kernel memory model of 500 sequential `iptables` rules versus a single `nftables` named set + `vmap`.
- **Level 5**: Design an atomic `nftables` migration plan for a production RHEL 9 server currently running `iptables-nft` rules without dropping active SSH or database connections.

---

## 16. References

1. Netfilter Project — *nftables Wiki*: https://wiki.nftables.org/
2. `nft(8)` Linux Programmer's Manual (`man 8 nft`)
3. `iptables(8)` and `iptables-translate(8)` Linux Programmer's Manuals
4. Linux Kernel Source: `net/netfilter/nf_tables_api.c` & `Documentation/networking/nf_tables.rst`
5. Red Hat Enterprise Linux 9 Documentation — *Configuring and Managing Networking: Using nftables*
