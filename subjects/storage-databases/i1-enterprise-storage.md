# Subject I1: Enterprise Storage Systems

> **Domain**: I — Storage and Databases
> **Status**: Complete
> **Prerequisites**: Linux Kernel & Filesystems, Networking Fundamentals (TCP/IP, Ethernet, MTU), systemd & Service Management

---

## 1. Introduction and Problem Definition

Enterprise storage engineering solves a deceptively simple problem: **how to persist, protect, share, and serve mutable bytes across unreliable hardware at predictable latency and throughput**.

Single-disk storage fails along four axes:
1. **Capacity**: A single spindle or NVMe namespace cannot scale to petabytes.
2. **Durability**: Mechanical drives and flash cells fail silently (bit rot) or catastrophically (controller/medium death).
3. **Availability & Concurrency**: Multiple compute hosts require simultaneous, coherent access to shared data without corrupting metadata.
4. **Performance**: A single bus, queue, or I/O path bottlenecks high-concurrency workloads.

Enterprise storage addresses these via layered abstractions: **block storage** (raw sectors over SAS/NVMe/iSCSI/FC), **file storage** (POSIX/SMB hierarchical namespaces over NFS/SMB), and **object storage** (immutable, flat key-value payloads over HTTP/S3), combined with **RAID**, **LVM2**, **journaling/CoW filesystems**, and **multipathing**.

---

## 2. History and Terminology

| Term / Acronym | Expansion | Origin & Meaning |
| :--- | :--- | :--- |
| **RAID** | Redundant Array of Independent (originally Inexpensive) Disks | Defined by Patterson, Gibson, and Katz (1988) at UC Berkeley to combine small drives for capacity, speed, and fault tolerance. |
| **LVM2** | Logical Volume Manager 2 | Built on Linux Device Mapper (`dm`) in kernel 2.6, decoupling physical extents from logical block devices. |
| **ext4** | Fourth Extended Filesystem | Successor to ext2/ext3 (2008); introduced extents, delayed allocation, and 64-bit block addressing. |
| **XFS** | eXtended File System | Created by Silicon Graphics (SGI) for IRIX (1993), ported to Linux (2001); B+tree-indexed, high-concurrency 64-bit filesystem. |
| **ZFS** | Zettabyte File System | Created at Sun Microsystems (2001–2005); unified volume manager + Copy-on-Write (CoW) transactional filesystem. |
| **ARC** | Adaptive Replacement Cache | ZFS's self-tuning RAM cache balancing recency (MRU) and frequency (MFU) without OS page-cache double-buffering. |
| **NFS** | Network File System | Developed by Sun Microsystems (1984); stateless RPC (v3) evolved into stateful, compound-op TCP protocol (v4.x). |
| **SMB / CIFS** | Server Message Block / Common Internet File System | Originated at IBM (1983), extended by Microsoft; stateful file/print sharing protocol implemented on Linux by Samba. |
| **iSCSI** | Internet Small Computer System Interface | Encapsulates SCSI CDBs (Command Descriptor Blocks) inside TCP/IP frames (RFC 3720 / RFC 7143). |
| **IQN** | iSCSI Qualified Name | Globally unique identifier: `iqn.YYYY-MM.reversed.domain:optional-identifier`. |
| **IOPS** | Input/Output Operations Per Second | Rate of discrete read/write requests completed per second; dominated by seek/flash latency and queue depth. |
| **Write Hole** | RAID-5/6 Parity Desynchronization | Corruption window when a power loss occurs between writing a data stripe and updating its parity stripe. |

---

## 3. Fundamentals

### 3.1 Storage Paradigms: Block vs. File vs. Object

| Dimension | Block Storage | File Storage | Object Storage |
| :--- | :--- | :--- | :--- |
| **Abstraction** | Fixed-size sectors (512B / 4KiB LBAs) | Hierarchical directories + byte-range files | Flat namespace: Bucket + Key + Metadata + Blob |
| **Access Protocol** | NVMe, SAS/SATA, iSCSI, Fibre Channel | NFSv3/v4, SMB2/3 | HTTP/HTTPS (S3 API, Swift) |
| **Metadata** | Minimal (LBA, size); FS owns structure | Rich POSIX/ACL (`uid`, `gid`, `mtime`, locks) | Arbitrary user-defined key-value headers |
| **Consistency** | Single-host ownership (unless clustered FS like GFS2/OCFS2) | POSIX semantics (NFS) or byte-range locks (SMB) | Eventual or strong read-after-write (modern S3) |
| **Primary Use Case** | Databases, VM disks, boot volumes | Shared home dirs, CI artifacts, media | Backups, data lakes, static assets, cloud-native |

### 3.2 RAID Mathematics and Failure Modes

Let $N$ be the number of disks and $C$ be the capacity of the smallest disk:

- **RAID 0 (Striping)**: Usable $= N \times C$. Fault tolerance $= 0$. Any single disk loss destroys the array.
- **RAID 1 (Mirroring)**: Usable $= C$ (for 2-way mirror). Fault tolerance $= N - 1$. Read scaling $\approx N\times$; write penalty $= 1\times$ (parallel writes).
- **RAID 5 (Single Distributed Parity)**: Usable $= (N - 1) \times C$ ($N \ge 3$). Parity computed via XOR: $P = D_1 \oplus D_2 \oplus \dots \oplus D_{n-1}$. Fault tolerance $= 1$ disk. **Write penalty = 4 I/Os** for small random writes (read old data, read old parity, write new data, write new parity).
- **RAID 6 (Dual Distributed Parity)**: Usable $= (N - 2) \times C$ ($N \ge 4$). Uses Reed-Solomon ($P$ via XOR, $Q$ via Galois Field $GF(2^8)$ arithmetic). Fault tolerance $= 2$ disks. **Write penalty = 6 I/Os** for small random writes.
- **RAID 10 (1+0, Striped Mirrors)**: Usable $= (N / 2) \times C$ ($N \ge 4$, even). Survives 1 disk per mirror pair; fast rebuild (sequential copy, no parity calculation).

**The RAID 5/6 Write Hole & URE Risk**:
1. **Write Hole**: If power fails after writing $D_1'$ but before writing $P'$, parity $P$ no longer matches the stripe. Upon reboot, a subsequent disk failure reconstructs corrupt data. Mitigated by battery-backed/flash-backed write cache (BBWC/FBWC), `mdadm` write-intent bitmaps/journals, or ZFS RAID-Z (which avoids in-place overwrites via CoW).
2. **URE (Unrecoverable Read Error) During Rebuild**: Consumer SATA drives have URE rates $\approx 10^{-14}$ bits ($\approx 1$ error per 12.5 TB read). Rebuilding a 16 TB RAID-5 array requires reading $(N-1) \times 16\text{ TB}$, making a second-disk URE during rebuild statistically probable—hence RAID-5 is deprecated for large capacities in favor of RAID-6 or RAID-10.

### 3.3 Storage Performance Metrics & Little's Law

- **Latency ($L$)**: Time from I/O submission to completion (ms or $\mu$s). Composed of queue time + service time.
- **Queue Depth ($QD$)**: Number of concurrent in-flight I/O requests.
- **IOPS**: Requests completed per second.
- **Throughput ($T$)**: Bytes transferred per second: $\text{Throughput} = \text{IOPS} \times \text{Block Size}$.
- **Little's Law**: Relates concurrency, latency, and rate in a steady-state system:
  $$\text{QD} = \text{IOPS} \times L_{\text{seconds}} \implies \text{IOPS} = \frac{\text{QD}}{L_{\text{seconds}}}$$
  *Example*: At $QD = 1$ and $L = 0.5\text{ ms}$ ($0.0005\text{ s}$), maximum IOPS $= 1 / 0.0005 = 2,000\text{ IOPS}$. Increasing $QD$ to 32 on an NVMe drive raises IOPS until the device saturates and latency climbs.

---

## 4. Architecture

### 4.1 Linux Storage Stack

```mermaid
flowchart TD
    APP["User-Space Application (open/read/write/fsync)"] --> VFS["Linux VFS (Virtual File System)"]
    VFS --> FS["Filesystem (ext4 / XFS / ZFS / NFS / CIFS)"]
    FS --> PC["Page Cache / ZFS ARC"]
    PC --> BLK["Generic Block Layer (bio / blk-mq)"]
    BLK --> DM["Device Mapper (LVM2 / dm-multipath / dm-crypt) & md (RAID)"]
    DM --> SCHED["I/O Scheduler (none / mq-deadline / kyber / bfq)"]
    SCHED --> DRV["Storage Driver (nvme / ahci / scsi_mod / iscsi_tcp)"]
    DRV --> HW["Physical Media / Network Fabric"]
```

### 4.2 iSCSI & Multipath Topology

```
+-----------------------+               +-----------------------+
|   Initiator Host      |               |    Target Array       |
|  (Linux Client)       |               |   (LIO / targetcli)   |
|                       |               |                       |
|  /dev/mapper/mpatha   |               |   Backstore:          |
|    /      \           |               |   /dev/vg_san/lun0    |
| /dev/sda   /dev/sdb   |               |                       |
|    |          |       |               |   TPG1 (Portal Group) |
|  NIC1       NIC2      |               |   NIC1       NIC2     |
|10.10.1.11  10.10.2.11 |               |10.10.1.10  10.10.2.10 |
+----+----------+-------+               +----+----------+-------+
     |          |                            |          |
     +----VLAN10+----------------------------+          |
                +-----------VLAN20----------------------+
```

---

## 5. Internal Mechanisms

### 5.1 LVM2 & Device Mapper
LVM2 is a user-space metadata layer over the kernel **Device Mapper (`dm`)** framework:
- **Physical Volume (PV)**: Block device stamped with a 1 MiB LVM header + metadata area (UUID, PE size, default 4 MiB).
- **Volume Group (VG)**: Pool of Physical Extents (PEs) across one or more PVs.
- **Logical Volume (LV)**: Virtual block device mapped to Logical Extents (LEs) via `dm-linear`, `dm-stripe`, `dm-mirror`, `dm-snapshot`, or `dm-thin`.
- **Thin Provisioning (`dm-thin`)**: Allocates physical blocks from a `thin-pool` only on first write (allocate-on-write), enabling overcommit and instant, low-overhead CoW snapshots.

### 5.2 Filesystems: Journaling (ext4, XFS) vs. CoW (ZFS)

| Feature | ext4 | XFS | ZFS (OpenZFS) |
| :--- | :--- | :--- | :--- |
| **Consistency Model** | `jbd2` journal (metadata default: `data=ordered`) | Metadata write-ahead log (XFS log) | Copy-on-Write (CoW) Merkle tree; atomic uberblock |
| **Allocation Unit** | Extents (up to 128 MiB contiguous) | B+tree extents + Allocation Groups (AGs) | Variable-block records (`recordsize`, default 128 KiB) |
| **Online Shrink** | No (only offline `resize2fs`) | **No** (grow-only via `xfs_growfs`) | Pool shrink limited (device removal on mirrors/stripes) |
| **Checksums** | Metadata checksums only (`metadata_csum`) | Metadata CRC32c only | **End-to-end data + metadata** (SHA-256 / Fletcher4 / BLAKE3) |
| **Snapshots** | Via LVM2 (block-level, CoW penalty) | Via LVM2 or `reflink` (`cp --reflink`) | Native, instantaneous, zero-copy CoW snapshots |
| **Caching** | Kernel Page Cache | Kernel Page Cache | ARC (RAM) + L2ARC (NVMe read) + SLOG (sync write ZIL) |

**ZFS Sync Write Path (ZIL & SLOG)**:
Synchronous writes (`O_SYNC`, `fsync()`, NFSv3/v4 `COMMIT`) must be on non-volatile media before returning `0` to the caller. ZFS writes sync data to the **ZFS Intent Log (ZIL)** immediately, then batches them into a **Transaction Group (TXG)** every ~5 seconds. Adding a low-latency, power-loss-protected NVMe **SLOG (Separate Intent Log)** accelerates sync writes without waiting for spinning-disk TXG flushes.

### 5.3 NFSv3 vs. NFSv4.1 / v4.2
- **NFSv3 (RFC 1813)**: Stateless server. Requires auxiliary daemons (`rpcbind`, `mountd`, `statd`, `lockd`) on dynamic or multiple ports. Hard to firewall; no built-in strong encryption.
- **NFSv4.1 / v4.2 (RFC 8881 / RFC 7862)**: Stateful, single-port (**TCP 2049**). Uses **COMPOUND** RPCs (combining `PUTROOTFH`, `LOOKUP`, `OPEN`, `READ` in one round-trip). Supports **Kerberos (sec=krb5p)**, **pNFS** (parallel NFS), **session trunking**, and in **v4.2**: server-side copy, sparse files, and security labels (SELinux over NFS).

### 5.4 iSCSI Protocol Flow
1. **Discovery**: Initiator connects to Target TCP **3260**, sends `SendTargets=All`, receives portal IPs and Target IQNs.
2. **Login**: Initiator authenticates (none or CHAP / mutual CHAP) and negotiates `MaxRecvDataSegmentLength`, `HeaderDigest`, `DataDigest`.
3. **Full Feature Phase**: SCSI CDBs (`READ(10)`, `WRITE(10)`, `INQUIRY`) are wrapped in iSCSI PDUs over TCP.

---

## 6. Dependencies

| Subsystem | Kernel Modules | User-Space Packages (Debian/Ubuntu \| RHEL-family) | Systemd Units & Ports |
| :--- | :--- | :--- | :--- |
| **MD RAID** | `md_mod`, `raid1`, `raid456` | `mdadm` \| `mdadm` | `mdmonitor.service` |
| **LVM2** | `dm_mod`, `dm_thin_pool`, `dm_snapshot` | `lvm2` \| `lvm2` | `lvm2-monitor.service` |
| **ZFS** | `zfs`, `spl` (DKMS/kmod) | `zfsutils-linux` \| `zfs` (OpenZFS repo) | `zfs-import-cache`, `zfs-mount` |
| **NFS Server** | `nfsd`, `sunrpc`, `lockd` | `nfs-kernel-server` \| `nfs-utils` | `nfs-server.service` (TCP/UDP 2049; v3 also 111) |
| **Samba (SMB)** | N/A (userspace) / `cifs` (client) | `samba` \| `samba` | `smbd.service` (TCP 445), `nmbd` (UDP 137/138) |
| **iSCSI Target** | `target_core_mod`, `iscsi_target_mod` | `targetcli-fb` \| `targetcli` | `rtslib-fb-targetctl` / `target.service` (TCP 3260) |
| **iSCSI Initiator** | `iscsi_tcp`, `scsi_transport_iscsi` | `open-iscsi` \| `iscsi-initiator-utils` | `iscsid.service`, `open-iscsi.service` |
| **Multipath** | `dm_multipath`, `dm_round_robin` | `multipath-tools` \| `device-mapper-multipath` | `multipathd.service` |

---

## 7. Command-Line Interface (13-Dimension Analysis)

### 7.1 `mdadm` — Linux Software RAID Manager
1. **Binary identity**: `/sbin/mdadm` (package `mdadm`).
2. **Purpose**: Create, assemble, monitor, and manage Linux kernel `md` RAID arrays.
3. **Syntax grammar**: `mdadm [mode] <device> [options] <component-devices...>`
   Modes: `-C/--create`, `-A/--assemble`, `-D/--detail`, `--manage`, `--monitor`.
4. **Options**: `-l/--level=0|1|5|6|10`, `-n/--raid-devices=N`, `-x/--spare-devices=N`, `-b/--bitmap=internal`, `--assume-clean`.
5. **Input**: Block device paths (`/dev/sd[b-e]`), `/etc/mdadm/mdadm.conf` (Debian) or `/etc/mdadm.conf` (RHEL).
6. **Output**: `stdout` array status/UUIDs; `--detail --scan` outputs config lines; `stderr` for device busy/superblock warnings.
7. **Side effects**: Writes MD superblock (v1.2 default) to component devices; registers `/dev/mdX` in kernel.
8. **Permissions**: Requires `root` (`CAP_SYS_ADMIN`).
9. **Exit status**: `0` success; `1` degraded/failed check; `2` fatal error/usage.
10. **Verification**: `cat /proc/mdstat` and `mdadm --detail /dev/md0`.
11. **Error diagnosis**: `"Device or resource busy"` → device mounted, held by LVM, or already part of an active array (`lsblk`, `fuser`).
12. **Discovery**: `man 8 mdadm`, `man 5 mdadm.conf`, `mdadm --help`.
13. **Distro notes**: Config path is `/etc/mdadm/mdadm.conf` on Debian/Ubuntu (requires `update-initramfs -u` after changes) vs. `/etc/mdadm.conf` on RHEL (`dracut -f`).

### 7.2 `lvcreate` / `lvs` — LVM2 Logical Volume Management
1. **Binary identity**: `/sbin/lvcreate`, `/sbin/lvs` (package `lvm2`).
2. **Purpose**: Allocate LVs from a VG (`lvcreate`) and report LV attributes (`lvs`).
3. **Syntax grammar**: `lvcreate [options] -n <lv_name> <vg_name>` | `lvs [options] [vg/lv]`
4. **Options**: `-L <size>` (e.g., `50G`), `-l 100%FREE`, `-T` (thin pool/vol), `-V <virtualsize>`, `-s` (snapshot), `-o +segtype,thin_count` (`lvs`).
5. **Input**: VG/LV names, `/etc/lvm/lvm.conf`.
6. **Output**: `lvs` prints tabular columns; `--reportformat json` produces JSON for automation.
7. **Side effects**: Updates VG metadata on PVs; creates `/dev/<vg>/<lv>` and `/dev/mapper/<vg>-<lv>`.
8. **Permissions**: `root` (`CAP_SYS_ADMIN`).
9. **Exit status**: `0` success; `5` (LVM command failure, e.g., insufficient extents).
10. **Verification**: `lvs -a -o +devices`, `dmsetup table`.
11. **Error diagnosis**: `"Insufficient free space"` → check `vgs` free extents (`VFree`).
12. **Discovery**: `man 8 lvcreate`, `man 8 lvs`, `man 7 lvmthin`.
13. **Distro notes**: Identical upstream `lvm2` behavior; RHEL enables `lvmlockd` in HA cluster repos.

### 7.3 `zpool` / `zfs` — OpenZFS Pool and Dataset Administration
1. **Binary identity**: `/sbin/zpool`, `/sbin/zfs` (package `zfsutils-linux` / `zfs`).
2. **Purpose**: `zpool` manages physical storage pools (vdevs); `zfs` manages filesystems, zvols, snapshots, and replication.
3. **Syntax grammar**: `zpool <subcommand> <pool> [vdev_spec]` | `zfs <subcommand> [options] <dataset>`
4. **Options**: `zpool create -o ashift=12 tank raidz2 sdb sdc sdd sde`; `zfs set compression=lz4 tank/data`; `zfs snapshot tank/data@snap1`; `zfs send -i @s1 @s2 | zfs recv ...`.
5. **Input**: Block devices (`/dev/disk/by-id/...` recommended), dataset properties, stdin stream for `zfs recv`.
6. **Output**: `zpool status` shows vdev state (`ONLINE`, `DEGRADED`), read/write/checksum error counts; `zfs list -H -p` outputs script-friendly tab-delimited parsable bytes.
7. **Side effects**: Labels disks with ZFS vdev labels; mounts datasets automatically at `/<pool>/<dataset>`.
8. **Permissions**: `root` (or delegated via `zfs allow`).
9. **Exit status**: `0` success; `1` error; `2` invalid CLI usage.
10. **Verification**: `zpool status -x`, `zfs get all tank/data`.
11. **Error diagnosis**: `"cannot import 'tank': one or more devices is currently unavailable"` → check `zpool import` with `-d /dev/disk/by-id`.
12. **Discovery**: `man 8 zpool`, `man 8 zfs`, `man 4 zfs` (module parameters).
13. **Distro notes**: Ubuntu ships ZFS kernel modules natively; RHEL requires OpenZFS EPEL/dkms or kABI packages.

### 7.4 `iscsiadm` — Open-iSCSI Initiator Utility
1. **Binary identity**: `/sbin/iscsiadm` (package `open-iscsi` / `iscsi-initiator-utils`).
2. **Purpose**: Discover iSCSI targets, manage node DB, and log in/out of iSCSI sessions.
3. **Syntax grammar**: `iscsiadm -m <mode> [options]` (`discovery`, `node`, `session`).
4. **Options**: `-t st` (`sendtargets`), `-p <ip:port>`, `-T <iqn>`, `-l` (login), `-u` (logout), `-P 3` (detailed session print).
5. **Input**: `/etc/iscsi/iscsid.conf`, `/etc/iscsi/initiatorname.iscsi`, node DB under `/etc/iscsi/nodes/`.
6. **Output**: `stdout` discovered portals/IQNs or active TCP sessions.
7. **Side effects**: Spawns SCSI host/device nodes (`/dev/sdX`) in kernel; persists target records in `/etc/iscsi/nodes/`.
8. **Permissions**: `root`.
9. **Exit status**: `0` success; `2` session not found; `8` connection refused/timeout; `21` no objects found.
10. **Verification**: `iscsiadm -m session -P 3`, `lsscsi`, `lsblk`.
11. **Error diagnosis**: `"initiator reported error (24 - iSCSI login failed due to authorization failure)"` → verify initiator IQN ACL on target and CHAP secrets.
12. **Discovery**: `man 8 iscsiadm`.
13. **Distro notes**: Service is `open-iscsi` + `iscsid` on Debian/Ubuntu vs `iscsid` on RHEL.

### 7.5 `fio` — Flexible I/O Tester
1. **Binary identity**: `/usr/bin/fio` (package `fio`).
2. **Purpose**: Synthetic storage benchmarking across configurable I/O engines, block sizes, patterns, and queue depths.
3. **Syntax grammar**: `fio [options] [jobfile.fio]`
4. **Options**: `--name=randread`, `--ioengine=libaio|io_uring`, `--direct=1` (bypass page cache), `--rw=randread|randrw|write`, `--bs=4k|1m`, `--iodepth=32`, `--numjobs=4`, `--time_based --runtime=60`, `--output-format=json`.
5. **Input**: CLI flags or INI-style `.fio` job files; target file or raw block device (`--filename=/dev/nvme0n1`).
6. **Output**: `stdout` IOPS, bandwidth (MiB/s), latency percentiles (`clat` p50/p95/p99/p99.99), CPU usage.
7. **Side effects**: **Destructive** if `--filename` points to a raw block device with write workloads!
8. **Permissions**: User permissions on test directory; `root` for raw block devices.
9. **Exit status**: `0` success; non-zero on I/O error or invalid job.
10. **Verification**: Cross-check with `iostat -xz 1` during the run.
11. **Error diagnosis**: `"io_uring"` permission/seccomp failure in containers → fall back to `--ioengine=libaio` or `psync`.
12. **Discovery**: `man 1 fio`, `/usr/share/doc/fio/examples/`.
13. **Distro notes**: Available in standard repos on both Debian/Ubuntu and RHEL.

---

## 8. Configuration Language

### 8.1 `/etc/exports` (NFS Server Export Table)
- **Parser**: `exportfs` (`nfs-utils` / `nfs-kernel-server`) parses `/etc/exports` and `/etc/exports.d/*.exports` on start or `exportfs -ra`.
- **Lexical & syntactic structure**: Line-oriented; `#` starts comments; `\` continues lines.
  Grammar: `<directory> <client1>(<opt1>,<opt2>,...) [<client2>(<opts>)...]`
  **Critical whitespace rule**: **No space** is permitted between `<client>` and `(`! `10.0.0.0/24 (rw)` grants `ro` default to `10.0.0.0/24` and `rw` to `*` (world)!
- **Data types & primitives**:
  - Clients: IPv4/IPv6 CIDR (`10.10.0.0/24`), hostname/wildcard (`*.lab.local`), netgroup (`@servers`), or `*`.
  - Options: `rw`/`ro`, `sync`/`async`, `root_squash`/`no_root_squash`/`all_squash`, `anonuid=N`, `anongid=N`, `sec=sys:krb5:krb5i:krb5p`, `fsid=0` (NFSv4 pseudo-root).
- **Precedence**: More specific host entries override wildcards; options inside parentheses apply only to that client tuple.
- **Validation**: `exportfs -rav` (re-export and print active table); `exportfs -v` inspects kernel `/proc/fs/nfsd/exports`.
- **Error behavior**: Syntax errors on one line log to `stderr`/`journald` and skip that export; valid lines still load (partial load).

### 8.2 `/etc/samba/smb.conf` (Samba Configuration)
- **Parser**: `smbd` / `testparm` using Samba's INI-style parser. Reloaded automatically every ~60s or immediately via `smbcontrol all reload-config`.
- **Lexical & syntactic structure**: INI sections `[section_name]`; comments `#` or `;`; `key = value` (case-insensitive keys, whitespace around `=` ignored); `\` line continuation.
- **Data types**: Booleans (`yes`/`no`/`true`/`false`/`1`/`0`), strings, comma/space-separated lists (`valid users = @storage, alice`), octal modes (`create mask = 0660`), integers.
- **Scope & inheritance**: `[global]` sets server-wide defaults (`workgroup`, `server min protocol = SMB2_10`, `smb encrypt = required`). Share sections (`[shared_data]`) inherit `[global]` defaults and override per-share (`path`, `read only`, `valid users`). Special sections `[homes]` and `[printers]` dynamically map user home directories and print queues.
- **Validation**: `testparm -s` (parses, validates syntax, flags deprecated parameters, dumps effective non-default config).
- **Error behavior**: Invalid parameters are logged to `/var/log/samba/log.smbd` and ignored (fail-open for unknown keys); fatal parse errors prevent `smbd` startup.

---

## 9. Installation and Implementation

### 9.1 NFSv4.2 Server (Manual Deployment)

**Debian / Ubuntu**:
```bash
sudo apt-get update && sudo apt-get install -y nfs-kernel-server
```
**RHEL / Rocky / AlmaLinux**:
```bash
sudo dnf install -y nfs-utils
```

1. **Create export root & bind-mount pattern (NFSv4 pseudo-root)**:
```bash
sudo mkdir -p /srv/nfs/export/shared
sudo chown nobody:nogroup /srv/nfs/export/shared   # RHEL: nobody:nobody
sudo chmod 0750 /srv/nfs/export/shared
```
2. **Configure `/etc/exports`**:
```text
/srv/nfs/export         10.10.20.0/24(ro,sync,fsid=0,crossmnt,no_subtree_check)
/srv/nfs/export/shared  10.10.20.0/24(rw,sync,no_subtree_check,root_squash)
```
3. **Apply, enable, and open firewall**:
```bash
sudo exportfs -rav
sudo systemctl enable --now nfs-server
# RHEL firewalld: sudo firewall-cmd --permanent --add-service=nfs && sudo firewall-cmd --reload
# Debian/Ubuntu ufw: sudo ufw allow from 10.10.20.0/24 to any port 2049 proto tcp
```
4. **Client mount (NFSv4.2)**:
```bash
sudo mount -t nfs4 -o vers=4.2,rw,hard,timeo=600,retrans=2 10.10.20.10:/shared /mnt/shared
```

### 9.2 iSCSI Target (`targetcli`) & Multipath Initiator
1. **On Target (`10.10.1.10`, `10.10.2.10`)**:
```bash
# Debian: apt install targetcli-fb | RHEL: dnf install targetcli
sudo targetcli /backstores/block create dev=/dev/vg_san/lun0 name=lun0
sudo targetcli /iscsi create iqn.2026-11.local.sea:storage.lun0
sudo targetcli /iscsi/iqn.2026-11.local.sea:storage.lun0/tpg1/luns create /backstores/block/lun0
sudo targetcli /iscsi/iqn.2026-11.local.sea:storage.lun0/tpg1/acls create iqn.2026-11.local.sea:client01
sudo targetcli /iscsi/iqn.2026-11.local.sea:storage.lun0/tpg1/portals create 10.10.1.10 3260
sudo targetcli /iscsi/iqn.2026-11.local.sea:storage.lun0/tpg1/portals create 10.10.2.10 3260
sudo targetcli saveconfig
```
2. **On Initiator**:
   Set `/etc/iscsi/initiatorname.iscsi` to `InitiatorName=iqn.2026-11.local.sea:client01`, restart `iscsid`, discover and log in across both portals, then configure `/etc/multipath.conf` and enable `multipathd`.

---

## 10. Verification and Validation

| Layer | Command | Healthy Indicator | Failure Indicator |
| :--- | :--- | :--- | :--- |
| **MD RAID** | `cat /proc/mdstat` | `[UU]` (all members active) | `[U_]` (degraded), `resync` stalled |
| **LVM2** | `lvs -a -o +lv_health_status` | `lv_active`, empty health warning | `partial`, `refresh needed`, thin pool >90% |
| **ZFS** | `zpool status -x` | `all pools are healthy` | `DEGRADED`, `FAULTED`, non-zero `CKSUM` |
| **NFS** | `exportfs -v` / `nfsstat -m` | Export listed with expected CIDR & `vers=4.2` | Empty export table; `vers=3` fallback |
| **Samba** | `testparm -s` / `smbstatus` | Exit `0`; active SMB3_11 sessions | Syntax error; `NT_STATUS_ACCESS_DENIED` |
| **iSCSI** | `iscsiadm -m session -P 3` | `iSCSI Session State: LOGGED_IN` | `TRANSPORT_ERROR`, missing path |
| **Multipath** | `multipath -ll` | `status=active` on both paths, `ready` | `faulty`, `ghost` without ALUA |

---

## 11. Troubleshooting

### 10-Step Structured Storage Diagnostic Method
1. **Define symptom & scope**: Single host vs. all hosts; read-only vs. I/O hang vs. corruption.
2. **Check physical & link layer**: `dmesg -T | grep -iE 'nvme|ata|scsi|iscsi|xfs|ext4'`, `smartctl -a /dev/sdX`, NIC link/MTU (`ip -s link`).
3. **Check multipath & iSCSI sessions**: `multipath -ll`, `iscsiadm -m session`.
4. **Check RAID / LVM / ZFS health**: `/proc/mdstat`, `pvs`/`vgs`/`lvs`, `zpool status`.
5. **Check mount & filesystem state**: `findmnt`, `df -h`, `df -i` (inode exhaustion!).
6. **Check network & firewall (for NAS/SAN)**: `ss -tulpn`, `nft list ruleset`, `ping -M do -s 8972 <target>` (MTU).
7. **Check daemon & export/share config**: `exportfs -v`, `testparm -s`, `systemctl status`.
8. **Check authentication & permissions**: POSIX `stat`, ACLs (`getfacl`), `root_squash`, SELinux/AppArmor (`ausearch -m avc`).
9. **Measure I/O latency & queue saturation**: `iostat -xz 1` (`await`, `%util`, `aqu-sz`).
10. **Isolate & reproduce**: Test raw block device vs. filesystem vs. network protocol (`fio`).

### Common Failure Modes
- **`Read-only file system` (EROFS)**: Kernel remounted ext4/XFS `ro` due to underlying I/O error or metadata corruption. Never blindly `remount,rw`; inspect `dmesg`, unmount, and run `fsck.ext4 -n` or `xfs_repair -n`.
- **NFS Stale File Handle (`ESTALE`)**: Server recreated/replaced an exported directory or filesystem without updating client mounts, or `fsid` changed. Remount on client.
- **LVM Thin Pool Exhaustion**: When `thin-pool` reaches 100% data or metadata usage, all thin LVs freeze or return `EIO`. Monitor `Data%` and `Meta%` via `lvs`, and configure `thin_pool_autoextend_threshold` in `/etc/lvm/lvm.conf`.

---

## 12. Security

- **Encryption at Rest**: Use `dm-crypt` / LUKS2 (`cryptsetup luksFormat --type luks2`) or ZFS native encryption (`zfs create -o encryption=aes-256-gcm -o keyformat=passphrase`) to protect against physical disk theft/decommissioning leaks.
- **Encryption in Transit**:
  - **NFS**: Never expose plain `sec=sys` over untrusted networks (UIDs are client-asserted!). Enforce Kerberos privacy (`sec=krb5p`) or IPsec/WireGuard tunnels.
  - **SMB**: Set `server min protocol = SMB2_10` (disable SMBv1!) and `smb encrypt = required` (AES-128-GCM/AES-256-GCM in SMB3).
  - **iSCSI**: Isolate storage traffic on dedicated non-routed VLANs, enforce initiator IQN ACLs, and use mutual CHAP (or IPsec).
- **Least Privilege**: Always use `root_squash` in `/etc/exports` unless diskless booting explicitly requires `no_root_squash`. Restrict Samba shares via `valid users` and OS-level POSIX/ACL permissions.

---

## 13. Advanced Engineering

- **I/O Scheduler Selection (`blk-mq`)**: Set `none` for high-speed NVMe drives (hardware has 64K+ queues); use `mq-deadline` for SATA/SAS spinning disks or RAID controllers to prevent starvation.
- **Alignment & `ashift`**: 4Kn and SSDs have 4 KiB (or 8 KiB) physical sectors/pages. Misaligned partitions or ZFS `ashift=9` (512B) on 4Kn drives cause severe read-modify-write amplification. Always align partitions to 1 MiB (`parted -a optimal`) and set `ashift=12` (4 KiB) or `13` (8 KiB) in ZFS.
- **NFS `hard` vs `soft` Mounts**: Always use `hard` mounts for writable/critical data (`soft` returns `EIO` to applications on timeout, risking silent data corruption). Combine `hard` with `intr` (kernel-handled) and appropriate `timeo`.
- **ZFS Tuning**: Cap ARC on mixed-workload servers (e.g., databases) via `/etc/modprobe.d/zfs.conf` (`options zfs zfs_arc_max=...`) so ZFS does not starve application memory under sudden allocation spikes.

---

## 14. Practical Laboratories

### Lab I1.1: LVM2 Thin Provisioning, RAID-10, and `fio` Benchmarking
1. **Learning Objective**: Build a software RAID-10 array, layer LVM2 thin provisioning, format XFS, and measure random 4K IOPS vs. sequential 1M throughput.
2. **Required Knowledge**: Sections 3–8 of this module.
3. **Required Environment**: 1 KVM/QEMU VM with 4 virtual disks (`/dev/vd[b-e]`, 5 GiB each).
4. **Topology**: Single host `lab-storage01` with 4 virtio-blk disks → `md0` (RAID-10) → `vg_data` → `tp_main` → `lv_app` → `/mnt/app`.
5. **Addressing**: Localhost (`127.0.0.1`).
6. **Initial Conditions**: Fresh Debian 12 or Rocky 9 VM with `mdadm`, `lvm2`, `xfsprogs`, `fio` installed.
7. **Tasks**:
   - Create `/dev/md0` (RAID-10, 4 disks).
   - Initialize `/dev/md0` as PV, create `vg_data`, create 10 GiB thin pool `tp_main`, create 8 GiB thin volume `lv_app` and format with XFS.
   - Run `fio --name=4k_randread --filename=/mnt/app/testfile --size=1G --bs=4k --rw=randread --ioengine=libaio --direct=1 --iodepth=32 --runtime=20 --time_based`.
   - Take a thin snapshot `lv_app_snap` before modifying `/mnt/app/testfile`.
8. **Expected Behavior**: Array reports `[UUUU]`, XFS mounts cleanly, `fio` reports IOPS and sub-millisecond/low-ms `clat` latency.
9. **Verification**: `cat /proc/mdstat`, `lvs -a`, `xfs_info /mnt/app`.
10. **Failure Injection**: Fail one disk: `sudo mdadm --manage /dev/md0 --fail /dev/vdc`. Observe `/proc/mdstat` (`[U_UU]`) and verify `fio` continues running without data loss. Remove and re-add `/dev/vdc` to observe rebuild.
11. **Systematic Troubleshooting**: Inspect `dmesg`, `mdadm --detail /dev/md0`, `iostat -xz 1` during rebuild.
12. **Cleanup**: `umount /mnt/app`, `lvremove`, `vgremove`, `mdadm --stop /dev/md0`, `mdadm --zero-superblock /dev/vd[b-e]`.
13. **Further Experiments**: Repeat with `raid5` and compare 4K random write IOPS against `raid10` to observe the RAID-5 write penalty.

### Lab I1.2: NFSv4.2 Server + Fault-Injection (`exports` Whitespace Bug)
1. **Learning Objective**: Deploy an NFSv4.2 export and diagnose a classic `/etc/exports` syntax/permission failure.
2. **Required Environment**: 2 VMs (`nfs-srv` `10.10.20.10`, `nfs-cli` `10.10.20.11`).
3. **Tasks**: Configure `/srv/nfs/export/shared` on `nfs-srv`, mount via `vers=4.2` on `nfs-cli`, verify read/write as non-root user.
4. **Failure Injection**: Insert a space between CIDR and `(` in `/etc/exports`: `/srv/nfs/export/shared 10.10.20.0/24 (rw,sync)`. Run `exportfs -rav` and attempt to write from `nfs-cli`.
5. **Systematic Troubleshooting**: Check `exportfs -v` on server (shows `(ro)` for `10.10.20.0/24` and `(rw)` for `*`!), check `mount` options on client, fix whitespace, re-export.

---

## 15. Assessment (Competency Levels 1–5)

| Level | Assessment Task | Pass Criteria |
| :--- | :--- | :--- |
| **Level 1 (Foundations)** | Explain the difference between block, file, and object storage, and calculate usable capacity and fault tolerance of 6×4 TB disks in RAID 5, RAID 6, and RAID 10. | Accurate math (20 TB / 16 TB / 12 TB) and clear explanation of the RAID-5 write hole and URE rebuild risk. |
| **Level 2 (Practitioner)** | Using `man` only, create an LVM2 thin pool, allocate a thin LV, format XFS, and validate a provided `/etc/samba/smb.conf` with `testparm`. | Correct LV hierarchy, clean `testparm -s` output, no `chmod 777`. |
| **Level 3 (Systems Engineer)** | Deploy an NFSv4.2 server with `root_squash` and firewall rules; benchmark an NVMe/block mount with `fio` (`--direct=1`) and explain how `QD` affects IOPS/latency via Little's Law. | Verified `vers=4.2` mount, firewall restricted to client subnet, accurate `fio` analysis. |
| **Level 4 (Senior Engineer)** | Diagnose a 3-fault scenario: (a) degraded `md` RAID, (b) `exports` whitespace bug, (c) iSCSI initiator CHAP mismatch, within 30 minutes using structured diagnostics. | Root-cause evidence for all 3 faults (`cat /proc/mdstat`, `exportfs -v`, `iscsiadm` logs) and clean remediation. |
| **Level 5 (Principal Architect)** | Design a multi-terabyte storage architecture for a high-IOPS OLTP database vs. a backup archive, justifying RAID/ZFS topology, SLOG/ARC sizing, multipathing, and encryption. | Defensible ADR covering write amplification, failure domains, RPO/RTO, and cost/performance trade-offs. |

---

## 16. References

1. **RFC 1813**: *NFS Version 3 Protocol Specification* (IETF, 1995).
2. **RFC 8881**: *Network File System (NFS) Version 4 Minor Version 1 Protocol* (IETF, 2020).
3. **RFC 7862**: *Network File System (NFS) Version 4 Minor Version 2 Protocol* (IETF, 2016).
4. **RFC 7143**: *Internet Small Computer System Interface (iSCSI) Protocol (Consolidated)* (IETF, 2014).
5. **RFC 3721**: *Internet Small Computer Systems Interface (iSCSI) Naming and Discovery* (IETF, 2004).
6. **Linux Man-Pages**: `mdadm(8)`, `lvm(8)`, `lvcreate(8)`, `mkfs.ext4(8)`, `mkfs.xfs(8)`, `exports(5)`, `exportfs(8)`, `smb.conf(5)`, `testparm(1)`, `iscsiadm(8)`, `multipath(8)`, `fio(1)`, `iostat(1)`.
7. **Linux Kernel Documentation**: `Documentation/admin-guide/md.rst`, `Documentation/filesystems/ext4/`, `Documentation/filesystems/xfs/`.
8. **OpenZFS Documentation**: `https://openzfs.github.io/openzfs-docs/`
9. **Samba Official Documentation**: `https://www.samba.org/samba/docs/`
10. Patterson, D. A., Gibson, G., & Katz, R. H. (1988). *A Case for Redundant Arrays of Inexpensive Disks (RAID)*. ACM SIGMOD.
