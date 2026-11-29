# Project 01: Linux Infrastructure Foundation

**Stage**: Stage 2 — Linux Administration & Storage Foundations  
**Prerequisites**: `A1`–`A3`, `B1`–`B4`, `C1`, `C2`, `I1`  
**Target Competency Levels**: Levels 2–3 (Applied Engineering & Diagnostic Independence)

---

## 1. Requirements

### 1.1 Functional Requirements
- **FR-1 (Base Provisioning)**: Provision two headless Linux VMs (`srv-core-01` and `srv-core-02`) from minimal installation media without a desktop environment.
- **FR-2 (Storage & Volume Management)**:
  - Boot/OS disk (`/dev/vda`): GPT partition table with EFI System Partition (`/boot/efi`, 512 MiB, FAT32) or BIOS Boot Partition (`1 MiB`), `/boot` (`1 GiB`, `ext4`), and an LVM Physical Volume (`PV`) holding Volume Group `vg_sys` with separate Logical Volumes for `/` (`lv_root`, `ext4`), `/var` (`lv_var`, `ext4`), `/var/log` (`lv_log`, `ext4`), and `swap` (`lv_swap`).
  - Data storage (`/dev/vdb`, `/dev/vdc`): Configure software `mdadm` RAID-1 (`/dev/md0`) layered under LVM (`vg_data` / `lv_data`, formatted `xfs` or `ext4`) mounted at `/srv/data` with `noexec,nosuid,nodev` mount options and UUID-based `/etc/fstab` entries.
- **FR-3 (Identity & Access Management)**:
  - Disable direct root login over SSH and console passwordless access.
  - Provision named administrative accounts (`ops-admin`) with `sudo` privileges scoped via `/etc/sudoers.d/ops-admin` and a dedicated non-privileged service account (`svc-backup`) with a `nologin` shell.
  - Enforce password aging and complexity policies via PAM (`pam_pwquality` / `/etc/login.defs`).
- **FR-4 (Time Synchronization)**: Configure `chrony` (`chronyd`) with multiple upstream NTP pools, `makestep 1.0 3`, and local driftfile persistence.
- **FR-5 (Hardened SSH)**: Configure `sshd` for Ed25519 key-only authentication, modern KEX/ciphers/MACs, `AllowGroups ssh-users`, and connection rate limiting.
- **FR-6 (Service & Resource Management)**: Create a custom `systemd` service (`sys-health-report.service`) paired with a `systemd.timer` (`sys-health-report.timer`) that writes structured health telemetry to `/srv/data/reports/` under strict `systemd` sandboxing (`ProtectSystem=strict`, `PrivateTmp=true`, `NoNewPrivileges=true`).
- **FR-7 (Persistent Logging & Rotation)**: Enable persistent `systemd-journald` storage (`/var/log/journal`), configure `logrotate` for `/srv/data/reports/*.log`, and set journal size caps (`SystemMaxUse=500M`).

### 1.2 Non-Functional Requirements
- **NFR-1 (Reliability)**: Both servers must survive a simulated single-disk failure on the RAID-1 array without data loss or boot failure (`nofail` / degraded array boot).
- **NFR-2 (Observability)**: Time offset against upstream NTP must remain within $\pm 10\text{ ms}$ under steady state.
- **NFR-3 (Maintainability)**: All custom configurations must reside in drop-in directories (`/etc/ssh/sshd_config.d/`, `/etc/sudoers.d/`, `/etc/systemd/journald.conf.d/`, `/etc/chrony/chrony.conf` or `/etc/chrony.d/`) rather than destructive edits to vendor defaults where supported.

---

## 2. Constraints

- **Platform**: Must be reproducible on both Debian 12 (Bookworm) / Ubuntu 24.04 LTS and RHEL 9 / Rocky Linux 9.
- **Resource Budget**: Each VM is constrained to 2 vCPUs, 2 GiB RAM, 20 GiB OS disk (`/dev/vda`), and two 10 GiB data disks (`/dev/vdb`, `/dev/vdc`).
- **No Fragile Hacks**:
  - `chmod 777`, disabling `SELinux`/`AppArmor`, or `PasswordAuthentication yes` are automatic fails.
  - All `/etc/fstab` mounts must use `UUID=` or `/dev/mapper/` paths—never raw `/dev/sdX` or `/dev/md0` device names that can shift across reboots.

---

## 3. Architecture

```mermaid
flowchart TB
    subgraph VM["Host: srv-core-01 (2 vCPU, 2 GiB RAM)"]
        direction TB
        subgraph Storage["Storage Stack"]
            VDA["/dev/vda (20G GPT)"] --> EFI["/boot/efi (vfat)"]
            VDA --> BOOT["/boot (ext4)"]
            VDA --> PV1["LVM PV -> vg_sys"]
            PV1 --> LV_ROOT["lv_root (/)"]
            PV1 --> LV_VAR["lv_var (/var)"]
            PV1 --> LV_LOG["lv_log (/var/log)"]
            PV1 --> LV_SWAP["lv_swap (swap)"]

            VDB["/dev/vdb (10G)"] --> MD0["mdadm RAID-1 (/dev/md0)"]
            VDC["/dev/vdc (10G)"] --> MD0
            MD0 --> PV2["LVM PV -> vg_data"]
            PV2 --> LV_DATA["lv_data (/srv/data)"]
        end

        subgraph Services["Core Daemons & Control Plane"]
            SSHD["sshd (Port 22, Ed25519 Only)"] --> PAM["PAM + Sudoers"]
            CHRONY["chronyd (NTP Sync)"]
            JOURNAL["systemd-journald (Persistent)"]
            TIMER["sys-health-report.timer"] --> SVC["sys-health-report.service (Sandboxed)"]
            SVC --> LV_DATA
        end
    end
```

### Design Rationale
- **Separate `/var` and `/var/log` LVs**: Prevents runaway application logs or package caches from exhausting the root filesystem (`/`) and locking out administrative recovery.
- **`mdadm` RAID-1 below LVM**: Provides block-level redundancy across `/dev/vdb` and `/dev/vdc` while retaining LVM's online resize and snapshot capabilities above the array.
- **Drop-in Configuration**: Isolates local policy overrides from package upgrades (`apt`/`dnf` will not prompt for three-way merges on unmodified vendor files).

---

## 4. Dependency Analysis

| Component | Upstream Dependencies | Downstream Dependents | Failure Impact |
| :--- | :--- | :--- | :--- |
| **GPT / `mdadm` / LVM2** | Kernel block drivers, `udev`, `initramfs` | `/etc/fstab` mounts, `journald`, all services | Boot drops to emergency shell if `vg_sys` or `initramfs` metadata is missing |
| **`systemd-journald`** | `/var/log` mount (`local-fs.target`) | `sshd`, `chronyd`, `sys-health-report.service` | Loss of persistent audit trail; services fall back to volatile ring buffer |
| **`chronyd`** | `network-online.target`, UDP/123 outbound | TLS/PKI validity, log timestamps, future auth (Kerberos/LDAP) | Clock skew breaks log correlation and future cryptographic handshakes |
| **`sshd`** | `network.target`, host keys, PAM, `/etc/ssh/sshd_config.d/` | Remote administration | Administrative lockout (requires out-of-band hypervisor console) |
| **`sys-health-report.timer`** | `timers.target`, `/srv/data` mount | Operational telemetry & `logrotate` | Missing health reports; disk exhaustion if `logrotate` fails |

---

## 5. Implementation Guidelines

### 5.1 Storage Stack (`mdadm` + LVM2)
1. **Create RAID-1 array** on `/dev/vdb` and `/dev/vdc`:
   ```bash
   mdadm --create --verbose /dev/md0 --level=1 --raid-devices=2 /dev/vdb /dev/vdc
   ```
2. **Persist array metadata** (distro differences):
   - **Debian/Ubuntu**: `mdadm --detail --scan >> /etc/mdadm/mdadm.conf && update-initramfs -u`
   - **RHEL/Rocky**: `mdadm --detail --scan >> /etc/mdadm.conf && dracut --force`
3. **Create LVM PV, VG, and LV**:
   ```bash
   pvcreate /dev/md0
   vgcreate vg_data /dev/md0
   lvcreate -l 80%FREE -n lv_data vg_data
   mkfs.xfs -L srv_data /dev/vg_data/lv_data
   ```
   *(Leave 20% unallocated in `vg_data` for future LVM snapshots or online expansion.)*
4. **Mount via UUID in `/etc/fstab`**:
   ```bash
   blkid /dev/vg_data/lv_data
   mkdir -p /srv/data
   # Add to /etc/fstab:
   # UUID=<UUID> /srv/data xfs defaults,nodev,nosuid,noexec 0 2
   mount -a
   ```

### 5.2 Users, Groups, and Sudoers
```bash
groupadd -r ssh-users
useradd -m -s /bin/bash -G ssh-users ops-admin
passwd ops-admin
useradd -r -s /usr/sbin/nologin svc-backup   # /sbin/nologin on RHEL
visudo -f /etc/sudoers.d/ops-admin
# Content: ops-admin ALL=(ALL:ALL) ALL
```

### 5.3 Hardened `sshd` Drop-in (`/etc/ssh/sshd_config.d/10-hardening.conf`)
```ini
PermitRootLogin no
PasswordAuthentication no
KbdInteractiveAuthentication no
PubkeyAuthentication yes
AuthenticationMethods publickey
AllowGroups ssh-users
X11Forwarding no
MaxAuthTries 3
ClientAliveInterval 300
ClientAliveCountMax 2
```
Validate syntax before reload: `sshd -t && systemctl reload sshd` (or `ssh` on Debian/Ubuntu).

### 5.4 Time Synchronization (`chrony`)
- **Debian/Ubuntu**: `/etc/chrony/chrony.conf` (service: `chrony`)
- **RHEL/Rocky**: `/etc/chrony.conf` (service: `chronyd`)
Ensure `makestep 1.0 3`, `rtcsync`, and valid pool directives are present, then restart and verify.

### 5.5 Persistent `journald` & Custom `systemd` Unit/Timer
Create `/etc/systemd/journald.conf.d/10-persistent.conf`:
```ini
[Journal]
Storage=persistent
SystemMaxUse=500M
MaxRetentionSec=1month
```
Restart: `systemctl restart systemd-journald`.

Create `/etc/systemd/system/sys-health-report.service`:
```ini
[Unit]
Description=System Health Telemetry Report
RequiresMountsFor=/srv/data

[Service]
Type=oneshot
User=svc-backup
ExecStart=/usr/local/bin/sys-health-report.sh
ProtectSystem=strict
ProtectHome=true
PrivateTmp=true
NoNewPrivileges=true
ReadWritePaths=/srv/data/reports
```
Pair with `sys-health-report.timer` (`OnCalendar=*:0/15`, `Persistent=true`), run `systemctl daemon-reload`, and `systemctl enable --now sys-health-report.timer`.

---

## 6. Security Design

- **Authentication**: Zero password-based SSH access; Ed25519 keys only; `AllowGroups ssh-users` prevents unintended accounts from authenticating.
- **Filesystem Hardening**: `/srv/data` mounted `nodev,nosuid,noexec` to prevent binary execution or setuid escalation from data volumes.
- **Process Sandboxing**: `sys-health-report.service` runs as unprivileged `svc-backup` with `ProtectSystem=strict` (entire OS read-only except `ReadWritePaths=/srv/data/reports`) and `NoNewPrivileges=true`.
- **Mandatory Access Control**: Keep AppArmor (Debian/Ubuntu) or SELinux in `enforcing` mode (RHEL/Rocky); verify file contexts with `restorecon -Rv /srv/data` on RHEL.

---

## 7. Verification Plan

| Test ID | Target | Command / Method | Expected Pass Criteria |
| :--- | :--- | :--- | :--- |
| **V-01** | RAID-1 Health | `cat /proc/mdstat` and `mdadm --detail /dev/md0` | State `clean`, `[2/2] [UU]` |
| **V-02** | LVM & Mounts | `lvs -a -o +devices` and `findmnt /srv/data` | `lv_data` on `/dev/md0`; options include `nodev,nosuid,noexec` |
| **V-03** | SSH Hardening | `sshd -T \| grep -E 'permitrootlogin\|passwordauthentication\|allowgroups'` | `permitrootlogin no`, `passwordauthentication no`, `allowgroups ssh-users` |
| **V-04** | SSH Negative Test | `ssh -o PubkeyAuthentication=no ops-admin@<ip>` | Rejected with `Permission denied (publickey)` |
| **V-05** | Chrony Sync | `chronyc tracking` and `chronyc sources -v` | Stratum < 5, `System time` offset < 10 ms, `^*` selected source |
| **V-06** | Systemd Timer | `systemctl list-timers sys-health-report.timer` & `systemd-analyze security sys-health-report.service` | Next trigger scheduled; security exposure score `< 3.0` (SAFE/MEDIUM) |
| **V-07** | Journald | `journalctl --disk-usage` and `ls -ld /var/log/journal` | Persistent directory populated; survives reboot |

---

## 8. Failure Testing

### Fault 1: Simulated Disk Failure in RAID-1
- **Injection**: `mdadm --manage /dev/md0 --fail /dev/vdc && mdadm --manage /dev/md0 --remove /dev/vdc`
- **Verification**: Confirm `/srv/data` remains readable/writable and `cat /proc/mdstat` shows `[2/1] [U_]`. Reboot VM to confirm non-blocking boot.
- **Recovery**: Re-add `/dev/vdc` (`mdadm --manage /dev/md0 --add /dev/vdc`) and monitor resync until `[UU]`.

### Fault 2: Corrupted `/etc/fstab` Option or Missing Mount
- **Injection**: Introduce a typo in a non-critical mount or inspect boot behavior without `nofail` on secondary data volumes.
- **Diagnostic Workflow**: Access hypervisor console -> inspect `systemctl status srv-data.mount` and `journalctl -xb` -> remount `/` read-write if in emergency shell -> fix `/etc/fstab` -> `systemctl daemon-reload && mount -a`.

### Fault 3: Unprivileged `systemd` Service Permission Denial
- **Injection**: Remove `ReadWritePaths=/srv/data/reports` from `sys-health-report.service`.
- **Diagnostic Workflow**: `systemctl status sys-health-report.service` (`status=226/NAMESPACE` or `Read-only file system`) -> `journalctl -u sys-health-report.service` -> restore `ReadWritePaths` and `daemon-reload`.

---

## 9. Documentation Requirements

1. **Storage & Partitioning Map**: Output of `lsblk -f`, `pvs`, `vgs`, `lvs`, and `/etc/fstab`.
2. **Account & Privilege Matrix**: List of all human and service accounts, groups, and `sudoers` rules.
3. **Verification Evidence Bundle**: Saved terminal outputs for `V-01` through `V-07` and `Fault 1` resync completion.

---

## 10. Evaluation Criteria

| Criterion | Weight | Assessment Level | Pass Standard |
| :--- | :--- | :--- | :--- |
| Storage Stack (GPT + RAID-1 + LVM + fstab UUID) | 25% | Level 2–3 | Clean `md0` `[UU]`, 20% free VG space, UUID mount with `nodev,nosuid,noexec` |
| Identity, Sudo, & SSH Hardening | 25% | Level 2–3 | Key-only auth, root disabled, scoped `sudoers.d`, negative SSH test passes |
| Time Sync & Persistent Logging | 20% | Level 2 | `chronyc` synchronized (`^*`), persistent journald with size cap |
| Sandboxed `systemd` Service & Timer | 15% | Level 3 | Unprivileged user, `ProtectSystem=strict`, timer active |
| Fault Injection & Recovery (RAID-1 Degraded) | 15% | Level 3 | Survives disk failure & reboot; clean rebuild verified |
| **Zero-Tolerance Rule** | — | — | `PasswordAuthentication yes`, `chmod 777`, or disabled SELinux/AppArmor = **0% (Fail)** |
