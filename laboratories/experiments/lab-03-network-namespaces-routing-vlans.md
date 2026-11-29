# Lab 03: Network Namespaces, Routing, and 802.1Q VLANs

## 1. Objective

Build a multi-subnet, VLAN-segmented virtual network on a single Linux kernel using `ip netns`, `veth` pairs, a VLAN-aware Linux `bridge`, and an 802.1Q "router-on-a-stick" namespace; verify L2/L3 forwarding with `tcpdump` (observing 802.1Q tags on the trunk); and diagnose deliberate subnet-mask and missing-gateway faults.

---

## 2. Required Knowledge

- OSI Layers 2 and 3 (Ethernet frames, MAC learning, ARP, IPv4 CIDR subnetting, longest-prefix-match routing)
- IEEE 802.1Q VLAN tagging (4-byte tag, TPID `0x8100`, VID 1–4094, access vs. trunk ports)
- Linux `iproute2` (`ip link`, `ip addr`, `ip route`, `ip netns`, `bridge vlan`)

---

## 3. Prerequisites

- Completed [Lab Environment Setup](../environment/lab-environment-setup.md)
- Linux host or VM with `iproute2`, `tcpdump`, and `bridge` kernel module (`8021q` module loaded)
- Root / `sudo` privileges

```bash
# Load 8021q module if not built-in
sudo modprobe 8021q
```

---

## 4. Environment

- **Platform**: Tier 2 Kernel Network Namespaces (`ip netns`) on Linux host or lab VM
- **Tools**: `ip`, `bridge`, `tcpdump`, `ping`, `arping` (optional)

---

## 5. Network and System Topology

```mermaid
flowchart LR
    H1["ns: host-a\nVLAN 10 Access\n10.10.10.10/24"] ---|veth-a| BR["Linux Bridge: br-sea\n(vlan_filtering 1)"]
    H2["ns: host-b\nVLAN 20 Access\n10.10.20.10/24"] ---|veth-b| BR
    BR ---|Trunk: VLAN 10, 20 tagged| RTR["ns: router\nveth-rtr.10: 10.10.10.1/24\nveth-rtr.20: 10.10.20.1/24\nip_forward=1"]
```

---

## 6. IP Addressing and Naming Plan

| Namespace / Bridge | Interface | VLAN / Mode | IPv4 Address | Default Gateway |
| :--- | :--- | :--- | :--- | :--- |
| `host-a` | `eth0` (`veth-a`) | Access VLAN 10 (untagged) | `10.10.10.10/24` | `10.10.10.1` |
| `host-b` | `eth0` (`veth-b`) | Access VLAN 20 (untagged) | `10.10.20.10/24` | `10.10.20.1` |
| `br-sea` | `br-a`, `br-b`, `br-rtr` | `vlan_filtering 1` | L2 only (no IP) | N/A |
| `router` | `eth0` (`veth-rtr`) | Trunk (VLAN 10, 20) | N/A | N/A |
| `router` | `eth0.10` | 802.1Q VID 10 | `10.10.10.1/24` | N/A |
| `router` | `eth0.20` | 802.1Q VID 20 | `10.10.20.1/24` | N/A |

---

## 7. Initial System State

1. No `host-a`, `host-b`, or `router` namespaces exist (`ip netns list` does not show them).
2. `br-sea` bridge does not exist.

---

## 8. Implementation Tasks

### Task 1: Create Namespaces, `veth` Pairs, and VLAN-Aware Bridge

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

### Task 2: Configure Access and Trunk Ports on `br-sea`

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

### Task 3: Configure Host IP Addressing and Router-on-a-Stick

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

## 9. Expected Behavior

1. `host-a` (`10.10.10.10`) can ping `host-b` (`10.10.20.10`) via `router` (`10.10.10.1` → `10.10.20.1`).
2. `tcpdump` on `br-rtr` (or `router` `eth0`) shows **802.1Q tagged frames** (`vlan 10` on ingress, `vlan 20` on egress), while `tcpdump` on `host-a` `eth0` shows **untagged** Ethernet frames.
3. Removing `ip_forward=1` or VLAN 20 from `br-rtr` immediately halts inter-VLAN routing.

---

## 10. Verification Procedure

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

## 11. Deliberate Failure Scenarios

### Failure Scenario A: Wrong Subnet Mask on `host-a`

1. Replace `10.10.10.10/24` on `host-a` with `10.10.10.10/16`:
   ```bash
   sudo ip -n host-a addr replace 10.10.10.10/16 dev eth0
   ```
2. Attempt `sudo ip netns exec host-a ping -c 2 10.10.20.10`.
3. **Symptom**: `Destination Host Unreachable` (ARP timeout). Why? Because `/16` makes `host-a` believe `10.10.20.10` is **on-link** in `10.10.0.0/16`, so it sends ARP requests for `10.10.20.10` directly on VLAN 10 instead of sending the packet to its gateway `10.10.10.1`.

### Failure Scenario B: Missing Default Gateway on `host-b`

1. Restore `host-a` to `/24`, then delete `host-b`'s default route:
   ```bash
   sudo ip -n host-a addr replace 10.10.10.10/24 dev eth0
   sudo ip -n host-a route add default via 10.10.10.1
   sudo ip -n host-b route del default
   ```
2. Ping `10.10.20.10` from `host-a` while running `tcpdump -i eth0 -n icmp` in `host-b`.
3. **Symptom**: `host-b` receives the ICMP Echo Request from `10.10.10.10`, but sends **no Echo Reply** because `ip route get 10.10.10.10` inside `host-b` fails with `RTNETLINK answers: Network is unreachable`.

---

## 12. Troubleshooting

Follow bottom-up OSI + kernel-path verification:

1. **L1/L2 Link & VLANs**: `ip -n <ns> link show` (check `UP`, `LOWER_UP`), `bridge vlan show`, `bridge fdb show`.
2. **L2 Resolution**: `ip -n <ns> neigh show` (check `REACHABLE` vs `INCOMPLETE`/`FAILED`).
3. **L3 Addressing & Routing Decision**: `ip -n <ns> route get <target-ip>` — immediately reveals whether the kernel chooses `dev eth0` (on-link) or `via <gateway>`.
4. **Forwarding & Host Firewall**: `ip netns exec router sysctl net.ipv4.ip_forward` and `sudo sysctl net.bridge.bridge-nf-call-iptables` (if `1` on host, host `nftables`/`iptables` may drop bridged frames).
5. **Packet Capture**: `tcpdump -i <iface> -e -n` at source, trunk, and destination to isolate where packets drop.

---

## 13. Cleanup and Reset

```bash
sudo ip netns del host-a
sudo ip netns del host-b
sudo ip netns del router
sudo ip link del br-sea
```

---

## 14. Extension Challenges

1. **Host-side Bridge Firewall Interaction**: Enable `net.bridge.bridge-nf-call-iptables=1` on the host, observe if host `FORWARD` rules affect `br-sea`, and understand why `br_netfilter` behaves that way.
2. **IPv6 Dual-Stack**: Assign `fd00:10::/64` (VLAN 10) and `fd00:20::/64` (VLAN 20), enable `net.ipv6.conf.all.forwarding=1` in `router`, and verify `ping -6`.
3. **Asymmetric Routing**: Add a second router namespace connected to both VLANs and observe ICMP redirects or asymmetric return paths with `tcpdump`.
