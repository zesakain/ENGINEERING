# H1: Hardware Virtualization, KVM Hypervisor Internals, and Libvirt Management

**Domain:** H — Virtualization, Container Runtimes & Kubernetes  
**Status:** Complete  
**Prerequisites:** Linux architecture (`b1`), process lifecycle (`b2`), storage management (`c2`).

---

## 1. The Engineering Challenge: Bare-Metal Multiplexing and Hypervisor Virtualization

Modern datacenter workloads cannot afford to dedicate raw physical server hardware to single applications. Running a lightweight DNS resolver or internal web portal directly on a 64-core, 256 GiB RAM server wastes over 90% of compute and power capacity. To solve this, hypervisors partition physical compute resources into isolated **Virtual Machines (VMs)**, each executing its own independent guest operating system kernel.

In the Linux ecosystem, the premier enterprise virtualization technology is **KVM (Kernel-based Virtual Machine)**. Unlike type-2 desktop hypervisors that run purely in userspace, KVM turns the Linux kernel into a **Type-1 bare-metal hypervisor** using CPU hardware extensions (Intel VT-x / AMD-V). KVM executes guest CPU instructions directly on the physical processor at native speeds, while **QEMU (Quick Emulator)** provides userspace device emulation (PCI buses, serial consoles, virtio virtual NICs, and block controllers). Managing these complex QEMU command lines manually is error-prone; administrators use **libvirt** to define VMs declaratively as XML domain specifications.

Our operational mission in this lesson:
- Audit and initialize KVM hardware virtualization extensions on Debian 12 server `10.0.1.10`.
- Install and configure the `libvirt` daemon and `virsh` administrative CLI.
- Construct a dedicated storage pool and NAT/bridged virtual network (`virbr0`).
- Author a production-grade XML domain definition for an enterprise guest VM.
- Provision, boot, and inspect the VM lifecycle via `virsh`.
- Inject virtualization faults (CPU VT-x missing, disk format mismatch, bridge carrier loss), diagnose them, and remediate them.

---

## 2. Step 1: Audit CPU Virtualization Extensions and Install KVM/Libvirt

Log in to the server `10.0.1.10` and verify hardware CPU virtualization support:

```bash
egrep -c '(vmx|svm)' /proc/cpuinfo
```

### Understand the hardware audit command

- `/proc/cpuinfo`: Virtual kernel pseudo-file enumerating processor flags and capabilities.
- `vmx`: Intel Virtual Machine Extensions (VT-x).
- `svm`: AMD Secure Virtual Machine (AMD-V).
- If the output count is greater than `0`, hardware-assisted virtualization is supported by the physical CPU. If `0`, virtualization is either unsupported or disabled in the motherboard BIOS/UEFI.

Now install KVM, QEMU, and libvirt packages:

```bash
sudo apt-get update && sudo apt-get install -y qemu-kvm libvirt-daemon-system libvirt-clients bridge-utils virtinst libguestfs-tools
```

### Understand the packages installed

- `qemu-kvm`: QEMU emulator built with direct KVM kernel acceleration support.
- `libvirt-daemon-system`: The systemd service files and daemon (`libvirtd`) managing VM lifecycle, storage pools, and virtual switches.
- `libvirt-clients`: Command-line management clients, principally `virsh`.
- `bridge-utils`: Tools to inspect Linux software bridges (`brctl`).
- `virtinst`: CLI provisioning helpers (`virt-install`, `virt-clone`).
- `libguestfs-tools`: Offline virtual machine disk inspection and modification utilities (`guestfish`).

Ensure the `libvirtd` service is running and enabled on boot:

```bash
sudo systemctl enable --now libvirtd
sudo systemctl is-active libvirtd
```

Verify KVM kernel modules are loaded:

```bash
lsmod | grep kvm
```

Expected output:
```
kvm_intel             368640  0
kvm                  1052672  1 kvm_intel
irqbypass              16384  1 kvm
```

---

## 3. Step 2: Configure Virtual Storage Pools and Networks (/etc/libvirt/qemu/networks/default.xml)

Libvirt abstracts physical storage and networking into modular XML definitions.

Inspect the default virtual network:

```bash
sudo virsh net-dumpxml default
```

If inactive, start and enable the default virtual NAT network:

```bash
sudo virsh net-start default || true
sudo virsh net-autostart default
sudo virsh net-list --all
```

Expected output:
```
 Name      State    Autostart   Persistent
--------------------------------------------
 default   active   yes         yes
```

Inspect the kernel bridge interface created by libvirt:

```bash
ip addr show dev virbr0
```

`virbr0` is an internal Linux software bridge configured with IP `192.168.122.1/24`. Libvirt automatically configures `dnsmasq` to serve DHCP and DNS to guests attached to this bridge, and inserts `iptables`/`nftables` rules to NAT outbound guest traffic to the physical network.

Now create a dedicated directory-backed storage pool at `/var/lib/libvirt/images/production-pool`:

```bash
sudo mkdir -p /var/lib/libvirt/images/production-pool
sudo virsh pool-define-as production-pool dir --target /var/lib/libvirt/images/production-pool
sudo virsh pool-build production-pool
sudo virsh pool-start production-pool
sudo virsh pool-autostart production-pool
sudo virsh pool-list
```

---

## 4. Step 3: Create a Fast Copy-On-Write QCOW2 Disk Volume

Raw disk formats allocate every byte immediately. In production, KVM uses **QCOW2 (QEMU Copy-On-Write version 2)**:
- Thin-provisioned (only consumes physical disk space as data is written).
- Supports internal snapshots.
- Supports zlib/zstd transparent compression.

Create a 10 GiB QCOW2 disk for our guest VM `guest-web01`:

```bash
sudo qemu-img create -f qcow2 /var/lib/libvirt/images/production-pool/guest-web01.qcow2 10G
```

Inspect the disk metadata:

```bash
qemu-img info /var/lib/libvirt/images/production-pool/guest-web01.qcow2
```

Expected output:
```
image: /var/lib/libvirt/images/production-pool/guest-web01.qcow2
file format: qcow2
virtual size: 10 GiB (10737418240 bytes)
disk size: 196 KiB
cluster_size: 65536
Format specific information:
    compat: 1.1
    compression type: zlib
```
Notice that while the virtual size is 10 GiB, actual physical disk usage is only 196 KiB!

---

## 5. Step 4: Author the Libvirt Domain XML Specification (/etc/libvirt/qemu/guest-web01.xml)

Libvirt domains are declared in structured XML. Create a minimal, high-performance production definition using paravirtualized `virtio` drivers:

```bash
sudo tee /etc/libvirt/qemu/guest-web01.xml << 'EOF' > /dev/null
<domain type='kvm'>
  <name>guest-web01</name>
  <uuid>d7a6e111-2222-3333-4444-555566667777</uuid>
  <memory unit='KiB'>2097152</memory>
  <currentMemory unit='KiB'>2097152</currentMemory>
  <vcpu placement='static'>2</vcpu>
  <os>
    <type arch='x86_64' machine='q35'>hvm</type>
    <boot dev='hd'/>
  </os>
  <features>
    <acpi/>
    <apic/>
  </features>
  <cpu mode='host-passthrough' check='none'/>
  <clock offset='utc'/>
  <on_poweroff>destroy</on_poweroff>
  <on_reboot>restart</on_reboot>
  <on_crash>destroy</on_crash>
  <devices>
    <emulator>/usr/bin/qemu-system-x86_64</emulator>
    <!-- Paravirtualized VirtIO Storage Controller -->
    <disk type='file' device='disk'>
      <driver name='qemu' type='qcow2' cache='none' io='native'/>
      <source file='/var/lib/libvirt/images/production-pool/guest-web01.qcow2'/>
      <target dev='vda' bus='virtio'/>
      <address type='pci' domain='0x0000' bus='0x04' slot='0x00' function='0x0'/>
    </disk>
    <!-- Paravirtualized VirtIO Network Adapter -->
    <interface type='network'>
      <mac address='52:54:00:11:22:33'/>
      <source network='default'/>
      <model type='virtio'/>
      <address type='pci' domain='0x0000' bus='0x01' slot='0x00' function='0x0'/>
    </interface>
    <!-- Serial and Console for Headless Management -->
    <serial type='pty'>
      <target type='isa-serial' port='0'>
        <model name='isa-serial'/>
      </target>
    </serial>
    <console type='pty'>
      <target type='serial' port='0'/>
    </console>
    <graphics type='vnc' port='-1' autoport='yes' listen='127.0.0.1'/>
  </devices>
</domain>
EOF
```

### Understand what you just configured line by line

- `<domain type='kvm'>`: Enables direct hardware-accelerated KVM virtualization rather than software emulation (`type='qemu'`).
- `<memory unit='KiB'>2097152</memory>`: Allocates exactly 2 GiB (2,097,152 KiB) of RAM to the guest.
- `<vcpu placement='static'>2</vcpu>`: Assigns 2 virtual CPU cores mapped to physical host threads.
- `<cpu mode='host-passthrough'/>`: Exposes the exact host CPU model, instruction set extensions (AVX2, AES-NI), and cache topology directly into the guest VM without CPU feature masking.
- `<disk type='file' device='disk'>`:
  - `driver name='qemu' type='qcow2'`: Declares QEMU handles the QCOW2 image format.
  - `cache='none' io='native'`: **Crucial Performance Tuning:** Bypasses host page cache and uses Linux kernel Asynchronous I/O (`io_submit()`), delivering direct block storage speeds without double-buffering latency.
  - `target dev='vda' bus='virtio'`: Uses the paravirtualized `virtio-blk` driver. Instead of emulating a slow IDE/SATA controller, the guest kernel communicates directly with QEMU via shared-memory ring buffers.
- `<interface type='network'>`:
  - `model type='virtio'`: Paravirtualized `virtio-net` network card capable of multi-gigabit throughput.
  - `source network='default'`: Bridges the guest to `virbr0`.
- `<serial type='pty'>` and `<console type='pty'>`: Creates a pseudo-terminal mapping. Allows administrators to connect directly to the guest login prompt over the command line via `virsh console guest-web01` without requiring graphical desktop clients.
- `<graphics type='vnc' listen='127.0.0.1'/>`: Spawns a local VNC server listening exclusively on loopback for emergency graphical access via SSH port forwarding.

---

## 6. Step 5: Define, Boot, and Manage Domain Lifecycle via virsh

Register the XML domain definition into libvirt:

```bash
sudo virsh define /etc/libvirt/qemu/guest-web01.xml
```

Start the virtual machine:

```bash
sudo virsh start guest-web01
```

Verify active domain state:

```bash
sudo virsh list --all
```

Expected output:
```
 Id   Name           State
------------------------------
 1    guest-web01    running
```

Inspect real-time CPU and memory allocation metrics:

```bash
sudo virsh dominfo guest-web01
```

Expected output:
```
Id:             1
Name:           guest-web01
UUID:           d7a6e111-2222-3333-4444-555566667777
OS Type:        hvm
State:          running
CPU(s):         2
Max memory:     2097152 KiB
Used memory:    2097152 KiB
Persistent:     yes
Autostart:      no
```

Query the active QEMU process on the host:

```bash
ps aux | grep "[q]emu-system-x86_64"
```

Notice that from the host Linux kernel's perspective, a virtual machine is simply a standard Linux process (`qemu-system-x86_64`) running threads for each vCPU!

---

## 7. Step 6: Break It, Diagnose It, Fix It (Failure Engineering)

---

### Failure Scenario 1: Disk Format Mismatch Blocks Domain Startup

**The Injected Fault:**  
An engineer converts a disk to `raw` format, but the domain XML still specifies `type='qcow2'`:

```bash
sudo qemu-img convert -O raw /var/lib/libvirt/images/production-pool/guest-web01.qcow2 /var/lib/libvirt/images/production-pool/guest-web01.raw
sudo sed -i 's|guest-web01.qcow2|guest-web01.raw|' /etc/libvirt/qemu/guest-web01.xml
sudo virsh define /etc/libvirt/qemu/guest-web01.xml
sudo virsh destroy guest-web01 || true
sudo virsh start guest-web01
```

**The Observable Symptom:**  
The domain fails to boot or reports disk format corruption:

```
error: Failed to start domain 'guest-web01'
error: internal error: process exited while connecting to monitor: qemu-system-x86_64: -blockdev ...: Image is not in qcow2 format
```

**The Diagnostic Procedure:**  
1. Inspect the true underlying format of the image using `qemu-img info`:
   ```bash
   qemu-img info /var/lib/libvirt/images/production-pool/guest-web01.raw
   ```
   Output: `file format: raw`.
2. Notice the XML configuration declared `driver type='qcow2'`. QEMU checks magic bytes at offset 0 (`QFI\xfb`). Because raw disks lack this header, QEMU safely refuses to boot.

**The Fix:**  
Edit the domain XML to match the actual disk driver type (`type='raw'`):

```bash
sudo virsh edit guest-web01
```
Change `<driver name='qemu' type='qcow2'.../>` to `<driver name='qemu' type='raw'.../>`. Start domain:

```bash
sudo virsh start guest-web01
```
Output: `Domain 'guest-web01' started`.

---

### Failure Scenario 2: Bridge Interface Down Causes Network Initialization Failure

**The Injected Fault:**  
An administrator shuts down the `default` virtual network:

```bash
sudo virsh net-destroy default
sudo virsh start guest-web01
```

**The Observable Symptom:**  
Domain startup halts with network interface error:

```
error: Failed to start domain 'guest-web01'
error: Cannot get interface MTU on 'virbr0': No such device
```

**The Diagnostic Procedure:**  
1. Check the status of virtual networks:
   ```bash
   sudo virsh net-list --all
   ```
   Output: `default inactive`.
2. Inspect the host interface table:
   ```bash
   ip link show dev virbr0
   ```
   Output confirms `virbr0` is missing from the kernel network stack.

**The Fix:**  
Restart the virtual network and re-enable autostart:

```bash
sudo virsh net-start default
sudo virsh net-autostart default
sudo virsh start guest-web01
```

---

## 8. Practical Mastery Challenge & Acceptance Criteria

Write an automated VM snapshot and state verification script `/usr/local/bin/vm-snapshot-manager.sh`:

1. **Requirements:**
   - Accepts VM name as `$1` and snapshot name as `$2`.
   - Checks if the domain is defined in `libvirt`.
   - Creates an external, crash-consistent QCOW2 live snapshot using `virsh snapshot-create-as`.
   - Lists all active snapshots for the VM.
   - Logs operations to `/var/log/vm-snapshots.log`.
   - Exit with status `0` on success.

### Script Implementation

```bash
sudo nano /usr/local/bin/vm-snapshot-manager.sh
```

Put this script into the file:

```bash
#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 2 ]; then
    echo "Usage: $0 <vm-name> <snapshot-name>" >&2
    exit 1
fi

VM_NAME="$1"
SNAP_NAME="$2"
LOG_FILE="/var/log/vm-snapshots.log"

echo "[$(date)] Requesting snapshot '${SNAP_NAME}' for domain '${VM_NAME}'..." >> "$LOG_FILE"

# Verify domain exists
if ! virsh dominfo "$VM_NAME" >/dev/null 2>&1; then
    echo "[ERROR] Domain '$VM_NAME' does not exist in libvirt!" >&2
    exit 1
fi

# Create snapshot
virsh snapshot-create-as \
    --domain "$VM_NAME" \
    --name "$SNAP_NAME" \
    --description "Automated operational snapshot taken on $(date)" \
    --disk-only \
    --atomic

echo "[$(date)] Successfully created snapshot '${SNAP_NAME}' for '${VM_NAME}'" >> "$LOG_FILE"

echo "Current snapshots for $VM_NAME:"
virsh snapshot-list "$VM_NAME"
exit 0
```

Make the script executable:

```bash
sudo chmod 750 /usr/local/bin/vm-snapshot-manager.sh
```

Execute and test the snapshot manager:

```bash
sudo /usr/local/bin/vm-snapshot-manager.sh guest-web01 snap-initial && echo "Exit code: $?"
cat /var/log/vm-snapshots.log
```

Expected output:
```
Current snapshots for guest-web01:
 Name           Creation Time               State
------------------------------------------------------------
 snap-initial   2026-11-30 ...              disk-snapshot

Exit code: 0
```
Virtual machine storage and domain lifecycle management are fully verified.
