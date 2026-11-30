# Milestone 00: Proxmox VE & Virtualized Lab Infrastructure

## A. Learning Objective

By the end of this milestone, you will be able to:

1. Distinguish Type 1 (bare-metal) and Type 2 (hosted) hypervisors and explain how Linux KVM (`kvm.ko`, `kvm_intel.ko`/`kvm_amd.ko`) combined with QEMU userspace device emulation implements hardware-assisted virtualization.
2. Design and configure Linux bridge virtual switches (`vmbr0` through `vmbr4`) on Proxmox VE 8.x to separate the physical host uplink (`vmbr0`), Management (`vmbr1` / `INT-MGMT`), External WAN (`vmbr2` / `NET-WAN`), Internal (`vmbr3` / `NET-INT`), and Demilitarized (`vmbr4` / `NET-DMZ`) network planes.
3. Provision, configure, and manage the lifecycle of all six Debian 12 (Bookworm) virtual machines (`fw`, `int-mail`, `web-lb`, `web-01`, `web-02`, `client` under `nusantara.id`) using `qm`, `pvesh`, `bridge`, and Proxmox configuration files.
4. Implement VM snapshots and rollback procedures to create deterministic recovery points prior to system or network changes.

---

## B. Prerequisites

- **Hardware**: x86_64 host CPU with hardware virtualization extensions enabled in UEFI/BIOS (`Intel VT-x` + `EPT` or `AMD-V` + `RVI`), minimum 16 GB RAM (32 GB recommended for 6 concurrent VMs), 100 GB free disk space (`local-lvm` or ZFS pool).
- **Host OS**: Proxmox VE 8.x installed on bare metal (based on Debian 12 Bookworm, Linux kernel 6.5/6.8) with physical NIC `enp1s0`.
- **ISO Media**: Debian 12 (`debian-12.x.x-amd64-netinst.iso`) uploaded to `/var/lib/vz/template/iso/` (`local:iso/`).
- **Access**: Root shell access on the Proxmox VE host (physical console or SSH via `192.168.100.22`).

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

### Network Plane Isolation via Linux Bridges (`vmbr0`–`vmbr4`)

A **Linux bridge** (`bridge.ko` kernel module) acts as a software Layer 2 Ethernet switch inside the Proxmox host kernel. Separating the physical uplink, management plane, WAN plane, internal LAN, and DMZ onto five distinct bridges guarantees deterministic traffic isolation:

| Bridge | Alias / Zone | Subnet (CIDR) | Proxmox Host IP | Role & Attached Endpoints |
| :--- | :--- | :--- | :--- | :--- |
| `vmbr0` | Physical Uplink | `192.168.100.0/24` | `192.168.100.22/24` (GW `192.168.100.1`) | Bridged to physical NIC `enp1s0`; Proxmox Web UI (`:8006`), host SSH, and upstream lab access |
| `vmbr1` | `INT-MGMT` | `172.20.0.0/24` | `172.20.0.1/24` | Out-of-band VM management & `TCP 9000` assessment plane; VMs `.11`–`.16` (`net0` / `ens18`) |
| `vmbr2` | `NET-WAN` | `200.200.200.0/24` | `200.200.200.1/24` | Simulated external WAN (`fw` `.254`, `client` `.100`) |
| `vmbr3` | `NET-INT` | `10.0.1.0/24` | **None** (`inet manual`) | Isolated internal corporate LAN (`fw` `.254`, `int-mail` `.10`) |
| `vmbr4` | `NET-DMZ` | `10.0.2.0/24` | **None** (`inet manual`) | Isolated demilitarized zone (`fw` `.254`, `web-lb` `.10`, `web-01` `.11`, `web-02` `.12`) |

> [!NOTE]
> **Engineering Trade-off — Why `vmbr3` (`NET-INT`) and `vmbr4` (`NET-DMZ`) Have No Host IP**:
> Assigning a host IP to `NET-INT` or `NET-DMZ` would attach the Proxmox host's own IP stack directly to internal security zones. If `ip_forward` were ever enabled on the host, the hypervisor would silently route between `INT` and `DMZ`, bypassing `fw.nusantara.id`. Keeping `vmbr3` and `vmbr4` as `inet manual` Layer 2-only bridges enforces strict zone isolation. Meanwhile, `vmbr1` (`172.20.0.1/24`) gives the host out-of-band management reachability to all VMs, and `vmbr2` (`200.200.200.1/24`) provides an optional WAN-side test/uplink anchor.
> *(Note: `10.0.10.0/24` is reserved for the OpenVPN `tun0` VPN subnet terminated on `fw.nusantara.id` in Milestone 10 and does not require a Proxmox bridge.)*

### The Six-VM LKS 2026 Topology

| VMID | Hostname | Role | vCPU | RAM | Disk | `net0` (`ens18`) | Data-Plane NICs |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `100` | `fw.nusantara.id` | Multi-homed Router, `nftables` Firewall, OpenVPN | 2 | 1024 MB | 16 GB | `vmbr1` (`172.20.0.12`) | `net1`=`vmbr3` (`INT` `.254`), `net2`=`vmbr4` (`DMZ` `.254`), `net3`=`vmbr2` (`WAN` `.254`) |
| `101` | `int-mail.nusantara.id` | Internal DNS (BIND9), OpenLDAP, Root CA, Postfix/Dovecot | 2 | 4096 MB | 32 GB | `vmbr1` (`172.20.0.11`) | `net1`=`vmbr3` (`INT` `10.0.1.10`) |
| `102` | `web-lb.nusantara.id` | DMZ HAProxy Reverse Proxy & TLS Terminator | 2 | 1024 MB | 16 GB | `vmbr1` (`172.20.0.13`) | `net1`=`vmbr4` (`DMZ` `10.0.2.10`) |
| `103` | `web-01.nusantara.id` | DMZ Nginx Web Backend 1 | 1 | 1024 MB | 16 GB | `vmbr1` (`172.20.0.14`) | `net1`=`vmbr4` (`DMZ` `10.0.2.11`) |
| `104` | `web-02.nusantara.id` | DMZ Nginx Web Backend 2 | 1 | 1024 MB | 16 GB | `vmbr1` (`172.20.0.15`) | `net1`=`vmbr4` (`DMZ` `10.0.2.12`) |
| `105` | `client.nusantara.id` | Simulated External WAN Client | 1 | 1024 MB | 16 GB | `vmbr1` (`172.20.0.16`) | `net1`=`vmbr2` (`WAN` `200.200.200.100`) |

---

## D. Internal Mechanism

### 1. KVM Hardware Virtualization (VMX Root vs. Non-Root)

When QEMU starts a VM with `-enable-kvm`, it opens `/dev/kvm` and issues `ioctl()` system calls:
1. `KVM_CREATE_VM`: Allocates a VM context and guest physical memory slots (`EPT` / Extended Page Tables).
2. `KVM_CREATE_VCPU`: Creates a kernel thread per vCPU.
3. `KVM_RUN`: Transitions the physical CPU from **VMX Root Mode** (host kernel) into **VMX Non-Root Mode** (guest kernel/userspace) via the `VMLAUNCH`/`VMRESUME` instruction.

Guest instructions execute natively on the physical CPU until a privileged event occurs (e.g., I/O port access, MMIO, `HLT`, or external interrupt). This triggers a **VM Exit** back to KVM. If KVM can handle it in-kernel (e.g., APIC timer), it resumes immediately; if it requires emulated hardware (e.g., virtual disk write), KVM returns to the QEMU userspace thread.

### 2. VirtIO Paravirtualization & TAP Devices

Emulating legacy hardware (`e1000` NIC, `IDE` disk) causes thousands of expensive VM Exits per second. Instead, we use **VirtIO** (`virtio-net-pci`, `virtio-scsi-pci`):
- Guest and host share lockless **virtqueues** (ring buffers in guest RAM).
- For networking, each VM NIC is backed on the Proxmox host by a **TAP device** (`tap100i0`, `tap100i1`, etc.) enslaved to a Linux bridge (`vmbr1`–`vmbr4`).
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
    EXT["Physical LAN / Gateway (192.168.100.1)"]
    subgraph HOST["Proxmox VE Host (Type 1 KVM Hypervisor - 192.168.100.22)"]
        direction TB
        NIC["Physical NIC: enp1s0"]
        subgraph BRIDGES["Linux Bridges (Layer 2 Virtual Switches)"]
            VMBR0["vmbr0: Uplink (192.168.100.22/24)"]
            VMBR1["vmbr1: INT-MGMT (172.20.0.1/24)"]
            VMBR2["vmbr2: NET-WAN (200.200.200.1/24)"]
            VMBR3["vmbr3: NET-INT (10.0.1.0/24 - No Host IP)"]
            VMBR4["vmbr4: NET-DMZ (10.0.2.0/24 - No Host IP)"]
        end

        VM100["VM 100: fw.nusantara.id"]
        VM101["VM 101: int-mail.nusantara.id"]
        VM102["VM 102: web-lb.nusantara.id"]
        VM103["VM 103: web-01.nusantara.id"]
        VM104["VM 104: web-02.nusantara.id"]
        VM105["VM 105: client.nusantara.id"]

        EXT --- NIC --- VMBR0

        VM100 --- VMBR1
        VM100 --- VMBR3
        VM100 --- VMBR4
        VM100 --- VMBR2

        VM101 --- VMBR1
        VM101 --- VMBR3

        VM102 --- VMBR1
        VM102 --- VMBR4

        VM103 --- VMBR1
        VM103 --- VMBR4

        VM104 --- VMBR1
        VM104 --- VMBR4

        VM105 --- VMBR1
        VM105 --- VMBR2
    end
```

---

## F. Virtualization and Network Primitives
Building an enterprise multi-tier lab on Proxmox VE requires mastering how Linux coordinates hypervisor modules with virtualized network fabrics:
- **Kernel-based Virtual Machine (`KVM`)**: The core Linux hypervisor module (`kvm.ko`). By leveraging hardware CPU virtualization extensions (`Intel VT-x` or `AMD-V`), KVM enables the kernel to execute guest virtual machine code directly at native processor speed without software binary interpretation.
- **Quick Emulator (`QEMU`)**: The userspace process paired with KVM. While KVM schedules vCPU instructions, QEMU emulates motherboard chipsets, PCI buses, firmware (`BIOS`/`UEFI`), and virtualized peripheral devices, exposing management sockets for orchestration.
- **Virtual Machine Manager CLI (`qm`)**: Proxmox VE's authoritative CLI utility for orchestrating virtual machine lifecycles (`qm create`, `qm set`, `qm start`, `qm snapshot`), directly updating `/etc/pve/qemu-server/<vmid>.conf` cluster configuration files.
- **Proxmox API Shell (`pvesh`)**: Direct terminal interface querying and mutating Proxmox's internal REST API endpoints (`/nodes/{node}/qemu`, `/storage`), enabling automated provisioning scripts without needing raw HTTP curl calls.
- **In-Kernel Software Bridges (`Linux Bridge` / `vmbr`)**: Layer 2 Ethernet switching instances created by the kernel `bridge.ko` driver. Each `vmbrX` maintains an in-memory Forwarding Database (`FDB`), learning source MAC addresses and switching frames cleanly between physical uplinks and virtual machine endpoints.
- **Virtual Network Taps (`TAP Device`)**: Dynamic software network interfaces (`tap<vmid>i<nic>`) created by the kernel when a VM boots. A TAP device acts as an unbuffered Layer 2 patch cord binding QEMU's virtual NIC to the designated Linux bridge.
- **Paravirtualized I/O (`VirtIO`)**: The open industry standard for high-performance virtual devices (`virtio-net`, `virtio-scsi`). By using shared-memory ring buffers between host and guest kernel drivers, VirtIO completely bypasses sluggish hardware register emulation.
- **Virtual Machine Identifier (`VMID`)**: The cluster-unique integer (`100`–`999999999`) assigned to each VM. The VMID anchors configuration filenames, firewall rule namespaces, disk volume tags, and TAP interface naming conventions.

---

## G. Command Anatomy

Every primary command in this milestone is analyzed across the **10-Part Command Pedagogy (A–J)**.

### Command 1: `qm` (QEMU/KVM Virtual Machine Manager)

#### A. Problem & Motivation
Managing six multi-homed VMs with identical VirtIO storage controllers, CPU instruction sets, and exact bridge mappings through a browser UI is slow, error-prone, and non-reproducible. `qm` provides deterministic, scriptable CLI control over VM creation, hardware attachment, lifecycle, and snapshots.

#### B. Command Identity
- **Binary**: `/usr/sbin/qm` (part of `qemu-server` package on Proxmox VE).
- **Implementation**: Perl CLI wrapper around `PVE::QemuServer` and the local Proxmox API Unix/REST handlers, writing directly to `/etc/pve/qemu-server/<vmid>.conf` via `pmxcfs` and spawning `qemu-system-x86_64` via `systemd` scopes.
- **Privilege**: Requires `root` (or Proxmox ACL `VM.Allocate`, `VM.Config.*`, `VM.PowerMgmt`).

#### C. Syntax Grammar
```text
qm <subcommand> <vmid> [OPTIONS]
qm create <vmid> [--name <str>] [--memory <MiB>] [--cores <N>] [--cpu <model>]
                 [--scsihw <ctrl>] [--scsi<N> <storage>:<size>[,opt=val...]]
                 [--net<N> <model>,bridge=<vmbr>[,opt=val...]]
                 [--ostype <type>] [--cdrom <volid>] [--boot order=<dev1>;<dev2>]
qm snapshot <vmid> <snapname> [--description <text>] [--vmstate <0|1>]
qm rollback <vmid> <snapname>
```

#### D. Token-by-Token Explanation
Example command for `fw.nusantara.id` (`VMID 100`):
```bash
qm create 100 --name fw.nusantara.id --memory 1024 --cores 2 --cpu x86-64-v2-AES \
  --scsihw virtio-scsi-single --scsi0 local-lvm:16,iothread=1,discard=on \
  --net0 virtio,bridge=vmbr1 --net1 virtio,bridge=vmbr3 \
  --net2 virtio,bridge=vmbr4 --net3 virtio,bridge=vmbr2 \
  --ostype l26 --cdrom local:iso/debian-12.7.0-amd64-netinst.iso --boot order=scsi0\;ide2
```

| Token / Character | Category | Meaning & Shell / Kernel Effect |
| :--- | :--- | :--- |
| `qm` | Binary | Invokes `/usr/sbin/qm`. |
| `create` | Subcommand | Allocates a new VM config at `/etc/pve/qemu-server/100.conf` and provisions storage volumes. |
| `100` | Positional Arg | Unique `VMID` (`>= 100`). |
| `--name fw.nusantara.id` | Flag + String | Double hyphen `--` marks a long option; dots (`.`) are literal metadata characters. |
| `--memory 1024` | Flag + Int | Allocates 1024 MiB guest RAM (`-m 1024` in QEMU, backed by host anonymous memory pages). |
| `--cores 2` | Flag + Int | Exposes 2 vCPU cores (`-smp 2`), creating 2 KVM vCPU threads. |
| `--cpu x86-64-v2-AES` | Flag + String | Exposes modern x86_64 v2 features (SSE4.2, POPCNT, AES-NI) for OpenVPN/TLS acceleration. |
| `--scsihw virtio-scsi-single` | Flag + String | Creates one VirtIO SCSI controller per disk so `iothread=1` can run in a dedicated thread. |
| `--scsi0 local-lvm:16,iothread=1,discard=on` | Storage Spec | `:` separates storage pool (`local-lvm`) from size in GiB (`16`); `,` separates `key=value` sub-options (`discard=on` enables TRIM/UNMAP). |
| `--net0 virtio,bridge=vmbr1` | Network Spec | Attaches NIC `0` (`ens18` in guest) via TAP `tap100i0` to `vmbr1` (`INT-MGMT`). |
| `--net1 ... --net2 ... --net3 ...` | Network Specs | Maps `ens19`->`vmbr3` (`NET-INT`), `ens20`->`vmbr4` (`NET-DMZ`), `ens21`->`vmbr2` (`NET-WAN`). |
| `--ostype l26` | Flag + String | Selects Linux 2.6–6.x kernel ACPI/timer/VirtIO defaults. |
| `--cdrom local:iso/...iso` | Media Spec | `:` separates storage (`local`) from path (`iso/...`); `/` is the directory separator. |
| `--boot order=scsi0\;ide2` | Boot Order | `=` assigns `order`; `\;` **escapes `;`** from Bash so Proxmox receives literal `scsi0;ide2`. |
| `\` (line-end) | Line Continuation | Tells Bash to ignore the newline and join the next line into one command. |

#### E. Engineering Decision Analysis
- **Why `virtio` instead of `e1000`?**: `e1000` emulates an Intel PCIe register set in QEMU userspace, triggering VM Exits on every descriptor update. `virtio` + `vhost_net` processes rings in kernel space with ~10x lower latency.
- **Why `virtio-scsi-single` + `iothread=1` instead of default `lsi`?**: Prevents disk I/O from blocking QEMU's main event loop.
- **Why escape `\;`?**: Without `\`, Bash splits the command at `;`, running `qm create ... --boot order=scsi0` and then failing on `ide2: command not found`. Wrapping in single quotes (`'order=scsi0;ide2'`) is an equally valid alternative.

#### F. I/O Semantics
- **Stdin**: None (interactive confirmation only on destructive commands unless `--purge` / `--skiplock` is used).
- **Stdout**: Status messages (`Logical volume "vm-100-disk-0" created.`), VM tables (`qm list`), or config dumps (`qm config 100`).
- **Stderr**: Validation errors (`400 Parameter verification failed`), lock conflicts, or storage errors.
- **Side Effects**: Writes `/etc/pve/qemu-server/<vmid>.conf`, creates LVM-thin LVs (`pve/vm-<vmid>-disk-0`), and creates/destroys TAP interfaces (`tap<vmid>i<n>`).
- **Exit Codes**: `0` on success; `255` (or non-zero) on invalid parameters, existing VMID, or storage exhaustion.

#### G. Reproducible Execution & Observation
```bash
qm config 100
qm status 100
qm snapshot 100 baseline-clean --description "Fresh Debian 12 install" && qm listsnapshot 100
```
Expected observation: `qm config 100` displays `net0: virtio=...,bridge=vmbr1` through `net3`, and `qm listsnapshot 100` shows `-> baseline-clean` above `-> current`.

#### H. Variations & Counterexamples
- **Hot-update a bridge**: `qm set 103 --net1 virtio,bridge=vmbr4` (updates config and moves TAP device live if VM is running).
- **Counterexample (Data loss)**: Running `qm rollback 100 baseline-clean` discards all disk writes made *after* `baseline-clean` without prompting.
- **Counterexample (Destructive)**: `qm destroy 100 --purge` permanently deletes the VM config and all associated LVM volumes.

#### I. Verification & Troubleshooting
- Verify config: `qm config 100`
- Verify LVM volume: `lvs | grep vm-100`
- If `qm start 100` fails with `bridge 'vmbr3' does not exist`: verify `vmbr3` is `UP` via `ip link show vmbr3` and `ifreload -a`.

#### J. Discovery & Transfer
- `man qm`, `qm help create`, `qm help set`
- Related tools: `pct` (LXC containers on Proxmox), `virsh` (libvirt/KVM on RHEL/Debian without Proxmox).

---

### Command 2: `pvesh` (Proxmox VE REST API Shell)

#### A. Problem & Motivation
Some Proxmox operations—such as querying cluster-wide resources in JSON, inspecting node network interfaces via the Proxmox API, or scripting bulk state checks—are exposed uniformly through the Proxmox REST API (`/api2/json/...`) rather than individual CLI wrappers like `qm`. `pvesh` lets engineers invoke and debug that exact REST API from the shell.

#### B. Command Identity
- **Binary**: `/usr/bin/pvesh` (part of `pve-manager` package).
- **Mechanism**: Connects to `pvedaemon` / `PVE::API2` locally over Unix/Perl dispatch without needing an HTTP token when run as `root`.

#### C. Syntax Grammar
```text
pvesh <get|set|create|delete|ls> <api_path> [--option value ...] [--output-format json|json-pretty|text]
```

#### D. Token-by-Token Explanation
```bash
pvesh get /nodes/$(hostname)/qemu --output-format json-pretty
```

| Token / Character | Category | Meaning & Effect |
| :--- | :--- | :--- |
| `pvesh` | Binary | Invokes the Proxmox API shell. |
| `get` | HTTP Method Verb | Maps to HTTP `GET` (read-only query). Other verbs: `set` (`PUT`), `create` (`POST`), `delete` (`DELETE`). |
| `/nodes/$(hostname)/qemu` | API Endpoint Path | `/` separates REST resource hierarchy. `$(hostname)` is Bash command substitution inserting the Proxmox node name dynamically. |
| `--output-format json-pretty` | Global Option | Formats API response as human-readable JSON (default is ASCII table `text`). |

#### E. Engineering Decision Analysis
- **When to use `pvesh` vs. `qm`**: Use `qm` for quick single-VM operations; use `pvesh` when automating across nodes, integrating with `jq` (`--output-format json`), or verifying what the Proxmox Web UI actually sees (since the Web UI calls the exact same `/api2/json/` endpoints).

#### F. I/O Semantics
- **Stdout**: Formatted ASCII table (`text`) or JSON (`json` / `json-pretty`) of the API return object.
- **Stderr**: HTTP-style API error codes (`400 Bad Request`, `403 Permission check failed`, `501 Not Implemented`).
- **Exit Codes**: `0` on HTTP 2xx success; `255` (non-zero) on API or parameter error.

#### G. Reproducible Execution & Observation
```bash
pvesh get /nodes/$(hostname)/network --output-format json | grep -E '"iface"|"cidr"|"bridge_ports"'
```
Expected: Shows `vmbr0` (`192.168.100.22/24`), `vmbr1` (`172.20.0.1/24`), `vmbr2` (`200.200.200.1/24`), `vmbr3`, and `vmbr4`.

#### H. Variations & Counterexamples
- **Explore API tree**: `pvesh ls /nodes/$(hostname)` lists available child endpoints.
- **Counterexample**: Calling `pvesh set /nodes/$(hostname)/network/vmbr3 ...` stages pending changes in `/etc/network/interfaces.new` rather than applying them immediately; you must subsequently run `pvesh set /nodes/$(hostname)/network` (PUT) or `ifreload -a`.

#### I. Verification & Troubleshooting
- Verify `pvedaemon` is running: `systemctl status pvedaemon`.
- If `pvesh` returns `400`: run `pvesh usage <path>` to inspect required schema parameters.

#### J. Discovery & Transfer
- `man pvesh`, `pvesh usage /nodes/{node}/qemu`
- Transfers directly to external `curl` / Ansible `uri` calls against `https://192.168.100.22:8006/api2/json/...`.

---

### Command 3: `bridge` (`iproute2` Layer 2 Bridge Inspection)

#### A. Problem & Motivation
When a VM cannot reach its peer or gateway, Proxmox's `qm config` only tells you what *should* be configured—not whether the kernel's `bridge.ko` switch actually has the TAP port enslaved in `FORWARDING` state or has learned the guest's MAC address. `bridge` queries the Linux kernel's Layer 2 Netlink tables directly.

#### B. Command Identity
- **Binary**: `/usr/sbin/bridge` (part of `iproute2` package on both Debian/Proxmox and RHEL).
- **Mechanism**: Sends `AF_NETLINK` (`NETLINK_ROUTE`: `RTM_GETLINK`, `RTM_GETNEIGH` with `AF_BRIDGE`) messages to the kernel.

#### C. Syntax Grammar
```text
bridge [OPTIONS] { link | fdb | mdb | vlan } { show | add | del | set } [dev DEV] [br BRDEV]
```

#### D. Token-by-Token Explanation
```bash
bridge -color link show && bridge fdb show br vmbr4
```

| Token / Character | Category | Meaning & Kernel Effect |
| :--- | :--- | :--- |
| `bridge` | Binary | `/usr/sbin/bridge` (`iproute2`). |
| `-color` | Option | Colorizes interface states (`UP` green, `DOWN` red) on TTY. |
| `link show` | Object + Action | Queries `AF_BRIDGE` link attributes: shows every enslaved port (`enp1s0`, `tap100i0`), its `master <vmbr>`, and STP port `state` (`forwarding`, `blocking`, `disabled`). |
| `&&` | Shell Operator | Runs the second command only if the first exits `0`. |
| `fdb show br vmbr4` | Object + Filter | Queries the kernel Forwarding Database (MAC table) filtered to bridge `vmbr4` (`NET-DMZ`). |

#### E. Engineering Decision Analysis
- **Why `bridge` instead of `brctl`?**: `brctl` (`bridge-utils`) uses deprecated `ioctl`/`sysfs` calls and is removed/unmaintained in modern Debian/RHEL. `bridge` uses Netlink, supports VLAN-aware bridges (`bridge vlan show`), and exposes per-port STP state and FDB aging timers.

#### F. I/O Semantics
- **Stdout**: Port list (`2: enp1s0: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 master vmbr0 state forwarding ...`) and FDB MAC entries (`52:54:00:xx:xx:xx dev tap103i1 master vmbr4`).
- **Stderr**: Netlink error if bridge/device does not exist (`Device "vmbr9" does not exist.`).
- **Exit Codes**: `0` on success; `1` or `255` on invalid arguments/missing device.

#### G. Reproducible Execution & Observation
```bash
bridge link show | grep tap100
```
Expected: Four TAP lines (`tap100i0` `master vmbr1`, `tap100i1` `master vmbr3`, `tap100i2` `master vmbr4`, `tap100i3` `master vmbr2`), all in `state forwarding`.

#### H. Variations & Counterexamples
- **Inspect VLAN filtering**: `bridge vlan show` (verifies untagged/tagged PVIDs if `bridge-vlan-aware yes` is ever enabled).
- **Counterexample**: Running `bridge fdb show` *without* `br <vmbr>` dumps FDB entries across all bridges and physical NICs, making it easy to misread which switch learned a MAC.

#### I. Verification & Troubleshooting
- If a TAP port shows `state disabled` or `NO-CARRIER`: check `link_down=1` in `qm config <vmid>` or guest NIC state.
- If a guest MAC is missing from `bridge fdb show br vmbr4`: the guest has not transmitted any frame yet (or its NIC is attached to the wrong bridge).

#### J. Discovery & Transfer
- `man bridge`, `bridge help`
- Identical on Debian, Ubuntu, and RHEL/Rocky Linux.

---

## H. Configuration Anatomy

### 1. Proxmox Host Network Configuration: `/etc/network/interfaces`

#### Character-Level Anatomy
`ifupdown2` parses `/etc/network/interfaces` line by line using indentation-based stanzas:

```text
auto lo
iface lo inet loopback

iface enp1s0 inet manual

auto vmbr0
iface vmbr0 inet static
    address 192.168.100.22/24
    gateway 192.168.100.1
    bridge-ports enp1s0
    bridge-stp off
    bridge-fd 0
# Host Uplink: Physical NIC enp1s0, Proxmox Web UI (:8006) & SSH

auto vmbr1
iface vmbr1 inet manual
    # wait: vmbr1 has host IP 172.20.0.1/24 -> use static!
```
Let's write the exact valid config:

```text
auto lo
iface lo inet loopback

iface enp1s0 inet manual

auto vmbr0
iface vmbr0 inet static
    address 192.168.100.22/24
    gateway 192.168.100.1
    bridge-ports enp1s0
    bridge-stp off
    bridge-fd 0
# Host Uplink (enp1s0): Proxmox Web UI (:8006), host SSH, upstream lab access

auto vmbr1
iface vmbr1 inet static
    address 172.20.0.1/24
    bridge-ports none
    bridge-stp off
    bridge-fd 0
# INT-MGMT: Out-of-band VM management & TCP 9000 assessment (VMs .11-.16)

auto vmbr2
iface vmbr2 inet static
    address 200.200.200.1/24
    bridge-ports none
    bridge-stp off
    bridge-fd 0
# NET-WAN: Simulated external WAN (fw .254, client .100)

auto vmbr3
iface vmbr3 inet manual
    bridge-ports none
    bridge-stp off
    bridge-fd 0
# NET-INT: Internal corporate LAN 10.0.1.0/24 (no host IP; fw .254, int-mail .10)

auto vmbr4
iface vmbr4 inet manual
    bridge-ports none
    bridge-stp off
    bridge-fd 0
# NET-DMZ: Demilitarized zone 10.0.2.0/24 (no host IP; fw .254, web-lb .10, web-01 .11, web-02 .12)
```

| Character / Token | Lexical Role | Exact Rule & Pitfall |
| :--- | :--- | :--- |
| `#` | Comment | Must appear at the start of a line (or after whitespace); everything to `\n` is ignored. |
| Leading whitespace (4 spaces or `\t`) | Stanza Continuation | Indented lines belong to the immediately preceding `iface` stanza. Removing indentation breaks parsing! |
| `/` in `192.168.100.22/24` | CIDR Delimiter | Separates the 32-bit IPv4 address from the prefix length (`24`). |
| `-` in `bridge-ports` | Key Hyphen | `ifupdown2` normalizes `bridge-ports` and `bridge_ports` identically, but hyphenated `bridge-*` is the Proxmox VE standard. |
| No `;` or `{}` | Line-Oriented Grammar | Unlike BIND9 or `nftables`, `interfaces(5)` uses newlines and indentation—adding `;` causes a syntax error. |

#### Semantic-Level Anatomy
- **Parser Lifecycle**: At boot (`networking.service`) or on `ifreload -a`, `ifupdown2` builds a dependency graph of interfaces, brings up physical ports (`enp1s0`), creates bridge devices (`vmbr0`–`vmbr4`), enslaves ports, and configures IPv4/routes via Netlink.
- **Scope & Precedence**: Top-level `auto <iface>` registers interfaces for automatic startup; directives indented under `iface <name> inet <method>` apply only to that interface. If `source /etc/network/interfaces.d/*` is present, drop-in files are merged; duplicate `iface` stanzas for the same interface are merged or overridden in order (never define two `gateway` lines across stanzas!).
- **`static` vs. `manual`**: `static` assigns a Layer 3 IP (`vmbr0`, `vmbr1`, `vmbr2`); `manual` brings the Layer 2 bridge interface `UP` with **zero** Layer 3 IP on the Proxmox host (`vmbr3`, `vmbr4`).
- **Validation & Runtime Effect**: Always run `ifreload -a --dry-run` before `ifreload -a`. Unlike `systemctl restart networking`, `ifreload -a` computes a diff and applies only changed stanzas without tearing down active SSH sessions on `vmbr0`.
- **Security**: Keeping `vmbr3` (`NET-INT`) and `vmbr4` (`NET-DMZ`) IP-less prevents the hypervisor from becoming an unintended router between internal zones.

##### Directive-by-Directive Engineering Breakdown (`/etc/network/interfaces`)

1. **`auto <interface>`**
   - **What it controls:** Marks the network interface to be brought up automatically at system boot time or when `ifup -a` / `ifreload -a` is invoked.
   - **Accepted values:** Interface name (e.g. `lo`, `vmbr0`, `vmbr1`).
   - **Default behavior:** Interfaces without `auto` or `allow-hotplug` remain down unless explicitly brought up by name (`ifup vmbr1`).
   - **Why it matters:** In Proxmox, all virtual bridges (`vmbr0` through `vmbr4`) must have `auto vmbrX`. If omitted, VMs attached to that bridge will boot into an isolated, disconnected virtual switch with zero link connectivity!

2. **`iface <interface> inet <method>`**
   - **What it controls:** Declares the address family (`inet` for IPv4, `inet6` for IPv6) and the configuration method.
   - **Accepted methods:** `static` (manual IP assignment), `manual` (bring up Layer 2 link without assigning a Layer 3 IP address), `dhcp` (obtain lease from DHCP server), `loopback`.
   - **Why `manual` on `vmbr3` and `vmbr4`:** `vmbr3` (`NET-INT` `10.0.1.0/24`) and `vmbr4` (`NET-DMZ` `10.0.2.0/24`) are internal broadcast domains. The Proxmox hypervisor itself **must not participate as an IP host** in these zones. By using `inet manual`, the Linux kernel creates an active Layer 2 software bridge switch (`UP`), allowing VM tap devices to talk to each other, while the host OS has no IP address in those subnets.
   - **The Multi-Homed Routing Danger:** If you accidentally assign host IP `10.0.1.1` to `vmbr3` and `10.0.2.1` to `vmbr4`, the hypervisor kernel will directly route packets between INT and DMZ, completely bypassing `fw.nusantara.id`! `manual` prevents this routing leak.

3. **`address <ip>/<cidr>`**
   - **What it controls:** Assigns the primary IPv4 address and subnet mask to the interface.
   - **Accepted values:** CIDR notation (e.g., `192.168.100.22/24` or legacy `address 192.168.100.22` with `netmask 255.255.255.0`).
   - **Why these specific addresses:**
     - `vmbr0`: `192.168.100.22/24` — Physical lab management uplink.
     - `vmbr1`: `172.20.0.1/24` — Host anchor for out-of-band VM management and automated grading probes on TCP 9000.
     - `vmbr2`: `200.200.200.1/24` — Host anchor on the simulated WAN, allowing grading scripts to reach `fw` (`200.200.200.254`) and `client` (`200.200.200.100`).

4. **`gateway <ip>`**
   - **What it controls:** Installs the default gateway (`0.0.0.0/0 via <ip>`) in the host kernel's `main` routing table.
   - **Accepted values:** A valid IPv4 address reachable directly within the interface's subnet.
   - **THE FATAL DUAL-GATEWAY TRAP:** Linux routing tables only support **one active default gateway**. If you declare `gateway` on both `vmbr0` (`192.168.100.1`) and `vmbr1` (`172.20.0.1`), the kernel installs two default routes or overwrites the first, breaking physical SSH and Web UI connectivity over `vmbr0`! In our topology, **only `vmbr0` has a `gateway`**.

5. **`bridge-ports <physical-nic | none>`**
   - **What it controls:** Enslaves physical network adapters into the software bridge.
   - **Accepted values:** A physical interface name (`enp1s0`), a space-separated list of interfaces, or `none`.
   - **Mechanism:** When set to `enp1s0`, frames arriving on the physical Ethernet cable are switched directly into `vmbr0`. When set to `none`, the bridge operates as a purely virtual, isolated internal switch contained inside the host memory.

6. **`bridge-stp off` and `bridge-fd 0`**
   - **What it controls:** Spanning Tree Protocol (STP) and Forward Delay.
   - **Accepted values:** `stp on|off`, `fd <seconds>`.
   - **Why `stp off` and `bridge-fd 0`:** In a single-host hypervisor with isolated virtual bridges, Layer 2 physical loops do not exist. Setting `bridge-stp off` disables Spanning Tree BPDU packet generation. Setting `bridge-fd 0` eliminates the 15-second forwarding delay, allowing VM network interfaces to pass traffic the instant they power on.

---

#### Meaningful Configuration Variations & Operational Impacts

1. **Variation A: Adding an isolated testing bridge (`vmbr5`)**
   - **Config:** Add stanza `auto vmbr5` with `iface vmbr5 inet manual` and `bridge-ports none`. Run `ifreload -a`.
   - **Operational test:** Run `ip link show vmbr5` and `brctl show vmbr5`.
   - **Result:** A new isolated Layer 2 switch is created instantly without restarting the host or disturbing running VMs.

2. **Variation B: Connecting a physical second NIC to the DMZ**
   - **Config:** Change `bridge-ports none` on `vmbr4` to `bridge-ports enp2s0`.
   - **Result:** Physical servers or hardware appliances plugged into port `enp2s0` can now directly communicate with DMZ virtual machines (`web-lb`, `web-01`, `web-02`) at wirespeed.

---

#### Representative Configuration Mistakes and Runtime Diagnostics

| Bad Configuration Snippet | Exact Type of Failure | Observable Error / Diagnostic Symptom | Root Cause & Exact Fix |
| :--- | :--- | :--- | :--- |
| `gateway 172.20.0.1` inside `iface vmbr1` | Routing Collision | Host loses physical internet access; `ip route` shows conflicting `default` route via `172.20.0.1`. | Multiple default gateways in Linux. Fix: Remove `gateway` from `vmbr1`; keep only one gateway on uplink bridge `vmbr0`. |
| `bridge-ports enp1s0` missing on `vmbr0` | Total Network Isolation | Proxmox Web UI (`:8006`) and SSH unreachable over physical network. | Bridge has no physical slave device. Fix: Add `bridge-ports enp1s0` under `vmbr0`. |
| `address 10.0.1.1/24` on `vmbr3` | Security & Routing Bypass | Hypervisor kernel routes packets between INT and DMZ, bypassing `fw.nusantara.id`. | Host assigned an IP in a zone meant to be isolated. Fix: Change `iface vmbr3 inet static` to `inet manual` and remove `address`. |
| Indentation missing before `address` | Parser / Syntax Error | `ifreload -a` reports `syntax error: address outside stanza`. | `ifupdown2` requires indentation (4 spaces) for options belonging to an `iface`. Fix: Indent all stanza directives. |

### 2. VM Hardware Configuration: `/etc/pve/qemu-server/100.conf`

#### Character-Level Anatomy
```ini
boot: order=scsi0;ide2
cores: 2
cpu: x86-64-v2-AES
memory: 1024
name: fw.nusantara.id
net0: virtio=BC:24:11:AA:BB:01,bridge=vmbr1
net1: virtio=BC:24:11:AA:BB:02,bridge=vmbr3
net2: virtio=BC:24:11:AA:BB:03,bridge=vmbr4
net3: virtio=BC:24:11:AA:BB:04,bridge=vmbr2
ostype: l26
scsi0: local-lvm:vm-100-disk-0,discard=on,iothread=1,size=16G
scsihw: virtio-scsi-single

[baseline-clean]
# Fresh Debian 12 install
parent:
snaptime: 1732870000
```

| Character / Token | Lexical Role | Meaning |
| :--- | :--- | :--- |
| `:` (first on line) | Key-Value Separator | Separates the top-level VM property (`net0`, `scsi0`) from its value. |
| `:` (inside `scsi0`) | Storage-Volume Delimiter | Separates Proxmox storage ID (`local-lvm`) from volume name (`vm-100-disk-0`). |
| `,` | Sub-option Delimiter | Separates `key=value` attributes within a single hardware device line. |
| `=` | Sub-option Assignment | Binds `bridge=vmbr1`, `iothread=1`, `order=scsi0;ide2`. |
| `;` | List Delimiter | Separates ordered boot devices inside `order=...` (safe inside the file, only needs escaping in Bash). |
| `[snapname]` | Section Header | Begins a frozen snapshot configuration block appended to the same `.conf` file. |
| `#` | Comment | Metadata comment (such as snapshot descriptions). |

#### Semantic-Level Anatomy
- **Storage & Sync**: `/etc/pve` is mounted by `pmxcfs` (Proxmox Cluster File System), a FUSE filesystem backed by SQLite (`/var/lib/pve-cluster/config.db`). Writes are atomic and replicated across cluster nodes.
- **Scope & Precedence**: Top-level lines (before any `[snapshot]` section) define the live/pending VM hardware. Lines under `[snapname]` are historical records used only during `qm rollback`.
- **Runtime Effect**: Changes to `net*` bridges can apply live; changes to `memory`, `cores`, or `cpu` are staged as `[PENDING]` until the next cold stop/start (`qm stop && qm start`).
- **Security**: `firewall=1` is omitted on `net*` so `pve-firewall` does not insert hidden host `fwbr` bridges; `fw.nusantara.id` remains the sole L3/L4 policy enforcement point.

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

### Lesson 2: Configure Linux Bridges (`vmbr0`–`vmbr4`)

1. **Understand**: `vmbr0` bridges physical `enp1s0` (`192.168.100.22/24`, GW `192.168.100.1`), `vmbr1` (`INT-MGMT`, `172.20.0.1/24`) and `vmbr2` (`NET-WAN`, `200.200.200.1/24`) provide host-reachable management/WAN anchors, while `vmbr3` (`NET-INT`) and `vmbr4` (`NET-DMZ`) remain IP-less Layer 2 switches.
2. **Implement**: Back up `/etc/network/interfaces` (`cp /etc/network/interfaces /etc/network/interfaces.bak`), write the configuration from Section H.1, and test before applying:
   ```bash
   ifreload -a --dry-run
   ifreload -a
   ```
3. **Observe & Verify**:
   ```bash
   bridge link show
   ip -br addr show type bridge
   ```
   Confirm:
   - `vmbr0`: `192.168.100.22/24` (`UP`)
   - `vmbr1`: `172.20.0.1/24` (`UP`)
   - `vmbr2`: `200.200.200.1/24` (`UP`)
   - `vmbr3` and `vmbr4`: `UP` with **no** IPv4 addresses.

### Lesson 3: Provision All Six VMs (`100`–`105`)

1. **Understand**: Every VM receives `vmbr1` (`INT-MGMT`) as `net0` (`ens18`) and its designated data-plane bridge(s) as `net1`+ (`ens19`+).
2. **Implement**: Run `qm create` for VM `100` (`fw.nusantara.id` — shown in Section G.1) and VMs `101`–`105`:
   ```bash
   # VM 101: int-mail.nusantara.id (INT-MGMT + NET-INT)
   qm create 101 --name int-mail.nusantara.id --memory 4096 --cores 2 --cpu x86-64-v2-AES \
     --scsihw virtio-scsi-single --scsi0 local-lvm:32,iothread=1,discard=on \
     --net0 virtio,bridge=vmbr1 --net1 virtio,bridge=vmbr3 \
     --ostype l26 --cdrom local:iso/debian-12.7.0-amd64-netinst.iso --boot order=scsi0\;ide2

   # VM 102: web-lb.nusantara.id (INT-MGMT + NET-DMZ)
   qm create 102 --name web-lb.nusantara.id --memory 1024 --cores 2 --cpu x86-64-v2-AES \
     --scsihw virtio-scsi-single --scsi0 local-lvm:16,iothread=1,discard=on \
     --net0 virtio,bridge=vmbr1 --net1 virtio,bridge=vmbr4 \
     --ostype l26 --cdrom local:iso/debian-12.7.0-amd64-netinst.iso --boot order=scsi0\;ide2

   # VM 103: web-01.nusantara.id (INT-MGMT + NET-DMZ)
   qm create 103 --name web-01.nusantara.id --memory 1024 --cores 1 --cpu x86-64-v2-AES \
     --scsihw virtio-scsi-single --scsi0 local-lvm:16,iothread=1,discard=on \
     --net0 virtio,bridge=vmbr1 --net1 virtio,bridge=vmbr4 \
     --ostype l26 --cdrom local:iso/debian-12.7.0-amd64-netinst.iso --boot order=scsi0\;ide2

   # VM 104: web-02.nusantara.id (INT-MGMT + NET-DMZ)
   qm create 104 --name web-02.nusantara.id --memory 1024 --cores 1 --cpu x86-64-v2-AES \
     --scsihw virtio-scsi-single --scsi0 local-lvm:16,iothread=1,discard=on \
     --net0 virtio,bridge=vmbr1 --net1 virtio,bridge=vmbr4 \
     --ostype l26 --cdrom local:iso/debian-12.7.0-amd64-netinst.iso --boot order=scsi0\;ide2

   # VM 105: client.nusantara.id (INT-MGMT + NET-WAN)
   qm create 105 --name client.nusantara.id --memory 1024 --cores 1 --cpu x86-64-v2-AES \
     --scsihw virtio-scsi-single --scsi0 local-lvm:16,iothread=1,discard=on \
     --net0 virtio,bridge=vmbr1 --net1 virtio,bridge=vmbr2 \
     --ostype l26 --cdrom local:iso/debian-12.7.0-amd64-netinst.iso --boot order=scsi0\;ide2
   ```
3. **Install Debian 12**: Start each VM (`qm start 100`, etc.) and install Debian 12 Bookworm via console with:
   - Guided partitioning (`ext4` on `/dev/sda1`), no desktop environment (only **SSH server** and **standard system utilities**).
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
ip -br addr show type bridge
bridge link show
for id in 100 101 102 103 104 105; do echo "=== VM $id ==="; qm listsnapshot "$id"; done
```

**Expected**:
- All 6 VMs (`100`–`105`) show status `running`.
- `vmbr0` (`192.168.100.22/24`), `vmbr1` (`172.20.0.1/24`), `vmbr2` (`200.200.200.1/24`), `vmbr3` (no IP), `vmbr4` (no IP) are all `UP`.
- `bridge link show` confirms:
  - `tap100i0`..`tap105i0` -> `master vmbr1` (`INT-MGMT`)
  - `tap100i1`, `tap101i1` -> `master vmbr3` (`NET-INT`)
  - `tap100i2`, `tap102i1`, `tap103i1`, `tap104i1` -> `master vmbr4` (`NET-DMZ`)
  - `tap100i3`, `tap105i1` -> `master vmbr2` (`NET-WAN`)
- Every VM has snapshot `baseline-clean`.

---

## K. Failure Injection

1. **Fault 1 (Bridge Misconfiguration)**: Move `web-01.nusantara.id` (`103`) `net1` onto `vmbr3` (`NET-INT`) instead of `vmbr4` (`NET-DMZ`) via `qm set 103 --net1 virtio,bridge=vmbr3`. Observe with `bridge link show` and `bridge fdb show br vmbr4` how `web-01` loses DMZ Layer 2 adjacency to `web-lb` (`102`).
2. **Fault 2 (Link Down)**: Set `link_down=1` on `fw` (`100`) `net2` (`qm set 100 --net2 virtio,bridge=vmbr4,link_down=1`) to simulate an unplugged DMZ patch cable.

---

## L. Troubleshooting

Follow the 10-step diagnostic method when a VM fails to boot or lacks network connectivity:
1. **Define symptom**: Exact error or unreachable segment.
2. **Inspect VM state**: `qm status <vmid>` and `qm config <vmid>`.
3. **Check hypervisor logs**: `journalctl -u pve-qemu -u networking -n 50`.
4. **Verify KVM/CPU**: `lsmod | grep kvm` and `free -h` (host OOM killer check).
5. **Verify storage**: `lvs` / `pvesm status` (thin pool full?).
6. **Inspect host bridges**: `ip -br link show type bridge` and `ip -br addr show type bridge`.
7. **Inspect TAP attachment**: `bridge link show | grep tap<vmid>`.
8. **Check link state**: Ensure `link_down=1` is not set in `/etc/pve/qemu-server/<vmid>.conf`.
9. **Test Layer 2 MAC learning**: `bridge fdb show br vmbr4` to verify guest MACs are learned.
10. **Apply fix & verify**: Correct config/bridge, verify `qm start` or `bridge link show`, and document root cause.

---

## M. Knowledge Check

1. **Level 1 (Recall)**: What kernel module turns Linux into a Type 1 hypervisor, and what userspace binary emulates the VM's hardware?
   - *Answer*: `kvm.ko` (plus `kvm_intel.ko`/`kvm_amd.ko`) in kernel space; `qemu-system-x86_64` in userspace.
2. **Level 2 (Comprehension)**: Why should `vmbr3` (`NET-INT`) and `vmbr4` (`NET-DMZ`) use `inet manual` with no IP address on the Proxmox host?
   - *Answer*: Assigning host IPs to `NET-INT` and `NET-DMZ` exposes the hypervisor directly to internal zones and allows the host kernel to route between them if `ip_forward` were enabled, bypassing `fw.nusantara.id`.
3. **Level 3 (Application)**: Why does `--boot order=scsi0\;ide2` require a backslash before `;` in Bash?
   - *Answer*: Unescaped `;` is a Bash command separator; escaping it passes a literal `;` to `qm`.
4. **Level 4 (Analysis)**: `web-lb` (`102`) experiences sluggish disk I/O and high CPU usage in `qemu-system-x86_64`. Which `--scsihw` and disk options mitigate this, and why?
   - *Answer*: `--scsihw virtio-scsi-single` with `iothread=1`, which offloads VirtIO ring processing from the main QEMU event loop to a dedicated kernel-scheduled thread per disk.
5. **Level 5 (Evaluation)**: Why must the Proxmox per-NIC `firewall=0` setting remain disabled on `fw`, `int-mail`, `web-*`, and `client`?
   - *Answer*: Enabling Proxmox's host-level `pve-firewall` creates hidden `fwbr` bridges and host `iptables`/`nftables` rules that can silently drop inter-zone traffic before it ever reaches `fw.nusantara.id`.

---

## N. Practical Challenge

Without using the Proxmox Web UI:
1. Create a temporary test VM (`VMID 199`, 512 MB RAM, 4 GB disk) attached to `vmbr1` (`INT-MGMT`).
2. Take a snapshot named `pre-break`, inject a corrupt disk/config change, verify the failure, and restore `pre-break` using `qm rollback`.
3. Cleanly decommission VM `199` with `qm destroy 199 --purge` and verify zero leftover LVM volumes or config files using `pvesh get /nodes/$(hostname)/qemu`.

---

## O. Acceptance Criteria

- [ ] Proxmox host has `vmbr0` (`192.168.100.22/24` on `enp1s0`), `vmbr1` (`172.20.0.1/24`), `vmbr2` (`200.200.200.1/24`), `vmbr3` (no IP), and `vmbr4` (no IP) configured and `UP` in `/etc/network/interfaces`.
- [ ] `vmbr3` (`NET-INT`) and `vmbr4` (`NET-DMZ`) have **no** IPv4 address assigned on the Proxmox host.
- [ ] All 6 VMs (`100`–`105`: `fw`, `int-mail`, `web-lb`, `web-01`, `web-02`, `client`) are installed with Debian 12 Bookworm, CD-ROMs ejected, and attached to their exact designated bridges.
- [ ] Every VM has a verified `baseline-clean` snapshot.

---

## P. Further Reading

- Proxmox VE Administration Guide — *QEMU/KVM Virtual Machines* & *Network Configuration*: `https://pve.proxmox.com/pve-docs/pve-admin-guide.html`
- Linux Kernel Documentation — *KVM API* (`Documentation/virt/kvm/api.rst`)
- Linux `man` pages: `qm(1)`, `pvesh(1)`, `interfaces(5)`, `bridge(8)`, `qemu-system-x86_64(1)`
