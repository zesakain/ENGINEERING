# Learning Methodology & Subject Standard

This document defines how every subject, command, configuration format, and laboratory in **Systems Engineering Academy (SEA)** is structured and taught.

---

## 1. The 16-Section Subject Standard

Every subject module under `subjects/` follows a canonical 16-section structure (adapted only where the nature of a foundational theory topic requires merging implementation sections):

1. **Introduction and Problem Definition**: What the technology is, what problem it solves, why that problem exists, alternatives, and historical motivation.
2. **History and Terminology**: Evolution, key design decisions, etymology, abbreviation expansions, and canonical vocabulary.
3. **Fundamentals**: Core concepts, mathematical/logical foundations, protocol models, and abstractions.
4. **Architecture**: Components, responsibilities, data flow, control flow, IPC/network boundaries.
5. **Internal Mechanisms**: Kernel interactions, syscalls, process/memory model, packet/protocol exchanges, config loading, execution lifecycle.
6. **Dependencies**: Required OS facilities, packages, services, network reachability, permissions, and external systems—and *why* each is required.
7. **Command-Line Interface**: Deep analysis of relevant executables (see Section 2 below).
8. **Configuration Language**: Grammar, directives, data types, scope, precedence, validation tools, and runtime interpretation (see Section 3 below).
9. **Installation and Implementation**: Manual, transparent deployment first (explaining package resolution, unit creation, paths, and permissions) before any automation.
10. **Verification**: Proving correctness via service status, config syntax checks, protocol-level probes, logs, and expected vs. failure indicators.
11. **Troubleshooting**: Failure modes, systematic diagnostic workflows, log/error interpretation, and root-cause isolation.
12. **Security**: Attack surface, least privilege, hardening, secrets handling, and safe defaults.
13. **Advanced Engineering**: Performance tuning, high availability, scaling limits, and architectural trade-offs.
14. **Laboratory**: Reproducible hands-on experiments and deliberate failure-injection exercises.
15. **Assessment**: Conceptual, practical, and troubleshooting evaluations tied to Competency Levels 1–5.
16. **References**: Primary sources—official documentation, RFCs, Linux man-pages, kernel docs, and standards.

---

## 2. Command-Line Learning Standard

Commands are **never** presented as magic incantations to memorize. Every major CLI tool (e.g., `ip`, `ss`, `systemctl`, `journalctl`, `nft`, `iptables`, `dig`, `tcpdump`, `ldapsearch`, `openssl`, `postfix`, `doveadm`, `nginx`, `haproxy`, `ansible`) is analyzed across 13 dimensions:

1. **Binary identity**: Executable path, package ownership, and suite (e.g., `ip` from `iproute2`).
2. **Purpose & problem solved**: Why the tool exists.
3. **Syntax grammar**: Commands, subcommands, objects, positional arguments, short/long flags.
4. **Options & modifiers**: Key flags and how they alter behavior.
5. **Input**: Arguments, `stdin`, environment variables, or config files consumed.
6. **Output**: `stdout` format, machine-readable modes (e.g., `-j` JSON), and `stderr` diagnostics.
7. **Side effects**: Kernel state, filesystem changes, or runtime vs. persistent mutations.
8. **Permissions**: Required UID/GID, capabilities (e.g., `CAP_NET_ADMIN`), or `sudo` scope.
9. **Exit status**: Meaning of `0` and non-zero return codes.
10. **Verification**: How to inspect the resulting state independently.
11. **Error diagnosis**: Interpreting common failure messages.
12. **Discovery**: How to find help locally (`--help`, `man`, `info`, `apropos`, `whatis`, `type`, `command -v`, `/usr/share/doc/`).
13. **Distribution/version notes**: Differences across Debian/Ubuntu, RHEL-family, and upstream versions.

---

## 3. Configuration-as-a-Language Standard

Every configuration format is taught as a formal language:
- **Purpose & parser**: Which daemon/library reads it and when (startup, reload, dynamic).
- **Lexical & syntactic structure**: Blocks, statements, key-value pairs, indentation sensitivity, quoting, comments.
- **Data types & primitives**: Strings, integers, CIDR blocks, durations, booleans, regexes, DNs.
- **Scope & inheritance**: Global vs. block vs. per-host/per-location precedence and override rules.
- **Validation**: Built-in syntax/semantic checkers (e.g., `named-checkconf`, `sshd -t`, `nginx -t`, `nft -c -f`, `visudo -c`, `postconf`).
- **Error behavior**: Fail-closed vs. fail-open, partial reloads, and log destinations.

---

## 4. Laboratory & Failure-Injection Strategy

### 4.1 Reproducible Environments
Laboratories are designed for **KVM/QEMU + libvirt** (primary), **Linux network namespaces** (lightweight kernel/networking labs), and **OCI containers** (service isolation labs), with VirtualBox/Vagrant notes where helpful.

### 4.2 Standard 13-Point Lab Template
Every laboratory specifies:
1. Learning objective
2. Required knowledge (prerequisite subjects)
3. Required environment
4. Network/system topology (Mermaid + ASCII)
5. Addressing & naming plan
6. Initial conditions
7. Tasks (step-by-step for guided labs; requirements-only for challenges)
8. Expected behavior
9. Verification commands & expected outputs
10. Failure scenarios (deliberate fault injection)
11. Systematic troubleshooting guide
12. Cleanup and recovery
13. Further experiments

### 4.3 Failure Injection Philosophy
Learners must encounter and diagnose realistic failures—wrong subnet masks, missing routes, asymmetric NAT, misordered firewall rules, broken DNS delegation, expired/mismatched X.509 SANs, LDAP ACL/schema errors, SMTP auth failures, non-idempotent playbooks—using a structured top-down/bottom-up OSI & kernel-path diagnostic method rather than trial-and-error edits.

---

## 5. Technical Reference & Quality Assurance Strategy

### 5.1 Source Hierarchy
1. Official project documentation & RFCs / IEEE / IETF / ISO standards
2. Linux `man-pages` and Linux kernel documentation (`Documentation/`)
3. Official distribution manuals (Debian Administrator's Handbook, Red Hat Documentation)
4. Reputable engineering texts and academic papers

### 5.2 Subject Lifecycle & Quality Gate
Every subject tracks an explicit status in its metadata and the master tracker:
`Planned` → `Researching` → `Drafting` → `Under Technical Review` → `Under Practical Validation` → `Complete` (or `Needs Revision`).

No subject is marked `Complete` until all 16 sections are verified against primary documentation, distribution differences are explicitly noted, and associated labs/assessments pass validation.
