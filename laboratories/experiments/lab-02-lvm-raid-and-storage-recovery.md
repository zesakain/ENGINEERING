# Lab 02: LVM2, mdadm RAID1, and Storage Recovery

## 1. Objective

Construct a layered Linux storage stack using loopback/virtual block devices, software `mdadm` RAID1 mirroring, LVM2 Physical Volumes, Volume Groups, Logical Volumes, and thin/copy-on-write snapshots; format and mount `ext4` and `XFS` filesystems; simulate a physical disk failure and rebuild the array; and recover a VM from a broken `/etc/fstab` entry that drops `systemd` into `emergency.target`.

---

## 2. Required Knowledge

- Linux block device layer (`/dev/sd*`, `/dev/vd*`, `/dev/loop*`, `lsblk`, `blkid`)
- Software RAID1 mirroring (`mdadm`) and degraded-array states
- LVM2 hierarchy: Physical Volume (PV) → Volume Group (VG) → Logical Volume (LV)
- Filesystem fundamentals (`ext4`, `xfs`, UUIDs, `/etc/fstab`, `systemd` mount units)

---

## 3. Prerequisites

- Completed [Lab Environment Setup](../environment/lab-environment-setup.md)
- A dedicated KVM/libvirt VM (`lab-02-storage`, 2 vCPU, 2 GB RAM) — **required** for the `/etc/fstab` emergency-target boot recovery exercise (do not break `/etc/fstab` on your host!)
- Packages installed: `mdadm`, `lvm2`, `xfsprogs`, `e2fsprogs`, `util-linux`

```bash
# Debian/Ubuntu
sudo apt-get update && sudo apt-get install -y mdadm lvm2 xfsprogs e2fsprogs

# RHEL/Rocky
sudo dnf install -y mdadm lvm2 xfsprogs e2fsprogs
```

---

## 4. Environment

- **Platform**: KVM/libvirt VM (`lab-02-storage`)
- **Storage**: Two 1 GB sparse image files attached via `losetup` (`/dev/loop10`, `/dev/loop11`) plus a third 1 GB spare image (`/dev/loop12`), or three 1 GB virtual `virtio-blk` disks (`/dev/vdb`, `/dev/vdc`, `/dev/vdd`). This lab uses loopback devices so it works identically without hot-plugging virtual disks, while noting `virtio-blk` equivalents.

---

## 5. Network and System Topology

```mermaid
flowchart TB
    Img0["/var/tmp/disk0.img (1 GiB)\n/dev/loop10"] --> MD0["mdadm RAID1\n/dev/md/sea_raid1 (/dev/md0)"]
    Img1["/var/tmp/disk1.img (1 GiB)\n/dev/loop11"] --> MD0
    Img2["/var/tmp/disk2.img (1 GiB)\n/dev/loop12 (Hot/Replacement Spare)"] -.->|Rebuild after fault| MD0
    MD0 --> PV["LVM2 Physical Volume\npvcreate /dev/md0"]
    PV --> VG["Volume Group: vg_sea"]
    VG --> LV1["lv_data (400 MiB, ext4)\nMounted at /mnt/sea-data"]
    VG --> LV2["lv_logs (300 MiB, XFS)\nMounted at /mnt/sea-logs"]
    LV1 -.-> Snap["lv_data_snap (100 MiB CoW Snapshot)"]
```

---

## 6. IP Addressing and Naming Plan

| Storage Layer | Device / Name | Size | Mount / Role |
| :--- | :--- | :--- | :--- |
| Backing Files | `/var/tmp/disk{0,1,2}.img` | 1 GiB each | Raw block backing files |
| Loopback Devices | `/dev/loop10`, `/dev/loop11`, `/dev/loop12` | 1 GiB each | Kernel block devices |
| RAID1 Array | `/dev/md0` (`sea_raid1`) | ~1022 MiB | Mirrored block device (`metadata=1.2`) |
| Volume Group | `vg_sea` | ~1016 MiB | LVM2 pool |
| Logical Volume 1 | `/dev/vg_sea/lv_data` | 400 MiB | `ext4` → `/mnt/sea-data` |
| Logical Volume 2 | `/dev/vg_sea/lv_logs` | 300 MiB | `XFS` → `/mnt/sea-logs` |
| LVM Snapshot | `/dev/vg_sea/lv_data_snap` | 100 MiB | Point-in-time CoW snapshot of `lv_data` |

---

## 7. Initial System State

1. Clean VM booted normally (`systemctl is-system-running` reports `running`).
2. Take a `libvirt` snapshot before modifying `/etc/fstab` or creating block devices:
   ```bash
   virsh -c qemu:///system snapshot-create-as lab-02-storage clean-baseline
   ```
3. Verify `/var/tmp/disk*.img` do not exist and `/proc/mdstat` shows no active arrays.

---

## 8. Implementation Tasks

### Task 1: Provision Backing Files and Loopback Devices

```bash
sudo truncate -s 1G /var/tmp/disk0.img /var/tmp/disk1.img /var/tmp/disk2.img
sudo losetup /dev/loop10 /var/tmp/disk0.img
sudo losetup /dev/loop11 /var/tmp/disk1.img
sudo losetup /dev/loop12 /var/tmp/disk2.img
lsblk /dev/loop10 /dev/loop11 /dev/loop12
```

### Task 2: Build a RAID1 Mirror with `mdadm`

```bash
sudo mdadm --create /dev/md0 \
  --level=1 \
  --raid-devices=2 \
  --metadata=1.2 \
  --name=sea_raid1 \
  /dev/loop10 /dev/loop11

# Wait for initial mirror resync to complete
cat /proc/mdstat
sudo mdadm --detail /dev/md0
```

### Task 3: Initialize LVM2 (PV → VG → LVs) and Filesystems

```bash
# 1. Create Physical Volume and Volume Group
sudo pvcreate /dev/md0
sudo vgcreate vg_sea /dev/md0

# 2. Create Logical Volumes
sudo lvcreate -L 400M -n lv_data vg_sea
sudo lvcreate -L 300M -n lv_logs vg_sea

# 3. Format with ext4 and XFS
sudo mkfs.ext4 -L sea-data /dev/vg_sea/lv_data
sudo mkfs.xfs -L sea-logs /dev/vg_sea/lv_logs

# 4. Create mount points and mount
sudo mkdir -p /mnt/sea-data /mnt/sea-logs
sudo mount /dev/vg_sea/lv_data /mnt/sea-data
sudo mount /dev/vg_sea/lv_logs /mnt/sea-logs

# 5. Write checksummed test data
echo "critical-production-record-v1" | sudo tee /mnt/sea-data/app.dat >/dev/null
sha256sum /mnt/sea-data/app.dat | sudo tee /mnt/sea-data/app.sha256 >/dev/null
```

### Task 4: Create and Test an LVM2 Copy-on-Write Snapshot

```bash
# 1. Create 100 MiB snapshot of lv_data
sudo lvcreate -L 100M -s -n lv_data_snap /dev/vg_sea/lv_data

# 2. Simulate accidental data corruption on the live volume
echo "CORRUPTED" | sudo tee /mnt/sea-data/app.dat >/dev/null

# 3. Verify snapshot still holds original data
sudo mkdir -p /mnt/sea-snap
# Note: On ext4, -o ro,noload avoids journal replay on read-only snapshot
sudo mount -o ro,noload /dev/vg_sea/lv_data_snap /mnt/sea-snap
cat /mnt/sea-snap/app.dat

# 4. Roll back live LV using lvconvert --merge
sudo umount /mnt/sea-snap /mnt/sea-data
sudo lvconvert --merge /dev/vg_sea/lv_data_snap
sudo mount /dev/vg_sea/lv_data /mnt/sea-data
sha256sum -c /mnt/sea-data/app.sha256
```

---

## 9. Expected Behavior

1. `/dev/md0` operates in `active raid1` state with `[UU]` (both mirrors up).
2. `vg_sea` exposes `lv_data` (`ext4`) and `lv_logs` (`XFS`).
3. Merging `lv_data_snap` restores `/mnt/sea-data/app.dat` to its exact pre-corruption SHA-256 checksum.

---

## 10. Verification Procedure

```bash
cat /proc/mdstat
sudo pvs
sudo vgs
sudo lvs -o lv_name,vg_name,lv_size,lv_attr,snap_percent
df -hT /mnt/sea-data /mnt/sea-logs
sha256sum -c /mnt/sea-data/app.sha256
```

---

## 11. Deliberate Failure Scenarios

### Failure Scenario A: Simulated Physical Disk Failure & Rebuild

1. Mark `/dev/loop11` as faulty and remove it from `/dev/md0`:
   ```bash
   sudo mdadm --manage /dev/md0 --fail /dev/loop11
   sudo mdadm --manage /dev/md0 --remove /dev/loop11
   ```
2. Observe degraded state `[U_]` in `cat /proc/mdstat` and verify `/mnt/sea-data/app.dat` remains readable and writable without downtime.
3. Add the replacement disk (`/dev/loop12`) and watch the kernel resync thread rebuild the mirror:
   ```bash
   sudo mdadm --manage /dev/md0 --add /dev/loop12
   watch -n 1 cat /proc/mdstat
   ```

### Failure Scenario B: Broken `/etc/fstab` Causing `systemd` `emergency.target`

1. Back up `/etc/fstab` first:
   ```bash
   sudo cp /etc/fstab /etc/fstab.bak
   ```
2. Append a nonexistent UUID with a blocking mount (no `nofail`):
   ```bash
   echo "UUID=00000000-dead-beef-0000-000000000000 /mnt/broken ext4 defaults 0 2" | sudo tee -a /etc/fstab
   ```
3. Reboot the VM (`sudo reboot`) and attach to the serial console from the hypervisor:
   ```bash
   virsh -c qemu:///system console lab-02-storage
   ```
4. Observe `systemd` timing out waiting for `/dev/disk/by-uuid/00000000-...` (90 seconds default) and dropping into `emergency.target` (root shell prompt after entering root password, or `sulogin`).

---

## 12. Troubleshooting

### Recovering from `emergency.target` (`/etc/fstab` Failure)

1. At the emergency shell prompt, check why boot stopped:
   ```bash
   systemctl --failed
   journalctl -xb -p err --no-pager
   ```
2. Check if root (`/`) is mounted read-only; if so, remount read-write:
   ```bash
   mount | grep ' on / '
   mount -o remount,rw /
   ```
3. Inspect `/etc/fstab` and compare against actual block device UUIDs (`blkid`).
4. Remove or comment out the invalid line (or add `nofail,x-systemd.device-timeout=5s` for non-critical mounts).
5. Validate `/etc/fstab` syntax and systemd unit generation **before** rebooting:
   ```bash
   sudo systemctl daemon-reload
   sudo findmnt --verify --verbose
   ```
6. Exit the emergency shell or run `systemctl default` to resume normal boot.

---

## 13. Cleanup and Reset

```bash
sudo umount /mnt/sea-data /mnt/sea-logs /mnt/sea-snap 2>/dev/null || true
sudo lvremove -fy vg_sea/lv_data vg_sea/lv_logs
sudo vgremove -fy vg_sea
sudo pvremove -fy /dev/md0
sudo mdadm --stop /dev/md0
sudo losetup -d /dev/loop10 /dev/loop11 /dev/loop12 2>/dev/null || true
sudo rm -f /var/tmp/disk{0,1,2}.img /etc/fstab.bak
sudo rmdir /mnt/sea-data /mnt/sea-logs /mnt/sea-snap 2>/dev/null || true
```

---

## 14. Extension Challenges

1. **Online Filesystem & LV Expansion**: Extend `lv_logs` by `+150M` (`lvextend -L +150M`) and grow the XFS filesystem online (`xfs_growfs /mnt/sea-logs`), then compare with `ext4` (`lvextend -r -L +100M /dev/vg_sea/lv_data`).
2. **Thin Provisioning**: Create an LVM thin pool (`lvcreate --type thin-pool`) and two thin LVs whose combined virtual size exceeds the physical VG size, and monitor `Data%` / `Meta%` with `lvs`.
3. **LUKS Encryption**: Insert `cryptsetup luksFormat` between `/dev/md0` and `pvcreate` so the entire LVM stack is encrypted at rest.
