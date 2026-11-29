# Lab 04: nftables Firewall, NAT, and Zone Segmentation

## 1. Objective

Design and implement a stateful 4-zone (`WAN`, `DMZ`, `LAN`, `MGMT`) perimeter firewall using `nftables` inside a multi-namespace topology; configure SNAT (masquerade) for outbound `LAN` traffic and DNAT (port forwarding) for inbound `WAN` → `DMZ` HTTP/HTTPS traffic; inspect Netfilter `conntrack` state; and diagnose deliberate rule-ordering and ICMPv6 Neighbor Discovery faults.

---

## 2. Required Knowledge

- Netfilter hooks (`prerouting`, `input`, `forward`, `output`, `postrouting`) and hook priorities
- Stateful connection tracking (`ct state established,related,new,invalid`)
- Source NAT (`snat` / `masquerade`) and Destination NAT (`dnat`)
- IPv6 Neighbor Discovery Protocol (NDP — ICMPv6 types 133–136) vs. IPv4 ARP

---

## 3. Prerequisites

- Completed [Lab 03: Network Namespaces, Routing, and 802.1Q VLANs](lab-03-network-namespaces-routing-vlans.md)
- Packages installed: `nftables`, `conntrack` (`conntrack-tools`), `iproute2`, `curl`, `python3`, `tcpdump`

```bash
# Debian/Ubuntu
sudo apt-get update && sudo apt-get install -y nftables conntrack tcpdump curl python3

# RHEL/Rocky
sudo dnf install -y nftables conntrack-tools tcpdump curl python3
```

---

## 4. Environment

- **Platform**: Tier 2 Kernel Network Namespaces (`ip netns`)
- **Nodes**: `wan`, `fw` (4-interface firewall), `dmz`, `lan`, `mgmt`

---

## 5. Network and System Topology

```mermaid
flowchart LR
    WAN["ns: wan\n203.0.113.10/24\n2001:db8:0::10/64"] ---|eth-wan| FW["ns: fw (nftables)\nWAN: 203.0.113.1/24\nDMZ: 172.16.10.1/24\nLAN: 10.20.0.1/24\nMGMT: 10.99.0.1/24"]
    FW ---|eth-dmz| DMZ["ns: dmz (HTTP :8080)\n172.16.10.10/24\n2001:db8:10::10/64"]
    FW ---|eth-lan| LAN["ns: lan\n10.20.0.10/24"]
    FW ---|eth-mgmt| MGMT["ns: mgmt\n10.99.0.10/24"]
```

---

## 6. IP Addressing and Naming Plan

| Zone / Namespace | Firewall Interface | Firewall IP | Host Namespace IP | Policy |
| :--- | :--- | :--- | :--- | :--- |
| `WAN` (`wan`) | `eth-wan` | `203.0.113.1/24`, `2001:db8:0::1/64` | `203.0.113.10/24`, `2001:db8:0::10/64` | Untrusted external |
| `DMZ` (`dmz`) | `eth-dmz` | `172.16.10.1/24`, `2001:db8:10::1/64` | `172.16.10.10/24`, `2001:db8:10::10/64` | Public HTTP (`:80` DNAT → `:8080`), no outbound to `LAN`/`MGMT` |
| `LAN` (`lan`) | `eth-lan` | `10.20.0.1/24` | `10.20.0.10/24` | Outbound to `WAN` (SNAT) & `DMZ` HTTP; blocked from `MGMT` |
| `MGMT` (`mgmt`) | `eth-mgmt` | `10.99.0.1/24` | `10.99.0.10/24` | Admin access to `fw` SSH/ICMP and `DMZ` |

---

## 7. Initial System State

1. Clean host without conflicting `wan`, `fw`, `dmz`, `lan`, `mgmt` namespaces.
2. `fw` initially has `ip_forward=1` and no `nftables` ruleset loaded.

---

## 8. Implementation Tasks

### Task 1: Build the 4-Zone Namespace Topology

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

Start a test HTTP server in `dmz` on port `8080`:

```bash
sudo ip netns exec dmz python3 -m http.server 8080 --bind 0.0.0.0 >/tmp/dmz-http.log 2>&1 &
```

### Task 2: Author and Apply the `nftables` Policy on `fw`

Create `/tmp/fw-sea.nft`:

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

Validate and load the ruleset inside `fw`:

```bash
sudo ip netns exec fw nft -c -f /tmp/fw-sea.nft
sudo ip netns exec fw nft -f /tmp/fw-sea.nft
```

---

## 9. Expected Behavior

1. `wan` (`203.0.113.10`) can `curl http://203.0.113.1:80` and reach `dmz` (`172.16.10.10:8080`) via DNAT.
2. `lan` (`10.20.0.10`) can reach `wan` (`203.0.113.10`) with its source IP SNAT'd to `203.0.113.1`.
3. `dmz` **cannot** initiate connections to `lan` or `mgmt`; `lan` **cannot** reach `mgmt`.

---

## 10. Verification Procedure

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

## 11. Deliberate Failure Scenarios

### Failure Scenario A: Rule-Ordering Mistake (Drop Before Accept)

1. Insert a blanket drop rule at the top (`position 0`) of `forward` before `ct state established,related accept`:
   ```bash
   sudo ip netns exec fw nft insert rule inet sea_filter forward iifname "eth-wan" drop
   ```
2. Observe `wan` → `dmz` HTTP failing immediately, even though the `dnat` rule in `prerouting` still rewrote the destination address.
3. Verify via `nft -a list chain inet sea_filter forward` that the `insert` placed the drop rule ahead of `accept`, and its packet counter increments.

### Failure Scenario B: Dropping ICMPv6 Neighbor Discovery

1. Delete the `nd-neighbor-solicit` / `nd-neighbor-advert` rule in `input` on `fw`:
   ```bash
   sudo ip netns exec fw nft flush chain inet sea_filter input
   sudo ip netns exec fw nft add rule inet sea_filter input iifname "lo" accept
   sudo ip netns exec fw nft add rule inet sea_filter input ct state established,related accept
   ```
2. Flush the IPv6 neighbor cache (`sudo ip -n wan neigh flush all`) and run `sudo ip netns exec wan ping -6 -c 2 2001:db8:0::1`.
3. **Symptom**: `ping -6` fails completely because IPv6 has no ARP — dropping ICMPv6 NDP (`135`/`136`) prevents L2 MAC resolution!

---

## 12. Troubleshooting

1. **Syntax check**: `sudo ip netns exec fw nft -c -f /tmp/fw-sea.nft`
2. **Trace a packet through every Netfilter hook** (`nftrace`):
   ```bash
   sudo ip netns exec fw nft add rule inet sea_filter forward meta nftrace set 1
   sudo ip netns exec fw nft monitor trace
   ```
3. **Inspect NAT vs. Filter**: Remember `prerouting` (DNAT) runs **before** routing and `forward`, so `forward` sees the **post-DNAT** destination IP (`172.16.10.10:8080`), while `postrouting` (SNAT) runs **after** `forward`.

Restore the clean policy:

```bash
sudo ip netns exec fw nft -f /tmp/fw-sea.nft
```

---

## 13. Cleanup and Reset

```bash
sudo pkill -f "http.server 8080" || true
for ns in wan fw dmz lan mgmt; do
  sudo ip netns del "$ns"
done
sudo rm -f /tmp/fw-sea.nft /tmp/dmz-http.log
```

---

## 14. Extension Challenges

1. **Per-Zone Named Counters & Maps**: Refactor `forward` using an `nftables` `vmap` (`iifname . oifname vmap { ... }`) to dispatch zone-pair traffic to dedicated subchains (`wan_to_dmz`, `lan_to_wan`).
2. **Rate Limiting**: Add `limit rate 10/second burst 20 packets` on `WAN` → `DMZ` new connections (`ct state new`) to mitigate SYN floods.
3. **Persistent Host Deployment**: Port the ruleset to `/etc/nftables.conf` on a VM and enable `systemctl enable --now nftables`.
