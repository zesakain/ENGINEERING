# C2: Storage Engineering, Backup, System Recovery, and Performance

> **Module Code:** `SEA-C2`
> **Domain:** Linux Systems Administration
> **Status:** Complete
> **Prerequisites:** Linux Kernel & VFS Fundamentals, System Provisioning (SEA-C1)

---

## 1. Introduction and Problem Definition

### 1.1 The Problem
Persistent data storage is the most failure-sensitive subsystem in any production Linux host. Raw block devices (`/dev/nvme0n1`, `/dev/sda`, `/dev/vda`) present flat arrays of 512-byte or 4096-byte logical blocks with no inherent structure, redundancy, online resize capability, or crash consistency. Furthermore, hardware degrades silently (bit rot, bad sectors, thermal throttling, ECC memory errors), and systems inevitably experience unbootable kernels, corrupted filesystems, or resource exhaustion.

**Storage, backup, recovery, and performance engineering** solves five fundamental problems:
1. **Block Abstraction & Partitioning:** Dividing raw disks into aligned, discoverable regions (MBR/GPT).
2. **Volume Virtualization & Redundancy:** Pooling disks, resizing volumes online, snapshotting, and surviving drive failures (LVM2 and `mdadm` RAID).
3. **Crash-Consistent Filesystems:** Organizing blocks into directories, files, and metadata with journaling or Copy-on-Write (`ext4`, `XFS`, `btrfs`).
4. **Data Durability & Disaster Recovery:** Protecting against deletion, ransomware, and site loss (3-2-1-1-0 backups, `rescue.target`, `chroot`, GRUB2 repair).
5. **Observability & Bottleneck Isolation:** Measuring CPU, memory, and I/O saturation before and during incidents (`vmstat`, `iostat`, `sar`, `smartctl`).

---

## 2. History and Terminology

### 2.1 Evolution
- **Partitioning (MBR → GPT):** IBM PC Master Boot Record (1983) used 32-bit LBA sector counts, capping disks at **2 TiB** (with 512B sectors) and allowing only **4 primary partitions**. UEFI introduced **GPT** (GUID Partition Table), using 64-bit LBAs (up to 8 ZiB), 128 partitions by default, and CRC32-protected backup headers.
- **Filesystems (`ext2` → `ext4`, `XFS`, `btrfs`):** `ext3` (2001) added journaling to `ext2`; `ext4` (2008) added extents and 48-bit block addressing. **XFS** (ported from SGI IRIX in 2001) became RHEL's default for massive parallel I/O and allocation-group scalability. **btrfs** (2009) introduced Copy-on-Write (CoW), subvolumes, and end-to-end data/metadata checksums.
- **Volume Management:** Linux **LVM2** (using the kernel `device-mapper` framework) decoupled logical filesystems from physical disk boundaries.

### 2.2 Core Storage Mechanics and Resilience

Rather than reciting an acronym glossary, examine how modern Linux storage subsystems translate physical magnetic or flash media into resilient block and filesystem abstractions:
- **Sector Geometry and Addressing (`LBA`, `4Kn`, `512e`)**: Storage controllers address storage as a linear sequence of Logical Block Addresses (`LBA`) starting at sector 0. Modern hard drives and NVMe SSDs utilize native 4096-byte physical sectors (`4Kn`), occasionally exposing 512-byte emulation (`512e`) to support legacy BIOS systems. Misaligning partition boundaries on 4K physical media incurs severe read-modify-write penalties.
- **Continuous Extents vs. Fragmented Block Lists**: Modern filesystems (`ext4`, `XFS`) abandon individual indirect block pointers in favor of **extents**—contiguous ranges of physical blocks mapped by single descriptors (`start_block`, `length`), dramatically reducing metadata overhead during sequential I/O.
- **Inodes and Metadata Integrity**: Inodes record file type, permissions, owner UID/GID, size, and extent pointers. Because the inode does not contain the filename, renaming a file simply updates a directory entry without touching file data blocks.
- **Atomic Persistence: Journaling vs. Copy-on-Write (`CoW`)**: Journaling filesystems (`ext4`, `XFS`) write metadata changes to a circular log (`jbd2`) before updating live structures, preventing corruption on crash. Advanced filesystems (`btrfs`, `ZFS`) employ Copy-on-Write (`CoW`), writing modified data to freshly allocated blocks and updating top-level pointers atomically, eliminating in-place overwrites.
- **Device-Mapper Abstraction (`LVM2`)**: The kernel's `device-mapper` framework pools Physical Volumes (`PV`) into flexible Volume Groups (`VG`), slicing them into Logical Volumes (`LV`) based on uniform allocation units termed Physical Extents (`PE`, typically 4 MiB).
- **The Parity Crash Window (RAID Write-Hole)**: In software RAID 5/6, an un-journaled power interruption between writing data stripes and updating parity stripes produces silent parity inconsistency.
- **Disaster Recovery Objectives (`RPO` & `RTO`)**: Systems design hinges on Recovery Point Objective (**RPO**—the maximum acceptable data loss measured in time) and Recovery Time Objective (**RTO**—the maximum allowable duration to restore full operational service).
- **Pressure Stall Information (`PSI`)**: Modern Linux exposes granular kernel stall metrics in `/proc/pressure/` (`cpu`, `memory`, `io`), measuring the exact percentage of wall-clock time tasks spend starved for I/O or RAM.

---

## 3. Fundamentals

### 3.1 MBR vs. GPT Layout
```
MBR Layout (Legacy BIOS):
[ LBA 0: 446B Bootloader | 64B Partition Table (4 entries) | 0x55AA ]

GPT Layout (UEFI & Modern Linux):
[ LBA 0: Protective MBR (type 0xEE) ]
[ LBA 1: Primary GPT Header (CRC32, MyLBA, AlternateLBA) ]
[ LBA 2..33: Partition Entry Array (128 entries x 128B = 16 KiB) ]
[ ... Usable Disk Space (1 MiB aligned) ... ]
[ LBA -33..-2: Backup Partition Entry Array ]
[ LBA -1: Backup GPT Header ]
```
- **Partition Alignment:** Partitions must start at **1 MiB** boundaries (`2048` sectors of 512B) so they align cleanly with 4 KiB physical sectors, SSD erase blocks, and RAID stripe boundaries.

### 3.2 Filesystem Architecture & Engineering Trade-Offs (`ext4` vs. `XFS` vs. `btrfs`)

| Feature | `ext4` | `XFS` | `btrfs` |
| :--- | :--- | :--- | :--- |
| **Default On** | Debian, Ubuntu | RHEL 7/8/9, Rocky, Alma | Fedora Desktop, SUSE |
| **Architecture** | Block groups + `jbd2` journal | Allocation Groups (AGs) + B+trees | B-trees + Copy-on-Write (CoW) |
| **Online Grow** | Yes (`resize2fs`) | Yes (`xfs_growfs`) | Yes (`btrfs filesystem resize`) |
| **Offline Shrink** | Yes (`resize2fs` after `e2fsck`) | **No (cannot shrink)** | Yes (online shrink supported) |
| **Checksums** | Metadata only (optional) | Metadata CRC32c (v5 default) | **Data + Metadata** (CRC32c/xxhash) |
| **Snapshots** | Via LVM2 | Via LVM2 (or `reflink` copies) | Native subvolume snapshots |

#### Engineering Trade-Offs: `ext4` vs. `XFS`
- **Choose `ext4` when:** You need **shrinkability** (e.g., shrinking VM root disks or rebalancing LVs), predictable performance on **small-file metadata-heavy workloads** (like Maildir, `git` objects, or `node_modules`), or alignment with Debian/Ubuntu defaults.
- **Choose `XFS` when:** You run **high-concurrency parallel I/O** on large files (PostgreSQL tablespaces, Kafka logs, video/object stores, multi-TB NVMe arrays). XFS partitions the volume into independent **Allocation Groups (AGs)** with separate inode/free-space B+trees, eliminating global lock contention across CPU cores. Its `reflink` support also enables instant zero-copy VM image clones.
- **Irreversibility Warning:** Because XFS **cannot be shrunk**, always under-allocate XFS Logical Volumes initially and grow them online with `lvextend -r` as demand materializes.

#### Engineering Trade-Offs: LVM2 vs. ZFS vs. Raw Partitions

| Dimension | Raw Partitions (`/dev/nvme0n1p1`) | LVM2 (`pv`/`vg`/`lv` + `ext4`/`XFS`) | ZFS (`zpool` + `zfs` datasets) |
| :--- | :--- | :--- | :--- |
| **Online Resize & Spanning** | None (bound to contiguous sectors on one disk). | Full online grow across multiple disks, live `pvmove` migration. | Full online pool expansion; datasets share pool space dynamically. |
| **Data Integrity (Bit Rot)** | Relies on underlying FS/hardware. | Relies on underlying FS (`ext4`/`XFS` do not checksum data). | End-to-end **data + metadata checksums** with automatic self-healing on mirror/RAIDZ. |
| **Memory & Kernel Footprint** | Zero overhead; native mainline kernel. | Minimal overhead; mainline `device-mapper` in every Linux kernel. | High RAM appetite (ARC cache); out-of-tree CDDL module (requires DKMS/kmod updates on kernel upgrades). |
| **Best Fit** | Single-purpose cloud ephemeral disks or `/boot/efi`. | Enterprise Linux servers needing flexible volume sizing on mainline kernels. | Dedicated NAS/backup appliances and storage servers where bit-rot protection and instant CoW snapshots justify RAM and DKMS management. |

### 3.3 Software RAID Levels (`mdadm`) & Engineering Trade-Offs

| Level | Min Disks | Fault Tolerance | Usable Capacity | Read / Write Profile |
| :--- | :--- | :--- | :--- | :--- |
| **RAID 0** | 2 | 0 disks (any failure = total loss) | $N \times S$ | Highest throughput, no redundancy |
| **RAID 1** | 2 | $N - 1$ disks | $1 \times S$ | Fast reads, $1\times$ write speed |
| **RAID 5** | 3 | 1 disk | $(N - 1) \times S$ | Fast reads, slow small writes (parity RMW) |
| **RAID 6** | 4 | 2 disks | $(N - 2) \times S$ | High read, double parity write penalty |
| **RAID 10** | 4 | 1 per mirror pair | $(N / 2) \times S$ | Fast random I/O, fast rebuilds |

#### Engineering Trade-Offs: RAID 10 vs. RAID 5/6
- **Write Amplification (Read-Modify-Write Penalty):** On RAID 5, a small random 4 KiB write requires **4 I/O operations** (read old data, read old parity, compute new parity, write new data + new parity). RAID 6 requires **6 I/O operations**. RAID 10 requires only **2 writes** (one to each mirror leg), making RAID 10 dramatically faster for databases and random-write workloads.
- **Rebuild Risk & UREs:** Rebuilding a failed 16 TB drive in RAID 5 forces sequential reads of every remaining sector across all surviving disks—taking 12–24+ hours while the array has zero redundancy. A single Unrecoverable Read Error (URE) during a RAID 5 rebuild causes data loss; RAID 10 rebuilds by copying only the surviving mirror leg at full sequential speed.
- **Write-Hole Vulnerability:** On power loss mid-stripe, RAID 5/6 data and parity can become desynchronized without a battery-backed cache or `mdadm` write-intent bitmap/journal.
- **Rule of Thumb:** Use **RAID 10** for production databases, virtualization, and transactional workloads; use **RAID 6** only for high-capacity, mostly-sequential archive/backup tiers where capacity efficiency outweighs random-write IOPS. Avoid RAID 5 on multi-TB rotational HDDs.

### 3.4 Backup Strategy: The 3-2-1-1-0 Rule
- **3** copies of data (1 primary + 2 backups).
- **2** different storage media types (e.g., local NVMe/NAS + object storage/tape).
- **1** copy offsite (geographically separated).
- **1** copy **immutable / air-gapped** (WORM S3 Object Lock or offline media to survive ransomware).
- **0** errors verified through automated **periodic restore testing**.

---

## 4. Architecture

### 4.1 Linux Storage Stack
Applications interact with the **VFS (Virtual File System)**, which dispatches to filesystem drivers, which submit `bio` structs through the **Block Layer** (`blk-mq`) and **Device Mapper** (`dm-mod`) to hardware drivers:

```mermaid
flowchart TD
    App["User Space (read/write/fsync)"] --> VFS["Virtual File System (VFS) + Page Cache"]
    VFS --> FS["Filesystem (ext4 / XFS / btrfs)"]
    FS --> DM["Device Mapper (LVM2: dm-linear / dm-thin / dm-crypt)"]
    DM --> MD["Software RAID (mdadm: md0)"]
    MD --> Blk["Block Layer (blk-mq I/O Scheduler: none / mq-deadline / bfq)"]
    Blk --> Drv["Hardware Driver (nvme / ahci / virtio_blk)"]
```

### 4.2 Systemd Boot & Recovery Targets
```mermaid
flowchart LR
    Initrd["initramfs (dracut / initramfs-tools)"] --> SysInit["sysinit.target<br/>(udev, mdadm, lvm2, cryptsetup)"]
    SysInit --> LocalFS["local-fs.target<br/>(/etc/fstab mounts)"]
    LocalFS --> Basic["basic.target"]
    Basic --> Multi["multi-user.target (Normal)"]
    SysInit -.->|"systemd.unit=emergency.target"| Emerg["emergency.target<br/>(Root shell, RO /, no mounts)"]
    LocalFS -.->|"systemd.unit=rescue.target"| Rescue["rescue.target<br/>(Root shell, /etc/fstab mounted)"]
```

---

## 5. Internal Mechanisms

### 5.1 LVM2 & Thin Provisioning Internals
- **Physical Volumes (`pvcreate`):** Writes a 512-byte LVM label at sector 1 and a Metadata Area (MDA) storing VG/LV UUIDs and extent maps.
- **Logical Volumes:** The `dm-linear` or `dm-striped` target maps contiguous Logical Extents (LEs) to potentially non-contiguous Physical Extents (PEs) across multiple PVs.
- **Thick Snapshots vs. Thin Provisioning:**
  - *Classic LVM Snapshot:* Allocates a fixed-size CoW exception table. Every write to the origin copies the old chunk to the snapshot—if the snapshot fills to 100%, the snapshot **becomes invalid and drops**.
  - *Thin Pool (`dm-thin`):* Allocates blocks on demand from a shared `thinpool` (`tmeta` metadata + `tdata` data). Supports overprovisioning and space-efficient snapshots, but requires monitoring `Data%` and `Meta%`—exhausting `tmeta` freezes the entire pool.

### 5.2 Swap & Memory Pressure
- When anonymous memory (`RSS`) exceeds RAM, the kernel's `kswapd` (or direct reclaim) pages out least-recently-used pages to swap.
- **Swap File Caveat:** `fallocate` creates unwritten extents that may have holes; `swapon` on XFS/ext4/btrfs requires contiguous allocated blocks. Always create swap files with `dd if=/dev/zero ... bs=1M` (or on btrfs, set `chattr +C` *before* writing and ensure no CoW/compression).
- **`vm.swappiness` (0–200, default 60):** Controls the kernel's preference for reclaiming page cache vs. swapping anonymous pages (not a strict percentage).

### 5.3 Linux Page Cache & `free` Accounting
`MemFree` in `/proc/meminfo` is often near zero on healthy Linux servers because unused RAM is aggressively used for **Page Cache** (`Buffers` + `Cached`). **`MemAvailable`** estimates how much memory is available for starting new applications without swapping, including reclaimable page cache and `SReclaimable` slab objects.

---

## 6. Dependencies

| Subsystem | Packages | Kernel Modules / Facilities | Permissions / Paths |
| :--- | :--- | :--- | :--- |
| **Partitioning** | `parted`, `gdisk` (`sgdisk`), `util-linux` (`fdisk`) | `BLKRRPART` ioctl, `udev` | Root (`CAP_SYS_ADMIN`) on `/dev/sd*` or `/dev/nvme*` |
| **Filesystems** | `e2fsprogs`, `xfsprogs`, `btrfs-progs` | `ext4`, `xfs`, `btrfs` kernel modules | Root; `fsck` requires unmounted (or RO) FS |
| **LVM2** | `lvm2` | `dm_mod`, `dm_thin_pool`, `dm_snapshot` | Root; metadata in `/etc/lvm/backup/` |
| **Software RAID** | `mdadm` | `md_mod`, `raid1`, `raid456`, `raid10` | Root; `/proc/mdstat` |
| **Backups** | `rsync`, `borgbackup`, `restic`, `tar` | `CAP_DAC_READ_SEARCH` (or root) | SSH/S3/NFS reachability for offsite |
| **Monitoring** | `smartmontools`, `lm-sensors`, `sysstat` | `SG_IO` ioctl, `hwmon` sysfs, `/proc/stat` | Root for `smartctl` raw device access |

---

## 7. Command-Line Interface

### 7.1 13-Dimension Quick Reference

#### `parted` & `sgdisk` (Partitioning)
- **`parted`** (`/usr/sbin/parted`, pkg `parted`):
  - **Syntax:** `parted [OPTIONS] [DEVICE [COMMAND [ARGUMENTS]]]` (use `-s` / `--script` for non-interactive automation, `-a optimal` for alignment).
  - **Example:** `parted -s -a optimal /dev/sdb mklabel gpt mkpart primary ext4 1MiB 100%`
  - **Side effects:** Immediately writes GPT/MBR tables to disk and notifies kernel via `BLKPG` ioctl (unlike `fdisk`, which buffers until `w`).
  - **Exit status:** `0` success; `1` failure.
- **`sgdisk`** (`/usr/sbin/sgdisk`, pkg `gdisk` on Debian / `gdisk` on RHEL):
  - **Syntax:** `sgdisk [OPTIONS] DEVICE` (`-p` print, `-Z` zap GPT+MBR, `-n 1:0:+10G` new partition, `-t 1:8e00` set type Linux LVM, `-R /dev/sdc /dev/sdb` replicate GPT from `sdb` to `sdc`, `-G` randomize GUIDs after cloning).
  - **Purpose:** Scriptable, non-interactive GPT manipulation and header backup/restore (`-b gpt.bak`).

#### `mkfs.ext4`, `tune2fs`, `xfs_repair`
- **`mkfs.ext4`** (`/sbin/mkfs.ext4`, pkg `e2fsprogs`):
  - **Syntax:** `mkfs.ext4 [-L label] [-m reserved-pct] [-b block-size] [-E stride=...,stripe-width=...] DEVICE`
  - **Options:** `-m 1` lowers root-reserved blocks from default 5% to 1% on large data disks; `-F` forces creation on whole disk or mounted check override.
- **`tune2fs`** (`/sbin/tune2fs`, pkg `e2fsprogs`):
  - **Syntax:** `tune2fs -l DEVICE` (inspect superblock, UUID, mount count, features); `tune2fs -m 0 DEVICE` (reclaim reserved space online); `tune2fs -L data DEVICE` (set label).
- **`xfs_repair`** (`/sbin/xfs_repair`, pkg `xfsprogs`):
  - **Syntax:** `xfs_repair [-n] [-L] DEVICE` (`-n` dry-run check only; `-L` **last-resort** zero log if log is corrupt and mount fails).
  - **Permissions & Constraints:** Target **must be unmounted**. Never run `-L` without first attempting `mount` + `umount` to replay a clean journal, as `-L` discards unplayed metadata transactions.

#### `lvm` (`pvcreate`, `vgcreate`, `lvcreate`, `lvextend`)
1. **Binary identity:** `/usr/sbin/lvm` (symlinked as `pvcreate`, `vgcreate`, `lvcreate`, `lvextend`, `pvs`, `vgs`, `lvs`; pkg `lvm2`).
2. **Purpose:** Manage LVM2 Physical Volumes, Volume Groups, and Logical Volumes.
3. **Syntax grammar:** `lvcreate -L <size> -n <lv_name> <vg_name>` (or `-l 100%FREE`, `-T` for thin pool, `-V` for thin volume, `-s` for snapshot).
4. **Options & modifiers:** `lvextend -r -L +10G /dev/vg_data/lv_app` (`-r` / `--resizefs` automatically invokes `fsadm` to grow `ext4` or `XFS` online!).
5. **Input/Output:** Reads `/etc/lvm/lvm.conf` and block device labels; `pvs`/`vgs`/`lvs` support `--reportformat json` and `-o +seg_pe_ranges`.
6. **Side effects:** Updates `/etc/lvm/backup/`, device-mapper kernel tables (`/dev/mapper/*`), and `udev` symlinks.
7. **Exit status:** `0` success; `5` command/locking error or insufficient free extents.
8. **Verification:** `lvs -a -o +devices,segtype,data_percent,metadata_percent`.

#### `mdadm` (Software RAID)
1. **Binary identity:** `/sbin/mdadm` (pkg `mdadm`).
2. **Purpose:** Create, assemble, monitor, and repair Linux kernel MD RAID arrays.
3. **Syntax grammar:** `mdadm [MODE] <raid-device> [OPTIONS] <component-devices>` (modes: `--create`, `--assemble`, `--manage`, `--detail`, `--examine`).
4. **Options:** `--level=1 --raid-devices=2 --metadata=1.2`, `--add`, `--fail`, `--remove`, `--scan`.
5. **Output:** `--detail` shows array state (`clean`, `active`, `degraded`, `recovering`); `/proc/mdstat` shows live rebuild percentage and speed.
6. **Exit status:** `0` success; `1` degraded or warning (`--detail --test`); `2` failure.
7. **Verification:** `cat /proc/mdstat`, `mdadm --detail /dev/md0`.

#### `rsync` & `borg` / `restic`
- **`rsync`** (`/usr/bin/rsync`, pkg `rsync`):
  - **Syntax:** `rsync [OPTIONS] SRC... [USER@]HOST:DEST`
  - **Key flags:** `-a` (`-rlptgoD` archive), `-H` (preserve hard links), `-A` (ACLs), `-X` (extended attributes), `--delete` (mirror deletions), `--dry-run` (`-n`), `--link-dest=<prev_dir>` (deduplicated hardlink snapshots).
  - **Critical trailing-slash rule:** `rsync -a /src/ /dest/` copies *contents* of `/src`; `rsync -a /src /dest/` creates `/dest/src/`.
  - **Exit status:** `0` success; `23` partial transfer due to error (e.g., permission denied); `24` vanished source files.
- **`restic` / `borg`** (`/usr/bin/restic`, `/usr/bin/borg`):
  - Content-defined chunking (CDC) deduplication + authenticated encryption (AES-256-GCM / ChaCha20-Poly1305).
  - `restic snapshots`, `restic restore latest --target /restore`, `restic check --read-data` (verifies cryptographic integrity of stored packs).

#### `smartctl`, `vmstat`, `iostat`
- **`smartctl`** (`/usr/sbin/smartctl`, pkg `smartmontools`):
  - `smartctl -H /dev/sda` (overall SMART health), `smartctl -a /dev/nvme0` (NVMe temperature, `Percentage Used`, `Media and Data Integrity Errors`), `smartctl -t long /dev/sda` (non-destructive background surface test).
  - **Bitmask Exit Status:** `smartctl` uses an 8-bit exit code! Bit 0 (1): cmdline error; Bit 1 (2): device open failed; Bit 2 (4): SMART checksum error; Bit 3 (8): **DISK FAILING**; Bit 4 (16): pre-fail attribute below threshold; Bit 6 (64): error log contains errors.
- **`vmstat`** (`/usr/bin/vmstat`, pkg `procps` / `procps-ng`):
  - `vmstat 1 5` (1-second interval, 5 samples; **always discard the first line**, which is averages since boot!).
  - Columns: `r` (runnable procs—if > CPU cores, CPU contention), `b` (uninterruptible sleep `D`—usually I/O wait), `si`/`so` (swap-in/swap-out KB/s—sustained non-zero = memory thrashing), `wa` (% CPU waiting on I/O).
- **`iostat`** (`/usr/bin/iostat`, pkg `sysstat`):
  - `iostat -xz 1` (extended stats, omit idle devices, 1-second interval).
  - Key metrics: `await` (avg ms per I/O including queue time), `r_await`/`w_await`, `aqu-sz` (average queue depth), `%util` (device busy time—note: on NVMe/RAID with parallel queues, `%util` near 100% does *not* necessarily mean saturation; check `await`!).

---

### 7.2 Primary Command Pedagogy (10-Part Deep Dives)

#### 7.2.1 `parted` and `sgdisk`
- **A. Problem & Motivation:** Interactive partitioning tools (`fdisk`, `cfdisk`) require human keystrokes and cannot be safely embedded in Kickstart, Ansible, or cloud provisioning scripts. Furthermore, misaligned partitions (starting at sector 63 instead of sector 2048) cause read-modify-write amplification on 4K physical sectors and SSD erase blocks. `parted` and `sgdisk` provide deterministic, scriptable, 1 MiB-aligned GPT partitioning.
- **B. Command Identity:**
  - `/usr/sbin/parted` (`parted` package; supports MBR and GPT).
  - `/usr/sbin/sgdisk` (`gdisk` package; GPT-only, non-interactive counterpart to `gdisk`).
- **C. Syntax Grammar:**
  ```text
  parted [-s] [-a optimal|minimal|none] DEVICE [SUBCOMMAND [ARGS...]]
  sgdisk [-Z] [-n partnum:start:end] [-t partnum:typecode] [-c partnum:name] DEVICE
  ```
- **D. Token-by-Token Explanation:**
  ```bash
  parted -s -a optimal /dev/sdb mklabel gpt mkpart primary 1MiB 100% set 1 lvm on
  ```
  - `parted`: Invokes GNU Parted.
  - `-s`: Script mode; suppresses all interactive confirmation prompts (fails rather than asking).
  - `-a optimal`: Instructs `parted` to align partition start/end to hardware I/O topology (1 MiB / 2048-sector boundaries or RAID stripe width).
  - `/dev/sdb`: Target raw block device.
  - `mklabel gpt`: Writes a fresh Protective MBR + Primary/Backup GPT header (destroying any prior partition table).
  - `mkpart primary 1MiB 100%`: Creates partition 1 starting at 1 MiB and spanning to 100% of usable disk space (leaving the last 33 sectors for Backup GPT).
  - `set 1 lvm on`: Sets the GPT partition type GUID to Linux LVM (`E6D6D379-F507-44C2-A23C-238F2A3DF928`, equivalent to `sgdisk -t 1:8e00`).
- **E. Engineering Decision Analysis:**
  - *When `sgdisk` vs `parted`?* `sgdisk` is superior for **cloning/backing up GPT layouts** (`sgdisk -R /dev/sdc /dev/sdb && sgdisk -G /dev/sdc` copies the exact partition table from a healthy RAID disk to a replacement disk and randomizes GUIDs) and for concise type codes (`8e00` LVM, `fd00` Linux RAID, `ef00` EFI System). `parted` is more widely pre-installed in minimal base images.
- **F. Input/Output Semantics:**
  - `parted -m /dev/sdb print` emits semicolon-delimited machine-parseable output.
  - Both tools issue `BLKPG` / `BLKRRPART` ioctls to notify the kernel; if a partition on the disk is currently mounted, the kernel refuses to re-read the table (`partprobe /dev/sdb` or reboot required).
- **G. Reproducible Execution & Observation:**
  ```text
  # sgdisk -Z /dev/sdb && sgdisk -n 1:0:0 -t 1:fd00 -c 1:raid_member /dev/sdb
  Creating new GPT entries in memory.
  GPT data structures destroyed! You may now partition the disk using fdisk or
  other utilities.
  The operation has completed successfully.
  # sgdisk -p /dev/sdb
  Number  Start (sector)    End (sector)  Size       Code  Name
     1            2048        41943006  20.0 GiB    FD00  raid_member
  ```
  Notice `Start (sector) = 2048` ($2048 \times 512\text{ B} = 1\text{ MiB}$ alignment).
- **H. Variations & Counterexamples:**
  - *Counterexample:* Passing `parted /dev/sdb mkpart primary 0% 100%` without `-a optimal` on older versions or odd topologies can fail alignment checks; `1MiB 100%` is explicit and safe.
  - *Counterexample:* Cloning a GPT disk with `dd` or `sgdisk -R` **without** `sgdisk -G` leaves duplicate Disk GUIDs and `PARTUUID`s, causing `udev` `/dev/disk/by-partuuid/` collisions!
- **I. Verification & Troubleshooting:** Run `parted /dev/sdb align-check optimal 1` (`1 aligned`), `lsblk -o NAME,PTTYPE,PARTTYPE,PARTUUID /dev/sdb`, and `partprobe -s /dev/sdb`.
- **J. Discovery & Transfer:** `man 8 parted`, `man 8 sgdisk`, `sgdisk --list-types`.

#### 7.2.2 `lvcreate` (and `lvextend`)
- **A. Problem & Motivation:** Fixed disk partitions force administrators to guess exact directory sizes (`/` vs `/var` vs `/srv`) on Day 0; expanding a full partition later requires downtime and adjacent free sectors. LVM2 virtualizes physical disks into a pool (Volume Group) from which Logical Volumes can be carved, striped, snapshotted, and grown online.
- **B. Command Identity:** `/usr/sbin/lvcreate` (symlink to `/usr/sbin/lvm`, package `lvm2`).
- **C. Syntax Grammar:**
  ```text
  lvcreate {-L Size | -l Extents[%VG|%FREE]} -n LV_Name VG_Name [PV...]
  ```
- **D. Token-by-Token Explanation:**
  ```bash
  lvcreate -L 20G -n lv_pgdata vg_data
  ```
  - `lvcreate`: Invokes the LVM2 Logical Volume creation command.
  - `-L 20G`: Allocates an exact size of 20 GiB (rounded up to the nearest Physical Extent multiple, default 4 MiB). Lowercase `-l` specifies extent count or percentage (e.g., `-l 50%FREE`).
  - `-n lv_pgdata`: Names the Logical Volume, creating `/dev/vg_data/lv_pgdata` and `/dev/mapper/vg_data-lv_pgdata`.
  - `vg_data`: Target Volume Group from which Physical Extents are allocated.
- **E. Engineering Decision Analysis:**
  - *Why leave 10–20% unallocated free space in the VG?* Unallocated extents in `vg_data` act as a reserve for **online `lvextend -r`** when an application spikes, or for temporary **LVM snapshots** during upgrades. Allocating `-l 100%FREE` on Day 0 eliminates that safety margin (especially dangerous with non-shrinkable XFS).
  - *Why `lvextend -r -L +10G` instead of `lvextend` + `xfs_growfs`?* `-r` (`--resizefs`) invokes `fsadm` atomically, eliminating the classic operator error of extending the block device while forgetting to grow the filesystem.
- **F. Input/Output Semantics:**
  - Acquires LVM metadata lock, updates VG metadata on PVs, creates device-mapper table via `libdevmapper`, archives backup to `/etc/lvm/backup/vg_data`.
  - Exit codes: `0` success, `5` command/locking error or insufficient free extents.
- **G. Reproducible Execution & Observation:**
  ```text
  # lvcreate -L 20G -n lv_pgdata vg_data
    Logical volume "lv_pgdata" created.
  # lvs -o lv_name,vg_name,lv_size,lv_attr,devices vg_data
    LV        VG      LSize  Attr       Devices
    lv_pgdata vg_data 20.00g -wi-a----- /dev/md0(0)
  ```
- **H. Variations & Counterexamples:**
  - *Thin Pool + Thin LV:* `lvcreate -L 50G -T vg_data/thinpool` then `lvcreate -V 100G -T vg_data/thinpool -n lv_thin` (overprovisions 100G virtual on 50G physical).
  - *Counterexample:* `lvextend -L 10G /dev/vg_data/lv_pgdata` **without the `+` sign** sets the *absolute* size to 10G instead of adding 10G—which fails on XFS or risks truncating `ext4`! Always verify `+10G` vs `10G`.
- **I. Verification & Troubleshooting:** `lvs -a -o +devices,segtype,data_percent,metadata_percent`, `vgs`, `dmsetup table`.
- **J. Discovery & Transfer:** `man 8 lvcreate`, `man 8 lvextend`, `man 8 lvmthin`.

#### 7.2.3 `mdadm`
- **A. Problem & Motivation:** Single physical drives fail without warning. Hardware RAID cards introduce vendor-specific metadata formats (making recovery impossible if the controller dies without an identical spare) and obscure SMART telemetry. Linux `mdadm` manages kernel-native software RAID whose arrays can be assembled on *any* Linux host with standard SATA/NVMe/HBA ports.
- **B. Command Identity:** `/sbin/mdadm` (`mdadm` package), controlling the kernel `md_mod` driver.
- **C. Syntax Grammar:**
  ```text
  mdadm {--create | --assemble | --manage | --detail | --examine} RAID_DEV [OPTIONS] [COMPONENT_DEVS...]
  ```
- **D. Token-by-Token Explanation:**
  ```bash
  mdadm --create /dev/md0 --level=1 --raid-devices=2 --metadata=1.2 --bitmap=internal /dev/sdb1 /dev/sdc1
  ```
  - `mdadm`: Invokes the MD array utility.
  - `--create`: Mode creating a brand-new array and writing MD superblocks to member partitions.
  - `/dev/md0`: Target MD device node.
  - `--level=1`: Sets RAID level 1 (mirroring; other values: `0`, `5`, `6`, `10`).
  - `--raid-devices=2`: Expects 2 active member devices.
  - `--metadata=1.2`: Writes the MD superblock 4 KiB from the start of each partition (default for modern arrays; note: `/boot` on legacy GRUB sometimes required `0.90` or `1.0` at the end of the partition).
  - `--bitmap=internal`: Enables a write-intent bitmap so if a drive disconnects briefly and is re-added, `md` resyncs only dirty regions instead of the entire multi-TB disk.
  - `/dev/sdb1 /dev/sdc1`: Component GPT partitions (type `fd00`).
- **E. Engineering Decision Analysis:**
  - *Why partition disks (`sdb1`) with type `fd00` instead of passing raw `/dev/sdb`?* Partitioning establishes a protective GPT header, ensures 1 MiB alignment, and allows slightly mismatched replacement drive sizes (e.g., a 2000.3 GB replacement for a 2000.4 GB failed drive) to fit cleanly.
- **F. Input/Output Semantics:**
  - `--detail` outputs array state (`clean`, `active`, `degraded`, `recovering`) and member roles.
  - Exit codes: `0` success, `1` degraded/warning (under `--detail --test`), `2` fatal error.
- **G. Reproducible Execution & Observation:**
  ```text
  # cat /proc/mdstat
  Personalities : [raid1]
  md0 : active raid1 sdc1[1] sdb1[0]
        20953088 blocks super 1.2 [2/2] [UU]
        bitmap: 0/1 pages [0KB], 65536KB chunk
  ```
  `[2/2] [UU]` confirms both members are Up (`_` denotes a failed/missing slot).
- **H. Variations & Counterexamples:**
  - *Replacing a failed disk:*
    ```bash
    mdadm --manage /dev/md0 --fail /dev/sdc1 --remove /dev/sdc1
    # Physically swap disk, copy GPT layout: sgdisk -R /dev/sdc /dev/sdb && sgdisk -G /dev/sdc
    mdadm --manage /dev/md0 --add /dev/sdc1
    ```
  - *Counterexample:* Re-adding a disk that still has an old MD superblock without `mdadm --zero-superblock` can cause assembly conflicts or stale array UUIDs.
- **I. Verification & Troubleshooting:** `cat /proc/mdstat`, `mdadm --detail /dev/md0`, `mdadm --examine /dev/sdb1` (reads raw superblock on a component).
- **J. Discovery & Transfer:** `man 8 mdadm`, `man 5 mdadm.conf`, `man 4 md`.

#### 7.2.4 `rsync`
- **A. Problem & Motivation:** Copying large directory trees with `cp -a` or `scp -r` re-transfers unchanged files, cannot resume interrupted transfers efficiently, and cannot delete files on the destination that were removed from the source. `rsync` uses a rolling-checksum delta-transfer algorithm over SSH or `rsyncd` to synchronize only changed blocks.
- **B. Command Identity:** `/usr/bin/rsync` (`rsync` package on both Debian/Ubuntu and RHEL).
- **C. Syntax Grammar:**
  ```text
  rsync [OPTIONS] SRC... [USER@]HOST:DEST
  ```
- **D. Token-by-Token Explanation:**
  ```bash
  rsync -aHAX --numeric-ids --delete --info=progress2 /srv/app/ backup@10.20.0.50:/backups/app-01/
  ```
  - `rsync`: Invokes the remote/local sync engine.
  - `-a`: Archive mode (equivalent to `-rlptgoD`: recursive, symlinks, permissions, timestamps, group, owner, device/special files).
  - `-H`: Preserves hard links (omitted by `-a`; critical for `/var/lib` or Maildir).
  - `-A`: Preserves POSIX ACLs.
  - `-X`: Preserves extended attributes (`xattr` / SELinux contexts!).
  - `--numeric-ids`: Copies numeric UID/GIDs instead of mapping by username (essential when backing up to a server with different `/etc/passwd` entries).
  - `--delete`: Removes files from `DEST` that no longer exist in `SRC` (true mirror).
  - `--info=progress2`: Displays overall transfer progress rather than per-file spam.
  - `/srv/app/`: **Trailing slash** means "copy the *contents* of `/srv/app/` into `/backups/app-01/`".
- **E. Engineering Decision Analysis:**
  - *When `rsync` vs `restic`/`borg`?* `rsync` creates a live, browsable mirror (or hardlink snapshot tree via `--link-dest`), ideal for fast local staging or migration. However, `rsync` has **no built-in client-side encryption or content-defined deduplication** across arbitrary file renames—use `restic` or `borg` for untrusted offsite/cloud backups and ransomware immutability.
- **F. Input/Output Semantics:**
  - Exit `0`: complete success.
  - Exit `23`: partial transfer due to error (e.g., permission denied on one file).
  - Exit `24`: partial transfer due to vanished source files (common on live `/var/log` or mail spools).
- **G. Reproducible Execution & Observation:**
  ```text
  $ rsync -aHAX --dry-run --itemize-changes /srv/app/ /mnt/backup/
  >f+++++++++ config.yaml
  .d..t...... ./
  *deleting   old-tmp.log
  ```
  `--dry-run --itemize-changes` (`-ni`) previews every file addition (`+`), timestamp change (`t`), and deletion (`*deleting`) before touching a byte.
- **H. Variations & Counterexamples:**
  - *Counterexample (The Classic Trailing-Slash Trap):* `rsync -a --delete /srv/app /backups/app-01/` (missing `/` on source) creates `/backups/app-01/app/...` instead of mirroring `/srv/app/` directly into `/backups/app-01/`. Always test `--delete` with `-n` (`--dry-run`) first!
- **I. Verification & Troubleshooting:** Re-run with `-ni` (should output nothing if in sync) or `-c` (checksum compare). If slow over 10GbE, check CPU bottleneck on SSH encryption (`-e "ssh -T -c aes128-gcm@openssh.com -o Compression=no"`).
- **J. Discovery & Transfer:** `man 1 rsync`, `rsync --help`.

---

## 8. Configuration Language

### 8.1 `/etc/fstab` Grammar
- **Purpose & Parser:** Read at boot by `systemd-fstab-generator` (which dynamically compiles each entry into a `.mount` unit under `/run/systemd/generator/`) and manually by `mount -a`.
- **Character-Level Anatomy:**
  1. **Record & Field Delimiters:** One mount entry per line; the 6 fields are separated by one or more spaces or tabs (`0x20` / `0x09`). Blank lines and lines starting with `#` are ignored.
  2. **Escaping Special Characters:** Literal spaces inside a mount path (`fs_file`) cannot be quoted with `"..."`; they **must** be octal-escaped as `\040` (e.g., `/mnt/my\040disk`), tabs as `\011`.
  3. **Option List:** Field 4 (`fs_mntops`) is a comma-separated list with **no spaces** around commas (`defaults,noatime,nofail`).
- **Semantic-Level Evaluation (The 6 Fields):**
  ```text
  <fs_spec>                               <fs_file>  <fs_vfstype>  <fs_mntops>                       <fs_freq>  <fs_passno>
  UUID=9f8a1b2c-3d4e-5f6a-7b8c-9d0e1f2a3b4c  /srv/app   xfs           defaults,noatime,nodev,nofail     0          0
  UUID=a1b2c3d4-0000-1111-2222-333344445555  /          ext4          errors=remount-ro                 0          1
  UUID=e5f6a7b8-9999-8888-7777-666655554444  /var/log   ext4          defaults,nodev,nosuid,nofail      0          2
  ```
  1. `fs_spec`: Persistent device identifier—`UUID=<fs_uuid>` (preferred), `PARTUUID=<gpt_part_uuid>`, `LABEL=<name>`, or `/dev/mapper/<vg>-<lv>`. **Never use `/dev/sdX`** because kernel probe order is non-deterministic across reboots.
  2. `fs_file`: Absolute mount point path (or `none` / `swap` for swap partitions/files).
  3. `fs_vfstype`: Filesystem driver (`ext4`, `xfs`, `btrfs`, `swap`, `nfs4`, `tmpfs`).
  4. `fs_mntops`: Mount flags:
     - `defaults`: `rw,suid,dev,exec,auto,nouser,async`.
     - `noatime`: Disables updating file access timestamps on reads (eliminates write I/O on read-heavy workloads).
     - `nodev,nosuid,noexec`: Security hardening for data/temp mounts.
     - `nofail`: **Critical for non-root data disks**—allows boot to continue if the disk is missing or detached rather than halting in `emergency.target`.
     - `_netdev` / `x-systemd.automount`: Delays network mounts until network is online, or mounts lazily on first access.
  5. `fs_freq`: Legacy `dump(8)` backup frequency (`0` on all modern systems).
  6. `fs_passno`: Boot-time `fsck` order: `1` for `/` (`ext4`), `2` for secondary `ext4` filesystems (checked in parallel after `/`), and **`0` for `XFS`, `btrfs`, `swap`, and `nfs`** (`XFS` replays its journal on mount and does not use `fsck.xfs` at boot).
- **Validation & Error Behavior:** Run `findmnt --verify` after every edit (checks syntax, duplicate targets, missing UUIDs, and invalid options) followed by `systemctl daemon-reload`. A missing non-`nofail` block device in `/etc/fstab` causes `local-fs.target` to fail and drops the host into **`emergency.target`** (halting boot!).

### 8.2 `systemd.mount` Unit (`/etc/systemd/system/data-logs.mount`)
- **Naming Rule:** Unit filename **must** match the escaped mount path (`systemd-escape -p --suffix=mount /data/logs` → `data-logs.mount`).
- **Sections:** `[Unit]`, `[Mount]` (`What=UUID=...`, `Where=/data/logs`, `Type=xfs`, `Options=noatime`), `[Install]` (`WantedBy=multi-user.target`).
- **Validation:** `systemd-analyze verify data-logs.mount`.

### 8.3 `/etc/mdadm/mdadm.conf` (Debian) vs. `/etc/mdadm.conf` (RHEL)
- **Purpose & Parser:** Read at boot (inside `initramfs` and by `mdadm --assemble --scan`) and by `mdadm --monitor` for degraded-array alerting.
- **Character-Level Anatomy:**
  1. **Line-Oriented Directives:** Keywords (`ARRAY`, `DEVICE`, `MAILADDR`, `HOMEHOST`) followed by whitespace-separated `key=value` tokens or paths.
  2. **Comments & Continuations:** `#` starts a comment; lines starting with whitespace continue the previous directive.
  3. **Canonical `ARRAY` Line:**
     ```text
     MAILADDR ops-alerts@example.internal
     ARRAY /dev/md/0 metadata=1.2 UUID=4c8b2a10:9f3e1d2c:7b6a5c4d:1e2f3a4b name=app-01:0
     ```
- **Semantic-Level Evaluation:**
  - `UUID=` binds the array by its MD superblock UUID rather than fragile `/dev/sdX` paths.
  - **Initramfs Coupling:** Editing `mdadm.conf` on disk is **not enough** if the array is needed at early boot—you must rebuild `initramfs` (`update-initramfs -u` on Debian/Ubuntu or `dracut -f` on RHEL) so the updated `mdadm.conf` is embedded inside the boot image.
- **Generation & Validation:** `mdadm --detail --scan >> /etc/mdadm/mdadm.conf` (ensure no duplicate `ARRAY` lines for the same UUID).

---

## 9. Installation and Implementation (Debian/Ubuntu vs. RHEL-Family)

| Task / Path | Debian / Ubuntu | RHEL / Rocky / AlmaLinux |
| :--- | :--- | :--- |
| **mdadm Config** | `/etc/mdadm/mdadm.conf` | `/etc/mdadm.conf` |
| **Rebuild Initramfs** | `update-initramfs -u -k all` | `dracut --regenerate-all --force` |
| **GRUB2 Config Update** | `update-grub` (`/boot/grub/grub.cfg`) | `grub2-mkconfig -o /boot/grub2/grub.cfg` (BIOS & RHEL9+ UEFI) |
| **Sysstat Logs** | `/var/log/sysstat/saDD` | `/var/log/sa/saDD` |
| **Default FS** | `ext4` | `xfs` |

### Manual Implementation: RAID1 + LVM2 + XFS + `fstab`
```bash
# 1. Partition two 20G disks with GPT and Linux RAID type (FD00)
sgdisk -Z /dev/sdb && sgdisk -n 1:0:0 -t 1:fd00 /dev/sdb
sgdisk -Z /dev/sdc && sgdisk -n 1:0:0 -t 1:fd00 /dev/sdc

# 2. Create RAID1 array
mdadm --create /dev/md0 --level=1 --raid-devices=2 --metadata=1.2 /dev/sdb1 /dev/sdc1
mdadm --detail --scan >> /etc/mdadm/mdadm.conf   # or /etc/mdadm.conf on RHEL

# 3. Create LVM PV, VG, LV and XFS filesystem
pvcreate /dev/md0
vgcreate vg_data /dev/md0
lvcreate -L 10G -n lv_app vg_data
mkfs.xfs -L appdata /dev/vg_data/lv_app

# 4. Persistent mount via UUID in /etc/fstab
mkdir -p /srv/app
UUID=$(blkid -s UUID -o value /dev/vg_data/lv_app)
echo "UUID=$UUID  /srv/app  xfs  defaults,noatime,nofail  0  0" >> /etc/fstab
findmnt --verify
systemctl daemon-reload
mount /srv/app
```

---

## 10. Verification and Validation

| Subsystem | Verification Command | Healthy Expected Output |
| :--- | :--- | :--- |
| **Partitions** | `lsblk -f` | Shows GPT partitions, RAID, LVM, FS type, UUID, and mountpoint. |
| **RAID** | `cat /proc/mdstat` | `[UU]` (all members Up) and no `resync` errors. |
| **LVM** | `pvs; vgs; lvs` | Expected sizes, `Attr` `-wi-ao----` (active, open). |
| **fstab** | `findmnt --verify` | `0 parse errors, 0 errors, 0 warnings`. |
| **SMART** | `smartctl -H /dev/sda` | `SMART overall-health self-assessment test result: PASSED`. |
| **Backups** | `restic check` / `borg check` | `no errors were found`. |

---

## 11. Troubleshooting

### 11.1 10-Step Storage & Performance Diagnostic Workflow
1. **Identify symptom:** Read-only filesystem (`EROFS`), boot failure, high latency, or OOM kill.
2. **Check kernel ring buffer:** `dmesg -T | grep -iE 'error|i/o|ext4|xfs|nvme|oom'` (kernel logs I/O errors and OOM kills immediately).
3. **Check block/mount state:** `lsblk -f`, `findmnt`, `df -h` AND `df -i` (inode exhaustion causes `No space left on device` even when `df -h` shows free GB!).
4. **Check deleted-but-open files:** If `df -h` shows 100% full but `du -sh /*` does not, run `lsof +L1` to find unlinked files still held open by a daemon.
5. **Check RAID & LVM health:** `cat /proc/mdstat`, `lvs -a`.
6. **Measure I/O saturation:** `iostat -xz 1 5` (look at `await` and `aqu-sz`).
7. **Measure CPU/Memory/Swap:** `vmstat 1 5`, `free -h`, `cat /proc/pressure/{cpu,memory,io}`.
8. **Check hardware health:** `smartctl -a /dev/sdX` (`Reallocated_Sector_Ct`, `Current_Pending_Sector` > 0 = failing disk).
9. **Isolate offending process:** `iotop -o` (I/O) or `pidstat -d 1` (disk) / `top` (CPU/mem).
10. **Apply minimal fix & verify** (e.g., extend LV, replace degraded RAID member, restart daemon holding unlinked log).

### 11.2 System Recovery: `chroot` + GRUB2 Repair from Live ISO
When a host fails to boot due to a broken `/etc/fstab`, missing initramfs, or corrupted GRUB2:
1. Boot from a Live ISO, open a root shell, and assemble LVM/RAID (`vgchange -ay`, `mdadm --assemble --scan`).
2. Mount root and virtual filesystems:
   ```bash
   mount /dev/vg_root/lv_root /mnt
   mount /dev/sda2 /mnt/boot            # if separate /boot
   mount /dev/sda1 /mnt/boot/efi        # if UEFI
   for d in dev proc sys run; do mount --rbind /$d /mnt/$d && mount --make-rslave /mnt/$d; done
   ```
3. Enter chroot and repair:
   ```bash
   chroot /mnt /bin/bash
   # Fix /etc/fstab, rebuild initramfs, and reinstall GRUB2:
   # Debian/Ubuntu: update-initramfs -u -k all && grub-install /dev/sda && update-grub
   # RHEL-family:   dracut --regenerate-all --force && grub2-install /dev/sda && grub2-mkconfig -o /boot/grub2/grub.cfg
   ```
4. `exit`, `umount -R /mnt`, and `reboot`.

---

## 12. Security

- **Mount Hardening:** Apply `nodev,nosuid,noexec` to `/tmp`, `/var/tmp`, and `/dev/shm` in `/etc/fstab` to block setuid escalation and binary execution from world-writable directories (note: `noexec` on `/tmp` may require `TMPDIR` adjustment for some package managers/installers).
- **Data-at-Rest Encryption (LUKS2):** Encrypt sensitive volumes with `cryptsetup luksFormat --type luks2 /dev/md0`. Store recovery keys in a vault or use Tang/Clevis for network-bound disk encryption (NBDE).
- **Backup Immutability:** Protect backup repositories from compromised hosts by using append-only server modes (`borg serve --append-only`) or cloud object locks (S3 WORM). Never store backup deletion credentials on the backed-up client.

---

## 13. Advanced Engineering

- **RAID 5/6 Write-Hole Mitigation:** Because a power loss mid-stripe leaves data and parity out of sync, use battery-backed hardware RAID write caches, UPS-integrated `apcupsd`/`nut`, or prefer **RAID 10** / **ZFS RAIDZ** (CoW) for critical write-heavy databases.
- **I/O Schedulers (`blk-mq`):** NVMe devices have deep hardware queues and perform best with `none` (no-op) scheduler. SATA/SAS HDDs benefit from `mq-deadline` to prevent read starvation during heavy writes. Inspect/set via `/sys/block/<dev>/queue/scheduler`.
- **PSI-Driven Proactive Alerting:** Unlike load average (which mixes CPU and uninterruptible I/O), `/proc/pressure/memory` (`some avg10`) and `/proc/pressure/io` directly measure stalled application time, enabling accurate autoscaling and OOM-prevention alerts before user-facing latency spikes.

---

## 14. Practical Laboratories

### Lab C2-A: RAID1 + LVM2 Thin Provisioning, Backup, and Fault Injection

1. **Learning Objective:** Build a redundant LVM-on-RAID1 volume, configure backups, and recover from both a degraded RAID disk and a broken `/etc/fstab`.
2. **Required Knowledge:** Sections 3–11 of this module.
3. **Required Environment:** 1 KVM VM with 2 extra virtual disks (`/dev/vdb`, `/dev/vdc`, 5 GiB each).
4. **Topology:**
   ```
   [/dev/vdb1 + /dev/vdc1] --> [md0 (RAID1)] --> [vg_lab] --> [lv_data (XFS)] --> [/mnt/labdata]
   ```
5. **Initial Conditions:** `/dev/vdb` and `/dev/vdc` are unpartitioned; VM has `mdadm`, `lvm2`, `xfsprogs`, `rsync`.
6. **Tasks:**
   1. Partition `/dev/vdb` and `/dev/vdc` with `sgdisk` (type `fd00`).
   2. Create `/dev/md0` (RAID1), create `vg_lab` and `lv_data` (2 GiB, XFS), mount at `/mnt/labdata` via UUID in `/etc/fstab` with `nofail`.
   3. Write a 500 MiB test file (`dd if=/dev/urandom of=/mnt/labdata/payload.bin bs=1M count=500`) and record its `sha256sum`.
   4. Back up `/mnt/labdata` to `/var/backups/labdata` using `rsync -aHAX --delete`.
7. **Verification Commands:** `cat /proc/mdstat` (`[UU]`), `findmnt --verify`, `lvs`.
8. **Failure Scenarios (Fault Injection):**
   - *Fault 1 (Disk Failure):* Simulate a dead drive: `mdadm --manage /dev/md0 --fail /dev/vdc1 --remove /dev/vdc1`. Observe `/proc/mdstat` showing `[U_]` while `/mnt/labdata/payload.bin` remains readable and intact.
   - *Fault 2 (Inode Exhaustion):* Create a small 10 MiB `ext4` loop image, fill all inodes with `touch` in a loop (`for i in $(seq 1 5000); do touch file_$i; done`), and observe `No space left on device` while `df -h` shows >50% free space.
   - *Fault 3 (Broken `fstab`):* Add a non-existent UUID without `nofail` to `/etc/fstab` and run `findmnt --verify` (or test rebooting into `emergency.target` and fixing it).
9. **Systematic Troubleshooting Guide:**
   - Fault 1: Inspect `mdadm --detail /dev/md0`, zero superblock on replacement disk (`mdadm --zero-superblock /dev/vdc1`), re-add (`mdadm --manage /dev/md0 --add /dev/vdc1`), and monitor rebuild in `/proc/mdstat`.
   - Fault 2: Run `df -i` to confirm `IUse% = 100%`, locate directory with excessive small files, clean up.
   - Fault 3: In `emergency.target`, remount root RW (`mount -o remount,rw /`), fix `/etc/fstab`, run `findmnt --verify`, and `systemctl default`.
10. **Cleanup:** `umount /mnt/labdata`, `lvremove`, `vgremove`, `pvremove`, `mdadm --stop /dev/md0`, `mdadm --zero-superblock /dev/vd[bc]1`.

---

## 15. Assessment

| Level | Competency Question / Task |
| :--- | :--- |
| **Level 1 (Recall)** | What are the 6 fields of `/etc/fstab`, and what happens if `fs_passno` is `0` vs `1`? |
| **Level 2 (Comprehension)** | Explain why `df -h` can show 40% free space while `touch /var/log/test` fails with `No space left on device`, and name two distinct root causes (`df -i` inode exhaustion, or `lsof +L1` unlinked open files—actually unlinked open files affect `df -h` vs `du`, while inodes affect `df -h` vs `df -i`). |
| **Level 3 (Application)** | Write the exact commands to extend `/dev/vg_data/lv_app` by 20 GiB and resize its XFS filesystem online without unmounting. |
| **Level 4 (Analysis)** | `vmstat 1 5` shows `r=12`, `b=8`, `si=2400`, `so=4100`, `wa=45`. Diagnose the primary and secondary bottlenecks and explain how memory thrashing is causing I/O wait. |
| **Level 5 (Architecture)** | Design a storage and backup architecture for a 10 TB PostgreSQL server requiring RPO ≤ 15 minutes, RTO ≤ 1 hour, ransomware immutability, and zero-downtime disk replacement. |

---

## 16. References

- **Linux Kernel Documentation:**
  - Block Layer & `blk-mq`: `https://docs.kernel.org/block/`
  - Device Mapper (`dm-thin`, `dm-snapshot`): `https://docs.kernel.org/admin-guide/device-mapper/`
  - Pressure Stall Information (PSI): `https://docs.kernel.org/accounting/psi.html`
- **Linux man-pages:** `parted(8)`, `sgdisk(8)`, `mkfs.ext4(8)`, `tune2fs(8)`, `xfs_repair(8)`, `fstab(5)`, `systemd.mount(5)`, `lvm(8)`, `lvcreate(8)`, `lvextend(8)`, `mdadm(8)`, `rsync(1)`, `smartctl(8)`, `vmstat(8)`, `iostat(1)`, `proc(5)`.
- **Upstream Documentation:**
  - XFS Administration Guide (kernel.org / Red Hat Enterprise Linux Storage Administration)
  - Btrfs Documentation: `https://btrfs.readthedocs.io/`
  - BorgBackup Documentation: `https://borgbackup.readthedocs.io/`
  - Restic Documentation: `https://restic.readthedocs.io/`
