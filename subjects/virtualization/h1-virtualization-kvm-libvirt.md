# H1: Virtualization, KVM, QEMU, and libvirt

**Domain**: H — Virtualization and Containers  
**Module ID**: H1  
**Status**: Complete  
**Prerequisites**: Linux Kernel & Process Model, Linux Storage & Filesystems, Linux Networking (`iproute2`, bridges, `nftables`)

---

## 1. Introduction and Problem Definition

### 1.1 What Virtualization Is and What Problem It Solves
Hardware virtualization is the abstraction of physical compute, memory, storage, and network resources into isolated, software-defined **Virtual Machines (VMs)**. Each VM presents a complete, independent hardware platform—virtual CPUs (vCPUs), physical-looking RAM (guest physical memory), virtual PCI buses, disk controllers, and NICs—capable of running an unmodified guest operating system (Linux, Windows, BSD) with its own kernel.

Before virtualization, physical servers suffered from **underutilization** (typically 5–15% CPU utilization) because deploying multiple services on a single OS created dependency conflicts, fault-domain coupling, and security blast-radius risks. Virtualization solves this by providing:
- **Hardware-level isolation**: A kernel panic or root compromise inside one guest OS does not crash or compromise the host or sibling VMs.
- **Workload consolidation**: Multiple heterogeneous OSes share a single physical host.
- **Hardware abstraction & portability**: A VM's state (disk images + XML hardware definition) is decoupled from specific physical hardware, enabling live migration and snapshots.

### 1.2 Type 1 vs. Type 2 Hypervisors (and Where KVM Fits)
| Characteristic | Type 1 (Bare-Metal) Hypervisor | Type 2 (Hosted) Hypervisor | KVM (Linux Kernel-as-Hypervisor) |
| :--- | :--- | :--- | :--- |
| **Execution Layer** | Runs directly on physical hardware (Ring 0 / VMX Root). | Runs as an application atop a general-purpose host OS. | Converts the Linux kernel itself into a Type 1 hypervisor via `kvm.ko`. |
| **Scheduling & Memory** | Hypervisor implements its own scheduler and memory manager. | Delegates scheduling/memory to host OS via kernel driver. | Uses the battle-tested Linux CFS/EEVDF scheduler, cgroups, and `mm` subsystem. |
| **Device Emulation** | Privileged management domain (e.g., Xen Dom0) or hypervisor drivers. | User-space hypervisor process emulates devices. | User-space **QEMU** process per VM handles device emulation & I/O. |
| **Examples** | VMware ESXi, Xen, Microsoft Hyper-V | VirtualBox, VMware Workstation | Linux KVM + QEMU + libvirt |

KVM is architecturally unique: it avoids reinventing a scheduler, memory allocator, or hardware driver stack by turning Linux into a bare-metal hypervisor, while delegating complex device emulation to user-space QEMU processes.

---

## 2. History and Terminology

### 2.1 Evolution
- **1974 — Popek and Goldberg Virtualization Requirements**: Formalized the conditions under which a CPU architecture is classically virtualizable: all sensitive instructions must be a subset of privileged instructions so they trap into the hypervisor.
- **1998–2005 — Binary Translation & Paravirtualization**: Early x86 lacked hardware virtualization because 17 sensitive instructions (e.g., `SGDT`, `SIDT`, `POPF`) failed silently in Ring 3 rather than trapping. VMware used dynamic binary translation; Xen used paravirtualization (modifying guest kernels to issue hypercalls).
- **2005–2006 — Hardware-Assisted Virtualization**: Intel introduced **VT-x** (VMX) and AMD introduced **AMD-V** (SVM), adding a new orthogonal privilege mode (root vs. non-root operation) so unmodified guests could run at native speed.
- **2007 — KVM Merged into Linux 2.6.20**: Developed by Qumranet (Avi Kivity et al.), KVM leveraged VT-x/AMD-V with a remarkably small kernel module (~10,000 LoC initially).
- **2008–2010 — Second-Level Address Translation (SLAT)**: Intel **EPT** (Extended Page Tables) and AMD **NPT** (Nested Page Tables) eliminated software shadow page tables, slashing memory virtualization overhead.
- **libvirt (2005–present)**: Started by Red Hat to provide a stable C API, daemon, and XML schema abstracting Xen, KVM/QEMU, LXC, and ESXi; recently refactored into modular daemons (`virtqemud`, `virtnetworkd`, `virtstoraged`).

### 2.2 Canonical Vocabulary
- **Host / Hypervisor**: The physical machine and Linux kernel running `kvm.ko`.
- **Guest / Domain**: A virtual machine instance (libvirt calls VMs *domains*, inherited from Xen terminology).
- **vCPU**: Virtual CPU, represented on the host as a standard Linux thread inside the QEMU process.
- **VMX Root / Non-Root Mode**: Intel VT-x execution modes. The host runs in VMX Root; the guest runs in VMX Non-Root (which itself has guest Rings 0–3).
- **VM-Entry / VM-Exit**: Hardware context switches from host to guest (`VMLAUNCH`/`VMRESUME`) and guest back to host when a trapped event occurs.
- **SLAT (EPT / NPT)**: Hardware two-dimensional page walk translating Guest Virtual Address (GVA) → Guest Physical Address (GPA) → Host Physical Address (HPA).
- **Virtio**: Standardized paravirtualized I/O framework (OASIS specification) using shared-memory ring buffers (`vring`) to bypass slow legacy hardware emulation.
- **QMP (QEMU Machine Protocol)**: JSON-based IPC protocol used by libvirt to control a running QEMU process.

---

## 3. Fundamentals

### 3.1 Trap-and-Emulate vs. Hardware-Assisted Virtualization
In classical virtualization, the guest kernel runs in a de-privileged ring (e.g., Ring 1). When it executes a privileged instruction (like `HLT` or writing `CR3`), the CPU traps to the hypervisor in Ring 0, which emulates the effect on virtual CPU state.

With **Intel VT-x / AMD-V**, the CPU introduces two orthogonal modes:
- **VMX Root Operation**: Used by the host kernel (`kvm.ko`) and host user space.
- **VMX Non-Root Operation**: Used by the guest. The guest kernel runs in *Non-Root Ring 0* and guest applications run in *Non-Root Ring 3*. Thus, the guest OS believes it owns Ring 0, eliminating Ring compression issues (such as 64-bit `SYSCALL`/`SYSRET` assumptions).

A hardware **VMCS** (Virtual Machine Control Structure on Intel) or **VMCB** (Virtual Machine Control Block on AMD) stores:
1. Guest state area (registers, `CR0`/`CR3`/`CR4`, segment selectors, `RIP`, `RSP`).
2. Host state area (restored automatically on VM-Exit).
3. VM-execution control fields (bitmaps specifying which events—I/O port access, `CPUID`, `HLT`, interrupts, EPT violations—trigger a VM-Exit).

### 3.2 Memory Virtualization: GVA → GPA → HPA
A guest OS manages its own page tables mapping **Guest Virtual Addresses (GVA)** to **Guest Physical Addresses (GPA)**. However, the guest's "physical" RAM is actually just a virtual memory allocation (`mmap`) inside the host's QEMU process, backed by **Host Physical Addresses (HPA)**.

```
+-------------------------------------------------------------------+
|                     Two-Dimensional Page Walk (EPT/NPT)           |
|                                                                   |
|  GVA --[Guest CR3 Page Tables]--> GPA --[Host EPT Pointer]--> HPA |
|                                                                   |
|  Note: Worst-case TLB miss requires (4+1)*(4+1)-1 = 24 memory     |
|  accesses on 4-level paging, mitigated by VPID/ASID & Hugepages.  |
+-------------------------------------------------------------------+
```

Without EPT/NPT, KVM had to maintain **Shadow Page Tables** in software (marking guest page tables read-only and trapping every guest page-table write—causing massive VM-Exit storms). With **EPT/NPT**, the CPU's MMU walks both page tables in hardware, and **VPID** (Virtual Processor ID, Intel) / **ASID** (Address Space ID, AMD) tag TLB entries so TLB flushes are unnecessary on VM-Entry/VM-Exit.

---

## 4. Architecture

### 4.1 Component Stack
```mermaid
flowchart TB
    subgraph UserSpace["Host User Space"]
        CLI["virsh / virt-install / Cockpit"]
        LIBVIRT["libvirtd or Modular Daemons<br/>(virtqemud, virtnetworkd, virtstoraged)"]
        subgraph QEMU_PROC["QEMU Process (per VM)"]
            VCPU1["vCPU 0 Thread"]
            VCPU2["vCPU 1 Thread"]
            IO["I/O & Event Loop Thread<br/>(Device Emulation, QMP)"]
        end
    end

    subgraph KernelSpace["Host Linux Kernel"]
        DEVKVM["/dev/kvm (kvm.ko + kvm_intel.ko/kvm_amd.ko)"]
        VHOST["vhost-net / vhost-scsi (Kernel/User dataplane)"]
        NET["Linux Bridge (virbr0/br0) / macvtap / OVS"]
        SCHED["Linux Scheduler, cgroups v2, Memory Manager"]
    end

    HW["Physical Hardware (VT-x/AMD-V, EPT/NPT, IOMMU, NVMe, NIC)"]

    CLI -->|Unix Socket / TLS| LIBVIRT
    LIBVIRT -->|Spawn & QMP JSON| QEMU_PROC
    VCPU1 -->|"ioctl(KVM_RUN)"| DEVKVM
    VCPU2 -->|"ioctl(KVM_RUN)"| DEVKVM
    IO <-->|virtio / eventfd| VHOST
    VHOST <--> NET
    DEVKVM --> SCHED
    DEVKVM --> HW
```

### 4.2 Responsibilities and Boundaries
1. **KVM (`kvm.ko`, `kvm_intel.ko` / `kvm_amd.ko`)**:
   - Exposes `/dev/kvm` character device.
   - Manages VMCS/VMCB, EPT/NPT tables, virtual APIC/interrupt injection, and executes guest code via `KVM_RUN`.
2. **QEMU (`qemu-system-x86_64`)**:
   - One OS process per VM.
   - Allocates guest RAM (`mmap`), spawns one POSIX thread (`pthread`) per vCPU, emulates chipset (Q35/i440fx), PCI bus, BIOS/UEFI (SeaBIOS/OVMF), and virtio devices.
   - Handles VM-Exits that KVM cannot satisfy in-kernel (e.g., MMIO to an emulated GPU or legacy IDE controller).
3. **libvirt (`libvirtd` / `virtqemud`)**:
   - Management plane: parses Domain XML, configures cgroups, SELinux/AppArmor labels (sVirt), virtual networks, and storage pools, then launches QEMU with the exact CLI arguments and manages it over QMP.
   - **Never** sits in the guest CPU or I/O data path. If `libvirtd` restarts, running VMs continue executing uninterrupted.

---

## 5. Internal Mechanisms

### 5.1 `/dev/kvm` Execution Lifecycle (`ioctl` Flow)
1. QEMU opens `/dev/kvm` and calls `ioctl(kvm_fd, KVM_CREATE_VM, 0)` → returns `vm_fd`.
2. QEMU allocates guest RAM via `mmap(NULL, size, PROT_READ|PROT_WRITE, MAP_PRIVATE|MAP_ANONYMOUS, -1, 0)` and registers it with `ioctl(vm_fd, KVM_SET_USER_MEMORY_REGION, &region)`.
3. For each vCPU, QEMU spawns a thread, calls `ioctl(vm_fd, KVM_CREATE_VCPU, vcpu_id)` → returns `vcpu_fd`, and mmaps a shared `kvm_run` struct.
4. The vCPU thread enters an infinite loop:
   ```c
   while (running) {
       ioctl(vcpu_fd, KVM_RUN, 0); // VM-Entry into guest
       switch (run->exit_reason) {
           case KVM_EXIT_IO:   /* handle port I/O in QEMU */ break;
           case KVM_EXIT_MMIO: /* handle MMIO in QEMU */ break;
           case KVM_EXIT_HLT:  /* wait for interrupt */ break;
           ...
       }
   }
   ```
5. When the guest executes normally, the thread stays inside `ioctl(KVM_RUN)` in VMX Non-Root mode. When a hardware VM-Exit occurs, KVM first attempts to handle it in-kernel (e.g., EPT page fault, in-kernel LAPIC/IOAPIC). Only if kernel handling is insufficient does `KVM_RUN` return to QEMU user space.

### 5.2 Virtio & `vhost-net` Data Plane
Emulating a real hardware NIC (like Intel `e1000`) requires trapping every register write (MMIO/PIO) into QEMU—causing thousands of VM-Exits per second. **Virtio** replaces this with shared-memory **virtqueues** (`vring`: Descriptor Table, Available Ring, Used Ring):
- Guest writes packet descriptors into the Available Ring in guest RAM and kicks a doorbell (single lightweight VM-Exit via `ioeventfd`).
- With **standard virtio-net**, QEMU reads the ring and writes to a `tap` device.
- With **`vhost-net`** (in-kernel), the kernel `vhost_net` thread reads the virtqueue directly from guest memory via `ioeventfd` and injects packets straight into the `tap` device, bypassing QEMU user space entirely for data plane traffic.
- With **`vhost-user`**, the virtqueue is mapped into another user-space process (e.g., Open vSwitch with DPDK) for zero-copy packet processing.

### 5.3 Virtual Networking Modes
| Mode | Kernel Mechanism | Connectivity | Use Case |
| :--- | :--- | :--- | :--- |
| **NAT (`default`)** | `virbr0` Linux bridge + `dnsmasq` + `nftables`/`iptables` MASQUERADE | Outbound works; inbound requires port forwarding; isolated from external L2. | Laptops, isolated test labs. |
| **Linux Bridge** | Host physical NIC enslaved to `br0`; VM `vnetN` tap attached to `br0`. | VM sits directly on the physical L2 LAN (gets DHCP from upstream router). | Production servers, VMs needing LAN presence. |
| **Macvtap** | Virtual interface stacked directly on physical NIC (`bridge`, `vepa`, `private`, `passthru` modes). | Direct L2 access without a Linux bridge. **Caveat**: Host cannot communicate with guest over the same physical NIC in `bridge` mode. | High-throughput VMs where host-to-guest traffic isn't needed on that NIC. |
| **Open vSwitch (OVS)** | Kernel OVS datapath + `ovs-vswitchd` | VLAN trunking, VXLAN/Geneve overlays, OpenFlow SDN, QoS policing. | Multi-tenant clouds (OpenStack), SDN labs. |

### 5.4 Virtual Storage: `raw` vs. `qcow2` and Backing Files
- **`raw`**: Unstructured flat file or block device (LVM LV, ZFS zvol). Zero metadata overhead, highest I/O performance, supports sparse allocation (`truncate`), but no internal snapshots or backing-file chains.
- **`qcow2`** (QEMU Copy-On-Write v2/v3): Stores a two-level lookup table (L1 → L2 → cluster) mapping virtual disk offsets to file offsets. Supports:
  - **Thin provisioning**: Clusters are allocated only when written.
  - **Backing files**: A base golden image (`ubuntu-base.qcow2`, read-only) can back 50 thin overlay images (`vm1.qcow2`, `vm2.qcow2`). Reads fall through to the backing file; writes go only to the overlay.
  - **Compression & AES/LUKS encryption**, and **internal snapshots**.

---

## 6. Dependencies

| Dependency | Component | Why Required |
| :--- | :--- | :--- |
| **CPU VT-x / AMD-V** | Hardware + BIOS/UEFI | Enables VMX/SVM instructions; must be enabled in firmware (`vmx` or `svm` flag in `/proc/cpuinfo`). |
| **KVM Kernel Modules** | `kvm.ko`, `kvm_intel.ko` / `kvm_amd.ko` | Provides `/dev/kvm` interface and hardware virtualization loop. |
| **IOMMU (VT-d / AMD-Vi)** | Hardware + `intel_iommu=on` / `amd_iommu=on` | Required for PCIe/SR-IOV device passthrough (VFIO) to remap DMA safely to guest memory. |
| **QEMU** | `qemu-system-x86_64` (Debian) / `qemu-kvm` (RHEL) | User-space device emulation, BIOS/UEFI firmware (`seabios`, `ovmf`), `qemu-img`. |
| **libvirt Daemons** | `libvirtd` or `virtqemud` + `virtnetworkd` + `virtstoraged` | Lifecycle management, XML parsing, cgroup/sVirt setup. |
| **Networking Helpers** | `dnsmasq`, `nftables`/`iptables`, `iproute2`, `bridge-utils` | DHCP/DNS and NAT masquerading for `virbr0` virtual networks. |
| **Permissions** | Membership in `libvirt` / `kvm` groups or PolicyKit | Unprivileged users need access to `/var/run/libvirt/libvirt-sock` and `/dev/kvm`. |

---

## 7. Command-Line Interface

### 7.1 `virsh` — 13-Dimension Analysis
1. **Binary identity**: `/usr/bin/virsh`, provided by `libvirt-clients` (Debian/Ubuntu) or `libvirt-client` (RHEL-family).
2. **Purpose & problem solved**: Primary CLI (and interactive shell) for managing libvirt domains, networks, storage pools, volumes, and snapshots without hand-editing raw QEMU flags.
3. **Syntax grammar**: `virsh [global-options] <subcommand> [domain/object] [subcommand-options]` (e.g., `virsh -c qemu:///system dominfo web01`).
4. **Options & modifiers**:
   - `-c, --connect <URI>`: Target hypervisor (`qemu:///system` for privileged, `qemu:///session` for unprivileged user VMs, `qemu+ssh://host/system` for remote).
   - `--all`: Include inactive/shut-off domains in `list`.
   - `--live`, `--config`, `--current`: Target running state, persistent XML, or both.
5. **Input**: CLI arguments, XML files (`define`, `create`, `attach-device`), or interactive stdin when invoked with no subcommand.
6. **Output**: Human-readable tables (`list`, `domstats`), raw XML (`dumpxml`), or diagnostic errors on `stderr`.
7. **Side effects**: Mutates runtime QEMU state (via QMP), writes persistent XML under `/etc/libvirt/qemu/`, creates/destroys `vnet*` tap devices and cgroup slices.
8. **Permissions**: `qemu:///system` requires `root`, `libvirt` group membership, or Polkit authorization (`org.libvirt.unix.manage`). `qemu:///session` runs as the invoking user.
9. **Exit status**: `0` on success; `1` on command failure (e.g., domain not found, invalid XML, daemon unreachable).
10. **Verification**: `virsh list --all`, `virsh domstate <vm>`, `ps aux | grep qemu`, `ss -xp | grep libvirt`.
11. **Error diagnosis**:
    - `error: failed to connect to the hypervisor`: `libvirtd`/`virtqemud` not running or socket permission denied.
    - `error: Requested operation is not valid: domain is already running`: Attempting `start` on an active VM.
12. **Discovery**: `virsh help`, `virsh help <subcommand>`, `man 1 virsh`, `/usr/share/doc/libvirt-doc/`.
13. **Distribution/version notes**: Newer libvirt (>= 8.0, RHEL 9, Ubuntu 24.04) supports modular daemons (`virtqemud.socket`) alongside monolithic `libvirtd.socket`.

### 7.2 `qemu-img` — 13-Dimension Analysis
1. **Binary identity**: `/usr/bin/qemu-img`, provided by `qemu-utils` (Debian/Ubuntu) or `qemu-img` (RHEL-family).
2. **Purpose & problem solved**: Creates, inspects, converts, resizes, and checks virtual disk images offline.
3. **Syntax grammar**: `qemu-img <subcommand> [options] <filename> [size]` (e.g., `qemu-img create -f qcow2 -F qcow2 -b base.qcow2 vm1.qcow2 20G`).
4. **Options & modifiers**:
   - `-f <fmt>`: Format of the target image (`qcow2`, `raw`, `vmdk`, `vdi`).
   - `-F <backing_fmt>`: Explicit format of the backing file (mandatory in modern QEMU to prevent format-probing security flaws).
   - `-b <backing_file>`: Path to read-only backing image.
   - `-O <out_fmt>` (with `convert`): Output format.
   - `-o <option=val>`: Format-specific options (e.g., `preallocation=metadata`, `cluster_size=64k`).
5. **Input**: Disk image files or block devices, CLI flags.
6. **Output**: Human-readable summary or JSON (`--output=json`) for `info` and `check`; progress bar (`-p`) on `convert`/`rebase`.
7. **Side effects**: Creates, modifies, or resizes disk image files on the host filesystem. **Warning**: Never run write operations (`resize`, `commit`, `rebase`, `snapshot`) on an image currently mounted/used by a running VM—it will corrupt the guest filesystem.
8. **Permissions**: Read/write filesystem permissions on the target image directory (typically `libvirt-qemu:kvm` on Debian or `qemu:qemu` on RHEL).
9. **Exit status**: `0` success; `1` general error; `2` image corruption detected (`check`); `3` leaks detected (`check`).
10. **Verification**: `qemu-img info --output=json <img.qcow2>`, `qemu-img check <img.qcow2>`.
11. **Error diagnosis**:
    - `Backing file specified without backing format`: Add `-F qcow2` (or `-F raw`).
    - `Failed to get "write" lock`: QEMU process currently holds an `fcntl` file lock on the image.
12. **Discovery**: `qemu-img --help`, `man 1 qemu-img`.
13. **Distribution/version notes**: Modern QEMU (>= 5.0) enforces explicit `-F` when creating backing chains and uses strict file locking (`locking=on`) to prevent accidental concurrent writes.

---

## 8. Configuration Language (libvirt Domain XML)

### 8.1 Parser, Lexical Structure, and Scope
- **Parser**: `libvirtd` / `virtqemud` parses XML using `libxml2` when `virsh define` or `virsh create` is called, validates against a RelaxNG schema (`/usr/share/libvirt/schemas/domain.rng`), and stores persistent definitions in `/etc/libvirt/qemu/<name>.xml`.
- **Important rule**: Never edit `/etc/libvirt/qemu/<name>.xml` directly with a text editor while libvirt is running—libvirt caches definitions in memory and will overwrite manual edits. Always use `virsh edit <name>` (which validates against the RelaxNG schema on save) or `virsh define`.

### 8.2 Core Schema Elements
```xml
<domain type='kvm'>
  <name>web01</name>
  <uuid>550e8400-e29b-41d4-a716-446655440000</uuid>
  <memory unit='MiB'>4096</memory>
  <currentMemory unit='MiB'>4096</currentMemory>
  <vcpu placement='static'>2</vcpu>
  <os>
    <type arch='x86_64' machine='pc-q35-8.2'>hvm</type>
    <boot dev='hd'/>
  </os>
  <features>
    <acpi/><apic/>
  </features>
  <cpu mode='host-passthrough' check='none'/>
  <devices>
    <emulator>/usr/bin/qemu-system-x86_64</emulator>
    <disk type='file' device='disk'>
      <driver name='qemu' type='qcow2' cache='none' io='native' discard='unmap'/>
      <source file='/var/lib/libvirt/images/web01.qcow2'/>
      <target dev='vda' bus='virtio'/>
    </disk>
    <interface type='network'>
      <source network='default'/>
      <model type='virtio'/>
    </interface>
    <console type='pty'/>
    <graphics type='vnc' port='-1' autoport='yes'/>
  </devices>
</domain>
```

### 8.3 Data Types, Precedence, and Validation
- **Data types**: Units (`KiB`, `MiB`, `GiB`), PCI addresses (`domain='0x0000' bus='0x01' slot='0x00' function='0x0'`), MAC addresses, booleans (`yes`/`no` or `on`/`off`).
- **Validation**: `virt-xml-validate /tmp/web01.xml` checks schema conformance offline before `virsh define`.
- **Error behavior**: Fail-closed. If XML fails schema validation or references a missing bridge/disk, `virsh define` or `virsh start` aborts with a descriptive error and leaves the previous configuration intact.

---

## 9. Installation and Implementation

### 9.1 Pre-flight Hardware Verification
```bash
# 1. Verify CPU virtualization extensions (must be > 0)
grep -E -c '(vmx|svm)' /proc/cpuinfo

# 2. Verify KVM modules and /dev/kvm
lsmod | grep kvm
ls -l /dev/kvm
```

### 9.2 Distribution Comparison: Debian/Ubuntu vs. RHEL-Family
| Aspect | Debian / Ubuntu | RHEL 9 / Rocky / AlmaLinux |
| :--- | :--- | :--- |
| **Core Packages** | `qemu-kvm libvirt-daemon-system libvirt-clients bridge-utils virtinst` | `qemu-kvm libvirt libvirt-client virt-install` |
| **QEMU Binary** | `/usr/bin/qemu-system-x86_64` | `/usr/libexec/qemu-kvm` |
| **QEMU User/Group** | `libvirt-qemu:kvm` | `qemu:qemu` |
| **Service Unit** | `libvirtd.service` (or modular `virtqemud.socket`) | Modular by default: `virtqemud.socket`, `virtnetworkd.socket`, `virtstoraged.socket` |
| **MAC / LSM** | AppArmor (`virt-aa-helper`) | SELinux (`svirt_t`, `virt_image_t`) |
| **User Group** | `sudo usermod -aG libvirt,kvm $USER` | `sudo usermod -aG libvirt $USER` |

### 9.3 Manual Deployment Steps (Ubuntu/Debian Example)
```bash
sudo apt update
sudo apt install -y qemu-kvm libvirt-daemon-system libvirt-clients virtinst bridge-utils
sudo systemctl enable --now libvirtd
sudo usermod -aG libvirt,kvm "$USER"
# Re-login or run `newgrp libvirt` so group membership takes effect
```
On RHEL 9:
```bash
sudo dnf install -y qemu-kvm libvirt virt-install
sudo systemctl enable --now virtqemud.socket virtnetworkd.socket virtstoraged.socket
sudo usermod -aG libvirt "$USER"
```

---

## 10. Verification

1. **Hypervisor & Host Capabilities**:
   ```bash
   virt-host-validate qemu
   # Expected: PASS for Hardware virtualization, /dev/kvm, cgroup controllers, IOMMU (if enabled)
   ```
2. **Daemon & Socket Reachability**:
   ```bash
   virsh -c qemu:///system version
   virsh net-list --all   # Verify 'default' network is active & autostart=yes
   virsh pool-list --all  # Verify 'default' pool (/var/lib/libvirt/images) is active
   ```
3. **Runtime Inspection of a Running VM**:
   ```bash
   virsh dominfo web01
   virsh domifaddr web01
   ps -ef | grep qemu
   ```

---

## 11. Troubleshooting

### 11.1 10-Step Structured Engineering Diagnostic Method
1. **Define the exact symptom**: VM fails to start, no network connectivity, slow disk I/O, or console unreachable?
2. **Check host hardware & kernel layer**: `dmesg | grep -i kvm`, `lsmod | grep kvm`, `ls -l /dev/kvm`.
3. **Verify libvirt daemon state**: `systemctl status libvirtd` (or `virtqemud.socket`).
4. **Inspect libvirt & QEMU per-VM logs**: `/var/log/libvirt/qemu/<vm>.log` contains the exact QEMU command line and stderr output.
5. **Check systemd journal**: `journalctl -u libvirtd -u virtqemud --since "10 minutes ago"`.
6. **Verify storage & permissions**: Check image existence, backing file chain (`qemu-img info --backing-chain`), ownership (`libvirt-qemu`/`qemu`), and disk space (`df -h`).
7. **Verify LSM (SELinux/AppArmor)**: `ausearch -m avc -ts recent` (RHEL) or `dmesg | grep apparmor` (Debian/Ubuntu).
8. **Verify network path**: `ip link show master virbr0`, `bridge link`, `nft list ruleset` / `iptables -t nat -L -n -v`.
9. **Test minimal reproduction**: Boot a live ISO or minimal cloud image with `virt-install` to isolate guest OS issues from hypervisor issues.
10. **Apply targeted fix & verify**: Re-run `virt-host-validate` and `virsh start`.

### 11.2 Common Failure Modes
- **Permission denied on disk image**: Image stored in `/home/user/` where `libvirt-qemu`/`qemu` lacks `+x` traverse permission on `/home/user`. *Fix*: Store images in `/var/lib/libvirt/images/` or grant ACLs (`setfacl -m u:libvirt-qemu:x /home/user`).
- **Broken backing file chain**: Base image moved or modified. *Fix*: Inspect with `qemu-img info --backing-chain` and repair with `qemu-img rebase -u -b <new_path> -F qcow2 <overlay>`.
- **`virbr0` missing or no DHCP in guest**: `default` network not started or `dnsmasq` blocked by `nftables`/`firewalld`. *Fix*: `virsh net-start default && virsh net-autostart default`.

---

## 12. Security

- **sVirt (SELinux / AppArmor)**: Libvirt dynamically assigns a unique MCS category (e.g., `svirt_t:s0:c123,c456`) to each QEMU process and its disk images (`svirt_image_t:s0:c123,c456`). Even if an attacker escapes QEMU into user space, the kernel blocks that QEMU process from reading another VM's disk image.
- **Process Isolation**: QEMU runs as an unprivileged user (`libvirt-qemu` / `qemu`), not `root`, inside dedicated `cgroups v2` slices (`machine.slice`) with seccomp syscall filtering (`seccomp_sandbox = 1` in `/etc/libvirt/qemu.conf`).
- **Virtual TPM & Secure Boot**: Use OVMF UEFI firmware + `swtpm` (`<tpm model='tpm-crb'>`) to provide BitLocker/LUKS sealing and measured boot inside guests.
- **Network Isolation**: Never expose VNC/SPICE listeners on `0.0.0.0` without TLS and SASL/password auth; bind to `127.0.0.1` and tunnel over SSH (`virsh console` or `virt-viewer`).

---

## 13. Advanced Engineering

- **CPU Pinning & NUMA Tuning**: On multi-socket servers, cross-NUMA memory access adds latency. Pin vCPUs to physical cores (`<vcpupin vcpu='0' cpuset='2'/>`) and bind guest memory to the matching host NUMA node (`<numatune><memory mode='strict' nodeset='0'/></numatune>`).
- **Hugepages**: Backing guest RAM with 2 MiB or 1 GiB hugepages shrinks EPT depth/TLB misses dramatically. Configure via `vm.nr_hugepages` sysctl and `<memoryBacking><hugepages/></memoryBacking>`.
- **Live Migration**: `virsh migrate --live --p2p --copy-storage-all web01 qemu+ssh://host2/system`. QEMU iteratively copies dirty memory pages (pre-copy) until the dirty rate converges, pauses the VM briefly (downtime < 50 ms), transfers final CPU/device state, and resumes on `host2`. Use `--postcopy` for write-heavy workloads that fail to converge.
- **Snapshots (Internal vs. External)**:
  - *Internal*: `virsh snapshot-create-as` (stores state inside a single `qcow2` file; pauses VM briefly).
  - *External*: `virsh snapshot-create-as --disk-only --atomic` freezes the base image read-only and creates a new `qcow2` overlay—zero downtime and safe for live backups.

---

## 14. Laboratory: KVM/libvirt Provisioning, Backing Chains, and Fault Injection

1. **Learning Objective**: Deploy a `qcow2` backing-chain VM with `virsh`, verify `virtio` and `virbr0` networking, and diagnose injected storage/network faults.
2. **Required Knowledge**: Linux CLI, `iproute2`, Section 7 & 8 of this module.
3. **Required Environment**: Linux host (or nested-VT-x VM) with KVM enabled, 4 GB RAM, 20 GB free disk, `qemu-kvm` + `libvirt` installed.
4. **Topology**:
   ```
   [Host: virbr0 (192.168.122.1/24)] <---vnet0---> [VM: lab-vm01 (192.168.122.x/24)]
                                                        |
                                              [lab-vm01.qcow2] -> [base.qcow2 (RO)]
   ```
5. **Addressing & Naming Plan**: Host `virbr0` = `192.168.122.1/24`; Guest `lab-vm01` = DHCP from `dnsmasq` (`192.168.122.0/24`).
6. **Initial Conditions**: `libvirtd`/`virtqemud` running; `default` network active; cloud image downloaded to `/var/lib/libvirt/images/base.qcow2`.
7. **Tasks**:
   - Create overlay: `sudo qemu-img create -f qcow2 -F qcow2 -b /var/lib/libvirt/images/base.qcow2 /var/lib/libvirt/images/lab-vm01.qcow2 10G`.
   - Provision VM with `virt-install --name lab-vm01 --memory 1024 --vcpus 1 --disk path=/var/lib/libvirt/images/lab-vm01.qcow2,bus=virtio --network network=default,model=virtio --import --osinfo detect=on,require=off --noautoconsole`.
   - Verify IP via `virsh domifaddr lab-vm01` and attach serial console `virsh console lab-vm01`.
8. **Expected Behavior**: `lab-vm01` boots in <15s, receives a `192.168.122.x` IP, and has outbound NAT connectivity.
9. **Verification Commands**:
   - `virsh domstate lab-vm01` → `running`
   - `qemu-img info --backing-chain /var/lib/libvirt/images/lab-vm01.qcow2` → shows 2-file chain.
   - `ip link show master virbr0` → shows `vnet0` in `UP` state.
10. **Failure Scenarios (Fault Injection)**:
    - *Fault A*: `virsh destroy lab-vm01 && sudo mv /var/lib/libvirt/images/base.qcow2 /var/lib/libvirt/images/base.qcow2.bak && virsh start lab-vm01`. Observe error.
    - *Fault B*: `virsh net-destroy default` while VM is running or before start. Observe DHCP/interface failure.
11. **Systematic Troubleshooting Guide**:
    - For Fault A: Inspect `/var/log/libvirt/qemu/lab-vm01.log` (`Could not open backing file`), verify with `qemu-img info --backing-chain`, restore file or rebase.
    - For Fault B: Run `virsh net-list --all`, observe `default` is `inactive`, restore with `virsh net-start default`.
12. **Cleanup and Recovery**:
    ```bash
    virsh destroy lab-vm01 2>/dev/null; virsh undefine lab-vm01 --remove-all-storage
    ```
13. **Further Experiments**: Attach a second `virtio-blk` disk live with `virsh attach-disk`, create an external snapshot with `--disk-only`, and measure disk IOPS with `cache=none` vs `cache=writeback`.

---

## 15. Assessment

- **Level 1 (Recall)**: Explain the difference between a Type 1 and Type 2 hypervisor and identify the kernel module and character device used by KVM.
- **Level 2 (Comprehension)**: Trace how EPT/NPT translates GVA → GPA → HPA and why `vhost-net` outperforms emulated `e1000` NICs.
- **Level 3 (Application)**: Write a `qemu-img` command to create a 20 GiB `qcow2` overlay backed by `golden.qcow2`, and define a libvirt domain using `virt-xml-validate`.
- **Level 4 (Analysis)**: A VM fails to start with `Permission denied` on `/home/admin/disk.qcow2` even though the file is `0644`. Diagnose the exact cause across filesystem traversal, `libvirt-qemu`/`qemu` UID, and SELinux/AppArmor.
- **Level 5 (Architecture)**: Design a KVM host for latency-sensitive database VMs using NUMA pinning, 1 GiB hugepages, `virtio-scsi` with `io=native`, and OVS-DPDK `vhost-user` networking.

---

## 16. References

1. Linux Kernel Documentation — KVM API (`/dev/kvm` ioctls): `https://docs.kernel.org/virt/kvm/api.html`
2. libvirt Official Documentation — Domain XML Format & Architecture: `https://libvirt.org/formatdomain.html`
3. QEMU Official Documentation — Disk Images & `qemu-img`: `https://www.qemu.org/docs/master/system/images.html`
4. OASIS Virtual I/O Device (VIRTIO) Specification v1.2: `https://docs.oasis-open.org/virtio/virtio/v1.2/virtio-v1.2.html`
5. Popek, G. J., & Goldberg, R. P. (1974). *Formal Requirements for Virtualizable Third Generation Architectures*. Communications of the ACM, 17(7), 412–421.
6. Linux Man-Pages: `virsh(1)`, `qemu-img(1)`, `virt-install(1)`, `virt-host-validate(1)`.
