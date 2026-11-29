# Laboratory Environment Setup Guide

This guide establishes the reproducible virtualization, containerization, and kernel-networking infrastructure required for all Systems Engineering Academy (SEA) laboratories (`lab-01` through `lab-12`). Every lab is designed to run on a single Linux host (bare-metal or nested-virtualization-capable VM) without cloud dependencies.

---

## 1. Architecture Overview

SEA laboratories use three isolation tiers depending on what layer of the stack is being exercised:

| Tier | Technology | Use Cases | Isolation Boundary |
| :--- | :--- | :--- | :--- |
| **Tier 1: Full System VMs** | KVM / QEMU + `libvirt` | Storage/RAID/LVM, `systemd` boot recovery, `nftables` multi-NIC routing, DNS/PKI/LDAP/Mail servers | Separate kernel, virtual block devices, virtual NICs |
| **Tier 2: Kernel Network Namespaces** | `ip netns`, `veth`, Linux `bridge`, 802.1Q VLANs | Routing, switching, VLANs, `tcpdump`, firewalling, fast topology spin-up | Shared kernel; isolated network stack (interfaces, routes, sockets, netfilter) |
| **Tier 3: OCI Containers** | Podman (rootless/rootful) or Docker | Stateless/stateful service isolation, multi-node Ansible targets, web/reverse-proxy labs | Shared kernel; isolated PID, mount, UTS, IPC, user, and network namespaces + cgroups v2 |

```mermaid
flowchart TB
    Host["Linux Host Kernel (x86_64 / aarch64)"]
    Host --> KVM["Tier 1: KVM/QEMU + libvirt VMs\n(qcow2 overlays, virtio-blk, virtio-net)"]
    Host --> NetNS["Tier 2: ip netns + veth + Linux Bridge\n(802.1Q VLANs, nftables, tcpdump)"]
    Host --> OCI["Tier 3: Podman / Docker OCI Containers\n(cgroups v2, overlayfs, slirp4netns/netavark)"]
    KVM --- Bridges["virbr0 / br-lab0 (libvirt / Linux Bridge)"]
    NetNS --- Bridges
```

---

## 2. Host Prerequisites & Hardware Virtualization Verification

### 2.1 Minimum Host Specifications

- **CPU**: 4+ cores with hardware virtualization (`VT-x` / `AMD-V` / ARMv8 Virtualization Extensions)
- **RAM**: 16 GB minimum (8 GB usable for lightweight namespace/container labs; 16–32 GB for multi-VM labs)
- **Disk**: 60 GB free space on SSD/NVMe (using thin-provisioned `qcow2` backing images)
- **OS**: Debian 12 (Bookworm), Ubuntu 24.04 LTS (Noble), Rocky Linux 9 / AlmaLinux 9, or RHEL 9

### 2.2 Verify Hardware Virtualization and Kernel Modules

```bash
# 1. Check CPU virtualization flags (must return > 0)
grep -Ec '(vmx|svm)' /proc/cpuinfo

# 2. Check KVM device node and kernel modules
ls -l /dev/kvm
lsmod | grep -E 'kvm|vhost_net'

# 3. Verify cgroups v2 (unified hierarchy)
stat -fc %T /sys/fs/cgroup/
# Expected output: cgroup2fs
```

If `/dev/kvm` is missing on a VM host, enable nested virtualization on the hypervisor:

```bash
# Intel (on bare-metal hypervisor)
cat /sys/module/kvm_intel/parameters/nested
# Expected: Y or 1. If N:
echo "options kvm_intel nested=1" | sudo tee /etc/modprobe.d/kvm-nested.conf

# AMD (on bare-metal hypervisor)
cat /sys/module/kvm_amd/parameters/nested
```

---

## 3. Tier 1: KVM / QEMU + libvirt Setup

### 3.1 Package Installation

#### Debian 12 / Ubuntu 24.04

```bash
sudo apt-get update
sudo apt-get install -y \
  qemu-kvm \
  libvirt-daemon-system \
  libvirt-clients \
  bridge-utils \
  virtinst \
  virt-viewer \
  cloud-image-utils \
  ovmf \
  swtpm \
  jq
```

#### RHEL 9 / Rocky Linux 9 / AlmaLinux 9

```bash
sudo dnf install -y \
  qemu-kvm \
  libvirt \
  libvirt-client \
  virt-install \
  virt-viewer \
  cloud-utils \
  edk2-ovmf \
  swtpm \
  jq
```

> [!NOTE]
> On RHEL-family systems, `cloud-image-utils` is provided as `cloud-utils` (or `genisoimage` / `mkisofs` for cloud-init ISO generation). If `cloud-localds` is unavailable, use `xorriso -as mkisofs -output seed.iso -volid cidata -joliet -rock user-data meta-data`.

### 3.2 Service Enablement and User Permissions

```bash
# Enable and start libvirtd (or modular sockets on RHEL 9 / Debian 12+)
sudo systemctl enable --now libvirtd

# Add current user to libvirt and kvm groups
sudo usermod -aG libvirt,kvm "$USER"

# Apply group membership in current shell (or re-login)
newgrp libvirt

# Verify non-root virsh connectivity
virsh -c qemu:///system list --all
```

### 3.3 Storage Pool Configuration

Create a dedicated directory-backed storage pool for SEA lab images so base images and per-lab overlays stay organized:

```bash
sudo mkdir -p /var/lib/libvirt/images/sea-base
sudo mkdir -p /var/lib/libvirt/images/sea-labs

# Define and start the default pool if not present
virsh -c qemu:///system pool-info default >/dev/null 2>&1 || {
  virsh -c qemu:///system pool-define-as default dir --target /var/lib/libvirt/images
  virsh -c qemu:///system pool-build default
  virsh -c qemu:///system pool-autostart default
  virsh -c qemu:///system pool-start default
}
```

### 3.4 Isolated Virtual Networks (`libvirt`)

In addition to `default` (NAT on `192.168.122.0/24`), define an isolated lab network (`sea-isolated`) without DHCP so VMs can test static addressing, custom DHCP, DNS, and routing without host interference:

```bash
cat <<'EOF' > /tmp/sea-isolated.xml
<network>
  <name>sea-isolated</name>
  <forward mode='none'/>
  <bridge name='virbr-sea0' stp='on' delay='0'/>
</network>
EOF

virsh -c qemu:///system net-define /tmp/sea-isolated.xml
virsh -c qemu:///system net-autostart sea-isolated
virsh -c qemu:///system net-start sea-isolated
virsh -c qemu:///system net-list --all
```

---

## 4. Reproducible VM Provisioning (Cloud-Init + Backing Images)

Never manually click through an OS installer for every lab VM. Instead, download an official cloud image once as a read-only **backing file**, and spawn disposable `qcow2` copy-on-write overlays per lab.

### 4.1 Download Official Base Cloud Images

```bash
cd /var/lib/libvirt/images/sea-base

# Debian 12 (Bookworm) genericcloud amd64
sudo curl -fLO https://cloud.debian.org/images/cloud/bookworm/latest/debian-12-genericcloud-amd64.qcow2

# Rocky Linux 9 GenericCloud x86_64
sudo curl -fLO https://dl.rockylinux.org/pub/rocky/9/images/x86_64/Rocky-9-GenericCloud-Base.latest.x86_64.qcow2

# Protect base images from accidental writes
sudo chmod 444 /var/lib/libvirt/images/sea-base/*.qcow2
```

### 4.2 Provision a VM from a Backing Image + Cloud-Init

Create a reusable provisioning helper (`sea-vm-create.sh`):

```bash
#!/usr/bin/env bash
set -euo pipefail

VM_NAME="${1:?Usage: $0 <vm-name> <base-image> [ram-mb] [vcpus]}"
BASE_IMG="${2:?Provide path to base qcow2 image}"
RAM_MB="${3:-2048}"
VCPUS="${4:-2}"

LAB_DIR="/var/lib/libvirt/images/sea-labs/${VM_NAME}"
sudo mkdir -p "${LAB_DIR}"

# 1. Create copy-on-write overlay disk (20G virtual size)
sudo qemu-img create -f qcow2 -F qcow2 -b "${BASE_IMG}" "${LAB_DIR}/root.qcow2" 20G

# 2. Generate cloud-init seed ISO (adjust SSH key path as needed)
SSH_PUBKEY="$(cat ~/.ssh/id_ed25519.pub 2>/dev/null || cat ~/.ssh/id_rsa.pub)"

cat <<EOF | sudo tee "${LAB_DIR}/meta-data" >/dev/null
instance-id: ${VM_NAME}
local-hostname: ${VM_NAME}
EOF

cat <<EOF | sudo tee "${LAB_DIR}/user-data" >/dev/null
#cloud-config
users:
  - name: engineer
    sudo: ALL=(ALL) NOPASSWD:ALL
    groups: users, admin
    shell: /bin/bash
    ssh_authorized_keys:
      - ${SSH_PUBKEY}
chpasswd:
  list: |
    engineer:sea-lab-pass
  expire: false
ssh_pwauth: true
package_update: false
EOF

sudo cloud-localds "${LAB_DIR}/seed.iso" "${LAB_DIR}/user-data" "${LAB_DIR}/meta-data"

# 3. Define and boot VM
virt-install \
  --connect qemu:///system \
  --name "${VM_NAME}" \
  --memory "${RAM_MB}" \
  --vcpus "${VCPUS}" \
  --disk path="${LAB_DIR}/root.qcow2",format=qcow2,bus=virtio \
  --disk path="${LAB_DIR}/seed.iso",device=cdrom \
  --os-variant debian12 \
  --network network=default,model=virtio \
  --graphics none \
  --console pty,target_type=serial \
  --import \
  --noautoconsole
```

---

## 5. Snapshot and Reset Workflows

### 5.1 Internal `libvirt` Snapshots (Baseline Before Fault Injection)

Always take a clean snapshot immediately after completing the initial lab build and before injecting faults:

```bash
# Take a named snapshot
virsh -c qemu:///system snapshot-create-as \
  --domain lab-node1 \
  --name clean-baseline \
  --description "Verified post-provisioning state before fault injection"

# List snapshots
virsh -c qemu:///system snapshot-list lab-node1

# Revert to clean state after troubleshooting or botched experiment
virsh -c qemu:///system snapshot-revert lab-node1 --snapshotname clean-baseline

# Delete snapshot when finished
virsh -c qemu:///system snapshot-delete lab-node1 --snapshotname clean-baseline
```

### 5.2 Complete VM Teardown

```bash
virsh -c qemu:///system destroy lab-node1 2>/dev/null || true
virsh -c qemu:///system undefine lab-node1 --remove-all-storage --snapshots-metadata
sudo rm -rf /var/lib/libvirt/images/sea-labs/lab-node1
```

---

## 6. Tier 2: Linux Network Namespaces, `veth`, Bridges, and VLANs

Network namespaces (`ip netns`) let you build multi-router, multi-VLAN topologies in milliseconds using a single Linux kernel.

### 6.1 Core Building Blocks

- **`ip netns add <ns>`**: Creates a persistent named network namespace bind-mounted at `/run/netns/<ns>`.
- **`ip link add <veth-a> type veth peer name <veth-b>`**: Creates a virtual Ethernet cable; frames entering `<veth-a>` exit `<veth-b>` immediately.
- **`ip link add br0 type bridge`**: Creates a kernel L2 learning switch (`bridge` module).
- **802.1Q VLANs**: Either via VLAN subinterfaces (`ip link add link eth0 name eth0.10 type vlan id 10`) or VLAN-aware Linux bridges (`vlan_filtering 1`).

### 6.2 Quick Smoke Test (Two Namespaces + Bridge)

```bash
# Create bridge and two namespaces
sudo ip link add br-test type bridge
sudo ip link set br-test up
sudo ip netns add ns1
sudo ip netns add ns2

# Create veth pairs
sudo ip link add veth1 type veth peer name br-veth1
sudo ip link add veth2 type veth peer name br-veth2

# Attach one end to namespaces, the other to bridge
sudo ip link set veth1 netns ns1
sudo ip link set veth2 netns ns2
sudo ip link set br-veth1 master br-test up
sudo ip link set br-veth2 master br-test up

# Configure IPs inside namespaces
sudo ip -n ns1 link set lo up
sudo ip -n ns1 addr add 10.99.0.1/24 dev veth1
sudo ip -n ns1 link set veth1 up

sudo ip -n ns2 link set lo up
sudo ip -n ns2 addr add 10.99.0.2/24 dev veth2
sudo ip -n ns2 link set veth2 up

# Verify L2/L3 connectivity
sudo ip netns exec ns1 ping -c 3 10.99.0.2

# Cleanup
sudo ip netns del ns1
sudo ip netns del ns2
sudo ip link del br-test
```

> [!WARNING]
> If `docker` or `ufw` is active on the host, `net.bridge.bridge-nf-call-iptables` may cause host firewall rules to drop forwarded frames across Linux bridges. Check `sysctl net.bridge.bridge-nf-call-iptables` and ensure your lab bridge traffic is permitted or isolated inside namespaces.

---

## 7. Tier 3: OCI Containers (Podman / Docker)

### 7.1 Podman Installation (Recommended for Rootless & Systemd Integration)

```bash
# Debian 12 / Ubuntu 24.04
sudo apt-get install -y podman podman-compose uidmap slirp4netns

# RHEL 9 / Rocky 9
sudo dnf install -y podman podman-compose

# Verify rootless user namespaces
podman info --format '{{.Host.Security.Rootless}}'
# Expected: true
```

### 7.2 Docker Engine Notes

If using Docker Engine (`docker-ce`), note that Docker modifies the host `FORWARD` chain policy to `DROP` via `iptables`/`nftables` (`DOCKER-USER` chain). When running KVM/libvirt or `ip netns` labs on the same host, keep Docker stopped or explicitly inspect `nft list ruleset` if bridged traffic unexpectedly drops.

---

## 8. Host Verification Checklist

Run this verification block before starting `lab-01`:

```bash
echo "=== Virtualization ==="
egrep -c '(vmx|svm)' /proc/cpuinfo
virsh -c qemu:///system version --daemon

echo "=== Networking Tools ==="
command -v ip nft tcpdump dig openssl

echo "=== Storage & Container Tools ==="
command -v qemu-img lvs mdadm podman
```

All commands must resolve cleanly and `virsh` must report both client and daemon versions without permission errors.
