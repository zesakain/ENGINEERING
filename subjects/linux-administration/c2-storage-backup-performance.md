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

### 2.2 Canonical Vocabulary

| Term | Definition |
| :--- | :--- |
| **LBA** | Logical Block Addressing — linear sector numbering starting at 0. |
| **4Kn / 512e** | Native 4096-byte physical sectors vs. 512-byte emulation on 4K physical media. |
| **Extent** | Contiguous range of physical blocks mapped by a single descriptor (replaces block lists). |
| **Inode** | Index node — filesystem structure storing file metadata (UID, mode, size, block pointers), not the filename. |
| **CoW** | Copy-on-Write — writes go to new blocks before atomically updating metadata pointers. |
| **PV / VG / LV** | Physical Volume / Volume Group / Logical Volume in LVM2. |
| **PE / LE** | Physical Extent / Logical Extent — allocation unit in LVM2 (default 4 MiB). |
| **Write-Hole** | RAID 5/6 crash window where data and parity stripes become inconsistent after power loss. |
| **RPO / RTO** | Recovery Point Objective (max tolerable data loss) / Recovery Time Objective (max tolerable downtime). |
| **PSI** | Pressure Stall Information (`/proc/pressure/`) — kernel metric of time tasks wait on CPU, memory, or I/O. |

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

### 3.2 Filesystem Architecture Comparison

| Feature | `ext4` | `XFS` | `btrfs` |
| :--- | :--- | :--- | :--- |
| **Default On** | Debian, Ubuntu | RHEL 7/8/9, Rocky, Alma | Fedora Desktop, SUSE |
| **Architecture** | Block groups + `jbd2` journal | Allocation Groups (AGs) + B+trees | B-trees + Copy-on-Write (CoW) |
| **Online Grow** | Yes (`resize2fs`) | Yes (`xfs_growfs`) | Yes (`btrfs filesystem resize`) |
| **Offline Shrink** | Yes (`resize2fs` after `e2fsck`) | **No (cannot shrink)** | Yes (online shrink supported) |
| **Checksums** | Metadata only (optional) | Metadata CRC32c (v5 default) | **Data + Metadata** (CRC32c/xxhash) |
| **Snapshots** | Via LVM2 | Via LVM2 (or `reflink` copies) | Native subvolume snapshots |

### 3.3 Software RAID Levels (`mdadm`)

| Level | Min Disks | Fault Tolerance | Usable Capacity | Read / Write Profile |
| :--- | :--- | :--- | :--- | :--- |
| **RAID 0** | 2 | 0 disks (any failure = total loss) | $N \times S$ | Highest throughput, no redundancy |
| **RAID 1** | 2 | $N - 1$ disks | $1 \times S$ | Fast reads, $1\times$ write speed |
| **RAID 5** | 3 | 1 disk | $(N - 1) \times S$ | Fast reads, slow small writes (parity RMW) |
| **RAID 6** | 4 | 2 disks | $(N - 2) \times S$ | High read, double parity write penalty |
| **RAID 10** | 4 | 1 per mirror pair | $(N / 2) \times S$ | Fast random I/O, fast rebuilds |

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

## 7. Command-Line Interface (13-Dimension Analysis)

### 7.1 `parted` & `sgdisk` (Partitioning)
- **`parted`** (`/usr/sbin/parted`, pkg `parted`):
  - **Syntax:** `parted [OPTIONS] [DEVICE [COMMAND [ARGUMENTS]]]` (use `-s` / `--script` for non-interactive automation, `-a optimal` for alignment).
  - **Example:** `parted -s -a optimal /dev/sdb mklabel gpt mkpart primary ext4 1MiB 100%`
  - **Side effects:** Immediately writes GPT/MBR tables to disk and notifies kernel via `BLKPG` ioctl (unlike `fdisk`, which buffers until `w`).
  - **Exit status:** `0` success; `1` failure.
- **`sgdisk`** (`/usr/sbin/sgdisk`, pkg `gdisk` on Debian / `gdisk` on RHEL):
  - **Syntax:** `sgdisk [OPTIONS] DEVICE` (`-p` print, `-Z` zap GPT+MBR, `-n 1:0:+10G` new partition, `-t 1:8e00` set type Linux LVM, `-R /dev/sdc /dev/sdb` replicate GPT from `sdb` to `sdc`, `-G` randomize GUIDs after cloning).
  - **Purpose:** Scriptable, non-interactive GPT manipulation and header backup/restore (`-b gpt.bak`).

### 7.2 `mkfs.ext4`, `tune2fs`, `xfs_repair`
- **`mkfs.ext4`** (`/sbin/mkfs.ext4`, pkg `e2fsprogs`):
  - **Syntax:** `mkfs.ext4 [-L label] [-m reserved-pct] [-b block-size] [-E stride=...,stripe-width=...] DEVICE`
  - **Options:** `-m 1` lowers root-reserved blocks from default 5% to 1% on large data disks; `-F` forces creation on whole disk or mounted check override.
- **`tune2fs`** (`/sbin/tune2fs`, pkg `e2fsprogs`):
  - **Syntax:** `tune2fs -l DEVICE` (inspect superblock, UUID, mount count, features); `tune2fs -m 0 DEVICE` (reclaim reserved space online); `tune2fs -L data DEVICE` (set label).
- **`xfs_repair`** (`/sbin/xfs_repair`, pkg `xfsprogs`):
  - **Syntax:** `xfs_repair [-n] [-L] DEVICE` (`-n` dry-run check only; `-L` **last-resort** zero log if log is corrupt and mount fails).
  - **Permissions & Constraints:** Target **must be unmounted**. Never run `-L` without first attempting `mount` + `umount` to replay a clean journal, as `-L` discards unplayed metadata transactions.

### 7.3 `lvm` (`pvcreate`, `vgcreate`, `lvcreate`, `lvextend`)
1. **Binary identity:** `/usr/sbin/lvm` (symlinked as `pvcreate`, `vgcreate`, `lvcreate`, `lvextend`, `pvs`, `vgs`, `lvs`; pkg `lvm2`).
2. **Purpose:** Manage LVM2 Physical Volumes, Volume Groups, and Logical Volumes.
3. **Syntax grammar:** `lvcreate -L <size> -n <lv_name> <vg_name>` (or `-l 100%FREE`, `-T` for thin pool, `-V` for thin volume, `-s` for snapshot).
4. **Options & modifiers:** `lvextend -r -L +10G /dev/vg_data/lv_app` (`-r` / `--resizefs` automatically invokes `fsadm` to grow `ext4` or `XFS` online!).
5. **Input/Output:** Reads `/etc/lvm/lvm.conf` and block device labels; `pvs`/`vgs`/`lvs` support `--reportformat json` and `-o +seg_pe_ranges`.
6. **Side effects:** Updates `/etc/lvm/backup/`, device-mapper kernel tables (`/dev/mapper/*`), and `udev` symlinks.
7. **Exit status:** `0` success; `5` command/locking error or insufficient free extents.
8. **Verification:** `lvs -a -o +devices,segtype,data_percent,metadata_percent`.

### 7.4 `mdadm` (Software RAID)
1. **Binary identity:** `/sbin/mdadm` (pkg `mdadm`).
2. **Purpose:** Create, assemble, monitor, and repair Linux kernel MD RAID arrays.
3. **Syntax grammar:** `mdadm [MODE] <raid-device> [OPTIONS] <component-devices>` (modes: `--create`, `--assemble`, `--manage`, `--detail`, `--examine`).
4. **Options:** `--level=1 --raid-devices=2 --metadata=1.2`, `--add`, `--fail`, `--remove`, `--scan`.
5. **Output:** `--detail` shows array state (`clean`, `active`, `degraded`, `recovering`); `/proc/mdstat` shows live rebuild percentage and speed.
6. **Exit status:** `0` success; `1` degraded or warning (`--detail --test`); `2` failure.
7. **Verification:** `cat /proc/mdstat`, `mdadm --detail /dev/md0`.

### 7.5 `rsync` & `borg` / `restic`
- **`rsync`** (`/usr/bin/rsync`, pkg `rsync`):
  - **Syntax:** `rsync [OPTIONS] SRC... [USER@]HOST:DEST`
  - **Key flags:** `-a` (`-rlptgoD` archive), `-H` (preserve hard links), `-A` (ACLs), `-X` (extended attributes), `--delete` (mirror deletions), `--dry-run` (`-n`), `--link-dest=<prev_dir>` (deduplicated hardlink snapshots).
  - **Critical trailing-slash rule:** `rsync -a /src/ /dest/` copies *contents* of `/src`; `rsync -a /src /dest/` creates `/dest/src/`.
  - **Exit status:** `0` success; `23` partial transfer due to error (e.g., permission denied); `24` vanished source files.
- **`restic` / `borg`** (`/usr/bin/restic`, `/usr/bin/borg`):
  - Content-defined chunking (CDC) deduplication + authenticated encryption (AES-256-GCM / ChaCha20-Poly1305).
  - `restic snapshots`, `restic restore latest --target /restore`, `restic check --read-data` (verifies cryptographic integrity of stored packs).

### 7.6 `smartctl`, `vmstat`, `iostat`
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

## 8. Configuration Language

### 8.1 `/etc/fstab` Grammar
- **Purpose & Parser:** Read at boot by `systemd-fstab-generator` (which dynamically generates `.mount` units under `/run/systemd/generator/`) and manually by `mount -a`.
- **Lexical & Syntactic Structure:** Whitespace-delimited (spaces or tabs) 6-field records; `#` starts comments.
- **6 Fields:** `<fs_spec> <fs_file> <fs_vfstype> <fs_mntops> <fs_freq> <fs_passno>`
  1. `fs_spec`: `UUID=<uuid>` (preferred), `PARTUUID=<uuid>`, `LABEL=<name>`, or `/dev/mapper/<vg>-<lv>`. Never use `/dev/sdX` (enumeration order is non-deterministic across reboots).
  2. `fs_file`: Absolute mount point path (or `none` for swap).
  3. `fs_vfstype`: `ext4`, `xfs`, `btrfs`, `swap`, `nfs4`, `tmpfs`.
  4. `fs_mntops`: Comma-separated options (`defaults,noatime,nodev,nosuid,_netdev,nofail,x-systemd.automount`).
  5. `fs_freq`: Legacy `dump(8)` flag (`0`).
  6. `fs_passno`: `fsck` order (`1` for `/`, `2` for other `ext4` filesystems, `0` for `XFS`/`btrfs`/`swap`/`nfs`).
- **Validation:** `findmnt --verify` (checks syntax, duplicate targets, missing devices, and invalid options).
- **Error Behavior:** A missing non-`nofail` block device in `/etc/fstab` causes `local-fs.target` to fail and drops the host into **`emergency.target`** (halting boot!). Always use `nofail` on non-critical data disks.

### 8.2 `systemd.mount` Unit (`/etc/systemd/system/data-logs.mount`)
- **Naming Rule:** Unit filename **must** match the escaped mount path (`systemd-escape -p --suffix=mount /data/logs` → `data-logs.mount`).
- **Sections:** `[Unit]`, `[Mount]` (`What=UUID=...`, `Where=/data/logs`, `Type=xfs`, `Options=noatime`), `[Install]` (`WantedBy=multi-user.target`).
- **Validation:** `systemd-analyze verify data-logs.mount`.

### 8.3 `/etc/mdadm/mdadm.conf` (Debian) vs. `/etc/mdadm.conf` (RHEL)
- **Key Directives:** `ARRAY /dev/md/0 metadata=1.2 UUID=...`, `MAILADDR root`.
- **Generation:** `mdadm --detail --scan >> /etc/mdadm/mdadm.conf` (followed by `update-initramfs -u` on Debian or `dracut -f` on RHEL so initramfs assembles the array at boot).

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
