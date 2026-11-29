# Proxmox VE Lab Architecture & Virtual Infrastructure

This document defines the physical-to-virtual virtualization layer for **LKS 2026 Modul A (Linux Environment)**. Every virtual machine, network bridge, virtual NIC, and storage volume is engineered to mirror an enterprise multi-zone deployment on **Proxmox VE** (Debian-based Type 1 KVM/QEMU hypervisor).

---

## 1. Hypervisor Architecture: Proxmox VE (KVM/QEMU)

**Proxmox Virtual Environment (PVE)** operates as a **Type 1 (bare-metal) hypervisor**:
- **Kernel-based Virtual Machine (`kvm.ko` + `kvm_intel.ko` / `kvm_amd.ko`)**: Turns the Linux kernel into a hypervisor using hardware virtualization extensions (Intel VT-x / AMD-V and EPT/NPT) to execute guest CPU instructions directly on physical cores.
- **QEMU (`qemu-system-x86_64`)**: Runs in userspace per VM, emulating PCI buses, virtio devices, BIOS/UEFI (SeaBIOS/OVMF), and managing memory/device I/O.
- **`pve-manager` / `pvedaemon` / `qemu-server`**: Control plane (`qm` CLI, REST API on TCP `8006`) that translates `/etc/pve/qemu-server/<vmid>.conf` into QEMU command-line invocations and Linux networking primitives.

### RHEL 9 Parity Note
On RHEL 9 (AlmaLinux/Rocky Linux 9), the identical KVM/QEMU + `vhost-net` kernel datapath is managed via `libvirtd` / `virtqemud` (`virsh`, `virt-install`) and NetworkManager/Open vSwitch or Linux `bridge` interfaces (`nmcli`). The guest-to-host kernel packet path is identical.

---

## 2. Linux Bridges (`vmbr0`–`vmbr4`)

Proxmox VE implements Layer 2 virtual switches using standard Linux kernel bridges (`ip link type bridge`, configured in `/etc/network/interfaces`). Each security zone is isolated on its own bridge:

| Bridge | Security Zone | Subnet / CIDR | Physical Uplink | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| **`vmbr0`** | **MGMT** | `172.20.0.0/24` | Physical NIC (Mode 2) or Host-only (Mode 1) | Proxmox Web UI (`:8006`), SSH, and out-of-band VM management (`TCP 9000` / SSH). |
| **`vmbr1`** | **INT** | `10.0.1.0/24` | None (Internal VM-only bridge) | Corporate LAN hosting `int-mail` (`10.0.1.10`) and `client` (`10.0.1.50`), routed via `fw` (`10.0.1.1`). |
| **`vmbr2`** | **DMZ** | `10.0.2.0/24` | None (Internal VM-only bridge) | Demilitarized Zone hosting `web-lb` (`10.0.2.10`), `web-01` (`10.0.2.11`), and `web-02` (`10.0.2.12`), routed via `fw` (`10.0.2.1`). |
| **`vmbr3`** | **WAN** | `200.200.200.0/24` | None (Simulated WAN bridge) | Simulated public Internet segment connected to `fw` (`200.200.200.2`) and external test/WAN client (`200.200.200.50`). |
| **`vmbr4`** | **UPLINK / AUX** | Host-defined (e.g., `192.168.x.0/24` or DHCP) | Physical NIC (`enp*` / `eth*`) | Optional dedicated internet-facing NAT/routed uplink in **Deployment Mode 2** (keeps `vmbr0` MGMT and `vmbr3` simulated WAN cleanly separated). |

> [!WARNING]
> Do **not** attach physical NICs to `vmbr1`, `vmbr2`, or `vmbr3`. Because `200.200.200.0/24` is a simulated WAN block (not owned by your lab), leaking it onto a physical campus or corporate LAN can cause routing conflicts or spoofed-source drops.

---

## 3. Virtual NICs & Virtual Disks

### 3.1 Virtual NICs (`virtio-net-pci`)
- **Driver**: Always select **VirtIO (paravirtualized)** (`model=virtio`) in Proxmox rather than `e1000` or `rtl8139`.
- **Why**: `e1000` emulates a legacy Intel hardware register set in QEMU userspace, incurring heavy VM exits (`VMEXIT`) on every packet. `virtio_net` uses shared memory ring buffers (`vring`) between the guest kernel and host `vhost-net` kernel thread, bypassing QEMU userspace on the data path.
- **Guest Interface Naming**: Debian 12 with `virtio_net` names interfaces predictably as `ens18`, `ens19`, `ens20`, `ens21` (PCI slot-based via `systemd-udevd`) or `eth0`–`eth3` if `net.ifnames=0` is set.
- **Proxmox Firewall Note**: Leave the Proxmox per-NIC `firewall=0` checkbox **unchecked** on `fw`, `int-mail`, `web-*`, and `client` so that `nftables` inside `fw` is the sole authoritative firewall (avoiding hidden `fwbr`/`pve-firewall` drops).

### 3.2 Virtual Disks (`qcow2` vs `raw` vs `LVM-thin`)

| Format / Backend | Mechanism | Snapshots | Performance | Recommended Use in LKS 2026 |
| :--- | :--- | :--- | :--- | :--- |
| **`qcow2`** (on directory/NFS) | Sparse copy-on-write file format with metadata cluster lookup. | Native (`qm snapshot`) | Good (slight metadata overhead on random writes) | Ideal for file-backed Proxmox labs needing fast rollback before fault injection. |
| **`raw`** (on directory/ZFS) | Flat binary image or ZFS zvol (`raw` block mapping). | Only via underlying ZFS/LVM | Near-native | Best when Proxmox root uses ZFS (`local-zfs`). |
| **`LVM-thin`** (`local-lvm`) | Thin-provisioned block logical volumes in a `pve` volume group. | Native thin snapshots | Highest (direct block I/O, no filesystem layer) | **Default Proxmox VE installation** (`local-lvm`); recommended for production-like lab performance. |

- **Controller**: Use **VirtIO SCSI single** (`scsihw: virtio-scsi-single`) with **`iothread=1`** and **`discard=on`** (enables `fstrim` thin-reclamation).

---

## 4. Packet Path: Guest NIC to Physical NIC

Understanding the Linux kernel virtualization datapath is essential when debugging with `tcpdump` at the guest, host bridge, or physical wire level:

```
+-----------------------------------------------------------------------+
| Guest VM (e.g., web-01)                                               |
|  App -> Socket -> TCP/IP Stack -> virtio_net driver (ens18)           |
|                                        | (shared vring / kick)        |
+----------------------------------------|------------------------------+
                                         v
+-----------------------------------------------------------------------+
| Proxmox Host Kernel                                                   |
|  vhost-net kernel thread <---> tap<VMID>i<NIC> (e.g., tap103i0)       |
|                                        |                              |
|                                        v                              |
|                           Linux Bridge (vmbr2 - MAC learning table)   |
|                            /                        \                 |
|     (East-West / DMZ-to-DMZ)                         (If bridged)     |
|            v                                              v           |
|      tap102i0 (web-lb)                        Physical NIC (enp3s0)   |
+-----------------------------------------------------------------------+
```

```mermaid
flowchart LR
    G["Guest Socket & TCP/IP"] --> VN["virtio_net (ens18)"]
    VN -->|"vring shared memory"| VH["Host vhost-net"]
    VH --> TAP["Host TAP (tap103i0)"]
    TAP --> BR["Linux Bridge (vmbr2)"]
    BR -->|"Intra-zone"| PEER["Peer TAP (tap102i0)"]
    BR -->|"Uplinked bridge"| PHY["Physical NIC (enp3s0)"]
```

- **Troubleshooting Insight**: If `tcpdump -i ens18` inside `web-01` sees outbound packets, but `tcpdump -i ens18` inside `web-lb` does not, inspect `tap103i0` and `vmbr2` on the Proxmox host (`bridge fdb show br vmbr2`) to verify MAC learning and bridge port state (`UP`).

---

## 5. Exact 6-VM Topology Table

All 6 VMs run **Debian 12 (Bookworm)** minimal netinst (no GUI on servers; optional lightweight X11/XFCE or CLI+SSH+OpenVPN on `client`).

| VMID | Hostname | OS | vNIC 0 (`vmbr0` MGMT) | vNIC 1 (`vmbr1` INT) | vNIC 2 (`vmbr2` DMZ) | vNIC 3 (`vmbr3` WAN) | Default GW | Primary Services / Roles |
| :---: | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **100** | `fw` | Debian 12 | `172.20.0.10/24` | `10.0.1.1/24` | `10.0.2.1/24` | `200.200.200.2/24` | `200.200.200.1` (sim WAN) | IPv4 Router, `nftables` Firewall/NAT/DNAT, OpenVPN Server (`UDP 1194`, `tun0` `10.0.10.0/24`) |
| **101** | `int-mail` | Debian 12 | `172.20.0.11/24` | `10.0.1.10/24` | — | — | `10.0.1.1` | BIND9 DNS (`nusantara.id`), OpenLDAP (`dc=nusantara,dc=id`), Root CA, Postfix (`:587`), Dovecot (`:993`), Roundcube (`https://int-mail.nusantara.id`) |
| **102** | `web-lb` | Debian 12 | `172.20.0.12/24` | — | `10.0.2.10/24` | — | `10.0.2.1` | HAProxy Reverse Proxy (`:80` -> `:443` TLS termination, `via-proxy` header, LB to `web-01`/`web-02`) |
| **103** | `web-01` | Debian 12 | `172.20.0.13/24` | — | `10.0.2.11/24` | — | `10.0.2.1` | Nginx Web Backend (`:8080`) |
| **104** | `web-02` | Debian 12 | `172.20.0.14/24` | — | `10.0.2.12/24` | — | `10.0.2.1` | Nginx Web Backend (`:8080`); `ansible` DNS `A` record target (`10.0.2.12`) |
| **105** | `client` | Debian 12 | `172.20.0.15/24` | `10.0.1.50/24` | — | (`200.200.200.50/24`*) | `10.0.1.1` | User `boaz` (`sudo`), OpenVPN client profile, CA trust store (`ca.pem`), E2E test workstation |

*\*Note on `client` WAN testing*: During internal LAN tests (M01–M11, M14), `client` operates on `vmbr1` (`10.0.1.50/24`). To test external DNAT and OpenVPN (`UDP 1194`) from the simulated WAN without a 7th VM, temporarily move `client`'s data NIC to `vmbr3` (`200.200.200.50/24`, gw `200.200.200.2`) or attach a secondary test interface on `vmbr3` when executing M12/M15 WAN tests.

---

## 6. Deployment Modes & Security Consequences

### Mode 1: Fully Isolated Proxmox Lab (Recommended for Assessment)
- **Design**: `vmbr1`, `vmbr2`, and `vmbr3` have no physical NIC attached. Packages are installed from a local Debian 12 DVD/ISO (`apt-cdrom`) or an offline `apt-mirror` / `apt-cacher-ng` on `vmbr0`.
- **Advantages**: Zero external attack surface; impossible to leak `200.200.200.0/24` or lab-only credentials onto a real network; deterministic packet captures.

### Mode 2: Internet-Connected via NAT / Routed Physical NIC (For Initial Build)
- **Design**: Proxmox host connects to the internet via `vmbr4` (or `vmbr0` behind a trusted private lab router with masquerade NAT) solely to run `apt update && apt install` during VM provisioning. Once packages are installed, detach the internet gateway or disable forwarding to `vmbr1`–`vmbr3`.
- **Host NAT Example** (on Proxmox `/etc/network/interfaces` for an isolated build bridge `vmbr4`):
  ```text
  auto vmbr4
  iface vmbr4 inet static
      address 192.168.100.1/24
      bridge-ports none
      bridge-stp off
      bridge-fd 0
      post-up   echo 1 > /proc/sys/net/ipv4/ip_forward
      post-up   iptables -t nat -A POSTROUTING -s '192.168.100.0/24' -o eno1 -j MASQUERADE
      post-down iptables -t nat -D POSTROUTING -s '192.168.100.0/24' -o eno1 -j MASQUERADE
  ```

### Security Consequences: Management Plane Isolation
> [!CAUTION]
> **NEVER expose `MGMT` (`172.20.0.0/24` / `vmbr0`) to the public Internet.**
> - `vmbr0` carries the Proxmox VE Web UI (`TCP 8006`), hypervisor `root` SSH, and out-of-band VM management (`TCP 9000` / SSH).
> - Exposing `MGMT` allows attackers to bypass `fw`'s `nftables` perimeter entirely, compromise the hypervisor kernel, and read VM memory/disks.
> - In production and in this lab, `MGMT` must remain strictly segregated from `WAN` (`vmbr3`) and `DMZ` (`vmbr2`), accessible only from a dedicated admin jump host or local physical console.

---

## 7. Minimum vs. Recommended Resource Plan

### Per-VM Resource Allocation

| VM | Minimum (vCPU / RAM / Disk) | Recommended (vCPU / RAM / Disk) | Rationale |
| :--- | :--- | :--- | :--- |
| `fw` | 1 vCPU / 512 MB / 8 GB | 2 vCPU / 1 GB / 16 GB | Kernel routing, `nftables` conntrack, OpenVPN crypto |
| `int-mail` | 2 vCPU / 2 GB / 16 GB | 2 vCPU / 4 GB / 32 GB | Runs BIND9, OpenLDAP, Postfix, Dovecot, PHP-FPM, Roundcube, DB |
| `web-lb` | 1 vCPU / 512 MB / 8 GB | 2 vCPU / 1 GB / 16 GB | HAProxy TLS termination & connection pooling |
| `web-01` | 1 vCPU / 512 MB / 8 GB | 1 vCPU / 1 GB / 16 GB | Nginx worker processes |
| `web-02` | 1 vCPU / 512 MB / 8 GB | 1 vCPU / 1 GB / 16 GB | Nginx worker processes + Ansible target |
| `client` | 1 vCPU / 1 GB / 12 GB | 2 vCPU / 2 GB / 20 GB | OpenVPN client, CLI tools, optional lightweight browser |

### Total Proxmox Host Hardware Requirement

| Tier | Physical CPU | Physical RAM | Storage | Notes |
| :--- | :--- | :--- | :--- | :--- |
| **Minimum** | 4 cores / 8 threads (VT-x/AMD-V) | 8 GB | 80 GB SSD/NVMe | Tight memory; requires KSM (`ksmtuned`) and minimal swap usage. |
| **Recommended** | 6+ cores / 12+ threads | 16 GB | 150 GB+ NVMe (LVM-thin / ZFS) | Leaves ~4–6 GB RAM for Proxmox host, ZFS ARC/pagecache, and snapshots. |
