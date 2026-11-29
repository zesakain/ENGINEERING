# Technical Standards Index

This index catalogues **non-IETF industry, IEEE, POSIX, Linux Foundation, OCI, NIST, CIS, and W3C standards** referenced across Systems Engineering Academy (SEA) Domains A–M.

---

## 1. Networking & Layer-2 Standards (Domain D)

| Standard | Issuing Body | Scope & Engineering Relevance | Official Reference |
| :--- | :--- | :--- | :--- |
| **IEEE 802.3** | IEEE | Ethernet physical and MAC sublayer (frame format, 1500-byte standard MTU, CRC-32 FCS, CSMA/CD history, multi-gigabit PHYs). | [IEEE 802.3 Working Group](https://www.ieee802.org/3/) |
| **IEEE 802.1Q** | IEEE | Bridges and Bridged Networks: 4-byte VLAN tag (`TPID 0x8100`, 12-bit VID `1–4094`, PCP QoS bits), trunking, and MSTP. | [IEEE 802.1Q](https://1.ieee802.org/tsn/802-1q/) |
| **IEEE 802.3ad / 802.1AX** | IEEE | Link Aggregation & LACP: bonding multiple physical links into a single logical interface (`802.3ad` was moved into `802.1AX`). | [IEEE 802.1AX](https://1.ieee802.org/802-1ax/) |

---

## 2. Operating System & Filesystem Standards (Domains A, B, C)

| Standard | Issuing Body | Scope & Engineering Relevance | Official Reference |
| :--- | :--- | :--- | :--- |
| **POSIX.1-2017** (IEEE Std 1003.1-2017) | IEEE / The Open Group | Standardizes C APIs (`fork`, `exec`, `pthread`, sockets), shell/utilities (`sh`, `sed`, `awk`), and signal semantics across UNIX-like OSes. | [The Open Group Base Specifications Issue 7](https://pubs.opengroup.org/onlinepubs/9699919799/) |
| **POSIX.1-2024** (IEEE Std 1003.1-2024) | IEEE / The Open Group | Issue 8 update adding `strlcpy`/`strlcat`, `getentropy`, `posix_spawn` enhancements, and updated utility flags. | [The Open Group Base Specifications Issue 8](https://pubs.opengroup.org/onlinepubs/9799919799/) |
| **FHS 3.0** (Filesystem Hierarchy Standard) | Linux Foundation | Defines standard directory layout (`/bin`, `/etc`, `/var`, `/usr`, `/srv`, `/run`, `/opt`) and host-specific vs. shareable state separation. | [FHS 3.0 Specification](https://refspecs.linuxfoundation.org/FHS_3.0/fhs/index.html) |

---

## 3. Container & Cloud-Native Specifications (Domain H)

| Standard | Issuing Body | Scope & Engineering Relevance | Official Reference |
| :--- | :--- | :--- | :--- |
| **OCI Runtime Specification** | Open Container Initiative | Defines `config.json`, container lifecycle (`create`, `start`, `kill`, `delete`), Linux namespaces, cgroups, and seccomp integration (`runc`, `crun`). | [opencontainers/runtime-spec](https://github.com/opencontainers/runtime-spec) |
| **OCI Image Specification** | Open Container Initiative | Defines content-addressable image manifests, image indexes (multi-arch), filesystem layers, and configuration JSON. | [opencontainers/image-spec](https://github.com/opencontainers/image-spec) |

---

## 4. Security Governance, Architecture & Baselines (Domain J)

| Standard | Issuing Body | Scope & Engineering Relevance | Official Reference |
| :--- | :--- | :--- | :--- |
| **NIST SP 800-53 (Rev. 5)** | NIST | Comprehensive catalog of security and privacy controls (Access Control `AC`, Audit `AU`, Configuration Management `CM`, System & Comms Protection `SC`). | [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) |
| **NIST SP 800-207** | NIST | Zero Trust Architecture (ZTA): policy engine/administrator/enforcement point, identity-based micro-segmentation, eliminating implicit network trust. | [NIST SP 800-207](https://csrc.nist.gov/pubs/sp/800/207/final) |
| **NIST SP 800-61 (Rev. 2)** | NIST | Computer Security Incident Handling Guide: Preparation, Detection & Analysis, Containment/Eradication/Recovery, Post-Incident Activity. | [NIST SP 800-61 Rev. 2](https://csrc.nist.gov/pubs/sp/800/61/r2/final) |
| **CIS Benchmarks** | Center for Internet Security | Consensus configuration hardening baselines (Level 1 Server, Level 2 High-Security) for Debian, RHEL, PostgreSQL, Nginx, Docker, and Kubernetes. | [CIS Benchmarks](https://www.cisecurity.org/cis-benchmarks) |

---

## 5. Observability & Distributed Tracing Standards (Domains K, L)

| Standard | Issuing Body | Scope & Engineering Relevance | Official Reference |
| :--- | :--- | :--- | :--- |
| **W3C Trace Context** | W3C | Standardizes HTTP propagation headers (`traceparent` and `tracestate`) for vendor-neutral distributed tracing across proxies and microservices. | [W3C Trace Context](https://www.w3.org/TR/trace-context/) |
