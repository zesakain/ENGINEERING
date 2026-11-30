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

## 2. Storage Architecture and Engineering Mechanisms
Enterprise storage reconciles physical failure realities with logical consistency guarantees across distinct architectural paradigms:
- **Redundant Array of Independent Disks (`RAID`)**: Formulated by Patterson, Gibson, and Katz (1988) at UC Berkeley. Hardware or software mechanisms (`mdadm`) distribute data stripes and parity calculations across multiple physical drives to protect against disk loss and increase aggregate IO throughput.
- **Logical Volume Manager (`LVM2`)**: Built upon the Linux kernel Device Mapper (`dm-mod`) subsystem. It decouples filesystem geometry from underlying block hardware by aggregating Physical Volumes (`PV`) into Volume Groups (`VG`), which carve out resizeable Logical Volumes (`LV`) via flexible Physical Extent (`PE`) allocation.
- **Modern Filesystem Architectures (`ext4` & `XFS`)**: Standard Linux journaled filesystems. `ext4` provides extent-based block allocation, delayed allocation (`delalloc`), and backward compatibility with `ext3`. SGI's `XFS` organizes space and metadata using concurrent $B^+$-trees and allocation groups (`AG`), designed for massive files and parallel multi-core I/O.
- **Copy-on-Write Storage (`ZFS` / OpenZFS)**: Originating at Sun Microsystems. ZFS fuses volume management with a transactional 128-bit filesystem. It eliminates the traditional RAID "write hole" by never overwriting data blocks in-place, verifying data integrity via Merkle tree cryptographic checksums, and auto-repairing silent bit corruption during pool scrubs.
- **Adaptive Replacement Cache (`ARC`)**: ZFS's self-tuning memory management subsystem that dynamically balances Most Recently Used (`MRU`) and Most Frequently Used (`MFU`) page caches, augmented by secondary flash read caches (`L2ARC`) and synchronous intent logs (`ZIL` / `SLOG`).
- **Network Attached Storage Protocols (`NFS` & `SMB`)**: Distributed filesystem protocols. `NFS` evolved from stateless UDP/RPC (`NFSv3`) to stateful, compound-operation TCP sessions (`NFSv4.x`) with integrated Kerberos security. `SMB` (Server Message Block / CIFS, implemented on Linux by Samba) handles cross-platform Windows/POSIX ACL semantics, file locking, and directory integration.
- **Block Fabric Protocols (`iSCSI` & `IQN`)**: SAN storage encapsulation protocols (`RFC 3720`, `RFC 7143`) that transport raw SCSI Command Descriptor Blocks (`CDB`) across standard TCP/IP networks. Storage endpoints and targets are globally identified using structured iSCSI Qualified Names (`IQN`: `iqn.YYYY-MM.reversed.domain:identifier`).
- **Performance Dynamics (`IOPS` & Queue Depth)**: Input/Output Operations Per Second measures discrete transaction completion rates. At scale, storage latency is governed by physical seek times, flash cell wear, bus saturation, and the kernel I/O scheduler's depth of concurrent command queuing.

---

## 3. Fundamentals

### 3.1 Storage Paradigms: Block vs. File vs. Object

Before choosing a storage protocol or filesystem, an engineer must understand **where the namespace and consistency boundary lives**:

1. **Block Storage** exposes raw, unformatted Logical Block Addresses (LBAs, typically 512B or 4 KiB sectors). The storage array has *no idea* what a file or directory is; it simply reads and writes fixed-size blocks. The host OS formats those blocks with a filesystem (ext4, XFS) and owns the page cache and locking. Because two hosts caching different views of the same raw blocks in RAM will overwrite each other's metadata, **block storage is strictly single-host** unless mediated by a cluster-aware filesystem (GFS2, OCFS2).
2. **File Storage** moves the filesystem *onto the storage server*. Clients mount a hierarchical directory tree over the network (NFS, SMB) and issue byte-range or file-level operations (`open`, `read`, `write`, `flock`). Multiple clients can safely share the same files because the server serializes metadata and lock state.
3. **Object Storage** abandons POSIX hierarchies and in-place byte-range writes altogether. Data is stored as immutable blobs identified by a flat key inside a bucket, accessed via stateless HTTP REST calls (`PUT`, `GET`, `DELETE`). Without POSIX locking or random-write semantics, object stores scale horizontally to exabytes.

| Dimension | Block Storage | File Storage | Object Storage |
| :--- | :--- | :--- | :--- |
| **Abstraction** | Fixed-size sectors (512B / 4KiB LBAs) | Hierarchical directories + byte-range files | Flat namespace: Bucket + Key + Metadata + Blob |
| **Access Protocol** | NVMe, SAS/SATA, iSCSI, Fibre Channel | NFSv3/v4, SMB2/3 | HTTP/HTTPS (S3 API, Swift) |
| **Metadata** | Minimal (LBA, size); FS owns structure | Rich POSIX/ACL (`uid`, `gid`, `mtime`, locks) | Arbitrary user-defined key-value headers |
| **Consistency** | Single-host ownership (unless clustered FS like GFS2/OCFS2) | POSIX semantics (NFS) or byte-range locks (SMB) | Eventual or strong read-after-write (modern S3) |
| **Primary Use Case** | Databases, VM disks, boot volumes | Shared home dirs, CI artifacts, media | Backups, data lakes, static assets, cloud-native |

### 3.2 RAID Mathematics, Parity, and URE Probability

Let $N$ be the number of disks in an array and $C$ be the usable capacity of the smallest disk:

- **RAID 0 (Striping)**: Usable $= N \times C$. Fault tolerance $= 0$. Data is split across $N$ disks in chunks (e.g., 64 KiB). Any single disk loss destroys the entire array.
- **RAID 1 (Mirroring)**: Usable $= C$ (for a 2-way mirror). Fault tolerance $= N - 1$. Every write goes to all $N$ mirrors simultaneously (write penalty $= 1\times$); reads can be balanced across all $N$ spindles.
- **RAID 5 (Single Distributed Parity)**: Usable $= (N - 1) \times C$ ($N \ge 3$). Fault tolerance $= 1$ disk. Parity $P$ is computed via bitwise XOR across all data chunks in a stripe:
  $$P = D_1 \oplus D_2 \oplus \dots \oplus D_{N-1}$$
  If disk $D_2$ fails, it is reconstructed by XORing the surviving disks with parity: $D_2 = P \oplus D_1 \oplus D_3 \oplus \dots \oplus D_{N-1}$.
  **Why small random writes cost 4 I/Os (Write Penalty = 4)**: To update $D_1 \to D_1'$ without reading all $N-1$ disks, the controller uses the identity $P' = P \oplus D_1 \oplus D_1'$. This requires **4 discrete I/Os**: (1) read old $D_1$, (2) read old $P$, (3) write new $D_1'$, (4) write new $P'$.
- **RAID 6 (Dual Distributed Parity)**: Usable $= (N - 2) \times C$ ($N \ge 4$). Fault tolerance $= 2$ disks. Uses two independent syndromes: $P$ (XOR) and $Q$ (Reed-Solomon multiplication in Galois Field $GF(2^8)$: $Q = g^0 D_1 \oplus g^1 D_2 \oplus \dots \oplus g^{N-3} D_{N-1}$, where $g$ is a generator of $GF(2^8)$). Because both $P$ and $Q$ must be read and rewritten, a small random write incurs **6 I/Os** (read $D_1, P, Q$; write $D_1', P', Q'$).
- **RAID 10 (1+0, Striped Mirrors)**: Usable $= (N / 2) \times C$ ($N \ge 4$, even). Survives 1 disk failure *per mirror pair*. Rebuilds are fast sequential copies from the surviving mirror with zero parity computation.

#### The RAID 5/6 Write Hole
Suppose a RAID-5 array is executing a stripe update ($D_1 \to D_1'$ and $P \to P'$). If power fails *after* $D_1'$ is committed to platter/flash but *before* $P'$ is written, the stripe is left in an inconsistent state ($P \neq D_1' \oplus D_2 \oplus \dots$). Because there is no checksum on the stripe, the array boots normally and silently serves corrupt parity. If a second disk later fails, reconstruction computes garbage.
- **Mitigations**: Battery/Flash-Backed Write Cache (BBWC/FBWC) on hardware RAID, `mdadm` write-intent bitmaps/journals (`--write-journal`), or **ZFS RAID-Z** (which never overwrites live stripes in place—it writes a new stripe and atomically updates the parent Merkle-tree pointer).

#### Unrecoverable Read Error (URE) Probability During Rebuild
Every disk has a specified Unrecoverable Read Error (URE) rate $p_{\text{URE}}$ per bit read:
- Consumer SATA HDDs: $p_{\text{URE}} \approx 10^{-14}$ (1 unrecoverable bit per $10^{14}$ bits $\approx 12.5\text{ TB}$ read).
- Enterprise SAS/NVMe drives: $p_{\text{URE}} \approx 10^{-15}$ to $10^{-16}$.

When a disk in a RAID-5 array fails, the controller must read **every bit** of all $(N-1)$ surviving disks to reconstruct it. Modeling each bit read as an independent Bernoulli trial, the probability of encountering **at least one** URE across $B$ total bits read is:
$$P(\text{URE} \ge 1) = 1 - (1 - p_{\text{URE}})^B \approx 1 - e^{-B \cdot p_{\text{URE}}}$$

*Worked Example (4-disk 16 TB SATA RAID-5)*:
- Surviving data to read: $(4 - 1) \times 16\text{ TB} = 48\text{ TB}$.
- Convert to bits (decimal TB): $B = 48 \times 10^{12}\text{ bytes} \times 8\text{ bits/byte} = 3.84 \times 10^{14}\text{ bits}$.
- With $p_{\text{URE}} = 10^{-14}$:
  $$P(\text{URE} \ge 1) \approx 1 - e^{-(3.84 \times 10^{14})(10^{-14})} = 1 - e^{-3.84} \approx 0.9785 \text{ (97.9\%!)}$$
Even for a smaller 4-disk 4 TB SATA RAID-5 ($B = 9.6 \times 10^{13}$ bits), $P(\text{URE} \ge 1) = 1 - e^{-0.96} \approx 61.7\%$. In RAID-5, a single URE during rebuild means the stripe cannot be reconstructed, causing data loss or array failure. **This is why RAID-5 is retired for multi-terabyte drives in favor of RAID-6 (which tolerates a URE on one disk using $Q$) or RAID-10.**

### 3.3 Storage Performance Metrics & Little's Law

Four metrics govern storage performance:
- **Latency ($L$)**: Time from I/O submission to completion (ms or $\mu$s), equal to $\text{Queue Time} + \text{Service Time}$.
- **Queue Depth ($QD$)**: Number of concurrent in-flight I/O requests.
- **IOPS**: Discrete I/O requests completed per second.
- **Throughput ($T$)**: Bytes transferred per second: $\text{Throughput} = \text{IOPS} \times \text{Block Size}$.

**Little's Law** relates concurrency, latency, and completion rate in any steady-state queuing system:
$$\text{QD} = \text{IOPS} \times L_{\text{seconds}} \implies \text{IOPS} = \frac{\text{QD}}{L_{\text{seconds}}}$$

*Progressive Intuition*:
1. **Single-threaded ($QD = 1$)**: Suppose an NVMe drive has a service time of $L = 100\,\mu\text{s} = 0.0001\text{ s}$. At $QD = 1$, the application waits for each I/O to finish before sending the next, capping performance at $\text{IOPS} = 1 / 0.0001 = 10,000\text{ IOPS}$ (only ~40 MiB/s at 4 KiB blocks), even though the drive is idle between internal NAND channels.
2. **Scaling Queue Depth ($QD = 32$)**: By keeping 32 requests in flight (`io_uring` / `libaio`), the drive parallelizes across NAND dies. If latency stays near $120\,\mu\text{s}$, $\text{IOPS} = 32 / 0.00012 \approx 266,667\text{ IOPS}$.
3. **Saturation Knee (Hockey-Stick Curve)**: Once $QD$ exceeds the hardware's parallel channels, additional requests sit in the queue rather than executing faster. IOPS plateaus at the device's physical ceiling ($\text{IOPS}_{\max}$), while latency climbs linearly with queue depth ($L = \text{QD} / \text{IOPS}_{\max}$). Increasing $QD$ from 64 to 512 on a saturated drive yields *zero* extra IOPS and $8\times$ worse tail latency (`p99`).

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
LVM2 is not a kernel driver itself; it is a **user-space metadata manager** that programs the kernel **Device Mapper (`dm`)** framework. Every logical block I/O passes through a mapping table (`dmsetup table`) that translates a Logical Extent (LE) offset into a Physical Extent (PE) on an underlying device:

1. **Physical Volume (PV)**: A block device stamped with a 1 MiB LVM header + metadata area (UUID, PE size, default 4 MiB).
2. **Volume Group (VG)**: A virtual pool aggregating PEs across one or more PVs.
3. **Logical Volume (LV)**: A virtual block device (`/dev/dm-N`, symlinked as `/dev/<vg>/<lv>` and `/dev/mapper/<vg>-<lv>`) backed by a `dm` target:
   - `dm-linear`: Concatenates contiguous or non-contiguous PEs.
   - `dm-stripe`: Interleaves chunks across multiple PVs for bandwidth.
   - `dm-thin`: **Thin Provisioning** allocates physical blocks from a `thin-pool` only on first write (allocate-on-write). Multiple thin LVs can overcommit physical storage, and snapshots are instantaneous because they share read-only blocks and only allocate new blocks when either origin or snapshot is written (Copy-on-Write).

### 5.2 Filesystems: Journaling (ext4, XFS) vs. Copy-on-Write (ZFS)

When a filesystem modifies metadata (allocating an inode, updating a directory entry, extending a file), a power loss mid-operation can leave the on-disk structures inconsistent. Filesystems solve this in two fundamentally different ways:

1. **Journaling (`ext4`, `XFS`)**: Before modifying metadata in place, the filesystem writes a description of the intended change to a circular write-ahead log (`jbd2` in ext4; XFS log).
   - In ext4's default `data=ordered` mode, **file data blocks are flushed to disk *before* the metadata commit record enters the journal**. This prevents a file from pointing to uninitialized garbage blocks after a crash without incurring the 2× write penalty of `data=journal`.
   - On mount after crash, the kernel replays committed journal transactions in seconds rather than scanning the entire disk with `fsck`.
2. **Copy-on-Write Merkle Tree (`ZFS`)**: ZFS **never overwrites live data or metadata in place**.
   - Every block contains a cryptographic checksum (Fletcher4, SHA-256, or BLAKE3) stored in its *parent* pointer block, forming a self-validating **Merkle tree** rooted at the **Uberblock**.
   - A write allocates *new* free blocks, writes the data, writes new parent blocks up to a new Uberblock, and atomically switches the active Uberblock (modulo 128-slot ring buffer). If power fails mid-write, the previous Uberblock still points to a 100% consistent tree—eliminating the `fsck` and RAID write-hole classes of corruption.

| Feature | ext4 | XFS | ZFS (OpenZFS) |
| :--- | :--- | :--- | :--- |
| **Consistency Model** | `jbd2` journal (metadata default: `data=ordered`) | Metadata write-ahead log (XFS log) | Copy-on-Write (CoW) Merkle tree; atomic uberblock |
| **Allocation Unit** | Extents (up to 128 MiB contiguous) | B+tree extents + Allocation Groups (AGs) | Variable-block records (`recordsize`, default 128 KiB) |
| **Online Shrink** | No (only offline `resize2fs`) | **No** (grow-only via `xfs_growfs`) | Pool shrink limited (device removal on mirrors/stripes) |
| **Checksums** | Metadata checksums only (`metadata_csum`) | Metadata CRC32c only | **End-to-end data + metadata** (SHA-256 / Fletcher4 / BLAKE3) |
| **Snapshots** | Via LVM2 (block-level, CoW penalty) | Via LVM2 or `reflink` (`cp --reflink`) | Native, instantaneous, zero-copy CoW snapshots |
| **Caching** | Kernel Page Cache | Kernel Page Cache | ARC (RAM) + L2ARC (NVMe read) + SLOG (sync write ZIL) |

**ZFS Sync Write Path (ZIL & SLOG)**:
Applications issuing `O_SYNC`, `fsync()`, or NFS `COMMIT` cannot return until bytes are on non-volatile media. Flushing an entire Transaction Group (TXG) on every `fsync()` would destroy latency, so ZFS splits the write path:
- **Async writes** go to RAM (ARC) and are flushed sequentially in a TXG every ~5 seconds.
- **Sync writes** are written *immediately* to the **ZFS Intent Log (ZIL)** (on-pool by default, or on a dedicated low-latency, power-loss-protected NVMe **SLOG** device) so `fsync()` returns in microseconds, while the same data is *also* batched into the next TXG. In normal operation, the ZIL/SLOG is **write-only**; it is only read during crash recovery on pool import.

### 5.3 NFSv3 vs. NFSv4.1 / v4.2
- **NFSv3 (RFC 1813)**: Stateless server. Each RPC (`LOOKUP`, `READ`, `WRITE`) is independent, requiring auxiliary daemons (`rpcbind` on 111, `mountd`, `statd`, `lockd`) on dynamic ports. Hard to firewall; no built-in encryption.
- **NFSv4.1 / v4.2 (RFC 8881 / RFC 7862)**: Stateful, single-port (**TCP 2049**). Replaces chatty multi-RPC sequences with **COMPOUND** RPCs (combining `PUTROOTFH`, `LOOKUP`, `OPEN`, `READ` in one TCP round-trip). Supports **Kerberos privacy (`sec=krb5p`)**, **pNFS** (parallel data paths), **session trunking**, and in **v4.2**: server-side copy, sparse files, and SELinux security labels.

### 5.4 iSCSI Protocol Flow
1. **Discovery**: Initiator connects to Target TCP **3260**, sends `SendTargets=All`, receives portal IPs (`10.10.1.10:3260`) and Target IQNs.
2. **Login**: Initiator authenticates (none or CHAP / mutual CHAP) and negotiates `MaxRecvDataSegmentLength`, `HeaderDigest`, `DataDigest`.
3. **Full Feature Phase**: Kernel `scsi_mod` generates SCSI Command Descriptor Blocks (`READ(10)`, `WRITE(10)`, `INQUIRY`); `iscsi_tcp` encapsulates each CDB inside an iSCSI PDU over TCP/IP. The kernel sees `/dev/sdX` just like a local SAS disk.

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

## 7. Command-Line Interface

Sections 7.1–7.5 provide the **13-dimension quick reference** for all primary storage tools. Sections 7.6–7.8 provide **full 10-part Command Pedagogy** for `zpool`/`zfs`, `iscsiadm`, and `fio`.

### 7.1 `mdadm` — Linux Software RAID Manager (13-Dimension Quick Reference)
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

### 7.2 `lvcreate` / `lvs` — LVM2 Logical Volume Management (13-Dimension Quick Reference)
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

### 7.3 `zpool` / `zfs` — OpenZFS Pool and Dataset Administration (13-Dimension Quick Reference)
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

### 7.4 `iscsiadm` — Open-iSCSI Initiator Utility (13-Dimension Quick Reference)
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

### 7.5 `fio` — Flexible I/O Tester (13-Dimension Quick Reference)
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

### 7.6 Command Pedagogy: `zpool` / `zfs`

- **A. Problem & Motivation**: Traditional Linux storage splits volume management (`mdadm` + `lvm2`) from filesystems (`ext4`/`xfs`). Because the filesystem has no visibility into the underlying RAID array and the RAID array has no checksums of the file data, silent bit rot goes undetected and snapshots incur heavy CoW penalties. `zpool` and `zfs` unify physical pool orchestration and logical dataset management into one transactional CoW stack.
- **B. Command Identity**: `/sbin/zpool` (manages physical vdevs, pool health, scrubs, and imports) and `/sbin/zfs` (manages datasets, properties, snapshots, clones, and `send`/`recv` streams).
- **C. Syntax Grammar**:
  - `zpool create [-f] [-o pool_prop=val] [-O fs_prop=val] <pool> <vdev_type> <dev1> [<dev2> ...]`
  - `zfs <snapshot|send|recv|set|get> [options] <dataset[@snap]>`
- **D. Token-by-Token Explanation of a Real Command**:
  ```bash
  sudo zpool create -o ashift=12 -O compression=lz4 -O atime=off tank mirror /dev/disk/by-id/nvme-eui.01 /dev/disk/by-id/nvme-eui.02
  ```
  - `sudo`: Elevates to `root` to write vdev labels and issue `ioctl`s to `/dev/zfs`.
  - `zpool create`: Subcommand that initializes a new storage pool and mounts its root dataset.
  - `-o ashift=12`: Pool-level property (`-o` lowercase) setting sector alignment to $2^{12} = 4096$ bytes. **Immutable after creation**—getting this wrong on 4Kn/NVMe drives causes permanent write amplification.
  - `-O compression=lz4`: Root dataset property (`-O` uppercase) inherited by all child datasets, enabling fast LZ4 inline compression.
  - `-O atime=off`: Disables access-time metadata writes on every file read, eliminating unnecessary CoW tree updates.
  - `tank`: Name of the new pool (mounted at `/tank` by default).
  - `mirror`: Top-level vdev topology (2-way mirror).
  - `/dev/disk/by-id/...`: Persistent hardware WWN/EUI paths instead of `/dev/sdX`, which can renumber across reboots.
- **E. Engineering Decision Analysis**: Why `mirror` vs `raidz2`? Striping multiple `mirror` vdevs (RAID-10 equivalent) delivers $N_{\text{vdevs}}\times$ random IOPS and fast sequential resilvering—ideal for databases and VM images. `raidz2` maximizes usable capacity while surviving 2 disk failures, at the cost of single-vdev IOPS—ideal for backups and bulk NAS.
- **F. Input/Output Semantics**: `zpool status` reads kernel `spa` state via `/dev/zfs` `ioctl` and prints `ONLINE`/`DEGRADED` plus `READ`/`WRITE`/`CKSUM` counters. `zfs send` serializes a snapshot delta to `stdout` as a binary stream; `zfs recv` reads that stream from `stdin` and commits it atomically.
- **G. Reproducible Execution & Observation**:
  ```bash
  # Create a 2-disk file-backed lab pool, take a snapshot, and inspect
  truncate -s 1G /tmp/d1.img /tmp/d2.img
  sudo zpool create -o ashift=12 labpool mirror /tmp/d1.img /tmp/d2.img
  sudo zfs create -o compression=lz4 labpool/app
  echo "v1" | sudo tee /labpool/app/data.txt
  sudo zfs snapshot labpool/app@s1
  sudo zpool status labpool
  ```
- **H. Variations & Counterexamples**:
  - *Counterexample*: `zpool create tank sdb sdc` without `mirror` creates a **striped pool (RAID-0)**! Losing either disk destroys the entire pool. Always verify `zpool status` shows `mirror-0` or `raidz2-0`.
  - *Incremental replication*: `zfs send -i @s1 tank/app@s2 | ssh backup zfs recv -F bak/app`.
- **I. Verification & Troubleshooting**: Run `zpool status -x` (healthy prints `all pools are healthy`). Non-zero `CKSUM` errors indicate silent hardware/cable corruption caught and healed by ZFS parity.
- **J. Discovery & Transfer**: `man 8 zpool`, `man 8 zfs`, `man 7 zpoolprops`, `man 7 zfsprops`.

---

### 7.7 Command Pedagogy: `iscsiadm`

- **A. Problem & Motivation**: Local disks cannot be shared across physical servers or dynamically reattached during failover. iSCSI solves this by encapsulating SCSI block commands inside TCP/IP, allowing a Linux host to attach remote SAN LUNs over standard Ethernet. `iscsiadm` is the control-plane CLI that discovers target portals, persists target records, and establishes kernel iSCSI sessions.
- **B. Command Identity**: `/sbin/iscsiadm` (from `open-iscsi` on Debian/Ubuntu, `iscsi-initiator-utils` on RHEL). Communicates with `iscsid` over a Unix socket and manages `/etc/iscsi/nodes/`.
- **C. Syntax Grammar**: `iscsiadm -m <discovery|node|session> [-t sendtargets] [-p ip:port] [-T iqn] [-l|-u|-o op] [-P level]`
- **D. Token-by-Token Explanation of a Real Command**:
  ```bash
  sudo iscsiadm -m node -T iqn.2026-11.local.sea:storage.lun0 -p 10.10.1.10:3260 --login
  ```
  - `-m node`: Operates on the persistent node database (`/etc/iscsi/nodes/`) populated by a prior `-m discovery` run.
  - `-T iqn.2026-11.local.sea:storage.lun0`: Specifies the exact Target IQN to authenticate against.
  - `-p 10.10.1.10:3260`: Selects the specific network portal IP and port (critical in multi-path topologies where the same IQN is reachable via two VLANs).
  - `--login` (or `-l`): Instructs `iscsid` to open the TCP connection, perform CHAP negotiation, and register the SCSI host/LUN in the Linux kernel (`iscsi_tcp`).
- **E. Engineering Decision Analysis**: Always run discovery (`-m discovery -t st -p <ip>`) *before* `--login` so `iscsiadm` populates `/etc/iscsi/nodes/` with target parameters (`node.startup = automatic`). In multipath environments, log in to *both* portals (`10.10.1.10` and `10.10.2.10`) so `dm-multipath` sees two independent paths (`/dev/sda`, `/dev/sdb`) to the same WWID.
- **F. Input/Output Semantics**: Discovery outputs `<portal>,<tpgt> <iqn>` to `stdout` and writes node files under `/etc/iscsi/nodes/<iqn>/<portal>`. Session mode (`-m session -P 3`) prints negotiated parameters, attached SCSI hosts, and `/dev/sdX` device names.
- **G. Reproducible Execution & Observation**:
  ```bash
  sudo iscsiadm -m discovery -t sendtargets -p 10.10.1.10:3260
  sudo iscsiadm -m node -T iqn.2026-11.local.sea:storage.lun0 -p 10.10.1.10:3260 --login
  sudo iscsiadm -m session -P 3
  ```
- **H. Variations & Counterexamples**:
  - *Counterexample*: Running `iscsiadm -m node --login` *without* `-T` or `-p` logs in to **every** discovered target in `/etc/iscsi/nodes/`, which can accidentally attach unintended LUNs on shared SAN fabrics.
  - *Logout & cleanup*: `iscsiadm -m node -T <iqn> -u` logs out; `-o delete` removes the persistent node record.
- **I. Verification & Troubleshooting**: `iscsiadm -m session -P 3` must show `iSCSI Session State: LOGGED_IN` and `Attached scsi disk sdX State: running`. Exit code `24` indicates CHAP or Initiator IQN ACL rejection on the target.
- **J. Discovery & Transfer**: `man 8 iscsiadm`, `/etc/iscsi/iscsid.conf`.

---

### 7.8 Command Pedagogy: `fio`

- **A. Problem & Motivation**: Naive benchmarks like `dd if=/dev/zero of=testfile bs=1M count=1000` measure **Linux page-cache RAM speed**, not disk speed, and only test sequential single-threaded writes. Real workloads (databases, VMs) issue concurrent random 4 KiB I/Os bypassing the page cache (`O_DIRECT`). `fio` provides deterministic, reproducible measurement of IOPS, bandwidth, and tail latency (`p99`, `p99.99`).
- **B. Command Identity**: `/usr/bin/fio` (package `fio`).
- **C. Syntax Grammar**: `fio [--global-options] --name=<job> [job-options] | fio <jobfile.fio>`
- **D. Token-by-Token Explanation of a Real Command**:
  ```bash
  fio --name=db_oltp --filename=/mnt/app/bench.dat --size=4G --ioengine=libaio --direct=1 --rw=randrw --rwmixread=70 --bs=8k --iodepth=32 --numjobs=4 --time_based --runtime=60 --group_reporting
  ```
  - `--name=db_oltp`: Starts a job definition named `db_oltp`.
  - `--filename=/mnt/app/bench.dat`: Target file on the mounted filesystem (safe; does not overwrite raw partition tables).
  - `--size=4G`: Allocates a 4 GiB test file (must exceed storage controller/RAID cache size so you test media, not DRAM cache).
  - `--ioengine=libaio`: Uses Linux asynchronous I/O (`io_submit`/`io_getevents`), required to keep multiple I/Os in flight simultaneously.
  - `--direct=1`: Opens the file with `O_DIRECT`, bypassing the kernel page cache so reads/writes hit the storage device.
  - `--rw=randrw --rwmixread=70`: Simulates an OLTP database workload (70% random reads, 30% random writes).
  - `--bs=8k`: Matches PostgreSQL's 8 KiB page size.
  - `--iodepth=32`: Keeps 32 concurrent I/Os in flight *per job* (total $QD = 4 \times 32 = 128$).
  - `--numjobs=4`: Spawns 4 parallel worker processes/threads.
  - `--time_based --runtime=60`: Runs for a full 60 seconds even if 4 GiB is traversed earlier, ensuring steady-state measurement.
  - `--group_reporting`: Aggregates all 4 jobs into a single summary instead of 4 separate blocks.
- **E. Engineering Decision Analysis**: Why `--ioengine=libaio` (or `io_uring`) instead of default `sync`? With `sync`, `--iodepth=32` is **silently ignored**—the thread blocks after every single I/O ($QD = 1$), artificially capping IOPS per Little's Law.
- **F. Input/Output Semantics**: Writes/reads test blocks and prints `read:` / `write:` sections with `IOPS`, `BW (MiB/s)`, `slat` (submission latency), `clat` (completion latency percentiles `50.00th`, `99.00th`, `99.99th`), and `cpu` utilization. Use `--output-format=json` for automated regression pipelines.
- **G. Reproducible Execution & Observation**: Run the command above inside `/mnt/app` while watching `iostat -xz 1` in a second terminal; verify `aqu-sz` (average queue size) matches `numjobs × iodepth` when saturated.
- **H. Variations & Counterexamples**:
  - *Counterexample (Data Destruction)*: Running `fio --filename=/dev/nvme0n1 --rw=randwrite` **destroys the partition table and filesystem** on `/dev/nvme0n1`. Only target raw block devices on unformatted, dedicated test disks.
  - *Cache-bypass caveat*: On ZFS, `O_DIRECT` behavior varies by OpenZFS version (`direct=always|standard`); test files larger than `zfs_arc_max` or use raw zvols/disks.
- **I. Verification & Troubleshooting**: If `fio` reports `io_uring` `Operation not permitted` inside a container, switch to `--ioengine=libaio`. Always verify `clat` `99.00th` percentile, not just average latency.
- **J. Discovery & Transfer**: `man 1 fio`, `/usr/share/doc/fio/examples/`.

---

## 8. Configuration Language

### 8.1 `/etc/exports` (NFS Server Export Table)

#### Character-Level & Lexical Mechanics
- **Parser**: `exportfs` (`nfs-utils` / `nfs-kernel-server`) reads `/etc/exports` and `/etc/exports.d/*.exports` (lexicographical order).
- **Line structure**: Each line defines one exported directory followed by one or more `<client>(<options>)` tuples:
  ```text
  /srv/nfs/export/shared  10.10.20.0/24(rw,sync,no_subtree_check,root_squash)  10.10.20.50(ro,all_squash)
  ```
- **Comments & Line Continuation**: `#` starts a comment to end-of-line; a trailing `\` joins the next line.
- **Path Quoting**: Paths containing spaces must be double-quoted (`"/srv/nfs/My Share"`).
- **The Critical Whitespace Rule**: **Zero whitespace is allowed between `<client>` and `(`**.
  - `10.10.20.0/24(rw)` → `10.10.20.0/24` gets `rw`.
  - `10.10.20.0/24 (rw)` → Parsed as **two separate client specs**: `10.10.20.0/24` (with *default* options, which is **`ro`**!) and `*` (world!) with `(rw)`! This single space is one of the most notorious NFS misconfigurations in production.

#### Semantic-Level Mechanics
- **Implicit Defaults**: Any option omitted from `(...)` falls back to `ro`, `sync`, `root_squash`, `wdelay`, `no_subtree_check` (modern `nfs-utils`). Always state `rw`/`ro`, `sync`, and `root_squash` explicitly.
- **Client Matching & Specificity**: Clients can be IPv4/IPv6 CIDRs (`10.10.20.0/24`), single IPs, DNS wildcards (`*.prod.internal`), NIS netgroups (`@web_tier`), or `*`. More specific host/IP entries take precedence over wildcards.
- **NFSv4 Pseudo-Root (`fsid=0`)**: NFSv4 presents all exports under a single virtual root (`/`). Marking `/srv/nfs/export` with `fsid=0,crossmnt` lets clients mount `server:/shared` instead of `server:/srv/nfs/export/shared`.
- **Kernel State & Validation**: `exportfs -rav` parses the files, resolves hostnames, and pushes the active export table into `/proc/fs/nfsd/exports` (and `/var/lib/nfs/etab`). `exportfs -v` displays the *actual* effective options (including defaults), immediately exposing whitespace bugs.
- **Error Behavior**: Syntax errors on one line log a warning to `stderr`/`journald` and **skip only that line**; valid lines still load (partial load).

### 8.2 `/etc/samba/smb.conf` (Samba INI Configuration)

#### Character-Level & Lexical Mechanics
- **Parser**: `smbd` and `testparm` use Samba's custom INI parser.
- **Comments & Continuation**: Both `#` and `;` start comments; `\` at end-of-line continues long directives.
- **Sections**: `[section_name]` (case-insensitive for built-in `[global]`, `[homes]`, `[printers]`; case-preserving for share names).
- **Key-Value Pairs**: `key = value`. Keys are **case-insensitive** and internal whitespace is collapsed (`read only = no` equals `ReadOnly = No`). Values are case-sensitive for paths (`path = /srv/samba/Data`) and case-insensitive for booleans (`yes`/`no`, `true`/`false`, `1`/`0`).
- **Data Types**:
  - Booleans: `yes`/`no`, `1`/`0`.
  - Lists (space or comma-separated): `valid users = @storage_eng, alice`. Prefix `@` denotes a Unix/NIS group; `+` denotes Unix group only.
  - Octal Modes: `create mask = 0660`, `directory mask = 0770`.

#### Semantic-Level Mechanics
- **Scope & Inheritance**:
  - `[global]` defines server-wide protocol, auth, and security defaults (`server min protocol = SMB2_10`, `smb encrypt = required`, `map to guest = never`).
  - Share sections (`[engineering]`) inherit all share-level defaults from `[global]` and override them locally.
  - **Magic Sections**: `[homes]` dynamically maps `\\server\<username>` to the authenticated user's Unix home directory; `[printers]` exposes CUPS print queues.
- **Runtime Reload**: `smbd` checks `smb.conf` mtime every ~60 seconds and reloads automatically, or immediately via `smbcontrol all reload-config` (existing TCP sessions keep old share definitions until reconnect).
- **Validation & Error Behavior**: Run `testparm -s` to parse, flag deprecated/conflicting parameters, and dump the effective non-default configuration. Unknown keys are logged to `/var/log/samba/log.smbd` and **ignored (fail-open)**; fatal parse errors prevent `smbd` startup.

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
