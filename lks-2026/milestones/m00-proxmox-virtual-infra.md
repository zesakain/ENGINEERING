# Milestone 00: Proxmox VE & Virtualized Lab Infrastructure

## A. Learning Objective

By the end of this milestone, you will be able to:

1. Distinguish Type 1 (bare-metal) and Type 2 (hosted) hypervisors and explain how Linux KVM (`kvm.ko`, `kvm_intel.ko`/`kvm_amd.ko`) combined with QEMU userspace device emulation implements hardware-assisted virtualization.
2. Design and configure Linux bridge virtual switches (`vmbr0` through `vmbr3`, plus optional `vmbr4` build uplink) on Proxmox VE 8.x to isolate Management (`MGMT`), Internal (`INT`), Demilitarized (`DMZ`), and External (`WAN`) network planes.
3. Provision, configure, and manage the lifecycle of all six Debian 12 (Bookworm) virtual machines (`fw`, `int-mail`, `web-lb`, `web-01`, `web-02`, `client` under `nusantara.id`) using both `qm` CLI commands and Proxmox configuration files.
4. Implement VM snapshots and rollback procedures to create deterministic recovery points prior to system or network changes.

---

## B. Prerequisites

- **Hardware**: x86_64 host CPU with hardware virtualization extensions enabled in UEFI/BIOS (`Intel VT-x` + `EPT` or `AMD-V` + `RVI`), minimum 16 GB RAM (32 GB recommended for 6 concurrent VMs), 100 GB free disk space (`local-lvm` or ZFS pool).
- **Host OS**: Proxmox VE 8.x installed on bare metal (based on Debian 12 Bookworm, Linux kernel 6.5/6.8).
- **ISO Media**: Debian 12 (`debian-12.x.x-amd64-netinst.iso`) uploaded to `/var/lib/vz/template/iso/` (`local:iso/`).
- **Access**: Root shell access on the Proxmox VE host (physical console or SSH).

---

## C. Conceptual Foundation

### Why Virtualize an Enterprise Lab?

Building an enterprise network topology (perimeter firewall/VPN, internal mail/DNS/LDAP, HAProxy load balancer, dual Nginx backends, and an external WAN client) on physical hardware requires six servers, multiple managed VLAN switches, and physical cabling. Virtualization collapses this physical topology into software-defined compute, storage, and Layer 2 switching while preserving **identical kernel, network stack, and OS behavior** inside each guest.

### Type 1 vs. Type 2 Hypervisors

| Dimension | Type 1 (Bare-Metal) | Type 2 (Hosted) |
| :--- | :--- | :--- |
| **Execution Layer** | Runs directly on physical hardware (Ring -1 / VMX root mode) | Runs as an application on top of a host OS (e.g., VirtualBox on Windows) |
| **Scheduling & Memory** | Hypervisor schedules vCPUs and allocates physical RAM directly | Host OS scheduler treats guest vCPUs as normal processes competing with desktop apps |
| **I/O Overhead** | Minimal; paravirtualized `virtio` rings or direct PCI passthrough | Higher; traverses host OS VFS, desktop network stack, and extra context switches |
| **Examples** | Proxmox VE (KVM), VMware ESXi, Xen | Oracle VirtualBox, VMware Workstation |

**Proxmox VE** is a Debian-based Type 1 hypervisor platform. The Linux kernel itself becomes the hypervisor via the **KVM (Kernel-based Virtual Machine)** subsystem, while **QEMU** runs in userspace per VM to emulate motherboard chipsets (`q35`), PCIe buses, and `virtio` devices.

### Network Plane Isolation via Linux Bridges

A **Linux bridge** (`bridge` kernel module) acts as a software Layer 2 Ethernet switch inside the Proxmox host kernel. Creating separate Linux bridges without IP addresses on the host for `INT`, `DMZ`, and `WAN` guarantees strict Layer 2 isolation between security zones:

| Bridge | Security Zone | Subnet (CIDR) | Host Uplink / Role |
| :--- | :--- | :--- | :--- |
| `vmbr0` | `MGMT` | `172.20.0.0/24` | Proxmox Web UI (`:8006`), SSH, and out-of-band VM management (`TCP 9000` assessment) |
| `vmbr1` | `INT` | `10.0.1.0/24` | Internal corporate LAN (`int-mail` and `fw` INT interface; no host IP) |
| `vmbr2` | `DMZ` | `10.0.2.0/24` | Demilitarized zone (`web-lb`, `web-01`, `web-02`, and `fw` DMZ interface; no host IP) |
| `vmbr3` | `WAN` | `200.200.200.0/24` | Simulated external WAN (`fw` WAN interface and `client` WAN peer; no host IP) |
| *(Optional)* `vmbr4` | `UPLINK` | Host-defined | Optional NAT/routed physical NIC uplink for `apt` during initial build only |

*(Note: `10.0.10.0/24` is reserved for the OpenVPN `tun0` VPN subnet terminated on `fw.nusantara.id` in later milestones and does not require a Proxmox bridge.)*

### The Six-VM LKS 2026 Topology

| VMID | Hostname | Role | vCPU | RAM | Disk | Attached Bridges |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `100` | `fw.nusantara.id` | Multi-homed Router, `nftables` Firewall, OpenVPN (`10.0.10.0/24`) | 2 | 1024 MB | 16 GB | `vmbr0`, `vmbr1`, `vmbr2`, `vmbr3` |
| `101` | `int-mail.nusantara.id` | Internal DNS (BIND9), OpenLDAP, Root CA, Postfix/Dovecot | 2 | 4096 MB | 32 GB | `vmbr0`, `vmbr1` |
| `102` | `web-lb.nusantara.id` | DMZ HAProxy Reverse Proxy & TLS Terminator | 2 | 1024 MB | 16 GB | `vmbr0`, `vmbr2` |
| `103` | `web-01.nusantara.id` | DMZ Nginx Web Backend 1 | 1 | 1024 MB | 16 GB | `vmbr0`, `vmbr2` |
| `104` | `web-02.nusantara.id` | DMZ Nginx Web Backend 2 | 1 | 1024 MB | 16 GB | `vmbr0`, `vmbr2` |
| `105` | `client.nusantara.id` | Simulated External WAN Client (`200.200.200.100/24`) | 1 | 1024 MB | 16 GB | `vmbr0`, `vmbr3` |

---

## D. Internal Mechanism

### 1. KVM Hardware Virtualization (VMX Root vs. Non-Root)

When QEMU starts a VM with `-enable-kvm`, it opens `/dev/kvm` and issues `ioctl()` system calls:
1. `KVM_CREATE_VM`: Allocates a VM context and guest physical memory slots (`EPT` / Extended Page Tables).
2. `KVM_CREATE_VCPU`: Creates a kernel thread per vCPU.
3. `KVM_RUN`: Transitions the physical CPU from **VMX Root Mode** (host kernel) into **VMX Non-Root Mode** (guest kernel/userspace) via the `VMLAUNCH`/`VMRESUME` instruction.

Guest instructions execute natively on the physical CPU until a privileged event occurs (e.g., I/O port access, MMIO, `HLT`, or external interrupt). This triggers a **VM Exit** back to KVM. If KVM can handle it in-kernel (e.g., APIC timer), it resumes immediately; if it requires emulated hardware (e.g., virtual disk write), KVM returns to the QEMU userspace thread.

### 2. Virtio Paravirtualization & Tap Devices

Emulating legacy hardware (`e1000` NIC, `IDE` disk) causes thousands of expensive VM Exits per second. Instead, we use **VirtIO** (`virtio-net-pci`, `virtio-scsi-pci`):
- Guest and host share lockless **virtqueues** (ring buffers in guest RAM).
- For networking, each VM NIC is backed on the Proxmox host by a **TAP device** (`tap100i0`, `tap100i1`, etc.) enslaved to a Linux bridge (`vmbr0`–`vmbr3`).
- `vhost_net` kernel module processes virtqueue packets directly in host kernel space, bypassing QEMU userspace on the data path.
- Leave the Proxmox per-NIC `firewall=0` option unchecked so `nftables` inside `fw.nusantara.id` is the sole authoritative firewall.

### 3. QCOW2 / LVM-Thin Copy-on-Write & Snapshots

When storing VM disks on thin-provisioned LVM-thin (`local-lvm`) or `qcow2` directory storage, snapshots preserve the disk state at a point in time without duplicating the entire disk:
- **LVM-thin**: Allocates 64 KB chunks on demand; taking a snapshot freezes the current chunk mapping table as a read-only origin and directs new writes to newly allocated chunks.
- **QCOW2**: Stores a backing file reference and an L1/L2 cluster lookup table; snapshots record internal VM state (RAM + device registers if `vmstate` is enabled) and cluster pointers.

---

## E. Architecture

```mermaid
flowchart TB
    subgraph HOST["Proxmox VE Host (Type 1 KVM Hypervisor)"]
        direction TB
        subgraph BRIDGES["Isolated Virtual Switches (Linux Bridges)"]
            VMBR0["vmbr0: MGMT (172.20.0.0/24)"]
            VMBR1["vmbr1: INT (10.0.1.0/24)"]
            VMBR2["vmbr2: DMZ (10.0.2.0/24)"]
            VMBR3["vmbr3: WAN (200.200.200.0/24)"]
        end

        VM100["VM 100: fw.nusantara.id"]
        VM101["VM 101: int-mail.nusantara.id"]
        VM102["VM 102: web-lb.nusantara.id"]
        VM103["VM 103: web-01.nusantara.id"]
        VM104["VM 104: web-02.nusantara.id"]
        VM105["VM 105: client.nusantara.id"]

        VM100 --- VMBR0
        VM100 --- VMBR1
        VM100 --- VMBR2
        VM100 --- VMBR3

        VM101 --- VMBR0
        VM101 --- VMBR1

        VM102 --- VMBR0
        VM102 --- VMBR2

        VM103 --- VMBR0
        VM103 --- VMBR2

        VM104 --- VMBR0
        VM104 --- VMBR2

        VM105 --- VMBR0
        VM105 --- VMBR3
    end
```

---

## F. Terminology

| Term | Definition |
| :--- | :--- |
| **KVM** | Kernel-based Virtual Machine; Linux kernel module (`kvm.ko`) turning Linux into a Type 1 hypervisor using Intel VT-x or AMD-V. |
| **QEMU** | Quick Emulator; userspace process that spawns KVM vCPU threads and emulates PCIe buses, BIOS/UEFI, and VirtIO devices. |
| **qm** | QEMU/KVM Virtual Machine Manager; Proxmox VE's primary CLI tool for creating, configuring, snapshotting, and controlling VMs. |
| **Linux Bridge** | In-kernel Layer 2 software switch (`bridge.ko`) that forwards Ethernet frames based on a MAC address learning table (`FDB`). |
| **TAP Device** | Virtual kernel network interface (`tap<vmid>i<nic>`) simulating a Layer 2 Ethernet link between a QEMU VM and a host bridge. |
| **VirtIO** | Standardized paravirtualization interface (`virtio-net`, `virtio-scsi`) enabling high-throughput ring-buffer I/O between guest and host. |
| **VMID** | Unique integer identifier (`100`–`999999999`) assigned to each VM or container in Proxmox VE. |
| **Snapshot** | Point-in-time capture of a VM's disk blocks (and optionally RAM state) enabling instant rollback. |

---

## G. Command Anatomy

### Command 1: Creating a Multi-Homed VM (`qm create`)

```bash
qm create 100 --name fw.nusantara.id --memory 1024 --cores 2 --cpu x86-64-v2-AES \
  --scsihw virtio-scsi-single --scsi0 local-lvm:16,iothread=1,discard=on \
  --net0 virtio,bridge=vmbr0 --net1 virtio,bridge=vmbr1 \
  --net2 virtio,bridge=vmbr2 --net3 virtio,bridge=vmbr3 \
  --ostype l26 --cdrom local:iso/debian-12.7.0-amd64-netinst.iso --boot order=scsi0\;ide2
```

#### Token-by-Token Dissection

| Token / Character | Category | Meaning & Shell/Kernel Effect |
| :--- | :--- | :--- |
| `qm` | Binary | `/usr/sbin/qm` — Perl wrapper around Proxmox VE REST API / `PVE::QemuServer` library. |
| `create` | Subcommand | Instructs `qm` to allocate a new VM configuration file at `/etc/pve/qemu-server/<vmid>.conf`. |
| `100` | Positional Arg | The `VMID`. Must be unique across the Proxmox cluster (`>= 100`). |
| `--name` | Long Option (`--`) | Double hyphen denotes a multi-character flag; sets the VM hostname metadata in Proxmox UI. |
| `fw.nusantara.id` | Option Value | String argument; dots (`.`) are literal characters here (FQDN naming convention). |
| `--memory 1024` | Option + Int | Allocates 1024 MiB of guest RAM via QEMU `-m 1024` (backed by host anonymous pages). |
| `--cores 2` | Option + Int | Exposes 2 virtual CPU cores (`-smp 2`) scheduled as 2 KVM threads. |
| `--cpu x86-64-v2-AES` | Option + String | Exposes modern x86_64 v2 instructions (SSE4.2, POPCNT, AES-NI) to the guest; hyphens (`-`) are literal inside the CPU model string. |
| `--scsihw virtio-scsi-single` | Option + String | Attaches a dedicated VirtIO SCSI controller per disk, enabling `iothread` parallelism. |
| `--scsi0` | Option | Defines SCSI disk slot `0`. |
| `local-lvm:16,iothread=1,discard=on` | Storage Spec | Colon (`:`) separates storage ID (`local-lvm`) from size in GiB (`16`). Comma (`,`) separates key-value (`=`) sub-options; `iothread=1` assigns a dedicated event loop thread; `discard=on` enables `fstrim` thin-reclamation. |
| `--net0 virtio,bridge=vmbr0` | Network Spec | Creates NIC `0` using `virtio-net-pci`, attached to host bridge `vmbr0` via TAP device `tap100i0`. |
| `--ostype l26` | Option + String | Hints Linux 2.6–6.x kernel behavior (enables ACPI, HPET, VirtIO defaults). |
| `--cdrom local:iso/debian-...iso` | Media Spec | Colon (`:`) separates storage (`local`) from content type/path (`iso/...`). Forward slash (`/`) is the path separator inside the ISO directory. |
| `--boot order=scsi0\;ide2` | Boot Order | Equal sign (`=`) assigns `order`. Semicolon (`;`) is the Proxmox boot-order delimiter; **escaped with backslash (`\;`)** so Bash does NOT interpret `;` as a command terminator! |

- **Quoting & Shell Parsing**: Without `\;` (or `'order=scsi0;ide2'`), Bash splits the line at `;`, running `qm create ... --boot order=scsi0` and then attempting to execute `ide2` as a separate shell command (`bash: ide2: command not found`).
- **System Effect**: Creates `/etc/pve/qemu-server/100.conf` and provisions a 16 GiB thin logical volume `vm-100-disk-0` in volume group `pve`.
- **Exit Codes**: `0` on success; `255` (or non-zero) if VMID exists, storage is full, or bridge does not exist.
- **Verification**: `qm config 100` and `lvs | grep vm-100`.
- **Rollback**: `qm destroy 100 --purge` removes both the config and the LVM volume.

### Command 2: Snapshot & Rollback (`qm snapshot` / `qm rollback`)

```bash
qm snapshot 100 baseline-clean --description "Fresh Debian 12 install" && qm listsnapshot 100
```

| Token / Character | Meaning & Effect |
| :--- | :--- |
| `qm snapshot` | Subcommand invoking `PVE::QemuServer::snapshot_create()`. |
| `100` | Target VMID. |
| `baseline-clean` | Snapshot identifier (alphanumeric, `-`, `_`; no spaces). |
| `--description "..."` | Double quotes (`"..."`) preserve spaces as a single argument passed to `qm`. |
| `&&` | Bash logical AND operator; executes `qm listsnapshot 100` **only if** `qm snapshot` exits with `0`. |
| `qm listsnapshot 100` | Prints the snapshot tree (`->` denotes parent-child chain; `current` denotes active state). |

- **Rollback**: `qm rollback 100 baseline-clean` stops the VM (if running without vmstate), reverts the LVM-thin/QCOW2 blocks to `baseline-clean`, and restores the exact VM config.

---

## H. Configuration Anatomy

### 1. Proxmox Host Network Configuration: `/etc/network/interfaces`

- **Location**: `/etc/network/interfaces` (parsed by `ifupdown2` on Proxmox VE 8).
- **Format**: Stanza-based plain text (`auto`, `iface`, indented key-value directives).
- **Grammar & Semantics**:

```text
auto lo
iface lo inet loopback

iface eno1 inet manual

auto vmbr0
iface vmbr0 inet static
    address 172.20.0.1/24
    bridge-ports eno1
    bridge-stp off
    bridge-fd 0
# MGMT: Proxmox Web UI (:8006), SSH, and TCP 9000 assessment plane

auto vmbr1
iface vmbr1 inet manual
    bridge-ports none
    bridge-stp off
    bridge-fd 0
# INT: Internal LAN bridge 10.0.1.0/24 (no host IP)

auto vmbr2
iface vmbr2 inet manual
    bridge-ports none
    bridge-stp off
    bridge-fd 0
# DMZ: Demilitarized zone bridge 10.0.2.0/24 (no host IP)

auto vmbr3
iface vmbr3 inet manual
    bridge-ports none
    bridge-stp off
    bridge-fd 0
# WAN: Simulated external WAN bridge 200.200.200.0/24 (no host IP)
```

| Directive | Scope | Meaning & Runtime Effect |
| :--- | :--- | :--- |
| `auto <iface>` | Global | Brings interface up automatically at boot via `networking.service`. |
| `iface <name> inet static\|manual` | Stanza | `static` assigns an IPv4 address (`172.20.0.1/24` on `vmbr0`); `manual` brings the L2 bridge up **without** an L3 IP on the Proxmox host (critical for `INT`, `DMZ`, `WAN` isolation). |
| `bridge-ports none` | Bridge Stanza | Creates an isolated internal virtual switch with no physical NIC uplink; only VM TAP devices attach to it. |
| `bridge-stp off` | Bridge Stanza | Disables Spanning Tree Protocol (no physical loops possible on isolated bridges). |
| `bridge-fd 0` | Bridge Stanza | Sets STP forward delay to 0 seconds so TAP ports enter `FORWARDING` state immediately. |

- **Validation**: `ifreload -a --dry-run` (checks syntax without applying).
- **Reload**: `ifreload -a` (applies bridge changes live without dropping existing SSH sessions).

### 2. VM Hardware Configuration: `/etc/pve/qemu-server/100.conf`

- **Location**: `/etc/pve/qemu-server/<vmid>.conf` (stored in `pmxcfs` SQLite-backed cluster filesystem mounted at `/etc/pve`).
- **Precedence**: Managed by `qm set` or Web UI; manual edits take effect on next VM cold start (`qm stop && qm start`).

---

## I. Guided Implementation

### Lesson 1: Verify Hardware Virtualization & Kernel Modules

1. **Understand**: KVM cannot accelerate VMs without CPU virtualization flags (`vmx` for Intel, `svm` for AMD) and loaded kernel modules.
2. **Inspect**:
   ```bash
   egrep -c '(vmx|svm)' /proc/cpuinfo
   lsmod | grep kvm
   ```
3. **Observe**: Non-zero CPU count and `kvm_intel` or `kvm_amd` loaded on top of `kvm`.
4. **Verify**: `ls -l /dev/kvm` shows character device `crw-rw---- 1 root kvm 10, 232`.

### Lesson 2: Configure Isolated Bridges (`vmbr0`–`vmbr3`)

1. **Understand**: Without separate bridges, all VMs share a single broadcast domain and cannot be segmented into `MGMT`, `INT`, `DMZ`, and `WAN`.
2. **Implement**: Back up `/etc/network/interfaces` (`cp /etc/network/interfaces /etc/network/interfaces.bak`), configure `vmbr0`–`vmbr3` as shown in Section H, and test before applying:
   ```bash
   ifreload -a --dry-run
   ifreload -a
   ```
3. **Observe & Verify**:
   ```bash
   bridge link show
   ip -br addr show type bridge
   ```
   Confirm `vmbr0` has `172.20.0.1/24` and `vmbr1`–`vmbr3` are `UP` with no IP addresses.

### Lesson 3: Provision All Six VMs (`100`–`105`)

1. **Understand**: Creating VMs via `qm` ensures identical VirtIO hardware profiles across the fleet.
2. **Implement**: Run `qm create` for VM `100` (`fw.nusantara.id` — 4 NICs) and then VMs `101`–`105` (each with `vmbr0` `MGMT` as `net0` and their respective data-plane bridge as `net1`):
   ```bash
   # VM 101: int-mail.nusantara.id (MGMT + INT)
   qm create 101 --name int-mail.nusantara.id --memory 4096 --cores 2 --cpu x86-64-v2-AES \
     --scsihw virtio-scsi-single --scsi0 local-lvm:32,iothread=1,discard=on \
     --net0 virtio,bridge=vmbr0 --net1 virtio,bridge=vmbr1 \
     --ostype l26 --cdrom local:iso/debian-12.7.0-amd64-netinst.iso --boot order=scsi0\;ide2

   # VM 102: web-lb.nusantara.id (MGMT + DMZ)
   qm create 102 --name web-lb.nusantara.id --memory 1024 --cores 2 --cpu x86-64-v2-AES \
     --scsihw virtio-scsi-single --scsi0 local-lvm:16,iothread=1,discard=on \
     --net0 virtio,bridge=vmbr0 --net1 virtio,bridge=vmbr2 \
     --ostype l26 --cdrom local:iso/debian-12.7.0-amd64-netinst.iso --boot order=scsi0\;ide2

   # VM 103: web-01.nusantara.id (MGMT + DMZ)
   qm create 103 --name web-01.nusantara.id --memory 1024 --cores 1 --cpu x86-64-v2-AES \
     --scsihw virtio-scsi-single --scsi0 local-lvm:16,iothread=1,discard=on \
     --net0 virtio,bridge=vmbr0 --net1 virtio,bridge=vmbr2 \
     --ostype l26 --cdrom local:iso/debian-12.7.0-amd64-netinst.iso --boot order=scsi0\;ide2

   # VM 104: web-02.nusantara.id (MGMT + DMZ)
   qm create 104 --name web-02.nusantara.id --memory 1024 --cores 1 --cpu x86-64-v2-AES \
     --scsihw virtio-scsi-single --scsi0 local-lvm:16,iothread=1,discard=on \
     --net0 virtio,bridge=vmbr0 --net1 virtio,bridge=vmbr2 \
     --ostype l26 --cdrom local:iso/debian-12.7.0-amd64-netinst.iso --boot order=scsi0\;ide2

   # VM 105: client.nusantara.id (MGMT + WAN)
   qm create 105 --name client.nusantara.id --memory 1024 --cores 1 --cpu x86-64-v2-AES \
     --scsihw virtio-scsi-single --scsi0 local-lvm:16,iothread=1,discard=on \
     --net0 virtio,bridge=vmbr0 --net1 virtio,bridge=vmbr3 \
     --ostype l26 --cdrom local:iso/debian-12.7.0-amd64-netinst.iso --boot order=scsi0\;ide2
   ```
3. **Install Debian 12**: Start each VM (`qm start 100`, etc.) and install Debian 12 Bookworm via console with:
   - Guided partitioning (ext4 on `/dev/sda1`), no desktop environment (only **SSH server** and **standard system utilities**).
   - Eject ISO after install (`qm set <vmid> --ide2 none,media=cdrom`).
4. **Snapshot**:
   ```bash
   for id in 100 101 102 103 104 105; do
     qm snapshot "$id" baseline-clean --description "Fresh Debian 12 Bookworm"
   done
   ```

---

## J. Verification

Run on the Proxmox VE host:

```bash
qm list
bridge link show
for id in 100 101 102 103 104 105; do echo "=== VM $id ==="; qm listsnapshot "$id"; done
```

**Expected**:
- All 6 VMs (`100`–`105`) show status `running`.
- `bridge link show` confirms `tap100i0`..`tap105i0` are `master vmbr0`, `tap100i1`/`101i1` are `master vmbr1`, `tap100i2`/`102i1`/`103i1`/`104i1` are `master vmbr2`, and `tap100i3`/`105i1` are `master vmbr3`.
- Every VM has snapshot `baseline-clean`.

---

## K. Failure Injection

1. **Fault 1 (Bridge Misconfiguration)**: Move `web-01.nusantara.id` (`103`) `net1` onto `vmbr1` (`INT`) instead of `vmbr2` (`DMZ`) via `qm set 103 --net1 virtio,bridge=vmbr1`. Observe how `web-01` loses DMZ Layer 2 adjacency to `web-lb` (`102`).
2. **Fault 2 (Link Down)**: Set `link_down=1` on `fw` (`100`) `net2` (`qm set 100 --net2 virtio,bridge=vmbr2,link_down=1`) to simulate an unplugged DMZ patch cable.

---

## L. Troubleshooting

Follow the 10-step diagnostic method when a VM fails to boot or lacks network connectivity:
1. **Define symptom**: Exact error or unreachable segment.
2. **Inspect VM state**: `qm status <vmid>` and `qm config <vmid>`.
3. **Check hypervisor logs**: `journalctl -u pve-qemu -u networking -n 50`.
4. **Verify KVM/CPU**: `lsmod | grep kvm` and `free -h` (host OOM killer check).
5. **Verify storage**: `lvs` / `pvesm status` (thin pool full?).
6. **Inspect host bridges**: `ip -br link show type bridge`.
7. **Inspect TAP attachment**: `bridge link show | grep tap<vmid>`.
8. **Check link state**: Ensure `link_down=1` is not set in `/etc/pve/qemu-server/<vmid>.conf`.
9. **Test Layer 2 MAC learning**: `bridge fdb show br vmbr2` to verify guest MACs are learned.
10. **Apply fix & verify**: Correct config/bridge, verify `qm start` or `bridge link show`, and document root cause.

---

## M. Knowledge Check

1. **Level 1 (Recall)**: What kernel module turns Linux into a Type 1 hypervisor, and what userspace binary emulates the VM's hardware?
   - *Answer*: `kvm.ko` (plus `kvm_intel.ko`/`kvm_amd.ko`) in kernel space; `qemu-system-x86_64` in userspace.
2. **Level 2 (Comprehension)**: Why should `vmbr1` (`INT`), `vmbr2` (`DMZ`), and `vmbr3` (`WAN`) use `inet manual` with no IP address on the Proxmox host?
   - *Answer*: Assigning host IPs to `INT`, `DMZ`, and `WAN` bridges exposes the hypervisor management plane directly to untrusted or segmented zones and allows the host kernel to route between them if `ip_forward` were enabled.
3. **Level 3 (Application)**: Why does `--boot order=scsi0\;ide2` require a backslash before `;` in Bash?
   - *Answer*: Unescaped `;` is a Bash command separator; escaping it passes a literal `;` to `qm`.
4. **Level 4 (Analysis)**: `web-lb` (`102`) experiences sluggish disk I/O and high CPU usage in `qemu-system-x86_64`. Which `--scsihw` and disk options mitigate this, and why?
   - *Answer*: `--scsihw virtio-scsi-single` with `iothread=1`, which offloads VirtIO ring processing from the main QEMU event loop to a dedicated kernel-scheduled thread per disk.
5. **Level 5 (Evaluation)**: Why must the Proxmox per-NIC `firewall=0` setting remain disabled on `fw`, `int-mail`, `web-*`, and `client`?
   - *Answer*: Enabling Proxmox's host-level `pve-firewall` creates hidden `fwbr` bridges and host `iptables`/`nftables` rules that can silently drop inter-zone traffic before it ever reaches `fw.nusantara.id`.

---

## N. Practical Challenge

Without using the Proxmox Web UI:
1. Create a temporary test VM (`VMID 199`, 512 MB RAM, 4 GB disk) attached to `vmbr0`.
2. Take a snapshot named `pre-break`, inject a corrupt disk/config change, verify the failure, and restore `pre-break` using `qm rollback`.
3. Cleanly decommission VM `199` with `qm destroy 199 --purge` and verify zero leftover LVM volumes or config files.

---

## O. Acceptance Criteria

- [ ] Proxmox host has `vmbr0`–`vmbr3` configured and `UP` in `/etc/network/interfaces`.
- [ ] `vmbr1`, `vmbr2`, and `vmbr3` have **no** IPv4 address assigned on the Proxmox host.
- [ ] All 6 VMs (`100`–`105`: `fw`, `int-mail`, `web-lb`, `web-01`, `web-02`, `client`) are installed with Debian 12 Bookworm, CD-ROMs ejected, and attached to their exact designated bridges.
- [ ] Every VM has a verified `baseline-clean` snapshot.

---

## P. Further Reading

- Proxmox VE Administration Guide — *QEMU/KVM Virtual Machines* & *Network Configuration*: `https://pve.proxmox.com/pve-docs/pve-admin-guide.html`
- Linux Kernel Documentation — *KVM API* (`Documentation/virt/kvm/api.rst`)
- Linux `man` pages: `qm(1)`, `interfaces(5)`, `bridge(8)`, `qemu-system-x86_64(1)`
