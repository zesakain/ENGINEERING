---
i18n:
  source: laboratories/environment/lab-environment-setup.md
  source_hash: 5e5b8f7c40c1
  status: translated
---

# Panduan Pengaturan Lingkungan Laboratorium

Panduan ini menetapkan infrastruktur virtualisasi, containerisasi, dan jaringan kernel yang dapat direproduksi yang diperlukan untuk semua laboratorium Systems Engineering Academy (SEA) (`lab-01` hingga `lab-12`). Setiap lab dirancang untuk berjalan pada satu host Linux (VM bare-metal atau berkemampuan virtualisasi bersarang) tanpa ketergantungan cloud.

---

## 1. Ikhtisar Arsitektur

Laboratorium SEA menggunakan tiga tingkatan isolasi tergantung pada lapisan tumpukan yang digunakan:

| Tingkat | Teknologi | Kasus Penggunaan | Batas Isolasi |
| :--- | :--- | :--- | :--- |
| **Tingkat 1: VM Sistem Lengkap** | KVM / QEMU + `libvirt` | Penyimpanan/RAID/LVM, pemulihan boot `systemd`, perutean multi-NIC `nftables`, server DNS/PKI/LDAP/Mail | Kernel terpisah, perangkat blok virtual, NIC virtual |
| **Tingkat 2: Namespace Jaringan Kernel** | `ip netns`, `veth`, Linux `bridge`, 802.1Q VLAN | Perutean, peralihan, VLAN, `tcpdump`, firewall, spin-up topologi cepat | Kernel bersama; tumpukan jaringan terisolasi (antarmuka, rute, soket, netfilter) |
| **Tingkat 3: Kontainer OCI** | Podman (tanpa root/rootful) atau Docker | Isolasi layanan stateless/stateful, target multi-node yang memungkinkan, laboratorium web/proxy terbalik | Kernel bersama; PID terisolasi, mount, UTS, IPC, pengguna, dan namespace jaringan + cgroups v2 |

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

## 2. Prasyarat Host & Verifikasi Virtualisasi Perangkat Keras

### 2.1 Spesifikasi Host Minimum

- **CPU**: 4+ inti dengan virtualisasi perangkat keras (Ekstensi Virtualisasi `VT-x` / `AMD-V` / ARMv8)
- **RAM**: minimum 16 GB (8 GB dapat digunakan untuk lab namespace/kontainer ringan; 16–32 GB untuk lab multi-VM)
- **Disk**: Ruang kosong 60 GB pada SSD/NVMe (menggunakan image pendukung `qcow2` yang disediakan secara tipis)
- **OS**: Debian 12 (Kutu Buku), Ubuntu 24.04 LTS (Noble), Rocky Linux 9 / AlmaLinux 9, atau RHEL 9

### 2.2 Verifikasi Virtualisasi Perangkat Keras dan Modul Kernel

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


Jika `/dev/kvm` tidak ada di host VM, aktifkan virtualisasi bertingkat di hypervisor:

```bash
# Intel (on bare-metal hypervisor)
cat /sys/module/kvm_intel/parameters/nested
# Expected: Y or 1. If N:
echo "options kvm_intel nested=1" | sudo tee /etc/modprobe.d/kvm-nested.conf

# AMD (on bare-metal hypervisor)
cat /sys/module/kvm_amd/parameters/nested
```


---

## 3. Tingkat 1: Pengaturan KVM / QEMU + libvirt

### 3.1 Instalasi Paket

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


> [!CATATAN]
> Pada sistem keluarga RHEL, `cloud-image-utils` disediakan sebagai `cloud-utils` (atau `genisoimage` / `mkisofs` untuk pembuatan ISO cloud-init). Jika `cloud-localds` tidak tersedia, gunakan `xorriso -as mkisofs -output seed.iso -volid cidata -joliet -rock user-data meta-data`.

### 3.2 Pengaktifan Layanan dan Izin Pengguna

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


### 3.3 Konfigurasi Kumpulan Penyimpanan

Buat kumpulan penyimpanan khusus yang didukung direktori untuk gambar lab SEA sehingga gambar dasar dan overlay per lab tetap teratur:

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


### 3.4 Jaringan Virtual Terisolasi (`libvirt`)

Selain `default` (NAT pada `192.168.122.0/24`), tentukan jaringan lab terisolasi (`sea-isolated`) tanpa DHCP sehingga VM dapat menguji pengalamatan statis, DHCP kustom, DNS, dan perutean tanpa gangguan host:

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

## 4. Penyediaan VM yang Dapat Direproduksi (Cloud-Init + Gambar Cadangan)

Jangan pernah mengklik secara manual penginstal OS untuk setiap VM lab. Sebagai gantinya, unduh image cloud resmi satu kali sebagai **file cadangan** yang hanya dapat dibaca, dan buat overlay copy-on-write `qcow2` sekali pakai per lab.

### 4.1 Unduh Gambar Cloud Basis Resmi

```bash
cd /var/lib/libvirt/images/sea-base

# Debian 12 (Bookworm) genericcloud amd64
sudo curl -fLO https://cloud.debian.org/images/cloud/bookworm/latest/debian-12-genericcloud-amd64.qcow2

# Rocky Linux 9 GenericCloud x86_64
sudo curl -fLO https://dl.rockylinux.org/pub/rocky/9/images/x86_64/Rocky-9-GenericCloud-Base.latest.x86_64.qcow2

# Protect base images from accidental writes
sudo chmod 444 /var/lib/libvirt/images/sea-base/*.qcow2
```


### 4.2 Menyediakan VM dari Backing Image + Cloud-Init

Buat pembantu penyediaan yang dapat digunakan kembali (`sea-vm-create.sh`):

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

## 5. Snapshot dan Reset Alur Kerja

### 5.1 Snapshot `libvirt` Internal (Dasar Sebelum Injeksi Kesalahan)

Selalu ambil snapshot bersih segera setelah menyelesaikan pembuatan lab awal dan sebelum memasukkan kesalahan:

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


### 5.2 Selesaikan Pembongkaran VM

```bash
virsh -c qemu:///system destroy lab-node1 2>/dev/null || true
virsh -c qemu:///system undefine lab-node1 --remove-all-storage --snapshots-metadata
sudo rm -rf /var/lib/libvirt/images/sea-labs/lab-node1
```


---

## 6. Tingkat 2: Namespace Jaringan Linux, `veth`, Bridge, dan VLAN

Namespace jaringan (`ip netns`) memungkinkan Anda membangun topologi multi-router dan multi-VLAN dalam hitungan milidetik menggunakan satu kernel Linux.

### 6.1 Blok Penyusun Inti

- **`ip netns add <ns>`**: Membuat namespace jaringan bernama persisten yang dipasang di `/run/netns/<ns>`.
- **`ip link add <veth-a> type veth peer name <veth-b>`**: Membuat kabel Ethernet virtual; frame memasuki `<veth-a>` segera keluar dari `<veth-b>`.
- **`ip link add br0 type bridge`**: Membuat saklar pembelajaran kernel L2 (modul `bridge`).
- **VLAN 802.1Q**: Baik melalui subantarmuka VLAN (`ip link add link eth0 name eth0.10 type vlan id 10`) atau jembatan Linux yang mendukung VLAN (`vlan_filtering 1`).

### 6.2 Tes Asap Cepat (Dua Namespace + Bridge)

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


> [!PERINGATAN]
> Jika `docker` atau `ufw` aktif di host, `net.bridge.bridge-nf-call-iptables` dapat menyebabkan aturan firewall host menghapus frame yang diteruskan di jembatan Linux. Periksa `sysctl net.bridge.bridge-nf-call-iptables` dan pastikan lalu lintas jembatan lab Anda diizinkan atau diisolasi di dalam namespace.

---

## 7. Tingkat 3: Kontainer OCI (Podman / Docker)

### 7.1 Instalasi Podman (Direkomendasikan untuk Integrasi Rootless & Systemd)

```bash
# Debian 12 / Ubuntu 24.04
sudo apt-get install -y podman podman-compose uidmap slirp4netns

# RHEL 9 / Rocky 9
sudo dnf install -y podman podman-compose

# Verify rootless user namespaces
podman info --format '{{.Host.Security.Rootless}}'
# Expected: true
```


### 7.2 Catatan Mesin Docker

Jika menggunakan Mesin Docker (`docker-ce`), perhatikan bahwa Docker mengubah kebijakan rantai host `FORWARD` menjadi `DROP` melalui `iptables`/`nftables` (rantai `DOCKER-USER`). Saat menjalankan lab KVM/libvirt atau `ip netns` di host yang sama, tetap hentikan Docker atau periksa `nft list ruleset` secara eksplisit jika lalu lintas yang dijembatani tiba-tiba turun.

---

## 8. Daftar Periksa Verifikasi Host

Jalankan blok verifikasi ini sebelum memulai `lab-01`:

```bash
echo "=== Virtualization ==="
egrep -c '(vmx|svm)' /proc/cpuinfo
virsh -c qemu:///system version --daemon

echo "=== Networking Tools ==="
command -v ip nft tcpdump dig openssl

echo "=== Storage & Container Tools ==="
command -v qemu-img lvs mdadm podman
```


Semua perintah harus diselesaikan dengan bersih dan `virsh` harus melaporkan versi klien dan daemon tanpa kesalahan izin.
