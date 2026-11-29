---
i18n:
  source: laboratories/experiments/lab-03-network-namespaces-routing-vlans.md
  source_hash: e941058c3151
  status: translated
---

# Lab 03: Namespace Jaringan, Perutean, dan VLAN 802.1Q

## 1. Tujuan

Membangun jaringan virtual multi-subnet, tersegmentasi VLAN pada satu kernel Linux menggunakan `ip netns`, pasangan `veth`, Linux `bridge` yang mendukung VLAN, dan namespace "router-on-a-stick" 802.1Q; verifikasi penerusan L2/L3 dengan `tcpdump` (mengamati tag 802.1Q di trunk); dan mendiagnosis kesalahan subnet-mask dan gerbang yang hilang.

---

## 2. Pengetahuan yang Dibutuhkan

- OSI Layers 2 dan 3 (frame Ethernet, pembelajaran MAC, ARP, subnet CIDR IPv4, perutean pencocokan awalan terpanjang)
- Penandaan VLAN IEEE 802.1Q (tag 4-byte, TPID `0x8100`, VID 1–4094, akses vs. port trunk)
-Linux `iproute2` (`ip link`, `ip addr`, `ip route`, `ip netns`, `bridge vlan`)

---

## 3. Prasyarat

- Menyelesaikan [Pengaturan Lingkungan Lab](../environment/lab-environment-setup.md)
- Host Linux atau VM dengan modul kernel `iproute2`, `tcpdump`, dan `bridge` (modul `8021q` dimuat)
- Hak istimewa Root / `sudo`

```bash
# Load 8021q module if not built-in
sudo modprobe 8021q
```


---

## 4. Lingkungan

- **Platform**: Namespace Jaringan Kernel Tingkat 2 (`ip netns`) di host Linux atau VM lab
- **Alat**: `ip`, `bridge`, `tcpdump`, `ping`, `arping` (opsional)

---

## 5. Topologi Jaringan dan Sistem

```mermaid
flowchart LR
    H1["ns: host-a\nVLAN 10 Access\n10.10.10.10/24"] ---|veth-a| BR["Linux Bridge: br-sea\n(vlan_filtering 1)"]
    H2["ns: host-b\nVLAN 20 Access\n10.10.20.10/24"] ---|veth-b| BR
    BR ---|Trunk: VLAN 10, 20 tagged| RTR["ns: router\nveth-rtr.10: 10.10.10.1/24\nveth-rtr.20: 10.10.20.1/24\nip_forward=1"]
```


---

## 6. Rencana Pengalamatan dan Penamaan IP

| Ruang Nama / Jembatan | Antarmuka | VLAN / Modus | Alamat IPv4 | Gerbang Bawaan |
| :--- | :--- | :--- | :--- | :--- |
| `host-a` | `eth0` (`veth-a`) | Akses VLAN 10 (tanpa tanda) | `10.10.10.10/24` | `10.10.10.1` |
| `host-b` | `eth0` (`veth-b`) | Akses VLAN 20 (tanpa tag) | `10.10.20.10/24` | `10.10.20.1` |
| `br-sea` | `br-a`, `br-b`, `br-rtr` | `vlan_filtering 1` | Hanya L2 (tanpa IP) | T/A |
| `router` | `eth0` (`veth-rtr`) | Batang (VLAN 10, 20) | T/A | T/A |
| `router` | `eth0.10` | 802.1Q VID 10 | `10.10.10.1/24` | T/A |
| `router` | `eth0.20` | 802.1Q VID 20 | `10.10.20.1/24` | T/A |

---

## 7. Status Sistem Awal

1. Tidak ada namespace `host-a`, `host-b`, atau `router` (`ip netns list` tidak menampilkannya).
2. Jembatan `br-sea` tidak ada.

---

## 8. Tugas Implementasi

### Tugas 1: Membuat Namespace, Pasangan `veth`, dan VLAN-Aware Bridge

```bash
# 1. Create namespaces
sudo ip netns add host-a
sudo ip netns add host-b
sudo ip netns add router

# 2. Create VLAN-aware Linux bridge
sudo ip link add br-sea type bridge vlan_filtering 1
sudo ip link set br-sea up

# 3. Create veth pairs
sudo ip link add veth-a type veth peer name br-a
sudo ip link add veth-b type veth peer name br-b
sudo ip link add veth-rtr type veth peer name br-rtr

# 4. Move namespace ends and rename to eth0 inside each namespace
sudo ip link set veth-a netns host-a
sudo ip -n host-a link set veth-a name eth0

sudo ip link set veth-b netns host-b
sudo ip -n host-b link set veth-b name eth0

sudo ip link set veth-rtr netns router
sudo ip -n router link set veth-rtr name eth0

# 5. Attach bridge ends and bring up
sudo ip link set br-a master br-sea up
sudo ip link set br-b master br-sea up
sudo ip link set br-rtr master br-sea up
```


### Tugas 2: Konfigurasikan Akses dan Port Batang di `br-sea`

```bash
# Remove default PVID 1 from lab ports and assign explicit VLANs
sudo bridge vlan del dev br-a vid 1
sudo bridge vlan add dev br-a vid 10 pvid untagged

sudo bridge vlan del dev br-b vid 1
sudo bridge vlan add dev br-b vid 20 pvid untagged

sudo bridge vlan del dev br-rtr vid 1
sudo bridge vlan add dev br-rtr vid 10
sudo bridge vlan add dev br-rtr vid 20

# Inspect bridge VLAN table
bridge vlan show
```


### Tugas 3: Konfigurasikan Pengalamatan IP Host dan Router-on-a-Stick

```bash
# Host A (VLAN 10)
sudo ip -n host-a link set lo up
sudo ip -n host-a link set eth0 up
sudo ip -n host-a addr add 10.10.10.10/24 dev eth0
sudo ip -n host-a route add default via 10.10.10.1

# Host B (VLAN 20)
sudo ip -n host-b link set lo up
sudo ip -n host-b link set eth0 up
sudo ip -n host-b addr add 10.10.20.10/24 dev eth0
sudo ip -n host-b route add default via 10.10.20.1

# Router (802.1Q subinterfaces + IPv4 forwarding)
sudo ip -n router link set lo up
sudo ip -n router link set eth0 up
sudo ip -n router link add link eth0 name eth0.10 type vlan id 10
sudo ip -n router link add link eth0 name eth0.20 type vlan id 20
sudo ip -n router addr add 10.10.10.1/24 dev eth0.10
sudo ip -n router addr add 10.10.20.1/24 dev eth0.20
sudo ip -n router link set eth0.10 up
sudo ip -n router link set eth0.20 up
sudo ip netns exec router sysctl -w net.ipv4.ip_forward=1
```


---

## 9. Perilaku yang Diharapkan

1. `host-a` (`10.10.10.10`) dapat melakukan ping ke `host-b` (`10.10.20.10`) melalui `router` (`10.10.10.1` → `10.10.20.1`).
2. `tcpdump` di `br-rtr` (atau `router` `eth0`) menampilkan **802.1Q bingkai yang diberi tag** (`vlan 10` saat masuk, `vlan 20` saat keluar), sedangkan `tcpdump` di `host-a` `eth0` menampilkan bingkai Ethernet **tanpa tanda**.
3. Menghapus `ip_forward=1` atau VLAN 20 dari `br-rtr` akan segera menghentikan perutean antar-VLAN.

---

## 10. Prosedur Verifikasi

```bash
# 1. Inter-VLAN ping
sudo ip netns exec host-a ping -c 4 10.10.20.10

# 2. Capture 802.1Q tagged frames on the trunk port
sudo ip netns exec router tcpdump -i eth0 -e -n -c 4 icmp &
sudo ip netns exec host-a ping -c 2 10.10.20.10
# Expected tcpdump output includes: "ethertype 802.1Q (0x8100), length 102: vlan 10, p 0, ethertype IPv4"

# 3. Inspect routing tables and ARP/neighbor caches
sudo ip -n host-a route
sudo ip -n router route
sudo ip -n router neigh
sudo bridge fdb show br br-sea | grep -E 'br-a|br-b|br-rtr'
```


---

## 11. Skenario Kegagalan yang Disengaja

### Skenario Kegagalan A: Subnet Mask Salah di `host-a`

1. Ganti `10.10.10.10/24` pada `host-a` dengan `10.10.10.10/16`:
   ``` pesta
   sudo ip -n host-a addr ganti 10.10.10.10/16 dev eth0
   ```
2. Coba `sudo ip netns exec host-a ping -c 2 10.10.20.10`.
3. **Gejala**: `Destination Host Unreachable` (batas waktu ARP). Mengapa? Karena `/16` membuat `host-a` percaya bahwa `10.10.20.10` adalah **on-link** di `10.10.0.0/16`, sehingga mengirimkan permintaan ARP untuk `10.10.20.10` langsung di VLAN 10 alih-alih mengirim paket ke gateway `10.10.10.1`.

### Skenario Kegagalan B: Gerbang Default Hilang di `host-b`

1. Pulihkan `host-a` ke `/24`, lalu hapus rute default `host-b`:
   ``` pesta
   sudo ip -n host-a addr ganti 10.10.10.10/24 dev eth0
   sudo ip -n host-rute tambahkan default melalui 10.10.10.1
   sudo ip -n host-b rute del default
   ```
2. Ping `10.10.20.10` dari `host-a` sambil menjalankan `tcpdump -i eth0 -n icmp` di `host-b`.
3. **Gejala**: `host-b` menerima Permintaan Gema ICMP dari `10.10.10.10`, tetapi mengirimkan **tidak ada Balasan Gema** karena `ip route get 10.10.10.10` di dalam `host-b` gagal dengan `RTNETLINK answers: Network is unreachable`.

---

## 12. Pemecahan masalah

Ikuti verifikasi OSI + jalur kernel dari bawah ke atas:

1. **L1/L2 Link & VLAN**: `ip -n <ns> link show` (centang `UP`, `LOWER_UP`), `bridge vlan show`, `bridge fdb show`.
2. **Resolusi L2**: `ip -n <ns> neigh show` (periksa `REACHABLE` vs `INCOMPLETE`/`FAILED`).
3. **L3 Addressing & Routing Decision**: `ip -n <ns> route get <target-ip>` — segera menunjukkan apakah kernel memilih `dev eth0` (on-link) atau `via <gateway>`.
4. **Forwarding & Host Firewall**: `ip netns exec router sysctl net.ipv4.ip_forward` dan `sudo sysctl net.bridge.bridge-nf-call-iptables` (jika `1` ada di host, host `nftables`/`iptables` dapat menghapus frame yang dijembatani).
5. **Pengambilan Paket**: `tcpdump -i <iface> -e -n` di sumber, trunk, dan tujuan untuk mengisolasi tempat paket dijatuhkan.

---

## 13. Bersihkan dan Reset

```bash
sudo ip netns del host-a
sudo ip netns del host-b
sudo ip netns del router
sudo ip link del br-sea
```


---

## 14. Tantangan Penyuluhan

1. **Interaksi Firewall Jembatan Sisi Host**: Aktifkan `net.bridge.bridge-nf-call-iptables=1` pada host, amati apakah aturan `FORWARD` host memengaruhi `br-sea`, dan pahami mengapa `br_netfilter` berperilaku seperti itu.
2. **IPv6 Dual-Stack**: Tetapkan `fd00:10::/64` (VLAN 10) dan `fd00:20::/64` (VLAN 20), aktifkan `net.ipv6.conf.all.forwarding=1` di `router`, dan verifikasi `ping -6`.
3. **Perutean Asimetris**: Tambahkan namespace router kedua yang terhubung ke kedua VLAN dan amati pengalihan ICMP atau jalur kembali asimetris dengan `tcpdump`.
