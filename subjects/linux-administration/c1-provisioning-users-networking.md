# C1: System Provisioning, Identity, Networking, Packages, and Access Control

> **Module Code:** `SEA-C1`
> **Domain:** Linux Systems Administration
> **Status:** Complete
> **Prerequisites:** Linux Kernel & Boot Process, TCP/IP Fundamentals, DNS & DHCP Protocols

---

## 1. Introduction and Problem Definition

### 1.1 The Problem
A freshly allocated bare-metal server, virtual machine, or cloud instance begins life as an unconfigured collection of hardware or virtualized devices with no organizational identity, no synchronized clock, no network reachability policy, no authorized human or service accounts, and an unpatched software baseline. **System provisioning and baseline administration** is the discipline of transforming an inert or freshly booted machine into a deterministic, reachable, time-synchronized, identity-enforced, and maintainable production host.

Without standardized provisioning and lifecycle management:
- **Configuration drift** causes ostensibly identical hosts to behave differently under load or failure.
- **Clock skew** breaks Kerberos tickets, TLS certificate validation, distributed consensus (Raft/Paxos), and log correlation.
- **Ad-hoc network configuration** produces asymmetric routing, broken DNS resolution, or unreachable hosts after reboot.
- **Uncontrolled user and privilege management** leaves orphaned accounts, shared root credentials, and un-audited `sudo` access.
- **Inconsistent package and service lifecycles** leave known CVEs unpatched or cause unplanned downtime during upgrades.

### 1.2 Scope of This Module
This module covers the complete Day-0 through Day-2 administrative lifecycle of a Linux host across both **Debian/Ubuntu** and **RHEL-family (RHEL, Rocky, AlmaLinux, Fedora)** distributions:
- **Day-0 Provisioning:** PXE/iPXE network boot, unattended installers (Preseed/Autoinstall, Kickstart), and `cloud-init`.
- **Host Identity & Time:** Hostnames, `/etc/hosts`, NSS, timezones (`timedatectl`), and NTP via `chrony`.
- **Networking & DNS:** Interface management (`Netplan` + `systemd-networkd` vs. `NetworkManager` / `nmcli`), static/DHCP addressing, routing, and DNS resolution (`systemd-resolved`, `/etc/resolv.conf`).
- **Identity & Access:** Local user/group lifecycle, SSH (`sshd_config`, key-based auth, hardening), and `sudo` policy.
- **Software & Service Lifecycle:** Package management (`apt`/`dpkg` vs. `dnf`/`rpm`), `systemd` unit lifecycle, unattended/controlled upgrades, and baseline hardening.

---

## 2. History and Terminology

### 2.1 Evolution of Linux Provisioning & Networking
- **1990s–2000s (Manual & Kickstart/Preseed):** Administrators booted from CD/ISO or early PXE (Intel Wired for Management, 1999) and fed declarative answer files—Red Hat **Kickstart** (1999) and Debian **Preseed**—to installers. Networking relied on `ifupdown` (`/etc/network/interfaces`) on Debian and `network-scripts` (`/etc/sysconfig/network-scripts/ifcfg-*`) on Red Hat.
- **2010s (Cloud & systemd Era):** **cloud-init** (originally created by Canonical for Ubuntu on AWS EC2) standardized instance initialization across cloud providers using metadata services and `#cloud-config` YAML. `systemd` replaced SysVinit and introduced `hostnamed`, `timedated`, `networkd`, and `resolved`. Red Hat adopted **NetworkManager** as the default; Ubuntu introduced **Netplan** (2016) as a YAML abstraction over `systemd-networkd` and NetworkManager.
- **2020s (Immutable & Declarative):** Ubuntu replaced Debian-Installer/Preseed with **Subiquity Autoinstall** (YAML); RHEL 9 deprecated `ifcfg-rh` scripts in favor of NetworkManager **keyfiles** (`.nmconnection`); `chrony` replaced the legacy `ntpd` daemon across both Debian/Ubuntu and RHEL-family distributions.

### 2.2 Canonical Vocabulary

| Term | Expansion / Definition |
| :--- | :--- |
| **PXE** | Preboot Execution Environment — firmware-level network boot standard using DHCP + TFTP. |
| **iPXE** | Open-source PXE implementation supporting HTTP, iSCSI, FCoE, and scripted boot menus. |
| **IMDS** | Instance Metadata Service — link-local HTTP endpoint (`169.254.169.254`) serving cloud-init data. |
| **NSS** | Name Service Switch (`/etc/nsswitch.conf`) — glibc dispatcher for hosts, passwd, group lookups. |
| **Stratum** | Distance in hops from a reference atomic/GPS clock (Stratum 0 = hardware, Stratum 1 = primary server). |
| **Slewing vs. Stepping** | Slewing gradually adjusts clock frequency; stepping jumps the clock instantaneously. |
| **NTS** | Network Time Security (RFC 8915) — TLS/AEAD authentication for NTP. |
| **PAM** | Pluggable Authentication Modules — modular authentication stack in `/etc/pam.d/`. |
| **Keyfile** | INI-style connection profile used natively by NetworkManager (`/etc/NetworkManager/system-connections/`). |
| **Deb822** | Modern RFC 822-style multiline repository format used by `apt` (`/etc/apt/sources.list.d/*.sources`). |

---

## 3. Fundamentals

### 3.1 Network Booting (PXE & iPXE)
A bare-metal host with no OS on disk relies on its NIC firmware (BIOS Legacy PXE or UEFI PXE/HTTP Boot) to obtain an IP address and locate a Network Bootstrap Program (NBP).

```
Client (NIC Firmware)              DHCP Server                  TFTP / HTTP Server
        |                               |                               |
        |--- DHCPDISCOVER (Opt 93) ---->|                               |
        |<-- DHCPOFFER (Opt 66, 67) ----|                               |
        |--- DHCPREQUEST -------------->|                               |
        |<-- DHCPACK -------------------|                               |
        |                                                               |
        |--- TFTP RRQ / HTTP GET (NBP: pxelinux.0 or ipxe.efi) -------->|
        |<-- NBP Binary ------------------------------------------------|
        |--- Fetch kernel (vmlinuz), initrd, and kickstart/autoinstall->|
        |<-- Kernel + Initrd + Answer File -----------------------------|
```

- **DHCP Option 93 (Client System Architecture Type):** Tells the DHCP server whether the client is BIOS (`0x0000`) or UEFI x86_64 (`0x0007` / `0x0009`), enabling conditional boot filename selection.
- **DHCP Option 66 (`next-server` / `tftp-server-name`) & Option 67 (`bootfile-name`):** Specify the server IP and path to the NBP.
- **iPXE Chainloading:** Standard PXE uses TFTP (UDP, slow over WAN/lossy links). Chainloading `undionly.kpxe` or `ipxe.efi` upgrades the stack to HTTP/HTTPS, cutting kernel/initrd transfer times from minutes to seconds.

### 3.2 Time Synchronization Theory
Linux maintains two clocks:
1. **System Clock (Kernel Clock):** Software counter driven by CPU/HPET/TSC interrupts, measuring seconds since the Unix Epoch (`1970-01-01T00:00:00Z`).
2. **Hardware Clock (RTC — Real-Time Clock):** Battery-backed CMOS chip on the motherboard that runs when powered off.

Crystal oscillators drift with temperature (typically 10–50 ppm, or ~1–4 seconds/day). **NTP (RFC 5905)** measures round-trip delay $\delta$ and clock offset $\theta$ using four timestamps ($T_1, T_2, T_3, T_4$):

$$\delta = (T_4 - T_1) - (T_3 - T_2), \qquad \theta = \frac{(T_2 - T_1) + (T_3 - T_4)}{2}$$

`chronyd` uses linear regression over recent samples to estimate both current offset and frequency drift rate, adjusting the kernel clock via `adjtimex(2)` (slewing) rather than jumping time backward—which would corrupt database WALs, `make` timestamps, and TLS session caches.

### 3.3 User & Privilege Model
Linux separates **authentication** (who you are), **authorization** (what you may do), and **accounting** (what you did).
- **UID 0 (`root`):** Bypasses traditional DAC (Discretionary Access Control) checks in the kernel.
- **UID Ranges:**
  - `0`: Superuser (`root`).
  - `1–999` (Debian/RHEL): System/service accounts (e.g., `sshd`, `chrony`, `_apt`). Debian reserves `100–999` for dynamic system users; RHEL reserves `201–999` for dynamic and `<200` for static system UIDs.
  - `1000–60000`: Regular interactive users.
  - `65534` (`nobody` / `nogroup`): Unprivileged fallback UID.

---

## 4. Architecture

### 4.1 `cloud-init` Execution Pipeline
`cloud-init` integrates into `systemd` across four ordered boot stages so that network, storage, and users are configured before application services start:

```mermaid
flowchart LR
    G["1. Generator<br/>(cloud-init-generator)"] --> L["2. Local Stage<br/>(cloud-init-local.service)<br/>Pre-network, IMDS/NoCloud"]
    L --> N["3. Network Stage<br/>(cloud-init.service)<br/>Apply netplan/NM, fetch IMDS"]
    N --> C["4. Config Stage<br/>(cloud-config.service)<br/>Users, SSH, packages, write_files"]
    C --> F["5. Final Stage<br/>(cloud-final.service)<br/>runcmd, scripts, phone_home"]
```

### 4.2 Linux Name Resolution & Network Stack
```mermaid
flowchart TD
    App["Application (getaddrinfo)"] --> NSS["glibc NSS (/etc/nsswitch.conf)"]
    NSS -->|"files"| Hosts["/etc/hosts"]
    NSS -->|"resolve"| ResolvD["systemd-resolved (D-Bus / 127.0.0.53:53)"]
    NSS -->|"dns"| ResolvConf["/etc/resolv.conf"]
    ResolvD -->|"Per-link DNS + DNSSEC"| Upstream["Upstream / Split DNS Servers"]
    ResolvConf -->|"Stub symlink or direct"| Upstream
```

### 4.3 Network Management Planes: Debian/Ubuntu vs. RHEL
- **Ubuntu (Server) / Modern Debian:** `Netplan` (`/etc/netplan/*.yaml`) acts as a declarative frontend. At boot (`netplan generate`), it compiles YAML into native unit files under `/run/systemd/network/` for `systemd-networkd` (or `/run/NetworkManager/system-connections/` on desktop).
- **RHEL-family (RHEL 8/9, Rocky, Alma):** `NetworkManager` is the sole default network daemon. `nmcli` and `nmtui` write persistent keyfiles to `/etc/NetworkManager/system-connections/*.nmconnection` (RHEL 9+) or legacy `ifcfg-*` files (RHEL 8). `systemd-networkd` is not installed by default on RHEL.

---

## 5. Internal Mechanisms

### 5.1 Identity & Time Kernel Interactions
- **Hostname:** `systemd-hostnamed` writes `/etc/hostname` and issues the `sethostname(2)` syscall so the kernel `utsname` structure (`uname -n`) updates immediately.
- **Timezone:** `systemd-timedated` atomically replaces `/etc/localtime` with a symlink to `/usr/share/zoneinfo/<Region>/<City>`. The kernel itself always operates in UTC; `glibc` reads `/etc/localtime` in user space to format local time.
- **Chrony:** `chronyd` drops privileges after binding UDP port 123 (or operates unprivileged as a client using ephemeral UDP ports) and calls `adjtimex(2)` (`ntp_adjtime`) to slew the kernel clock frequency (`tick` and `freq` ppm adjustments).

### 5.2 User Authentication & Privilege Escalation
1. **SSH Login:** `sshd` forks a privilege-separated child (`[net]` unprivileged sandbox + `[priv]` monitor). After key exchange and `authorized_keys` signature verification (or PAM password/2FA), `sshd` invokes PAM (`pam_unix.so`, `pam_limits.so`, `pam_systemd.so`), calls `setgid(2)` / `initgroups(3)` / `setuid(2)`, and execs the user's login shell.
2. **Sudo Execution:** `/usr/bin/sudo` is owned by `root:root` with mode `4755` (setuid root). When invoked, the kernel sets EUID=0. `sudo` parses `/etc/sudoers` (and `/etc/sudoers.d/*`), authenticates via PAM (`pam_unix.so`) unless `NOPASSWD` is set, sanitizes the environment (`env_reset`, `secure_path`), logs the command to `syslog`/`journald`, and calls `execve(2)` on the target command.

### 5.3 Package Management Internals
- **Debian/Ubuntu (`dpkg` + `apt`):** `apt` downloads `InRelease`/`Release.gpg` metadata, verifies GPG signatures against `/etc/apt/trusted.gpg.d/` or `Signed-By` keyrings, solves the SAT/dependency graph, downloads `.deb` archives to `/var/cache/apt/archives/`, and invokes `dpkg` to unpack files, run maintainer scripts (`preinst`, `postinst`, `prerm`, `postrm`), and update `/var/lib/dpkg/status`.
- **RHEL-family (`rpm` + `dnf`):** `dnf` (using `libsolv` SAT solver) fetches `repomd.xml` and `repomd.xml.asc`, verifies GPG keys from `/etc/pki/rpm-gpg/`, downloads `.rpm` packages to `/var/cache/dnf/`, and executes `rpm` transactions using `%pre`, `%post`, `%preun`, `%postun` scriptlets while recording state in the SQLite RPM database (`/var/lib/rpm/rpmdb.sqlite`).

---

## 6. Dependencies

| Subsystem | Required Packages / Daemons | Kernel / OS Facilities | Network / Permissions |
| :--- | :--- | :--- | :--- |
| **cloud-init** | `cloud-init`, Python 3, `systemd` | `systemd-generator` | HTTP reachability to `169.254.169.254` or local ISO/NoCloud; root. |
| **Chrony** | `chrony` (`chronyd`, `chronyc`) | `adjtimex(2)`, `CAP_SYS_TIME` | UDP/123 outbound (client) or inbound (server); TCP/4460 for NTS. |
| **Netplan / networkd** | `netplan.io`, `systemd` | Netlink (`NETLINK_ROUTE`), `CAP_NET_ADMIN` | Root to apply; `/etc/netplan/` mode `0600` (secrets). |
| **NetworkManager** | `NetworkManager`, `nmcli` | Netlink, `CAP_NET_ADMIN`, D-Bus | Root or `polkit` authorization (`net.reactivate`). |
| **resolved** | `systemd-resolved` | Loopback `127.0.0.53:53` | UDP/TCP 53 (or TCP 853 for DoT) outbound. |
| **OpenSSH** | `openssh-server` (`sshd`), `openssh-clients` | `AF_INET`/`AF_INET6`, PAM, `/dev/ptmx` | TCP/22 (configurable); root to bind <1024 and switch UIDs. |
| **Sudo** | `sudo` | Setuid bit (`4755`), PAM | `root:root` ownership; `/etc/sudoers` mode `0440`. |

---

## 7. Command-Line Interface (13-Dimension Analysis)

### 7.1 `nmcli` (NetworkManager CLI)
1. **Binary identity:** `/usr/bin/nmcli` (package `NetworkManager` on RHEL, `network-manager` on Debian/Ubuntu).
2. **Purpose:** Inspect and control NetworkManager connections, devices, and networking state.
3. **Syntax grammar:** `nmcli [OPTIONS] OBJECT { COMMAND | help }` where `OBJECT` is `general`, `networking`, `radio`, `connection`, `device`, `agent`, `monitor`.
4. **Options & modifiers:** `-t` (terse, colon-delimited for scripts), `-f <fields>` (select columns), `-p` (pretty), `-g <field>` (get single value), `con mod <name> +ipv4.dns ...` (`+`/`-` to append/remove).
5. **Input:** CLI arguments, interactive password prompts (`--ask`), and D-Bus state from `NetworkManager`.
6. **Output:** Human-readable tables to `stdout` (or `:`-separated with `-t`), errors to `stderr`.
7. **Side effects:** `con mod` writes persistent `.nmconnection` keyfiles; `con up` / `dev reapply` mutates kernel Netlink interfaces, IPs, and routes.
8. **Permissions:** Read operations work as any user; mutations require `root` or `polkit` `org.freedesktop.NetworkManager.settings.modify.system`.
9. **Exit status:** `0` success; `1` unknown/unspecified error; `2` invalid user input; `3` timeout; `4` connection activation failed; `8` network/device not found; `10` connection/device does not exist.
10. **Verification:** `ip addr show`, `ip route show`, `nmcli con show --active`.
11. **Error diagnosis:** `Error: Connection activation failed: IP configuration could not be reserved` → DHCP timeout or static IP conflict (ARP DAD failure).
12. **Discovery:** `nmcli --help`, `man 1 nmcli`, `man 5 nm-settings-keyfile`, `nmcli con mod <id> --help`.
13. **Distribution notes:** Primary tool on RHEL 8/9; optional on Ubuntu Server (where Netplan + `networkd` is default).

### 7.2 `chronyc` (Chrony Control Utility)
1. **Binary identity:** `/usr/bin/chronyc` (package `chrony` on both Debian/Ubuntu and RHEL).
2. **Purpose:** Monitor and dynamically control the `chronyd` time daemon.
3. **Syntax grammar:** `chronyc [OPTIONS] [COMMAND]` (interactive shell if no command is passed).
4. **Options & modifiers:** `-n` (do not resolve hostnames), `-v` (verbose/column headers in some modes), `-4`/`-6` (address family), `-c` (CSV output).
5. **Input:** CLI subcommands (`tracking`, `sources`, `sourcestats`, `makestep`, `waitsync`, `ntpdata`).
6. **Output:** Tabular or key-value telemetry to `stdout`.
7. **Side effects:** Read-only commands have none; `makestep` immediately steps the system clock; `add server` alters runtime peers (non-persistent).
8. **Permissions:** Read-only commands (`tracking`, `sources`) use UDP/323 and work unprivileged; state-mutating commands (`makestep`, `burst`) require Unix domain socket `/run/chrony/chronyd.sock` (root or `chrony`/`_chrony` group).
9. **Exit status:** `0` success; `1` failure (e.g., `506 Cannot talk to daemon` if `chronyd` is stopped).
10. **Verification:** `timedatectl status`, `chronyc tracking` (`System time` offset < 1 ms, `Leap status : Normal`).
11. **Error diagnosis:** `^*` = current synced source, `^+` = combined acceptable, `^?` = unreachable/unusable, `^x` = falseticker.
12. **Discovery:** `man 1 chronyc`, `chronyc help`.
13. **Distribution notes:** Identical binary across distros; daemon user is `_chrony` on Debian/Ubuntu and `chrony` on RHEL.

### 7.3 `useradd` & `chage` (User Lifecycle & Password Aging)
- **`useradd`** (`/usr/sbin/useradd`, pkg `passwd` on Debian / `shadow-utils` on RHEL):
  - **Syntax:** `useradd [OPTIONS] LOGIN` (`-m` create home, `-s` shell, `-u` UID, `-g` primary GID, `-G` supplementary groups, `-r` system account, `-e` expire date).
  - **Input/Side effects:** Reads `/etc/login.defs` and `/etc/default/useradd`, copies `/etc/skel` when `-m` is used, atomically updates `/etc/passwd`, `/etc/shadow`, `/etc/group`, `/etc/gshadow` using `lckpwdf(3)`.
  - **Permissions & Exit codes:** Requires `root` (`CAP_DAC_OVERRIDE`, `CAP_CHOWN`). Exit `0` success, `1` cannot update password file, `2` invalid syntax, `6` specified group does not exist, `9` username already in use.
  - **Distro notes:** On Debian/Ubuntu, `-m` is *not* default in `useradd` (use `useradd -m` or the Perl wrapper `adduser`); on RHEL, `CREATE_HOME yes` is set in `/etc/login.defs` so `useradd` creates `/home/<user>` by default.
- **`chage`** (`/usr/bin/chage`, pkg `passwd` / `shadow-utils`):
  - **Syntax:** `chage [OPTIONS] LOGIN` (`-l` list aging info, `-M` max days, `-m` min days, `-W` warn days, `-I` inactive days after expiry, `-E` account expiration `YYYY-MM-DD`, `-d 0` force password change at next login).
  - **Side effects:** Modifies fields 3–8 in `/etc/shadow`.

### 7.4 `apt` / `dpkg` vs. `dnf` / `rpm`
- **`apt`** (`/usr/bin/apt`, pkg `apt` on Debian/Ubuntu):
  - **Syntax:** `apt [OPTIONS] {update | upgrade | full-upgrade | install | remove | purge | autoremove | search | show}`
  - **Side effects:** `update` refreshes `/var/lib/apt/lists/`; `install`/`upgrade` modifies `/var/lib/dpkg/status` and filesystem. `purge` removes `/etc/` conffiles too; `remove` preserves them.
  - **Exit status:** `0` success, `100` error (e.g., lock held `/var/lib/dpkg/lock-frontend`, broken deps, hash mismatch).
- **`dnf`** (`/usr/bin/dnf`, pkg `dnf` on RHEL 8/9):
  - **Syntax:** `dnf [OPTIONS] {makecache | check-update | upgrade | install | remove | autoremove | provides | repoquery | history}`
  - **Side effects:** Updates `/var/cache/dnf/` and `/var/lib/rpm/rpmdb.sqlite`. `dnf history undo <ID>` can roll back transactions.
  - **Exit status:** `0` success, `1` error, `100` (`check-update` only) updates available.

### 7.5 `resolvectl`, `hostnamectl`, `timedatectl`, `systemctl`, `visudo`, `sshd`
- **`resolvectl`:** (`/usr/bin/resolvectl`, `systemd`). `resolvectl status` inspects per-link DNS servers, DNSSEC, and search domains; `resolvectl query <name>` tests resolution through `systemd-resolved`; `resolvectl flush-caches` clears the local DNS cache.
- **`hostnamectl`:** (`/usr/bin/hostnamectl`, `systemd`). `hostnamectl set-hostname <fqdn>` sets static (`/etc/hostname`), transient, and pretty hostnames.
- **`timedatectl`:** (`/usr/bin/timedatectl`, `systemd`). `timedatectl set-timezone UTC`, `timedatectl set-ntp true` (enables/starts `chronyd` or `systemd-timesyncd`).
- **`visudo`:** (`/usr/sbin/visudo`, `sudo`). Acquires lock on `/etc/sudoers.tmp`, invokes `$EDITOR`, runs syntax parser before committing. `visudo -c -f /etc/sudoers.d/ops` validates drop-in files without editing.
- **`sshd`:** (`/usr/sbin/sshd`, `openssh-server`). `sshd -t` validates `/etc/ssh/sshd_config` and drop-ins; `sshd -T` dumps the effective computed configuration (including defaults and `Match` evaluation with `-C user=...,addr=...`).

---

## 8. Configuration Language

### 8.1 `cloud-init` (`#cloud-config` YAML)
- **Purpose & Parser:** Read by `cloud-init` (Python `PyYAML` + JSONSchema validator) during `config` and `final` stages.
- **Lexical & Syntactic Structure:** Must begin with the exact magic comment `#cloud-config` on line 1. Strictly 2-space-indented YAML (tabs are illegal). Comments start with `#`.
- **Data Types:** Mappings (dicts), sequences (lists), scalars (strings, booleans `true`/`false`, integers), multiline block scalars (`|` literal, `>` folded).
- **Scope & Precedence:** Cloud-init merges user-data, vendor-data, and `/etc/cloud/cloud.cfg.d/*.cfg` (lexicographical order; `99_*` overrides `00_*`).
- **Validation:** `cloud-init schema --config-file user-data.yaml` (or `cloud-init schema --system` on a booted host).
- **Error Behavior:** Invalid YAML syntax causes `cloud-init` to log a traceback to `/var/log/cloud-init.log` and skip module execution (fail-open for boot, fail-closed for the specific module).

```yaml
#cloud-config
hostname: web-01
fqdn: web-01.prod.internal
manage_etc_hosts: true
timezone: UTC
users:
  - name: opsadmin
    groups: sudo
    shell: /bin/bash
    sudo: ALL=(ALL) NOPASSWD:ALL
    ssh_authorized_keys:
      - ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAI... opsadmin@bastion
package_update: true
packages:
  - chrony
  - curl
```

### 8.2 `chrony.conf` (`/etc/chrony/chrony.conf` or `/etc/chrony.conf`)
- **Purpose & Parser:** Read by `chronyd` at startup (and partially re-evaluated via `chronyc reload sources`).
- **Lexical & Syntactic Structure:** Line-oriented, whitespace-delimited directives. `#` or `!` starts a comment.
- **Data Types:** Hostnames/IPs, integer/float seconds, CIDR networks (`allow 10.0.0.0/8`), keyword flags (`iburst`, `nts`, `offline`).
- **Key Directives:**
  - `pool 2.pool.ntp.org iburst` — Queries pool DNS and sends a burst of 4–8 packets at startup for rapid initial sync.
  - `makestep 1.0 3` — Steps the clock if offset > 1.0s during the first 3 updates (prevents multi-hour slews at boot).
  - `driftfile /var/lib/chrony/chrony.drift` — Persists measured oscillator drift across reboots.
  - `rtcsync` — Periodically copies system time to hardware RTC every 11 minutes.
- **Validation & Error Behavior:** `chronyd -p` parses and prints the configuration without starting; invalid syntax causes `chronyd` to exit non-zero (fail-closed).

### 8.3 `sshd_config` (`/etc/ssh/sshd_config` & `/etc/ssh/sshd_config.d/*.conf`)
- **Purpose & Parser:** Read by `sshd` at startup and on `SIGHUP` (`systemctl reload sshd`).
- **Lexical & Syntactic Structure:** Case-insensitive `Keyword Argument(s)` pairs per line. `#` comments. Quotes required only for arguments with spaces.
- **Scope & Inheritance (Critical Rule):** **First match wins** for global directives (unlike most config languages where last wins!). `Include /etc/ssh/sshd_config.d/*.conf` is evaluated at the exact line it appears—so `50-cloud-init.conf` placed at the top overrides directives later in `sshd_config`. `Match` blocks (`Match User`, `Match Address`, `Match Group`) at the bottom override global settings for matching connections.
- **Validation & Error Behavior:** `sshd -t` (syntax) and `sshd -T` (effective config). `sshd` refuses to start or reload if syntax is invalid (fail-closed, preserving existing active sessions).

### 8.4 `/etc/sudoers` & `/etc/sudoers.d/*`
- **Purpose & Parser:** Read dynamically on every `sudo` invocation by `sudoers.so`.
- **Lexical & Syntactic Structure:** EBNF-like policy language. Lines ending in `\` continue. `#include` / `#includedir` are **directives**, not comments!
- **Grammar:** `USER_SPEC HOST_LIST = (RUNAS_USER:RUNAS_GROUP) [TAG_SPEC:] CMND_LIST`
  - Example: `%ops ALL=(ALL:ALL) NOPASSWD: /usr/bin/systemctl restart nginx`
- **Scope & Precedence:** **Last match wins** for a given user/command pair. Files in `/etc/sudoers.d/` are read in lexical order (files containing `.` or ending in `~` are ignored).
- **Validation & Error Behavior:** `visudo -c`. Syntax errors cause `sudo` to fail-closed and refuse privilege escalation.

### 8.5 Netplan YAML (`/etc/netplan/*.yaml`) vs. NetworkManager Keyfile (`.nmconnection`)
- **Netplan YAML:** Strict YAML under `network:` (`version: 2`, `renderer: networkd | NetworkManager`, `ethernets:`, `bonds:`, `vlans:`). Files must be `0600` owned by `root:root`. Validated with `netplan try` (auto-reverts after 120s if unconfirmed) or `netplan generate`.
- **NetworkManager Keyfile:** INI-format (`[connection]`, `[ipv4]`, `[ipv6]`, `[ethernet]`). Must be mode `0600` owned by `root:root`, otherwise NetworkManager ignores the file for security. Reloaded via `nmcli con reload` + `nmcli con up <id>`.

---

## 9. Installation and Implementation (Debian/Ubuntu vs. RHEL-Family)

| Subsystem | Debian / Ubuntu | RHEL / Rocky / AlmaLinux |
| :--- | :--- | :--- |
| **Network Config** | `/etc/netplan/01-netcfg.yaml` (`netplan apply`) | `/etc/NetworkManager/system-connections/eth0.nmconnection` (`nmcli con reload`) |
| **Chrony Config** | `/etc/chrony/chrony.conf` (service `chrony`) | `/etc/chrony.conf` (service `chronyd`) |
| **SSH Service** | `ssh.service` (`openssh-server`) | `sshd.service` (`openssh-server`) |
| **Admin Group** | `sudo` (GID 27) | `wheel` (GID 10) |
| **Package Manager** | `apt` / `dpkg` (`/etc/apt/sources.list.d/*.sources`) | `dnf` / `rpm` (`/etc/yum.repos.d/*.repo`) |
| **Unattended Upgrades** | `unattended-upgrades` (`/etc/apt/apt.conf.d/50unattended-upgrades`) | `dnf-automatic` (`/etc/dnf/automatic.conf`) |
| **User Creation** | `adduser` (interactive) or `useradd -m` | `useradd` (creates home by default) |

### Manual Baseline Implementation Workflow
1. **Hostname & Time:**
   ```bash
   hostnamectl set-hostname app-01.prod.internal
   timedatectl set-timezone UTC
   timedatectl set-ntp true
   ```
2. **Static Networking (Netplan example on Ubuntu):**
   ```yaml
   # /etc/netplan/01-static.yaml (chmod 600)
   network:
     version: 2
     renderer: networkd
     ethernets:
       ens18:
         addresses: [10.20.1.50/24]
         routes:
           - to: default
             via: 10.20.1.1
         nameservers:
           addresses: [10.20.0.10, 10.20.0.11]
           search: [prod.internal]
   ```
   Apply safely with `netplan try --timeout 60`.
3. **Static Networking (nmcli example on RHEL 9):**
   ```bash
   nmcli con mod ens18 ipv4.method manual ipv4.addresses 10.20.1.50/24 \
     ipv4.gateway 10.20.1.1 ipv4.dns "10.20.0.10 10.20.0.11" ipv4.dns-search "prod.internal"
   nmcli con up ens18
   ```
4. **Admin User & Hardened SSH:**
   ```bash
   useradd -m -s /bin/bash -G wheel opsadmin   # use 'sudo' group on Debian/Ubuntu
   install -d -m 700 -o opsadmin -g opsadmin /home/opsadmin/.ssh
   # Place public key in /home/opsadmin/.ssh/authorized_keys with mode 0600
   ```
   Drop `/etc/ssh/sshd_config.d/99-hardening.conf`:
   ```text
   PermitRootLogin no
   PasswordAuthentication no
   KbdInteractiveAuthentication no
   AllowGroups wheel
   ```
   Validate with `sshd -t && systemctl reload sshd` (or `ssh` on Debian/Ubuntu).

---

## 10. Verification and Validation

| Component | Verification Command | Healthy Expected Indicator |
| :--- | :--- | :--- |
| **Hostname** | `hostnamectl` | `Static hostname` matches FQDN; `/etc/hosts` resolves it. |
| **Time / NTP** | `chronyc tracking` | `Leap status : Normal`, `System time` offset < 5 ms, valid Stratum (2–4). |
| **Network IP/Route** | `ip -br addr; ip route` | Interface `UP`, expected CIDR, `default via <gw>` present. |
| **DNS** | `resolvectl query google.com` / `dig @10.20.0.10 ...` | `NOERROR`, expected IP returned, `systemd-resolved` stub active. |
| **SSH** | `sshd -t && sshd -T \| grep -E 'permitroot\|passwordauth'` | Exit `0`; `permitrootlogin no`, `passwordauthentication no`. |
| **Sudo** | `visudo -c && sudo -l -U opsadmin` | `parsed OK`; lists expected allowed commands. |
| **Packages** | `apt-get check` / `dnf check` | Exit `0` with no broken dependencies. |
| **Services** | `systemctl --failed` | `0 loaded units listed.` |

---

## 11. Troubleshooting

### 11.1 10-Step Structured Engineering Diagnostic Method
1. **Define the symptom precisely** (e.g., "SSH hangs after banner" vs. "Connection refused").
2. **Check scope** (single user, single host, or entire subnet?).
3. **Verify recent changes** (`journalctl -u <unit> --since "1 hour ago"`, `/etc/ssh/sshd_config.d/`, `dnf history` / `/var/log/apt/history.log`).
4. **Inspect Layer 1/2 (Link/MAC):** `ip -s link show dev ens18` (carrier `UP`, RX/TX errors = 0).
5. **Inspect Layer 3 (IP/Routing):** `ip addr`, `ip route get <dest>`, `ping -c 2 <gateway>`.
6. **Inspect Layer 4 (Ports/Firewall):** `ss -tulpn`, `nft list ruleset` / `firewall-cmd --list-all`.
7. **Inspect Layer 7 (DNS/Name Resolution):** `resolvectl status`, `dig +trace` or `getent hosts <name>`.
8. **Inspect Service & Config Syntax:** `systemctl status <unit>`, `sshd -t`, `visudo -c`, `chronyd -p`.
9. **Check Security Frameworks:** `ausearch -m avc -ts recent` (SELinux on RHEL) or `aa-status` / `dmesg | grep DENIED` (AppArmor on Ubuntu).
10. **Form hypothesis, test minimal fix, verify, and document.**

### 11.2 Common Failure Modes
- **Netplan permissions too open:** `Permissions for /etc/netplan/01-netcfg.yaml are too open` → `chmod 600 /etc/netplan/*.yaml`.
- **Broken `/etc/resolv.conf` symlink:** Overwritten by a static file or `dhclient` hook, bypassing `systemd-resolved`. Fix: `ln -sf /run/systemd/resolve/stub-resolv.conf /etc/resolv.conf`.
- **SSH `PasswordAuthentication no` overridden:** `50-cloud-init.conf` in `/etc/ssh/sshd_config.d/` has `PasswordAuthentication yes` and is included *before* `sshd_config` settings (first-match-wins). Fix: create `01-hardening.conf` or remove `50-cloud-init.conf`.
- **Chrony stuck at `^?` (unreachable):** Outbound UDP/123 blocked by firewall or DNS failure at boot. Check `ss -uapn | grep chrony` and `tcpdump -ni any port 123`.

---

## 12. Security

- **SSH Hardening:** Disable root login (`PermitRootLogin no`), disable password/keyboard-interactive auth (`PasswordAuthentication no`), restrict to `ssh-ed25519` or ECDSA keys, enforce `MaxAuthTries 3`, `LoginGraceTime 30`, and `AllowUsers`/`AllowGroups`.
- **Sudo Least Privilege:** Never grant `ALL=(ALL) NOPASSWD: ALL` to application or junior accounts. Avoid granting `sudo` to editors (`vim`, `less`, `nano`) or interpreters (`python3`) without `NOEXEC:`—they allow trivial shell escapes (`:!bash`).
- **Package Integrity:** Never use `--nogpgcheck` (`dnf`) or `--allow-unauthenticated` (`apt`) in production. Pin repositories using `Signed-By` in deb822 `.sources` files rather than global `/etc/apt/trusted.gpg`.
- **Time Security:** Use authenticated NTP (NTS via `nts` keyword in `chrony.conf`) or internal redundant Stratum 2 servers to prevent MITM time-shifting attacks that bypass TLS certificate expiration or replay protections.

---

## 13. Advanced Engineering

- **Network Bonding & LACP (802.3ad):** Combine two physical NICs into a single fault-tolerant, load-balanced interface (`mode: 802.3ad`, `lacp-rate: fast`, `mii-monitor-interval: 100` in Netplan; `nmcli con add type bond bond.options "mode=802.3ad,miimon=100"` in RHEL).
- **Policy-Based Routing (Multi-Homed Hosts):** When a host has two NICs on different subnets, standard single-table routing causes asymmetric return traffic. Create custom routing tables in `/etc/iproute2/rt_tables` and bind source-IP rules (`ip rule add from 10.30.1.50/32 table 100`).
- **SSH Certificates (CA-Signed):** Replace static `authorized_keys` distribution with an internal SSH CA (`ssh-keygen -s ca_key -I user_id -n opsadmin -V +8h id_ed25519.pub`). Hosts trust only `TrustedUserCAKeys /etc/ssh/ca.pub`, eliminating key rotation sprawl.
- **Unattended Upgrades & Livepatching:** Configure `unattended-upgrades` (Debian/Ubuntu) or `dnf-automatic` (RHEL) for security-only updates, paired with `needrestart` / `needs-restarting -r` to detect kernel/glibc updates requiring reboot, or Canonical Livepatch / RHEL `kpatch` for zero-reboot CVE mitigation.

---

## 14. Practical Laboratories

### Lab C1-A: Provisioning, Static Networking, Chrony, and SSH Hardening (with Fault Injection)

1. **Learning Objective:** Configure a fresh Linux VM with deterministic identity, NTP synchronization, static networking, least-privilege `sudo`, and hardened SSH; then diagnose injected faults.
2. **Required Knowledge:** Sections 3–12 of this module.
3. **Required Environment:** 1 KVM/QEMU VM (Ubuntu 24.04 LTS or Rocky Linux 9) with console access (virsh/serial) and 1 virtual NIC (`ens18` / `enp1s0`).
4. **Topology:**
   ```
   [Host: lab-c1 (192.168.122.50/24)] ---> [Gateway/DNS: 192.168.122.1] ---> [NTP Pool]
   ```
5. **Addressing Plan:** IP `192.168.122.50/24`, Gateway `192.168.122.1`, DNS `192.168.122.1`, Hostname `lab-c1.sea.internal`.
6. **Initial Conditions:** Fresh VM with DHCP lease and `root` password access via console.
7. **Tasks:**
   1. Set hostname to `lab-c1.sea.internal` and timezone to `UTC`.
   2. Configure static IP `192.168.122.50/24` using Netplan (Ubuntu) or `nmcli` (Rocky).
   3. Configure `chrony` with `makestep 1.0 3` and verify synchronization.
   4. Create user `sysops`, add to `sudo`/`wheel`, configure Ed25519 SSH key auth, and create a `sudoers.d/sysops` rule allowing only `/usr/bin/systemctl restart chrony*` without password.
   5. Harden `sshd` (`PermitRootLogin no`, `PasswordAuthentication no`).
8. **Expected Behavior:** SSH key login as `sysops` succeeds; `root` and password logins are rejected; `chronyc tracking` shows `Normal`.
9. **Verification Commands:**
   - `hostnamectl --static` → `lab-c1.sea.internal`
   - `chronyc tracking` → `Leap status : Normal`
   - `sudo -l -U sysops` → `(root) NOPASSWD: /usr/bin/systemctl restart chrony*`
10. **Failure Scenarios (Fault Injection):**
    - *Fault 1 (SSH Override):* Create `/etc/ssh/sshd_config.d/00-break.conf` with `PasswordAuthentication yes` and reload `sshd`. Observe why `99-hardening.conf` is ignored (first-match-wins).
    - *Fault 2 (DNS Breakage):* Replace `/etc/resolv.conf` with `nameserver 192.0.2.1` (TEST-NET-1 blackhole) and observe `chrony` pool resolution and `apt`/`dnf` failures.
    - *Fault 3 (Sudoers Syntax Error):* Write `sysops ALL=(ALL) NOPASSWD /bin/ls` (missing colon) into `/etc/sudoers.d/broken` using `tee` (bypassing `visudo`). Observe `sudo` failing closed.
11. **Systematic Troubleshooting Guide:**
    - For Fault 1: Run `sshd -T | grep passwordauthentication` to see the effective value; inspect include order in `/etc/ssh/sshd_config`.
    - For Fault 2: Run `resolvectl status` and `ls -l /etc/resolv.conf` to detect the overwritten symlink; restore symlink to `/run/systemd/resolve/stub-resolv.conf` (or NM-managed file).
    - For Fault 3: Log in via console/root (or `pkexec` if available), run `visudo -c` to pinpoint the exact line number in `/etc/sudoers.d/broken`, and fix or remove it.
12. **Cleanup & Recovery:** Remove test drop-in files, restore `sshd_config`, verify `systemctl --failed` is empty.
13. **Further Experiments:** Configure a local `NoCloud` ISO (`cidata` volume label) with `user-data` and `meta-data` to automate the entire lab via `cloud-init`.

---

## 15. Assessment

| Level | Competency Question / Task |
| :--- | :--- |
| **Level 1 (Recall)** | What is the difference between `/etc/chrony/chrony.conf` and `/etc/chrony.conf`, and what does the `iburst` directive do? |
| **Level 2 (Comprehension)** | Explain why `sshd_config` uses first-match-wins semantics while `/etc/sudoers` uses last-match-wins semantics, and how `Include` placement affects `sshd`. |
| **Level 3 (Application)** | Write a Netplan YAML file and an equivalent `nmcli` command sequence to configure `eth0` with `10.10.5.20/24`, gateway `10.10.5.1`, and DNS `10.10.5.2`. |
| **Level 4 (Analysis)** | A host boots without network connectivity after a Netplan edit. `ip link` shows `eth0` is `DOWN` and `journalctl -u systemd-networkd` shows no config applied. Diagnose the cause (e.g., file permissions `0644` or YAML syntax error). |
| **Level 5 (Architecture)** | Design a zero-touch bare-metal provisioning pipeline using iPXE, Kickstart/Autoinstall, `cloud-init`, and SSH CA certificates for a 500-node fleet. Justify every protocol and security boundary. |

---

## 16. References

- **RFC 2131:** *Dynamic Host Configuration Protocol* (DHCP) — IETF.
- **RFC 4578:** *Dynamic Host Configuration Protocol (DHCP) Options for the Intel Preboot Execution Environment (PXE)* — IETF.
- **RFC 5905:** *Network Time Protocol Version 4: Protocol and Algorithms Specification* — IETF.
- **RFC 8915:** *Network Time Security for the Network Time Protocol* — IETF.
- **RFC 4251 / 4252 / 4253:** *The Secure Shell (SSH) Protocol Architecture, Authentication, and Transport Layer* — IETF.
- **Linux man-pages:** `useradd(8)`, `chage(1)`, `passwd(5)`, `shadow(5)`, `sshd_config(5)`, `sudoers(5)`, `visudo(8)`, `chrony.conf(5)`, `chronyc(1)`, `nsswitch.conf(5)`.
- **systemd Documentation:** `systemd-resolved.service(8)`, `systemd-networkd.service(8)`, `hostnamectl(1)`, `timedatectl(1)`, `systemctl(1)`.
- **Upstream Manuals:**
  - cloud-init Documentation: `https://cloudinit.readthedocs.io/`
  - Netplan Documentation: `https://netplan.readthedocs.io/`
  - NetworkManager Documentation: `https://networkmanager.dev/docs/`
  - Chrony Documentation: `https://chrony-project.org/documentation.html`
  - Debian Administrator's Handbook & Red Hat Enterprise Linux 9 Configuring and Managing Networking Guide.
