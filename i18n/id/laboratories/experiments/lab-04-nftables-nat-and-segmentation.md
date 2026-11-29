---
i18n:
  source: laboratories/experiments/lab-04-nftables-nat-and-segmentation.md
  source_hash: decb167321c9
  status: translated
---

# Lab 04: nftables Firewall, NAT, dan Segmentasi Zona

## 1. Tujuan

Merancang dan mengimplementasikan firewall perimeter 4 zona stateful (`WAN`, `DMZ`, `LAN`, `MGMT`) menggunakan `nftables` di dalam topologi multi-namespace; konfigurasikan SNAT (masquerade) untuk lalu lintas `LAN` keluar dan DNAT (penerusan port) untuk lalu lintas `WAN` masuk → `DMZ` HTTP/HTTPS; periksa status Netfilter `conntrack`; dan mendiagnosis kesalahan pemesanan aturan yang disengaja dan ICMPv6 Neighbor Discovery.

---

## 2. Pengetahuan yang Dibutuhkan

- Kait Netfilter (`prerouting`, `input`, `forward`, `output`, `postrouting`) dan prioritas kait
- Pelacakan koneksi stateful (`ct state established,related,new,invalid`)
- NAT Sumber (`snat` / `masquerade`) dan NAT Tujuan (`dnat`)
- Protokol Penemuan Tetangga IPv6 (NDP — ICMPv6 tipe 133–136) vs. IPv4 ARP

---

## 3. Prasyarat

- Selesai [Lab 03: Namespace Jaringan, Perutean, dan VLAN 802.1Q](lab-03-network-namespaces-routing-vlans.md)
- Paket terinstal: `nftables`, `conntrack` (`conntrack-tools`), `iproute2`, `curl`, `python3`, `tcpdump`

```bash
# Debian/Ubuntu
sudo apt-get update && sudo apt-get install -y nftables conntrack tcpdump curl python3

# RHEL/Rocky
sudo dnf install -y nftables conntrack-tools tcpdump curl python3
```


---

## 4. Lingkungan

- **Platform**: Namespace Jaringan Kernel Tingkat 2 (`ip netns`)
- **Node**: `wan`, `fw` (firewall 4 antarmuka), `dmz`, `lan`, `mgmt`

---

## 5. Topologi Jaringan dan Sistem

```mermaid
flowchart LR
    WAN["ns: wan\n203.0.113.10/24\n2001:db8:0::10/64"] ---|eth-wan| FW["ns: fw (nftables)\nWAN: 203.0.113.1/24\nDMZ: 172.16.10.1/24\nLAN: 10.20.0.1/24\nMGMT: 10.99.0.1/24"]
    FW ---|eth-dmz| DMZ["ns: dmz (HTTP :8080)\n172.16.10.10/24\n2001:db8:10::10/64"]
    FW ---|eth-lan| LAN["ns: lan\n10.20.0.10/24"]
    FW ---|eth-mgmt| MGMT["ns: mgmt\n10.99.0.10/24"]
```


---

## 6. Rencana Pengalamatan dan Penamaan IP

| Zona / Ruang Nama | Antarmuka Firewall | IP dinding api | IP Ruang Nama Host | Kebijakan |
| :--- | :--- | :--- | :--- | :--- |
| `WAN` (`wan`) | `eth-wan` | `203.0.113.1/24`, `2001:db8:0::1/64` | `203.0.113.10/24`, `2001:db8:0::10/64` | Eksternal tidak tepercaya |
| `DMZ` (`dmz`) | `eth-dmz` | `172.16.10.1/24`, `2001:db8:10::1/64` | `172.16.10.10/24`, `2001:db8:10::10/64` | HTTP publik (`:80` DNAT → `:8080`), tidak ada keluar ke `LAN`/`MGMT` |
| `LAN` (`lan`) | `eth-lan` | `10.20.0.1/24` | `10.20.0.10/24` | Keluar ke `WAN` (SNAT) & `DMZ` HTTP; diblokir dari `MGMT` |
| `MGMT` (`mgmt`) | `eth-mgmt` | `10.99.0.1/24` | `10.99.0.10/24` | Akses Admin ke `fw` SSH/ICMP dan `DMZ` |

---

## 7. Status Sistem Awal

1. Bersihkan host tanpa namespace `wan`, `fw`, `dmz`, `lan`, `mgmt` yang saling bertentangan.
2. `fw` awalnya memiliki `ip_forward=1` dan tidak ada aturan `nftables` yang dimuat.

---

## 8. Tugas Implementasi

### Tugas 1: Membangun Topologi Namespace 4 Zona

```bash
for ns in wan fw dmz lan mgmt; do
  sudo ip netns add "$ns"
  sudo ip -n "$ns" link set lo up
done

# Helper function to wire a namespace to fw
wire_zone() {
  local ns="$1" fw_if="$2" fw_ip4="$3" host_ip4="$4" gw4="$5"
  sudo ip link add "eth0-${ns}" type veth peer name "${fw_if}"
  sudo ip link set "eth0-${ns}" netns "${ns}"
  sudo ip -n "${ns}" link set "eth0-${ns}" name eth0
  sudo ip link set "${fw_if}" netns fw

  sudo ip -n "${ns}" addr add "${host_ip4}" dev eth0
  sudo ip -n "${ns}" link set eth0 up
  sudo ip -n "${ns}" route add default via "${gw4}"

  sudo ip -n fw addr add "${fw_ip4}" dev "${fw_if}"
  sudo ip -n fw link set "${fw_if}" up
}

wire_zone wan  eth-wan  203.0.113.1/24  203.0.113.10/24 203.0.113.1
wire_zone dmz  eth-dmz  172.16.10.1/24  172.16.10.10/24 172.16.10.1
wire_zone lan  eth-lan  10.20.0.1/24    10.20.0.10/24   10.20.0.1
wire_zone mgmt eth-mgmt 10.99.0.1/24    10.99.0.10/24   10.99.0.1

# Add IPv6 on WAN and DMZ for ICMPv6 NDP testing
sudo ip -n wan addr add 2001:db8:0::10/64 dev eth0
sudo ip -n wan route add default via 2001:db8:0::1
sudo ip -n fw  addr add 2001:db8:0::1/64 dev eth-wan
sudo ip -n fw  addr add 2001:db8:10::1/64 dev eth-dmz
sudo ip -n dmz addr add 2001:db8:10::10/64 dev eth0
sudo ip -n dmz route add default via 2001:db8:10::1

# Enable IPv4 and IPv6 forwarding on fw
sudo ip netns exec fw sysctl -w net.ipv4.ip_forward=1
sudo ip netns exec fw sysctl -w net.ipv6.conf.all.forwarding=1
```


Mulai uji server HTTP di `dmz` pada port `8080`:

```bash
sudo ip netns exec dmz python3 -m http.server 8080 --bind 0.0.0.0 >/tmp/dmz-http.log 2>&1 &
```


### Tugas 2: Membuat dan Menerapkan Kebijakan `nftables` di `fw`

Buat `/tmp/fw-sea.nft`:

```nft
flush ruleset

table inet sea_filter {
    chain input {
        type filter hook input priority filter; policy drop;

        iifname "lo" accept
        ct state established,related accept
        ct state invalid drop

        # Allow ICMPv4 and essential ICMPv6 (NDP + Echo)
        ip protocol icmp accept
        ip6 nexthdr icmpv6 icmpv6 type {
            nd-neighbor-solicit, nd-neighbor-advert,
            nd-router-solicit, nd-router-advert,
            echo-request, echo-reply, packet-too-big, time-exceeded
        } accept

        # Allow SSH/admin to firewall only from MGMT
        iifname "eth-mgmt" tcp dport 22 accept
    }

    chain forward {
        type filter hook forward priority filter; policy drop;

        ct state established,related accept
        ct state invalid drop

        # Allow ICMP diagnostics from MGMT and LAN
        iifname { "eth-mgmt", "eth-lan" } ip protocol icmp accept
        iifname { "eth-mgmt", "eth-lan" } ip6 nexthdr icmpv6 accept

        # WAN -> DMZ: Only DNAT'd HTTP to dmz:8080
        iifname "eth-wan" oifname "eth-dmz" ip daddr 172.16.10.10 tcp dport 8080 ct status dnat accept

        # LAN -> WAN & LAN -> DMZ (HTTP)
        iifname "eth-lan" oifname "eth-wan" accept
        iifname "eth-lan" oifname "eth-dmz" tcp dport 8080 accept

        # MGMT -> DMZ (admin)
        iifname "eth-mgmt" oifname "eth-dmz" accept

        # Explicitly log and drop everything else (including DMZ -> LAN, LAN -> MGMT)
        counter log prefix "SEA-FWD-DROP: " drop
    }

    chain output {
        type filter hook output priority filter; policy accept;
    }
}

table ip sea_nat {
    chain prerouting {
        type nat hook prerouting priority dstnat; policy accept;
        iifname "eth-wan" ip daddr 203.0.113.1 tcp dport 80 dnat to 172.16.10.10:8080
    }

    chain postrouting {
        type nat hook postrouting priority srcnat; policy accept;
        iifname "eth-lan" oifname "eth-wan" masquerade
    }
}
```


Validasi dan muat kumpulan aturan di dalam `fw`:

```bash
sudo ip netns exec fw nft -c -f /tmp/fw-sea.nft
sudo ip netns exec fw nft -f /tmp/fw-sea.nft
```


---

## 9. Perilaku yang Diharapkan

1. `wan` (`203.0.113.10`) dapat `curl http://203.0.113.1:80` dan mencapai `dmz` (`172.16.10.10:8080`) melalui DNAT.
2. `lan` (`10.20.0.10`) dapat mencapai `wan` (`203.0.113.10`) dengan IP sumbernya SNAT ke `203.0.113.1`.
3. `dmz` **tidak dapat** memulai koneksi ke `lan` atau `mgmt`; `lan` **tidak dapat** mencapai `mgmt`.

---

## 10. Prosedur Verifikasi

```bash
# 1. WAN -> DMZ DNAT test
sudo ip netns exec wan curl -sI http://203.0.113.1:80 | head -n 3

# 2. LAN -> WAN SNAT test (observe source IP in wan tcpdump)
sudo ip netns exec wan tcpdump -i eth0 -n -c 2 icmp &
sudo ip netns exec lan ping -c 2 203.0.113.10
# Expected tcpdump source: 203.0.113.1 (masqueraded), NOT 10.20.0.10

# 3. Segmentation negative tests (must fail / timeout)
sudo ip netns exec dmz ping -c 1 -W 1 10.20.0.10 || echo "DMZ->LAN blocked as expected"
sudo ip netns exec lan ping -c 1 -W 1 10.99.0.10 || echo "LAN->MGMT blocked as expected"

# 4. Inspect conntrack table and nftables counters
sudo ip netns exec fw conntrack -L
sudo ip netns exec fw nft list ruleset
```


---

## 11. Skenario Kegagalan yang Disengaja

### Skenario Kegagalan A: Kesalahan Pengurutan Aturan (Lepaskan Sebelum Diterima)

1. Masukkan aturan drop selimut di bagian atas (`position 0`) dari `forward` sebelum `ct state established,related accept`:
   ``` pesta
   sudo ip netns exec fw nft masukkan aturan inet sea_filter forward iifname "eth-wan" drop
   ```
2. Amati `wan` → `dmz` HTTP langsung gagal, padahal aturan `dnat` di `prerouting` masih menulis ulang alamat tujuan.
3. Verifikasi melalui `nft -a list chain inet sea_filter forward` bahwa `insert` menempatkan aturan drop di depan `accept`, dan kenaikan penghitung paketnya.

### Skenario Kegagalan B: Menghapus Penemuan Tetangga ICMPv6

1. Hapus aturan `nd-neighbor-solicit` / `nd-neighbor-advert` di `input` di `fw`:
   ``` pesta
   sudo ip netns exec fw nft flush chain inet masukan sea_filter
   sudo ip netns exec fw nft tambahkan aturan inet sea_filter masukan nama iif "lo" terima
   sudo ip netns exec fw nft tambahkan aturan inet sea_filter input ct state didirikan, terkait diterima
   ```
2. Hapus cache tetangga IPv6 (`sudo ip -n wan neigh flush all`) dan jalankan `sudo ip netns exec wan ping -6 -c 2 2001:db8:0::1`.
3. **Gejala**: `ping -6` gagal sepenuhnya karena IPv6 tidak memiliki ARP — menghapus NDP ICMPv6 (`135`/`136`) mencegah resolusi MAC L2!

---

## 12. Pemecahan masalah

1. **Pemeriksaan sintaksis**: `sudo ip netns exec fw nft -c -f /tmp/fw-sea.nft`
2. **Melacak paket melalui setiap hook Netfilter** (`nftrace`):
   ``` pesta
   sudo ip netns exec fw nft tambahkan aturan inet sea_filter forward meta nftrace set 1
   sudo ip netns exec fw nft memantau jejak
   ```
3. **Periksa NAT vs. Filter**: Ingat `prerouting` (DNAT) berjalan **sebelum** perutean dan `forward`, jadi `forward` melihat IP tujuan **pasca-DNAT** (`172.16.10.10:8080`), sedangkan `postrouting` (SNAT) berjalan **setelah** `forward`.

Pulihkan kebijakan bersih:

```bash
sudo ip netns exec fw nft -f /tmp/fw-sea.nft
```


---

## 13. Bersihkan dan Reset

```bash
sudo pkill -f "http.server 8080" || true
for ns in wan fw dmz lan mgmt; do
  sudo ip netns del "$ns"
done
sudo rm -f /tmp/fw-sea.nft /tmp/dmz-http.log
```


---

## 14. Tantangan Penyuluhan

1. **Penghitung & Peta Bernama Per-Zona**: Refaktor `forward` menggunakan `nftables` `vmap` (`iifname . oifname vmap { ... }`) untuk mengirimkan lalu lintas pasangan zona ke subchain khusus (`wan_to_dmz`, `lan_to_wan`).
2. **Pembatasan Tarif**: Tambahkan `limit rate 10/second burst 20 packets` pada `WAN` → `DMZ` koneksi baru (`ct state new`) untuk mengurangi banjir SYN.
3. **Penerapan Host Persisten**: Port set aturan ke `/etc/nftables.conf` pada VM dan aktifkan `systemctl enable --now nftables`.
