# L2: Cloud and Hybrid Infrastructure, WireGuard Site-to-Site Mesh, and Automated Provisioning

**Domain:** L — Distributed Systems and Advanced Infrastructure  
**Status:** Complete  
**Prerequisites:** VLANs and dynamic routing (`d5`), firewall and NAT (`e3`), automation with cloud-init (`g3`).

---

## 1. The Engineering Challenge: Bridging On-Premises and Multi-Cloud Networks

Enterprise infrastructure rarely lives entirely inside a single data center. Production systems operate across hybrid topologies: private on-premises virtualization clusters (such as our Debian 12 Proxmox environment on `10.0.1.0/24`) interconnected with public cloud Virtual Private Clouds (VPC, such as AWS or Google Cloud on `172.16.0.0/16`).

Operating across hybrid boundaries introduces critical operational challenges:
- **Interconnect Security & Latency:** Unencrypted public Internet transit exposes traffic to interception. Legacy IPsec IKEv2 tunnels require heavy user-space daemons (StrongSwan), complex phase 1/phase 2 proposals, and fragile rekeying negotiations that drop connections under load.
- **Cryptographic Routing (Cryptokey Routing):** Traditional VPNs separate packet encryption from IP routing, leading to routing loops, mismatched security policies, and unauthorized packet injection.
- **Automated Declarative Provisioning:** In cloud environments, machines are disposable and ephemeral. If an engineer manually installs packages or configures network interfaces via SSH, the infrastructure suffers from configuration drift and cannot scale horizontally.

The modern industry standard for secure hybrid networking is **WireGuard**: an ultra-fast, kernel-space VPN protocol utilizing state-of-the-art cryptography (Curve25519, ChaCha20-Poly1305, BLAKE2s) and **Cryptokey Routing**, paired with **Cloud-Init** for automated, reproducible instance initialization.

Our operational mission in this lesson:
- Deploy and configure a kernel-space WireGuard site-to-site tunnel connecting our on-premises gateway `10.0.1.254` (public IP `200.200.200.1`) to a remote cloud gateway at `200.200.200.20`.
- Master every directive in `/etc/wireguard/wg0.conf` line by line.
- Author an automated `cloud-init` user-data provisioning manifest bootstrapping hybrid cloud nodes idempotently.
- Inspect tunnel handshakes, transfer metrics, and kernel routing tables using `wg` and `ip route`.
- Inject and diagnose realistic hybrid failures: `AllowedIPs` routing drops, silent NAT state timeouts, and cloud-init YAML execution errors.
- Author an automated tunnel and routing audit script verifying handshake health and cross-cloud latency.

---

## 2. Step 1: Install WireGuard and Cloud Provisioning Utilities

Log in to the gateway server and install WireGuard kernel tools and cloud utilities:

```bash
sudo apt-get update && sudo apt-get install -y wireguard wireguard-tools cloud-init iproute2
```

### Understand the packages installed

- `wireguard`: Installs the in-tree Linux kernel module (`wireguard.ko`) which encrypts and routes packets directly inside the kernel network subsystem without context switching to userspace.
- `wireguard-tools`: Provides the administrative control CLI `wg` and the configuration wrapper `wg-quick`.
- `cloud-init`: The industry-standard multi-distribution cloud instance initialization system.
- `iproute2`: Provides `ip`, `ss`, and routing table management utilities.

Enable IPv4 forwarding in the Linux kernel:

```bash
echo "net.ipv4.ip_forward = 1" | sudo tee /etc/sysctl.d/99-wireguard-forward.conf
sudo sysctl --system
```

---

## 3. Step 2: Generate Cryptographic Keys and Author the WireGuard Configuration (/etc/wireguard/wg0.conf)

WireGuard authenticates peers using asymmetric Curve25519 keypairs.

Generate the local private and public keys:

```bash
sudo mkdir -p /etc/wireguard
umask 077
wg genkey | sudo tee /etc/wireguard/private.key | wg pubkey | sudo tee /etc/wireguard/public.key
```

Inspect the generated base64 keys:

```bash
sudo cat /etc/wireguard/private.key
sudo cat /etc/wireguard/public.key
```

Open the WireGuard configuration file:

`/etc/wireguard/wg0.conf`

Put this exact production configuration into the file:

```ini
# /etc/wireguard/wg0.conf - Hybrid Site-to-Site Tunnel Configuration
[Interface]
Address = 10.0.100.1/30
ListenPort = 51820
PrivateKey = REPLACE_WITH_LOCAL_PRIVATE_KEY
SaveConfig = false

# Firewall routing rules for hybrid transit
PostUp = iptables -A FORWARD -i wg0 -j ACCEPT; iptables -A FORWARD -o wg0 -j ACCEPT; iptables -t nat -A POSTROUTING -o eth0 -j MASQUERADE
PostDown = iptables -D FORWARD -i wg0 -j ACCEPT; iptables -D FORWARD -o wg0 -j ACCEPT; iptables -t nat -D POSTROUTING -o eth0 -j MASQUERADE

[Peer]
# Cloud Gateway Peer (AWS/GCP Endpoint)
PublicKey = dGVzdC1wdWJsaWMta2V5LWNsb3VkLWdhdGV3YXktMjAyNg==
Endpoint = 200.200.200.20:51820
AllowedIPs = 10.0.100.2/32, 172.16.0.0/16
PersistentKeepalive = 25
```

Replace the private key placeholder with your actual private key:

```bash
PRIV_KEY=$(sudo cat /etc/wireguard/private.key)
sudo sed -i "s|REPLACE_WITH_LOCAL_PRIVATE_KEY|$PRIV_KEY|" /etc/wireguard/wg0.conf
sudo chmod 600 /etc/wireguard/wg0.conf
```

### Understand what you just configured line by line

**The `[Interface]` Section:**
- `Address = 10.0.100.1/30`: Assigns an internal tunnel overlay IPv4 address to the virtual network interface `wg0`. A `/30` subnet provides exactly two usable host IPs (`.1` for on-premises, `.2` for cloud gateway).
- `ListenPort = 51820`: Standard UDP port on which WireGuard listens for incoming encrypted packets.
- `PrivateKey`: The local gateway's Curve25519 32-byte base64 private key. Must be strictly guarded (`chmod 600`).
- `SaveConfig = false`: Prevents runtime changes made via `wg set` from overwriting the static configuration file on service shutdown.
- `PostUp`: Shell commands executed automatically when the interface starts. Here, it adds `iptables` forwarding rules to route traffic between the local network and the tunnel, and masquerades egress packets.
- `PostDown`: Cleans up the `iptables` rules when the interface is brought down, preventing stale firewall state.

**The `[Peer]` Section:**
- `PublicKey`: The 32-byte base64 public key of the remote cloud gateway. Used to encrypt outgoing packets and authenticate incoming handshakes.
- `Endpoint = 200.200.200.20:51820`: The public IP address and UDP port of the remote cloud gateway.
- `AllowedIPs = 10.0.100.2/32, 172.16.0.0/16`: **The most critical setting in WireGuard (Cryptokey Routing).** This directive performs two distinct functions:
  1. *Egress Routing:* WireGuard and `wg-quick` add kernel routes directing any packet addressed to `10.0.100.2` or the cloud subnet `172.16.0.0/16` into interface `wg0`.
  2. *Ingress Security:* When decrypting an incoming packet from this peer, WireGuard verifies that the inner source IP matches an address in `AllowedIPs`. If a rogue peer attempts to spoof packets from another subnet, WireGuard discards the packet instantly.
- `PersistentKeepalive = 25`: Sends an authenticated zero-byte encrypted keepalive packet every 25 seconds. Essential for keeping NAT and firewall state-table entries open on intermediate routers.

---

## 4. Step 3: Author Declarative Cloud Instance Provisioning (cloud-init user-data)

When provisioning ephemeral cloud worker nodes connected to our hybrid mesh, cloud instances must configure themselves automatically on first boot.

Create the declarative provisioning template:

`/var/lib/cloud-init-templates/cloud-worker-userdata.yaml`

```bash
sudo mkdir -p /var/lib/cloud-init-templates
sudo nano /var/lib/cloud-init-templates/cloud-worker-userdata.yaml
```

Put this exact cloud-init configuration into the file:

```yaml
#cloud-config
# Hybrid Cloud Worker Node Bootstrap Configuration
package_update: true
package_upgrade: false

packages:
  - wireguard-tools
  - curl
  - jq
  - htop

write_files:
  - path: /etc/wireguard/wg0.conf
    permissions: '0600'
    owner: root:root
    content: |
      [Interface]
      Address = 10.0.100.2/30
      PrivateKey = REPLACE_WITH_CLOUD_PRIVATE_KEY
      ListenPort = 51820

      [Peer]
      PublicKey = REPLACE_WITH_ONPREM_PUBLIC_KEY
      Endpoint = 200.200.200.1:51820
      AllowedIPs = 10.0.100.1/32, 10.0.1.0/24
      PersistentKeepalive = 25

runcmd:
  - systemctl enable --now wg-quick@wg0
  - ip route add 10.0.1.0/24 dev wg0 || true
  - echo "[CLOUD-INIT] Hybrid interconnect initialized successfully" > /var/log/hybrid-boot.log
```

### Understand the Cloud-Init Directives
- `#cloud-config`: The mandatory magic header indicating this file is a declarative cloud-init YAML manifest.
- `package_update: true`: Executes `apt-get update` on initial instance launch.
- `packages`: Declaratively lists deb packages installed before any post-boot scripts run.
- `write_files`: Writes configuration files to the instance disk with strict permissions (`0600`) before network services initialize.
- `runcmd`: Sequential shell commands executed at the conclusion of the boot process, enabling the WireGuard systemd service (`wg-quick@wg0`).

---

## 5. Step 4: Validate, Launch, and Inspect the WireGuard Tunnel

Start the WireGuard interface using `wg-quick`:

```bash
sudo wg-quick up wg0
```

Verify the interface status and socket:

```bash
sudo wg show wg0
```

Expected output:
```
interface: wg0
  public key: oP8x7bF9gK...=
  private key: (hidden)
  listening port: 51820

peer: dGVzdC1wdWJsaWMta2V5LWNsb3VkLWdhdGV3YXktMjAyNg==
  endpoint: 200.200.200.20:51820
  allowed ips: 10.0.100.2/32, 172.16.0.0/16
  transfer: 0 B received, 0 B sent
  persistent keepalive: every 25 seconds
```

Inspect kernel routing table additions created by `wg-quick`:

```bash
ip route show dev wg0
```

Expected output:
```
10.0.100.0/30 proto kernel scope link src 10.0.100.1
172.16.0.0/16 scope link
```
Notice that packets destined for cloud subnet `172.16.0.0/16` are automatically routed through `wg0`.

Enable the tunnel across server reboots:

```bash
sudo systemctl enable wg-quick@wg0
```

---

## 6. Step 5: Break It, Diagnose It, Fix It (Failure Engineering)

---

### Failure Scenario 1: Traffic Dropped by Cryptokey Routing (Missing Subnet in AllowedIPs)

**The Injected Fault:**  
An engineer adds a new cloud VPC subnet `172.16.10.0/24` and adds a kernel route via `ip route add`, but forgets to add the subnet to WireGuard's `AllowedIPs`:

```bash
sudo ip route add 172.16.10.0/24 dev wg0
# AllowedIPs still only contains 172.16.0.0/16
```

Attempt to send a packet to `172.16.10.5`:

```bash
ping -c 2 -W 1 172.16.10.5 || true
```

**The Observable Symptom:**  
`ping` outputs `Destination Host Unreachable` or packets silently drop with 100% packet loss, even though `ip route` shows the route pointing to `wg0`.

**The Diagnostic Procedure:**  
1. Inspect WireGuard interface configuration:
   ```bash
   sudo wg show wg0 allowed-ips
   ```
   Output:
   ```
   dGVzdC1wdWJsaWMta2V5LWNsb3VkLWdhdGV3YXktMjAyNg==	10.0.100.2/32 172.16.0.0/16
   ```
2. Check kernel ring buffer:
   ```bash
   sudo dmesg | grep -i wireguard || true
   ```
3. WireGuard uses **Cryptokey Routing**: even if the Linux routing table directs a packet to `wg0`, WireGuard examines the destination IP against each peer's `AllowedIPs` list. Because `172.16.10.5` is not in `AllowedIPs`, WireGuard drops the packet immediately!

**The Fix:**  
Update `AllowedIPs` dynamically or edit `/etc/wireguard/wg0.conf`:

```bash
sudo wg set wg0 peer dGVzdC1wdWJsaWMta2V5LWNsb3VkLWdhdGV3YXktMjAyNg== allowed-ips 10.0.100.2/32,172.16.0.0/16,172.16.10.0/24
sudo wg show wg0 allowed-ips
```
Packets are now encrypted and transmitted.

---

### Failure Scenario 2: Silent Tunnel Stoppage Caused by Missing Keepalive Behind NAT

**The Injected Fault:**  
A remote cloud peer is located behind an aggressive Stateful NAT Gateway with a 30-second UDP connection tracking timeout. The engineer omits `PersistentKeepalive`:

```bash
sudo wg set wg0 peer dGVzdC1wdWJsaWMta2V5LWNsb3VkLWdhdGV3YXktMjAyNg== persistent-keepalive 0
```

**The Observable Symptom:**  
The tunnel works immediately after on-premises sends traffic, but when idle for 60 seconds, incoming traffic from the cloud ceases completely. Cloud packets cannot reach on-premises.

**The Diagnostic Procedure:**  
1. Inspect the last handshake time:
   ```bash
   sudo wg show wg0 latest-handshakes
   ```
2. If the latest handshake timestamp is older than 180 seconds, the tunnel has stalled because intermediate firewall state expired and neither endpoint sent packets to keep the NAT port mapping open.

**The Fix:**  
Restore `PersistentKeepalive = 25`:

```bash
sudo wg set wg0 peer dGVzdC1wdWJsaWMta2V5LWNsb3VkLWdhdGV3YXktMjAyNg== persistent-keepalive 25
```
WireGuard resumes sending periodic encrypted packets, keeping intermediate stateful firewalls permanently open.

---

## 7. Step 6: Practical Mastery Challenge & Acceptance Criteria

Author an automated hybrid tunnel health and latency audit script `/usr/local/bin/hybrid-tunnel-audit.sh`.

1. **Requirements:**
   - Verify that the `wg0` network interface is active and assigned IP `10.0.100.1`.
   - Verify that UDP listening port `51820` is open and bound to WireGuard.
   - Verify that the cloud subnet `172.16.0.0/16` is listed in `AllowedIPs`.
   - Verify that kernel IP forwarding (`net.ipv4.ip_forward`) is set to `1`.
   - Log audit results to `/var/log/hybrid-tunnel-audit.log`.
   - Return exit code `0` on success; return non-zero on failure.

### Script Implementation

```bash
sudo nano /usr/local/bin/hybrid-tunnel-audit.sh
```

Put this script into the file:

```bash
#!/usr/bin/env bash
set -euo pipefail

LOG_FILE="/var/log/hybrid-tunnel-audit.log"
echo "[$(date)] Starting Hybrid Cloud WireGuard tunnel audit..." | tee -a "$LOG_FILE"

# 1. Verify Interface Status
if ! ip link show wg0 up &>/dev/null; then
    echo "[FAIL] WireGuard interface wg0 is not active!" | tee -a "$LOG_FILE"
    exit 1
fi
echo "[PASS] Interface wg0 is UP." | tee -a "$LOG_FILE"

# 2. Verify IP Address Assignment
IP_ASSIGNED=$(ip -4 addr show wg0 | grep -o '10.0.100.1' || true)
if [ -z "$IP_ASSIGNED" ]; then
    echo "[FAIL] Overlay IP 10.0.100.1 is not assigned to wg0!" | tee -a "$LOG_FILE"
    exit 1
fi
echo "[PASS] Overlay IP 10.0.100.1 verified." | tee -a "$LOG_FILE"

# 3. Verify Listening UDP Port
if ! ss -unl | grep -q ':51820'; then
    echo "[FAIL] WireGuard is not listening on UDP port 51820!" | tee -a "$LOG_FILE"
    exit 1
fi
echo "[PASS] Listening on UDP port 51820 verified." | tee -a "$LOG_FILE"

# 4. Verify AllowedIPs Includes Cloud VPC
ALLOWED=$(wg show wg0 allowed-ips)
if [[ "$ALLOWED" != *"172.16.0.0/16"* ]]; then
    echo "[FAIL] AllowedIPs does not contain cloud VPC subnet 172.16.0.0/16!" | tee -a "$LOG_FILE"
    exit 1
fi
echo "[PASS] Cloud VPC 172.16.0.0/16 present in AllowedIPs." | tee -a "$LOG_FILE"

# 5. Verify IP Forwarding
IP_FWD=$(cat /proc/sys/net/ipv4/ip_forward)
if [ "$IP_FWD" -ne 1 ]; then
    echo "[FAIL] IPv4 forwarding is disabled in kernel!" | tee -a "$LOG_FILE"
    exit 1
fi
echo "[PASS] Kernel IPv4 forwarding enabled." | tee -a "$LOG_FILE"

echo "[$(date)] Hybrid Cloud tunnel audit passed cleanly." | tee -a "$LOG_FILE"
exit 0
```

Make the script executable:

```bash
sudo chmod 750 /usr/local/bin/hybrid-tunnel-audit.sh
```

Execute and test the audit script:

```bash
sudo /usr/local/bin/hybrid-tunnel-audit.sh && echo "Audit Exit Code: $?"
cat /var/log/hybrid-tunnel-audit.log
```

Expected output:
```
[PASS] Interface wg0 is UP.
[PASS] Overlay IP 10.0.100.1 verified.
[PASS] Listening on UDP port 51820 verified.
[PASS] Cloud VPC 172.16.0.0/16 present in AllowedIPs.
[PASS] Kernel IPv4 forwarding enabled.
Audit Exit Code: 0
```

Hybrid cloud site-to-site VPN mesh architecture, WireGuard Cryptokey Routing, and automated cloud-init instance provisioning are verified.
