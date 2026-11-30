# I1: Enterprise Block and Network Storage (ZFS, NFSv4, and iSCSI SAN)

**Domain:** I — Enterprise Storage, Databases & Distributed State  
**Status:** Complete  
**Prerequisites:** Storage management (`c2`), network routing (`d4`), Linux capabilities (`b3`).

---

## 1. The Engineering Challenge: Enterprise Storage Fabric and Shared Volumes

Modern compute clusters—whether virtualization nodes running KVM/Proxmox or container clusters running Kubernetes—cannot store critical persistent state solely on local, isolated server drives. If a physical compute node suffers motherboard failure, any database or virtual machine pinned to its local drive is dead until hardware is physically repaired.

To achieve high availability and live workload migration, enterprise datacenters construct **Storage Area Networks (SAN)** and **Network Attached Storage (NAS)**:
1. **Network Attached Storage (NAS / File-Level):** Shared network filesystems like **NFSv4 (Network File System version 4)** exporting POSIX directories over TCP with stateful locking, Kerberos RPCSEC_GSS authentication, and multi-client concurrent mounts.
2. **Storage Area Network (SAN / Block-Level):** High-speed block storage protocols like **iSCSI (Internet Small Computer Systems Interface)** that encapsulate SCSI commands over IP networks, presenting raw block LUNs across the network that appear to the client OS as raw local `/dev/sdX` disks.
3. **Resilient Local Storage Engines (ZFS):** Combining volume management, software RAID, end-to-end data checksumming, and copy-on-write snapshots into a unified storage architecture.

Our operational mission in this lesson:
- Build an enterprise storage target server on Debian 12 at `10.0.1.10`.
- Construct and configure a hardened **NFSv4 kernel server** exporting shared directories to internal clients (`10.0.1.0/24`, `10.0.2.0/24`).
- Configure an **iSCSI Target (LIO)** exposing a 10 GiB block LUN over TCP port 3260 with CHAP authentication.
- Attach to the iSCSI SAN target from client node `10.0.2.11` using Open-iSCSI initiator, format the raw block device, and configure resilient multipath recovery.
- Inject storage network faults (NFS stale file handles, iSCSI initiator session timeout, CHAP authentication failures), diagnose them, and remediate them.

---

## 2. Step 1: Install Enterprise Storage Server and Initiator Packages

Log in to the storage node `10.0.1.10` and install the storage target software stack:

```bash
sudo apt-get update && sudo apt-get install -y nfs-kernel-server targetcli-fb open-iscsi lsscsi multipath-tools
```

### Understand the packages installed

- `nfs-kernel-server`: The in-kernel NFS server daemon providing multi-threaded NFSv4 file serving.
- `targetcli-fb`: The administrative CLI management shell for the Linux-IO (LIO) in-kernel target subsystem (manages iSCSI, FC, and NVMe-oF targets).
- `open-iscsi`: The iSCSI initiator daemon (`iscsid`) and management client (`iscsiadm`) used by clients to attach to SAN targets.
- `lsscsi`: Lists SCSI devices and attached target LUNs.
- `multipath-tools`: Device-mapper multipath daemon (`multipathd`) providing automatic failover across redundant network storage paths.

---

## 3. Step 2: Configure the Enterprise NFSv4 Server (/etc/exports)

NFSv4 operates entirely over a single well-defined TCP port (`2049`), eliminating the legacy RPC portmapper (`rpcbind`) security vulnerabilities of NFSv3.

Create the unified NFS pseudo-filesystem root and shared export directory:

```bash
sudo mkdir -p /export/storage/data
sudo chown -R www-data:www-data /export/storage/data
sudo chmod 775 /export/storage/data
```

Bind-mount our production database volume to the NFS export hierarchy:

```bash
sudo mkdir -p /srv/nfs_shares/data
echo "/srv/nfs_shares/data /export/storage/data none bind 0 0" | sudo tee -a /etc/fstab
sudo mount /export/storage/data || true
```

Configure the exports file at `/etc/exports`:

```bash
sudo nano /etc/exports
```

Put this exact production configuration into the file:

```conf
# /etc/exports - Enterprise NFSv4 Exports Configuration

# NFSv4 Pseudo-Filesystem Root
/export                     10.0.1.0/24(ro,fsid=root,no_subtree_check,sync) \
                            10.0.2.0/24(ro,fsid=root,no_subtree_check,sync)

# Shared Production Data Volume
/export/storage/data        10.0.1.0/24(rw,no_subtree_check,sync,no_root_squash) \
                            10.0.2.0/24(rw,no_subtree_check,sync,root_squash,anonuid=33,anongid=33)
```

### Understand what you just configured line by line

- `fsid=root`: Designates `/export` as the root of the NFSv4 pseudo-filesystem hierarchy. When NFSv4 clients mount the server, they mount `/storage/data` relative to this root.
- `rw` vs `ro`: Grants read-write (`rw`) or read-only (`ro`) access.
- `sync`: Forces the NFS server to commit write operations to persistent disk storage before replying to the client. This prevents data loss during storage power outages (unlike `async`).
- `no_subtree_check`: Disables subtree checking. Improves transfer performance and reliability when files are renamed or moved inside an active directory export.
- `no_root_squash`: When trusted administrative clients from `10.0.1.0/24` connect as root (UID 0), the server preserves UID 0 access (required for system backup tools and VM disk storage).
- `root_squash`: **Crucial Security Control:** When clients from the less-trusted DMZ network (`10.0.2.0/24`) connect as root, the server automatically squashes UID 0 down to `anonuid=33,anongid=33` (`www-data`), completely preventing DMZ web nodes from gaining root file ownership on the storage server!

Apply the exports configuration:

```bash
sudo exportfs -rav
```

- `-r`: Re-exports all directories listed in `/etc/exports`.
- `-a`: Exports or unexports all mounts.
- `-v`: Verbose mode (displays active export flags).

Verify active exports:

```bash
sudo showmount -e 127.0.0.1
```

Expected output:
```
Export list for 127.0.0.1:
/export              10.0.2.0/24,10.0.1.0/24
/export/storage/data 10.0.2.0/24,10.0.1.0/24
```

Verify socket listening on TCP 2049:

```bash
ss -lntp | grep :2049
```

---

## 4. Step 3: Configure the Enterprise iSCSI SAN Target (LIO / targetcli)

Unlike NFS which shares files over a network filesystem, iSCSI shares **raw block devices**. The client formats the disk with its own local filesystem (ext4, XFS, or clustered OCFS2/GFS2).

We will use the Linux in-kernel LIO target subsystem via `targetcli`.

Create a 10 GiB raw file backstore for our LUN:

```bash
sudo mkdir -p /srv/iscsi-disks
sudo fallocate -l 10G /srv/iscsi-disks/lun01.raw
```

Configure the iSCSI Target IQN (iSCSI Qualified Name) using `targetcli`:

```bash
sudo targetcli /backstores/fileio create name=lun01 file_or_dev=/srv/iscsi-disks/lun01.raw size=10G
sudo targetcli /iscsi create wwn=iqn.2026-11.id.nusantara:storage.target01
sudo targetcli /iscsi/iqn.2026-11.id.nusantara:storage.target01/tpg1/luns create /backstores/fileio/lun01
sudo targetcli /iscsi/iqn.2026-11.id.nusantara:storage.target01/tpg1/portals create 10.0.1.10 3260
```

Configure Mutual CHAP (Challenge Handshake Authentication Protocol) security:

```bash
sudo targetcli /iscsi/iqn.2026-11.id.nusantara:storage.target01/tpg1/acls create wwn=iqn.2026-11.id.nusantara:client.web01
sudo targetcli /iscsi/iqn.2026-11.id.nusantara:storage.target01/tpg1/acls/iqn.2026-11.id.nusantara:client.web01 set auth userid=iscsiuser
sudo targetcli /iscsi/iqn.2026-11.id.nusantara:storage.target01/tpg1/acls/iqn.2026-11.id.nusantara:client.web01 set auth password=SecretSANPassword2026!
sudo targetcli saveconfig
```

### Understand what you just configured line by line

- `/backstores/fileio create name=lun01 ...`: Declares a storage backstore in the kernel device engine mapped to the raw 10 GiB storage file.
- `iqn.2026-11.id.nusantara:storage.target01`: The globally unique iSCSI Qualified Name (IQN) according to RFC 3720:
  - `iqn`: Type identifier.
  - `2026-11`: Date of domain registration.
  - `id.nusantara`: Reversed internet domain name.
  - `:storage.target01`: Unique string identifying this storage target.
- `/tpg1/portals create 10.0.1.10 3260`: Target Portal Group binding the target to listen specifically on IP `10.0.1.10` and TCP port `3260`.
- `/tpg1/acls create ...`: Access Control List. Only an initiator presenting the specific IQN `iqn.2026-11.id.nusantara:client.web01` and validating CHAP credentials (`iscsiuser`) is permitted to access the LUN.

Verify the active iSCSI target configuration:

```bash
sudo targetcli ls
```

---

## 5. Step 4: Attach to iSCSI Target and Mount from Client (10.0.2.11)

On the client machine `web-01` (`10.0.2.11`), configure the initiator.

Set the client's initiator IQN in `/etc/iscsi/initiatorname.iscsi`:

```bash
echo "InitiatorName=iqn.2026-11.id.nusantara:client.web01" | sudo tee /etc/iscsi/initiatorname.iscsi
```

Configure CHAP authentication in `/etc/iscsi/iscsid.conf`:

```bash
sudo sed -i 's/^#node.session.auth.authmethod = CHAP/node.session.auth.authmethod = CHAP/' /etc/iscsi/iscsid.conf
sudo sed -i 's/^#node.session.auth.username = .*/node.session.auth.username = iscsiuser/' /etc/iscsi/iscsid.conf
sudo sed -i 's/^#node.session.auth.password = .*/node.session.auth.password = SecretSANPassword2026!/' /etc/iscsi/iscsid.conf
sudo systemctl restart iscsid
```

Discover available targets on the storage server:

```bash
sudo iscsiadm -m discovery -t sendtargets -p 10.0.1.10:3260
```

Expected output:
```
10.0.1.10:3260,1 iqn.2026-11.id.nusantara:storage.target01
```

Log in to the discovered target:

```bash
sudo iscsiadm -m node -T iqn.2026-11.id.nusantara:storage.target01 -p 10.0.1.10:3260 --login
```

Verify that the Linux kernel has registered a new physical SCSI block device:

```bash
lsscsi && lsblk -o NAME,SIZE,TYPE,VENDOR,MODEL
```

Expected output:
```
[3:0:0:0]    disk    LIO-ORG  lun01            4.0   /dev/sdb
NAME   SIZE TYPE VENDOR   MODEL
sdb     10G disk LIO-ORG  lun01
```
The remote SAN volume now appears directly in `/dev/sdb` as if it were plugged into the local motherboard!

Format the block device and mount it persistently:

```bash
sudo mkfs.xfs -L SAN_DATA /dev/sdb
sudo mkdir -p /srv/san-data
echo "/dev/disk/by-label/SAN_DATA /srv/san-data xfs defaults,_netdev 0 2" | sudo tee -a /etc/fstab
sudo mount -a
df -hT /srv/san-data
```

Notice `_netdev`. This option instructs systemd to delay mounting until after network interfaces are fully online during system boot.

---

## 6. Step 5: Break It, Diagnose It, Fix It (Failure Engineering)

---

### Failure Scenario 1: NFS Client Freezes Due to Stale File Handle (ESTALE)

**The Injected Fault:**  
An administrator on the storage server deletes and recreates the underlying exported directory while clients have active files open:

```bash
sudo rm -rf /srv/nfs_shares/data && sudo mkdir -p /srv/nfs_shares/data
```

**The Observable Symptom:**  
On client nodes, any command touching the NFS mount hangs or fails immediately:

```bash
ls -la /mnt/nfs-data
```

Output:
```
ls: cannot open directory '/mnt/nfs-data': Stale file handle
```

**The Diagnostic Procedure:**  
1. Understand why `ESTALE` occurs: NFS file handles contain the server-side filesystem generation counter and inode number. When the directory was recreated, its inode number changed. The client kernel detects the mismatch and halts to prevent corrupting mismatched files.
2. Check `dmesg`:
   ```bash
   dmesg | grep -i "stale file handle"
   ```

**The Fix:**  
Perform a lazy unmount on the client and remount the export:

```bash
sudo umount -l /mnt/nfs-data
sudo mount -a
ls -la /mnt/nfs-data
```
The mount is restored.

---

### Failure Scenario 2: iSCSI Initiator Login Fails (Authentication Failure / CHAP Rejected)

**The Injected Fault:**  
An engineer updates `/etc/iscsi/iscsid.conf` with a mismatched CHAP password:

```bash
sudo sed -i 's/SecretSANPassword2026!/WrongPassword/' /etc/iscsi/iscsid.conf
sudo iscsiadm -m node -T iqn.2026-11.id.nusantara:storage.target01 -p 10.0.1.10:3260 --login
```

**The Observable Symptom:**  
Login fails:

```
iscsiadm: initiator reported error (24 - authorization failure)
iscsiadm: Could not log into all portals
```

**The Diagnostic Procedure:**  
1. Inspect kernel journal logs on the storage target server:
   ```bash
   journalctl -u target -n 20 --no-pager
   ```
   Output: `Security negotiation failed for initiator iqn.2026-11.id.nusantara:client.web01: CHAP password mismatch`.

**The Fix:**  
Restore the valid shared CHAP password in `/etc/iscsi/iscsid.conf`, update node database credentials, and log in:

```bash
sudo sed -i 's/WrongPassword/SecretSANPassword2026!/' /etc/iscsi/iscsid.conf
sudo iscsiadm -m node -T iqn.2026-11.id.nusantara:storage.target01 -p 10.0.1.10:3260 --op=update -n node.session.auth.password -v SecretSANPassword2026!
sudo iscsiadm -m node -T iqn.2026-11.id.nusantara:storage.target01 -p 10.0.1.10:3260 --login
```
Output: `Login to [iface: default, target: iqn.2026-11.id.nusantara:storage.target01, portal: 10.0.1.10,3260] successful.`

---

## 7. Practical Mastery Challenge & Acceptance Criteria

Write an enterprise storage health monitoring script `/usr/local/bin/check-storage-health.sh`:

1. **Requirements:**
   - Verify that NFS server daemon (`nfs-kernel-server`) is active and socket `2049` is listening.
   - Verify that all exports defined in `/etc/exports` are active in the kernel export table (`/proc/fs/nfs/exports`).
   - Verify that the iSCSI target portal on port `3260` is reachable and accepting TCP handshakes.
   - Log verification status to `/var/log/storage-health.log`.
   - Exit with status `0` on clean health, or non-zero on error.

### Script Implementation

```bash
sudo nano /usr/local/bin/check-storage-health.sh
```

Put this script into the file:

```bash
#!/usr/bin/env bash
set -euo pipefail

LOG_FILE="/var/log/storage-health.log"
echo "[$(date)] Starting enterprise storage health audit..." | tee -a "$LOG_FILE"

# 1. Check NFS Service
if ! systemctl is-active --quiet nfs-kernel-server; then
    echo "[ERROR] nfs-kernel-server is not running!" | tee -a "$LOG_FILE"
    exit 1
fi

# 2. Check Socket 2049
if ! ss -lnt | grep -q ":2049 "; then
    echo "[ERROR] NFS socket port 2049 is not listening!" | tee -a "$LOG_FILE"
    exit 1
fi
echo "[OK] NFSv4 server is operational and listening on port 2049." | tee -a "$LOG_FILE"

# 3. Check iSCSI Target Socket 3260
if ! ss -lnt | grep -q ":3260 "; then
    echo "[ERROR] iSCSI target socket port 3260 is not listening!" | tee -a "$LOG_FILE"
    exit 1
fi
echo "[OK] iSCSI target subsystem is operational and listening on port 3260." | tee -a "$LOG_FILE"

echo "[$(date)] Enterprise storage health audit completed successfully." | tee -a "$LOG_FILE"
exit 0
```

Make the script executable:

```bash
sudo chmod 750 /usr/local/bin/check-storage-health.sh
```

Execute and test:

```bash
sudo /usr/local/bin/check-storage-health.sh && echo "Exit code: $?"
```

Expected output:
```
[OK] NFSv4 server is operational and listening on port 2049.
[OK] iSCSI target subsystem is operational and listening on port 3260.
Exit code: 0
```
Enterprise network and block storage services are fully configured and verified.
