# C2: Storage Management (LVM/Filesystems), Disaster Recovery, and Performance Tuning

**Domain:** C — Linux System Administration & Core Infrastructure  
**Status:** Complete  
**Prerequisites:** Shell utilities (`b1`), process lifecycle (`b2`), systemd architecture (`b4`).

---

## 1. The Engineering Challenge: Dynamic Storage Scaling and Resilient Disaster Recovery

Modern production systems cannot predict exact disk storage consumption at initial installation. A database partition that starts at 20 GiB may rapidly grow to 200 GiB due to unexpected transaction spikes. If physical partitions are hardcoded directly to raw disk sectors using fixed MBR/GPT tables, resizing a filesystem requires unmounting the partition, taking the database offline, and risking catastrophic filesystem corruption.

Furthermore, disks fail. Without Logical Volume Management (LVM) snapshots, automated atomic backups, and continuous I/O performance monitoring, organizations suffer irreversible data loss during hardware failures or ransomware incidents. An administrator must understand how to abstract physical disks into Logical Volumes, format filesystems with tailored block allocation parameters, capture point-in-time LVM snapshots, execute incremental remote backups with `rsync`, and analyze I/O bottlenecks with `iostat`.

Our operational mission in this lesson:
- Attach and initialize raw block devices on Debian 12 server `10.0.1.10`.
- Construct an enterprise LVM stack: Physical Volumes (PV), Volume Groups (VG), and Logical Volumes (LV).
- Format and mount ext4/XFS filesystems with persistent UUID entries in `/etc/fstab`.
- Perform zero-downtime online volume expansion (`lvextend`, `resize2fs`).
- Create and manage LVM point-in-time snapshots for crash-consistent database backups.
- Implement an automated backup and restore pipeline using `rsync` and `tar`.
- Diagnose storage degradation, corrupt filesystems, and restore service continuity.

---

## 2. Step 1: Install Storage Administration and Monitoring Toolchain

Log in to the server `10.0.1.10` and install the storage and benchmarking tools:

```bash
sudo apt-get update && sudo apt-get install -y lvm2 xfsprogs e2fsprogs rsync sysstat fio
```

### Understand the packages installed

- `lvm2`: The core Logical Volume Manager package providing `pvcreate`, `vgcreate`, `lvcreate`, `lvextend`, and daemon `lvmetad`.
- `xfsprogs`: Userland tools to manage, format (`mkfs.xfs`), and repair XFS filesystems.
- `e2fsprogs`: Ext2/3/4 filesystem management suite (`mkfs.ext4`, `resize2fs`, `e2fsck`, `tune2fs`).
- `rsync`: High-performance remote/local file copying tool supporting delta-transfer algorithms.
- `sysstat`: Provides `iostat` for block device queue and latency monitoring.
- `fio`: Flexible I/O tester used to benchmark IOPS, bandwidth, and latency under synthetic workloads.

---

## 3. Step 2: Build the LVM Hierarchy (PV, VG, LV)

We will use a dedicated 20 GiB secondary drive (`/dev/sdb`) to create our enterprise data volume.

Inspect available raw block devices:

```bash
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINT
```

Initialize the raw block device as an LVM Physical Volume (PV):

```bash
sudo pvcreate /dev/sdb
```

Create a Volume Group (VG) named `vg_data` spanning the disk:

```bash
sudo vgcreate -s 4M vg_data /dev/sdb
```

Create a Logical Volume (LV) named `lv_database` of initial size 10 GiB:

```bash
sudo lvcreate -L 10G -n lv_database vg_data
```

### Understand what you just configured line by line

- `pvcreate /dev/sdb`: Writes an LVM label and metadata area to the first sectors of `/dev/sdb`. This registers the disk with the kernel device-mapper as an available storage building block.
- `vgcreate -s 4M vg_data /dev/sdb`:
  - `vgcreate`: Combines one or more PVs into a shared storage allocation pool.
  - `-s 4M`: Sets the Physical Extent (PE) size to 4 MiB. The PE is the atomic chunk size allocated to logical volumes.
  - `vg_data`: The name of the volume group.
- `lvcreate -L 10G -n lv_database vg_data`:
  - `lvcreate`: Carves out a virtual partition (Logical Volume) from the volume group pool.
  - `-L 10G`: Allocates exactly 10 GiB (2,560 physical extents).
  - `-n lv_database`: Names the logical volume device (`/dev/vg_data/lv_database` or `/dev/mapper/vg_data-lv_database`).

Verify the LVM hierarchy:

```bash
sudo pvs && sudo vgs && sudo lvs
```

---

## 4. Step 3: Format Filesystem and Configure Persistent Mounting (/etc/fstab)

Format the logical volume with an ext4 filesystem tailored for database operations:

```bash
sudo mkfs.ext4 -m 1 -b 4096 -L DB_DATA /dev/vg_data/lv_database
```

- `-m 1`: Reduces the reserved block percentage from the default 5% down to 1%. On modern multi-terabyte drives, a 5% reserve needlessly wastes tens of gigabytes of disk space.
- `-b 4096`: Sets block size to 4096 bytes (4 KiB), matching the CPU architecture page size.
- `-L DB_DATA`: Assigns a volume label.

Retrieve the unique filesystem UUID:

```bash
FS_UUID=$(sudo blkid -s UUID -o value /dev/vg_data/lv_database)
echo "Filesystem UUID: $FS_UUID"
```

Create mount directory and append persistent entry to `/etc/fstab`:

```bash
sudo mkdir -p /srv/database
echo "UUID=$FS_UUID /srv/database ext4 defaults,noatime,nodiratime,errors=remount-ro 0 2" | sudo tee -a /etc/fstab
```

### Understand the /etc/fstab options line by line

- `UUID=$FS_UUID`: Never use device paths like `/dev/sdb1` or `/dev/mapper/...` in `/etc/fstab`. Device letters can shift if disks are physically reconnected or controller scan orders change on reboot. UUIDs are burned directly into the filesystem superblock and remain globally invariant.
- `/srv/database`: The mount target directory.
- `ext4`: The filesystem type.
- `defaults`: Enables standard options (`rw`, `suid`, `dev`, `exec`, `auto`, `nouser`, `async`).
- `noatime,nodiratime`: Disables writing access timestamps every time a file or directory is read. This eliminates 50% of write I/O on busy read-heavy databases.
- `errors=remount-ro`: If filesystem metadata corruption is detected by the kernel, it instantly remounts the filesystem as read-only to prevent further data destruction.
- `0`: Dump field (disables legacy dump backup utility).
- `2`: `fsck` pass order. `1` is reserved strictly for root (`/`), while non-root filesystems are checked in pass `2`.

Mount the volume and test:

```bash
sudo mount -a
df -hT /srv/database
```

Expected output:
```
Filesystem                        Type  Size  Used Avail Use% Mounted on
/dev/mapper/vg_data-lv_database   ext4  9.8G   24K  9.7G   1% /srv/database
```

---

## 5. Step 4: Perform Zero-Downtime Online Volume Expansion

When disk space nears exhaustion, LVM allows expanding both the underlying logical volume and the ext4 filesystem live, without unmounting or stopping active database connections.

Simulate expansion by adding 5 GiB to `lv_database`:

```bash
sudo lvextend -L +5G -r /dev/vg_data/lv_database
```

### Understand the expansion command

- `lvextend`: Expands the physical extent allocation of an existing logical volume.
- `-L +5G`: Increases the volume size by 5 GiB.
- `-r` (`--resizefs`): Tells LVM to automatically invoke the appropriate filesystem resizing tool (`resize2fs` for ext4, `xfs_growfs` for XFS) immediately after the block device is expanded.

Verify that the volume has expanded online:

```bash
df -hT /srv/database
```

Size immediately increases from 10G to 15G with zero seconds of application downtime!

---

## 6. Step 5: Point-in-Time LVM Snapshots and Backup Automation

LVM copy-on-write (COW) snapshots allow freezing a block-level view of a volume at an exact point in time. While the primary volume continues serving live writes, backup tools read from the snapshot device, guaranteeing a consistent, non-corrupted database state.

Create some test data:

```bash
echo "DATABASE TRANSACTION 001 - COMMITTED" | sudo tee /srv/database/tx.log
```

Create a 1 GiB snapshot of `lv_database`:

```bash
sudo lvcreate -L 1G -s -n lv_database_snap /dev/vg_data/lv_database
```

- `-s`: Declares that this is a **snapshot** volume.
- `-L 1G`: The COW delta space. As new writes modify the original volume, old blocks are copied into this 1 GiB buffer. If changes exceed 1 GiB, the snapshot becomes invalid (`INACTIVE`).

Mount the snapshot to an isolated backup location:

```bash
sudo mkdir -p /mnt/snapshot
sudo mount -o ro /dev/vg_data/lv_database_snap /mnt/snapshot
```

Execute an incremental backup using `rsync`:

```bash
sudo mkdir -p /var/backups/database
sudo rsync -aHAX --delete --info=stats2 /mnt/snapshot/ /var/backups/database/
```

- `-a`: Archive mode (recursively preserves permissions, ownership, timestamps, and symlinks).
- `-H`: Preserves hard links.
- `-A`: Preserves POSIX Access Control Lists.
- `-X`: Preserves Extended Attributes (`xattr`).
- `--delete`: Removes files in destination that no longer exist in the snapshot.

Unmount and destroy the temporary snapshot immediately to reclaim COW storage:

```bash
sudo umount /mnt/snapshot
sudo lvremove -y /dev/vg_data/lv_database_snap
```

---

## 7. Step 6: Break It, Diagnose It, Fix It (Failure Engineering)

---

### Failure Scenario 1: /etc/fstab Misconfiguration Drops System into Emergency Mode

**The Injected Fault:**  
An engineer adds an invalid UUID or typo in `/etc/fstab` for a non-critical volume without the `nofail` option:

```bash
echo "UUID=11111111-2222-3333-4444-555555555555 /mnt/data ext4 defaults 0 2" | sudo tee -a /etc/fstab
```

**The Observable Symptom:**  
On reboot, systemd attempts to mount all entries in `/etc/fstab`. Because device `11111111...` never appears, systemd hits a 90-second timeout, fails `local-fs.target`, and drops into the emergency shell:

```
Welcome to emergency mode! After logging in, type "journalctl -xb" to view system logs...
Give root password for maintenance:
```

**The Diagnostic Procedure:**  
1. Remount root as read-write (in emergency mode root is often mounted read-only):
   ```bash
   mount -o remount,rw /
   ```
2. Inspect the failed mounts using journalctl:
   ```bash
   journalctl -xb | grep -i "Timed out waiting for device"
   ```
3. Check `/etc/fstab` syntax using `findmnt --verify`:
   ```bash
   findmnt --verify
   ```

**The Fix:**  
Edit `/etc/fstab` and either remove the broken line or append the `nofail` option (`defaults,nofail`), allowing the system to complete booting even if the storage volume is offline:

```bash
sudo sed -i '/11111111-2222-3333-4444-555555555555/d' /etc/fstab
sudo systemctl daemon-reload
```

---

### Failure Scenario 2: High Disk I/O Latency Caused by Queue Starvation

**The Injected Fault:**  
A malfunctioning script or background query spawns multiple unthrottled disk write loops:

```bash
fio --name=heavy_io --ioengine=libaio --rw=randwrite --bs=4k --numjobs=8 --size=1G --runtime=30 --time_based --filename=/srv/database/fio_test &
```

**The Observable Symptom:**  
System load averages spike above the physical CPU core count, but `top` reveals CPU utilization is mostly `wa` (I/O Wait).

**The Diagnostic Procedure:**  
1. Run `iostat` to inspect device queue depth and latency:
   ```bash
   iostat -xz 1 5
   ```
   Look at:
   - `%util`: If near 100%, the storage controller is saturated.
   - `await`: Average time (in milliseconds) for I/O requests to be served. Latency exceeding 20ms indicates severe bottleneck.
   - `aqu-sz`: Average queue size. High values mean requests are piling up in the kernel block scheduler queue.
2. Identify the process generating high I/O using `pidstat`:
   ```bash
   pidstat -d 1 3
   ```

**The Fix:**  
1. Terminate or throttle the rogue process using `ionice`:
   ```bash
   ionice -c 3 -p "$PID"
   ```
   `-c 3` sets scheduling class to Idle, allowing the process to write only when no other process requires disk access.
2. In production, place the service inside a systemd unit with `IOReadBandwidthMax=` and `IOWriteBandwidthMax=` limits.

---

## 8. Practical Mastery Challenge & Acceptance Criteria

Write a production-grade automated disaster recovery backup script `/usr/local/bin/backup-storage.sh`:

1. **Requirements:**
   - Verify that Volume Group `vg_data` has at least 2 GiB of free unallocated space for snapshotting.
   - Create an LVM snapshot `snap_database` of size 1 GiB from `lv_database`.
   - Mount the snapshot read-only to `/mnt/backup-snap`.
   - Create a compressed tarball archive `/var/backups/db-backup-$(date +%F).tar.gz` containing all files.
   - Unmount and remove the snapshot cleanly.
   - Retain only the last 7 daily backup archives in `/var/backups/`.
   - Exit with status `0` on complete success, or non-zero on failure.

### Script Implementation

```bash
sudo nano /usr/local/bin/backup-storage.sh
```

Put this script into the file:

```bash
#!/usr/bin/env bash
set -euo pipefail

VG_NAME="vg_data"
LV_ORIGIN="lv_database"
SNAP_NAME="snap_database"
SNAP_SIZE="1G"
MOUNT_POINT="/mnt/backup-snap"
BACKUP_DIR="/var/backups"
ARCHIVE="$BACKUP_DIR/db-backup-$(date +%F).tar.gz"

echo "[$(date)] Starting LVM snapshot disaster recovery backup..."

# Ensure mount directory exists
mkdir -p "$MOUNT_POINT" "$BACKUP_DIR"

# Clean up any stale snapshot from past failed runs
if lvs "/dev/$VG_NAME/$SNAP_NAME" >/dev/null 2>&1; then
    umount "$MOUNT_POINT" 2>/dev/null || true
    lvremove -y "/dev/$VG_NAME/$SNAP_NAME"
fi

# Create snapshot
lvcreate -L "$SNAP_SIZE" -s -n "$SNAP_NAME" "/dev/$VG_NAME/$LV_ORIGIN"

# Mount snapshot read-only
mount -o ro "/dev/$VG_NAME/$SNAP_NAME" "$MOUNT_POINT"

# Create compressed archive
tar -czf "$ARCHIVE" -C "$MOUNT_POINT" .

# Unmount and clean up snapshot
umount "$MOUNT_POINT"
lvremove -y "/dev/$VG_NAME/$SNAP_NAME"

# Prune backups older than 7 days
find "$BACKUP_DIR" -type f -name "db-backup-*.tar.gz" -mtime +7 -delete

echo "[$(date)] Disaster recovery backup completed successfully: $ARCHIVE"
exit 0
```

Make the script executable:

```bash
sudo chmod 750 /usr/local/bin/backup-storage.sh
```

Execute and test the backup script:

```bash
sudo /usr/local/bin/backup-storage.sh && echo "Backup exit code: $?"
ls -lh /var/backups/
```

Expected output:
```
Backup exit code: 0
-rw-r--r-- 1 root root ... /var/backups/db-backup-...tar.gz
```
