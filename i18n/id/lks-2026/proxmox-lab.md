---
i18n:
  source: lks-2026/proxmox-lab.md
  source_hash: 106d1584c2db
  status: translated
---

# Arsitektur Lab Proxmox VE & Infrastruktur Virtual

Dokumen ini mendefinisikan lapisan virtualisasi fisik-ke-virtual untuk **LKS 2026 Modul A (Lingkungan Linux)**. Setiap mesin virtual, jembatan jaringan, NIC virtual, dan volume penyimpanan dirancang untuk mencerminkan penerapan multi-zona perusahaan di **Proxmox VE** (hypervisor KVM/QEMU Tipe 1 berbasis Debian).

---

## 1. Arsitektur Hypervisor: Proxmox VE (KVM/QEMU)

**Proxmox Virtual Environment (PVE)** beroperasi sebagai **Hypervisor Tipe 1 (bare-metal)**:
- **Mesin Virtual berbasis Kernel (`kvm.ko` + `kvm_intel.ko` / `kvm_amd.ko`)**: Mengubah kernel Linux menjadi hypervisor menggunakan ekstensi virtualisasi perangkat keras (Intel VT-x / AMD-V dan EPT/NPT) untuk menjalankan instruksi CPU tamu langsung pada inti fisik.
- **QEMU (`qemu-system-x86_64`)**: Berjalan di ruang pengguna per VM, meniru bus PCI, perangkat virtio, BIOS/UEFI (SeaBIOS/OVMF), dan mengelola memori/I/O perangkat.
- **`pve-manager` / `pvedaemon` / `qemu-server`**: Bidang kontrol (`qm` CLI, REST API pada TCP `8006`) yang menerjemahkan `/etc/pve/qemu-server/<vmid>.conf` menjadi pemanggilan baris perintah QEMU dan primitif jaringan Linux.

### Catatan Paritas RHEL 9
Pada RHEL 9 (AlmaLinux/Rocky Linux 9), jalur data kernel KVM/QEMU + `vhost-net` yang identik dikelola melalui antarmuka `libvirtd` / `virtqemud` (`virsh`, `virt-install`) dan NetworkManager/Open vSwitch atau Linux `bridge` (`nmcli`). Jalur paket kernel guest-to-host identik.

---

## 2. Jembatan Linux (`vmbr0`–`vmbr4`)

Proxmox VE mengimplementasikan sakelar virtual Lapisan 2 menggunakan jembatan kernel Linux standar (`ip link type bridge`, dikonfigurasi dalam `/etc/network/interfaces`). Setiap zona keamanan diisolasi di jembatannya sendiri:

| Jembatan | Zona Keamanan | Subnet / CIDR | Tautan Fisik | Tujuan |
| :--- | :--- | :--- | :--- | :--- |
| **`vmbr0`** | **LINKUP** | `192.168.100.22/24` (GW `192.168.100.1`) | NIC Fisik (`enp1s0`) | Proxmox Web UI (`:8006`), hypervisor SSH, dan NAT/uplink internet yang dirutekan opsional untuk `apt` selama pembuatan awal. |
| **`vmbr1`** (`INT-MGMT`) | **MGMT** | `172.20.0.0/24` (Tuan Rumah: `172.20.0.1/24`) | Tidak ada (jembatan khusus VM internal) | Manajemen VM out-of-band & penilaian TCP `9000` (`fw` `.12`, `int-mail` `.11`, `web-lb` `.13`, `web-01` `.14`, `web-02` `.15`, `client` `.16`). |
| **`vmbr2`** (`NET-WAN`) | **WAN** | `200.200.200.0/24` (Tuan Rumah: `200.200.200.1/24`) | Tidak ada (Simulasi jembatan WAN) | Simulasi segmen Internet publik yang terhubung ke `fw` (`200.200.200.254/24`) dan `client` (`200.200.200.100/24`). |
| **`vmbr3`** (`NET-INT`) | **INT** | `10.0.1.0/24` (Tanpa IP host) | Tidak ada (jembatan khusus VM internal) | Hosting LAN perusahaan internal `int-mail` (`10.0.1.10/24`), dirutekan melalui `fw` (`10.0.1.254/24`). |
| **`vmbr4`** (`NET-DMZ`) | **DMZ** | `10.0.2.0/24` (Tanpa IP host) | Tidak ada (jembatan khusus VM internal) | Zona Demiliterisasi yang menampung `web-lb` (`10.0.2.10/24`), `web-01` (`10.0.2.11/24`), dan `web-02` (`10.0.2.12/24`), dirutekan melalui `fw` (`10.0.2.254/24`). |

> [!PERINGATAN]
> Jangan **jangan** melampirkan NIC fisik ke `vmbr1`, `vmbr2`, `vmbr3`, atau `vmbr4`. Karena `200.200.200.0/24` (`vmbr2`) adalah blok WAN yang disimulasikan (bukan milik lab Anda), membocorkannya ke kampus fisik atau LAN perusahaan dapat menyebabkan konflik perutean atau penurunan sumber palsu.

---

## 3. NIC Virtual & Disk Virtual

### 3.1 NIC Virtual (`virtio-net-pci`)
- **Driver**: Selalu pilih **VirtIO (paravirtualized)** (`model=virtio`) di Proxmox, bukan `e1000` atau `rtl8139`.
- **Mengapa**: `e1000` mengemulasi register perangkat keras Intel lama yang diatur di ruang pengguna QEMU, menyebabkan keluarnya VM dalam jumlah besar (`VMEXIT`) pada setiap paket. `virtio_net` menggunakan buffer cincin memori bersama (`vring`) antara kernel tamu dan thread kernel host `vhost-net`, melewati ruang pengguna QEMU di jalur data.
- **Penamaan Antarmuka Tamu**: Debian 12 dengan nama antarmuka `virtio_net` yang dapat diprediksi sebagai `ens18`, `ens19`, `ens20`, `ens21` (berbasis slot PCI melalui `systemd-udevd`) atau `eth0`–`eth3` jika `net.ifnames=0` disetel.
- **Catatan Firewall Proxmox**: Biarkan kotak centang Proxmox per-NIC `firewall=0` **tidak dicentang** pada `fw`, `int-mail`, `web-*`, dan `client` sehingga `nftables` di dalam `fw` adalah satu-satunya firewall yang otoritatif (hindari tetesan `fwbr`/`pve-firewall` tersembunyi).

### 3.2 Disk Virtual (`qcow2` vs `raw` vs `LVM-thin`)

| Format / Latar Belakang | Mekanisme | Jepretan | Kinerja | Rekomendasi Penggunaan pada LKS 2026 |
| :--- | :--- | :--- | :--- | :--- |
| **`qcow2`** (di direktori/NFS) | Format file copy-on-write yang jarang dengan pencarian cluster metadata. | Asli (`qm snapshot`) | Bagus (sedikit overhead metadata pada penulisan acak) | Ideal untuk laboratorium Proxmox yang didukung file yang memerlukan rollback cepat sebelum injeksi kesalahan. |
| **`raw`** (di direktori/ZFS) | Gambar biner datar atau ZFS zvol (pemetaan blok `raw`). | Hanya melalui ZFS/LVM | Hampir asli | Paling baik jika root Proxmox menggunakan ZFS (`local-zfs`). |
| **`LVM-thin`** (`local-lvm`) | Volume logika blok dengan ketentuan tipis dalam grup volume `pve`. | Snapshot tipis asli | Tertinggi (I/O blok langsung, tanpa lapisan sistem file) | **Instalasi Proxmox VE bawaan** (`local-lvm`); direkomendasikan untuk kinerja laboratorium seperti produksi. |

- **Pengontrol**: Gunakan **VirtIO SCSI tunggal** (`scsihw: virtio-scsi-single`) dengan **`iothread=1`** dan **`discard=on`** (mengaktifkan reklamasi tipis `fstrim`).

---

## 4. Jalur Paket: NIC Tamu ke NIC Fisik

Memahami jalur data virtualisasi kernel Linux sangat penting saat melakukan debug dengan `tcpdump` di tingkat tamu, jembatan host, atau kabel fisik:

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
|                           Linux Bridge (vmbr4 - MAC learning table)   |
|                            /                        \                 |
|     (East-West / DMZ-to-DMZ)                         (If bridged)     |
|            v                                              v           |
|      tap102i0 (web-lb)                        Physical NIC (enp1s0)   |
+-----------------------------------------------------------------------+
```

```mermaid
flowchart LR
    G["Guest Socket & TCP/IP"] --> VN["virtio_net (ens18)"]
    VN -->|"vring shared memory"| VH["Host vhost-net"]
    VH --> TAP["Host TAP (tap103i0)"]
    TAP --> BR["Linux Bridge (vmbr4)"]
    BR -->|"Intra-zone"| PEER["Peer TAP (tap102i0)"]
    BR -->|"Uplinked bridge (vmbr0)"| PHY["Physical NIC (enp1s0)"]
```


- **Wawasan Pemecahan Masalah**: Jika `tcpdump -i ens18` di dalam `web-01` melihat paket keluar, namun `tcpdump -i ens18` di dalam `web-lb` tidak, periksa `tap103i0` dan `vmbr4` di host Proxmox (`bridge fdb show br vmbr4`) untuk memverifikasi pembelajaran MAC dan status port jembatan (`UP`).

---

## 5. Tabel Topologi 6-VM yang Tepat

Keenam VM menjalankan **Debian 12 (Kutu Buku)** netinst minimal (tidak ada GUI di server; X11/XFCE ringan opsional atau CLI+SSH+OpenVPN di `client`).

| VMID | Nama host | sistem operasi | `vmbr1` (`INT-MGMT`) | `vmbr2` (`NET-WAN`) | `vmbr3` (`NET-INT`) | `vmbr4` (`NET-DMZ`) | GW bawaan | Layanan / Peran Utama |
| :---: | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **100** | `fw` | Debian 12 | `172.20.0.12/24` | `200.200.200.254/24` | `10.0.1.254/24` | `10.0.2.254/24` | `200.200.200.1` (sim WAN) | Router IPv4, Firewall/NAT/DNAT `nftables`, Server OpenVPN (`UDP 1194`, `tun0` `10.0.10.0/24`) |
| **101** | `int-mail` | Debian 12 | `172.20.0.11/24` | — | `10.0.1.10/24` | — | `10.0.1.254` | BIND9 DNS (`nusantara.id`), OpenLDAP (`dc=nusantara,dc=id`), Root CA, Postfix (`:587`), Dovecot (`:993`), Roundcube (`https://int-mail.nusantara.id`) |
| **102** | `web-lb` | Debian 12 | `172.20.0.13/24` | — | — | `10.0.2.10/24` | `10.0.2.254` | HAProxy Reverse Proxy (`:80` -> `:443` penghentian TLS, header `via-proxy`, LB ke `web-01`/`web-02`) |
| **103** | `web-01` | Debian 12 | `172.20.0.14/24` | — | — | `10.0.2.11/24` | `10.0.2.254` | Bagian Belakang Web Nginx (`:8080`) |
| **104** | `web-02` | Debian 12 | `172.20.0.15/24` | — | — | `10.0.2.12/24` | `10.0.2.254` | Bagian Belakang Web Nginx (`:8080`); `ansible` Target rekaman DNS `A` (`10.0.2.12`) |
| **105** | `client` (`client.nusantara.id`) | Debian 12 | `172.20.0.16/24` | `200.200.200.100/24` | — | — | `200.200.200.254` | Pengguna `boaz` (`sudo`), profil klien OpenVPN, toko kepercayaan CA (`ca.pem`), stasiun kerja uji E2E |

*Catatan tentang penempatan WAN `client.nusantara.id`*: `client` berada di `vmbr2` (`NET-WAN`, `200.200.200.100/24`, gateway default `200.200.200.254`) sehingga berfungsi sebagai workstation eksternal/jarak jauh untuk menguji DNAT, HTTPS eksternal, dan OpenVPN (`UDP 1194`) di seluruh `fw` tanpa memerlukan VM ke-7, dengan tetap mempertahankan akses manajemen out-of-band di `vmbr1` (`172.20.0.16/24`).

---

## 6. Mode Penerapan & Konsekuensi Keamanan

### Mode 1: Lab Proxmox Terisolasi Sepenuhnya (Direkomendasikan untuk Penilaian)
- **Desain**: `vmbr1`, `vmbr2`, `vmbr3`, dan `vmbr4` tidak memiliki NIC fisik yang terpasang. Paket diinstal dari DVD/ISO Debian 12 lokal (`apt-cdrom`) atau `apt-mirror` / `apt-cacher-ng` offline di `vmbr1`.
- **Kelebihan**: Tidak ada permukaan serangan eksternal; tidak mungkin membocorkan kredensial `200.200.200.0/24` atau laboratorium saja ke jaringan nyata; pengambilan paket deterministik.

### Mode 2: Terhubung ke Internet melalui NAT / NIC Fisik yang Dirutekan (Untuk Pembuatan Awal)
- **Desain**: Host Proxmox terhubung ke internet melalui `vmbr0` (`enp1s0`, `192.168.100.22/24`, Gateway `192.168.100.1`) semata-mata untuk menjalankan `apt update && apt install` selama penyediaan VM (misalnya, melalui NAT penyamaran sementara dari `vmbr1` `172.20.0.0/24` keluar `vmbr0`). Setelah paket diinstal, hapus aturan penyamaran NAT atau nonaktifkan penerusan sehingga `vmbr1`–`vmbr4` tetap terisolasi.
- **Contoh Uplink Host & NAT Sementara** (di Proxmox `/etc/network/interfaces`):
  ```teks
  vmbr0 otomatis
  iface vmbr0 inet statis
      alamat 192.168.100.22/24
      gerbang 192.168.100.1
      port jembatan enp1s0
      jembatan-stp mati
      jembatan-fd 0

vmbr1 otomatis
  iface vmbr1 inet statis
      alamat 172.20.0.1/24
      jembatan-pelabuhan tidak ada
      jembatan-stp mati
      jembatan-fd 0
      # NAT sementara opsional hanya untuk penyediaan apt awal:
      post-up echo 1 > /proc/sys/net/ipv4/ip_forward
      iptables pasca-up -t nat -A POSTROUTING -s '172.20.0.0/24' -o vmbr0 -j MASQUERADE
      iptables pasca-turun -t nat -D POSTROUTING -s '172.20.0.0/24' -o vmbr0 -j MASQUERADE
  ```

### Konsekuensi Keamanan: Isolasi Bidang Manajemen
> [!PERHATIAN]
> **JANGAN PERNAH mengekspos `INT-MGMT` (`172.20.0.0/24` / `vmbr1`) atau uplink host Proxmox (`vmbr0`) ke jaringan yang tidak tepercaya.**
> - `vmbr0` (`192.168.100.22/24`) mengusung Proxmox VE Web UI (`TCP 8006`) dan hypervisor `root` SSH, sedangkan `vmbr1` (`172.20.0.0/24`) menjalankan manajemen VM out-of-band dan penilaian TCP `9000`.
> - Mengekspos `MGMT` memungkinkan penyerang untuk melewati seluruh perimeter `nftables` `nftables`, menyusupi kernel hypervisor, dan membaca memori/disk VM.
> - Dalam produksi dan di lab ini, `MGMT` (`vmbr1`) harus tetap dipisahkan secara ketat dari `WAN` (`vmbr2`), `INT` (`vmbr3`), dan `DMZ` (`vmbr4`), hanya dapat diakses dari a host lompat admin khusus atau konsol fisik lokal.

---

## 7. Paket Sumber Daya Minimum vs. yang Direkomendasikan

### Alokasi Sumber Daya Per-VM

| VM | Minimum (vCPU/RAM/Disk) | Direkomendasikan (vCPU/RAM/Disk) | Dasar Pemikiran |
| :--- | :--- | :--- | :--- |
| `fw` | 1 vCPU / 512 MB / 8 GB | 2 vCPU / 1GB / 16GB | Perutean kernel, koneksi `nftables`, kripto OpenVPN |
| `int-mail` | 2 vCPU / 2GB / 16GB | 2 vCPU / 4GB / 32GB | Menjalankan BIND9, OpenLDAP, Postfix, Dovecot, PHP-FPM, Roundcube, DB |
| `web-lb` | 1 vCPU / 512 MB / 8 GB | 2 vCPU / 1GB / 16GB | Pengakhiran HAProxy TLS & pengumpulan koneksi |
| `web-01` | 1 vCPU / 512 MB / 8 GB | 1 vCPU / 1GB / 16GB | Proses pekerja Nginx |
| `web-02` | 1 vCPU / 512 MB / 8 GB | 1 vCPU / 1GB / 16GB | Proses pekerja Nginx + Target yang memungkinkan |
| `client` | 1 vCPU / 1GB / 12GB | 2 vCPU / 2GB / 20GB | Klien OpenVPN, alat CLI, browser ringan opsional |

### Total Persyaratan Perangkat Keras Host Proxmox

| Tingkat | CPU Fisik | RAM Fisik | Penyimpanan | Catatan |
| :--- | :--- | :--- | :--- | :--- |
| **Minimal** | 4 core / 8 thread (VT-x/AMD-V) | 8GB | SSD/NVMe 80 GB | Memori yang ketat; membutuhkan KSM (`ksmtuned`) dan penggunaan swap minimal. |
| **Direkomendasikan** | 6+ core / 12+ thread | 16GB | 150 GB+ NVMe (setipis LVM / ZFS) | Meninggalkan ~4–6 GB RAM untuk host Proxmox, ZFS ARC/pagecache, dan snapshot. |
