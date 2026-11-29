---
title: "L2: Cloud and Hybrid Infrastructure"
domain: "Domain L — Distributed Systems and Advanced Infrastructure"
module_id: "L2"
competency_levels: "1–5"
status: "Complete"
prerequisites:
  - "L1: Distributed Systems, Consensus, and Messaging"
  - "TCP/IP Routing, BGP, VLANs/VXLAN, and IPsec"
  - "DNS Architecture and TLS/PKI"
---

# L2: Cloud and Hybrid Infrastructure

---

## 1. Introduction and Problem Definition

### What This Technology Is
**Cloud and Hybrid Infrastructure** encompasses the software-defined compute, networking, identity, and edge-routing primitives used to operate distributed systems across public cloud providers (AWS, Azure, GCP) and on-premises data centers. Rather than racking physical switches and configuring static VLANs manually, engineers define **Virtual Private Clouds (VPCs/VNets)**, **Identity and Access Management (IAM)** trust boundaries, **BGP-routed hybrid interconnects**, **Anycast global ingress**, and **declarative Infrastructure as Code (IaC)** control planes.

### What Problem It Solves
1. **Elasticity & Capital Efficiency**: Provisions compute and network capacity via API in seconds rather than 8–12 week hardware procurement cycles.
2. **Multi-Tenant Isolation**: Runs untrusted workloads on shared physical hypervisors and underlay networks with strict cryptographic and virtualized L2/L3 isolation.
3. **Global Reach & Blast-Radius Containment**: Isolates faults to Availability Zones (AZs) and Regions while routing users to the nearest healthy edge Point of Presence (PoP).
4. **Hybrid Continuity**: Bridges legacy on-premises data centers, regulated workloads, and cloud-native services over deterministic, encrypted, or dedicated private circuits.

### Why That Problem Exists
Multi-tenant data centers cannot give tenants raw L2 broadcast access to physical Top-of-Rack (ToR) switches or physical firewall appliances per customer. Instead, cloud providers decouple the **virtual overlay network** (VXLAN/GENEVE-like encapsulation, SDN flow tables) from the **physical underlay**, and replace physical network perimeters with **identity-centric control planes (IAM)** and **stateful virtual firewalls (Security Groups)**.

### Alternatives and Historical Motivation
- **Colocation + Bare-Metal Provisioning**: Predictable unit economics at massive steady-state scale, but slow elasticity and high operational overhead for global Anycast/multi-region presence.
- **On-Premises Private Cloud (OpenStack / VMware VCF)**: Brings cloud-like APIs on-premises, but still constrained by physical capacity ceilings and hardware lifecycle management.
- **Public Cloud + Hybrid Interconnect**: Combines elastic public cloud APIs with dedicated private links (Direct Connect / ExpressRoute) and BGP/IPsec for regulated or latency-sensitive on-premises systems.

---

## 2. History and Terminology

### Historical Evolution
- **2006–2009 — IaaS & VPC Emergence**: AWS launched EC2/S3 (2006) initially on a flat shared network ("EC2-Classic"), then introduced **Amazon VPC** (2009) to provide isolated RFC 1918 subnets, route tables, and VPN gateways.
- **2010–2015 — SDN Overlays & Cloud IAM**: Providers replaced hardware L2/L3 appliances with custom SDN controllers (e.g., AWS Nitro/Hyperplane, Google Andromeda, Azure VFP) and fine-grained JSON/RBAC IAM with temporary STS credentials.
- **2016–Present — Transit Hubs, Anycast & FinOps**: Transit Gateways replaced $O(N^2)$ VPC peering meshes; cloud providers deployed global Anycast edge networks (CloudFront, Cloudflare, GCP Global LB); **FinOps** emerged as a discipline as variable cloud egress and idle capacity overtook hardware CapEx.

### Canonical Vocabulary & Abbreviations
| Term | Definition |
| :--- | :--- |
| **IaaS / PaaS / SaaS** | Infrastructure / Platform / Software as a Service—representing shifting operational responsibility boundaries between customer and provider. |
| **VPC / VNet** | Virtual Private Cloud (AWS/GCP) / Virtual Network (Azure); an isolated software-defined L3 network domain. |
| **AZ (Availability Zone)** | One or more physically separate data centers within a Region with independent power, cooling, and networking, connected by low-latency fiber (< 2ms RTT). |
| **IGW / NAT GW** | Internet Gateway (1:1 stateless public-to-private IP mapping) vs. NAT Gateway (stateful outbound-only SNAT for private subnets). |
| **TGW (Transit Gateway)** | Regional L3 hub-and-spoke virtual router interconnecting thousands of VPCs and on-premises VPN/Direct Connect links. |
| **SG vs. NACL** | Security Group (stateful, ENI-attached allow-only rules) vs. Network ACL (stateless, subnet-attached ordered allow/deny rules). |
| **IAM / STS** | Identity and Access Management / Security Token Service (issues short-lived temporary credentials via `AssumeRole` or OIDC federation). |
| **Direct Connect / ExpressRoute** | Dedicated physical fiber circuits (802.1Q VLAN + BGP) bypassing the public internet between colocation/on-prem and cloud regions. |
| **Anycast** | Routing methodology where multiple geographically distributed PoPs advertise the same IP prefix via BGP, routing clients to the topologically nearest PoP. |
| **RPO / RTO** | Recovery Point Objective (max tolerable data loss in time) and Recovery Time Objective (max tolerable downtime). |
| **FinOps** | Cloud financial management practice aligning engineering architecture decisions with unit economics and cost visibility. |

---

## 3. Fundamentals

### 3.1 Cloud Service Models & Shared Responsibility
| Layer | On-Premises | IaaS (EC2/GCE) | PaaS (RDS/App Engine) | SaaS (M365/Snowflake) |
| :--- | :--- | :--- | :--- | :--- |
| **Data, IAM & Classification** | Customer | Customer | Customer | Customer |
| **App Code & Runtime** | Customer | Customer | Customer | Provider |
| **OS, Patching & Host Firewall** | Customer | Customer | Provider | Provider |
| **Hypervisor, Network & Physical** | Customer | Provider | Provider | Provider |

### 3.2 Cloud Networking Primitives
- **CIDR Planning**: Allocate non-overlapping RFC 1918 blocks (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`) across regions, environments, and on-premises networks. Overlapping CIDRs break Transit Gateway routing and require complex NAT translation.
- **Public vs. Private Subnets**: Determined solely by the **Route Table**:
  - *Public Subnet*: Default route `0.0.0.0/0 -> Internet Gateway (IGW)`. Instances require a public IPv4/IPv6 to communicate externally.
  - *Private Subnet*: Default route `0.0.0.0/0 -> NAT Gateway` (for outbound-only internet) or no `0.0.0.0/0` route (fully isolated).
- **Security Groups vs. NACLs**:
  - **Security Groups**: Stateful (return traffic automatically permitted), evaluate all rules together (allow-only), can reference other Security Group IDs (dynamic membership).
  - **NACLs**: Stateless (must explicitly allow both inbound *and* ephemeral return ports `1024-65535`), evaluated in ascending rule-number order, support explicit `DENY` rules.

### 3.3 Cloud IAM Fundamentals
Modern cloud IAM evaluates authorization using a **Default Deny -> Explicit Deny -> Explicit Allow** model:
1. **Authentication**: Verifies the principal (IAM Role, OIDC federated identity, Workload Identity). Long-lived static access keys are an anti-pattern; use **STS temporary credentials** (`AssumeRole` / IMDSv2).
2. **Authorization**: Evaluates Identity-based policies, Resource-based policies (e.g., S3 bucket policy, KMS key policy), **Permission Boundaries**, and **Service Control Policies (SCPs)** at the organization level. An explicit `Deny` anywhere overrides all `Allow` statements.

### 3.4 Anycast & Global Load Balancing
- **GeoDNS / Latency-Based DNS**: Authoritative DNS returns different A/AAAA records based on client resolver IP/EDNS Client Subnet (ECS). Subject to DNS TTL caching delays during failover.
- **BGP Anycast**: Multiple edge PoPs announce the same `/24` IPv4 (or `/48` IPv6) prefix via BGP. Internet routers forward packets to the nearest PoP by AS-path length/IGP metric. Combined with health-checked L4/L7 proxies (e.g., GCP Global HTTP(S) LB, AWS Global Accelerator, Cloudflare), failover is near-instantaneous without waiting for DNS TTL expiration.

---

## 4. Architecture

### 4.1 Hybrid Hub-and-Spoke Cloud Network Architecture
```mermaid
flowchart TB
    subgraph OnPrem["On-Premises Data Center (10.100.0.0/16)"]
        Router["Customer Edge Router\n(BGP ASN 65010)"]
    end

    subgraph CloudRegion["Cloud Region (us-east-1)"]
        DX["Direct Connect / VGW\n(BGP ASN 64512)"]
        VPN["Site-to-Site IPsec VPN\n(Backup Path, Worse MED/AS-Path)"]
        TGW["Transit Gateway (Regional L3 Hub)"]

        subgraph ProdVPC["Prod VPC (10.10.0.0/16)"]
            PubSub["Public Subnet\n(ALB / NAT GW -> IGW)"]
            PrivSub["Private Subnet\n(App / EKS Nodes)"]
            DBSub["Isolated DB Subnet\n(No 0.0.0.0/0)"]
        end

        subgraph SharedVPC["Shared Services VPC (10.20.0.0/16)"]
            DNS["Private DNS Resolver\n& Bastion / KMS"]
        end
    end

    Router <-->|"802.1Q + eBGP (Primary)"| DX
    Router <-->|"IKEv2/ESP + BGP (Failover)"| VPN
    DX <--> TGW
    VPN <--> TGW
    TGW <--> ProdVPC
    TGW <--> SharedVPC
```

### 4.2 Multi-Region High Availability Patterns
| Pattern | Architecture | RPO | RTO | Cost & Complexity |
| :--- | :--- | :--- | :--- | :--- |
| **Backup & Restore** | Periodic snapshots replicated cross-region; infra provisioned on demand via IaC. | Hours | Hours | Lowest cost |
| **Pilot Light** | Core DB replicated cross-region; compute scaled at 0/minimal until failover. | Seconds–Minutes | Minutes | Low–Medium |
| **Warm Standby** | Scaled-down copy of full stack running continuously in secondary region. | Seconds | Minutes | Medium–High |
| **Active-Active (Multi-Region)** | Traffic served simultaneously from $\ge 2$ regions via Anycast/GeoDNS; multi-region DB (CockroachDB, Spanner, DynamoDB Global Tables). | Near-Zero | Seconds | Highest cost; cross-region replication latency & conflict handling |

---

## 5. Internal Mechanisms

### 5.1 Cloud SDN Packet Encapsulation & Virtualization
In a cloud VPC, guest VMs do not send raw Ethernet frames onto the physical fabric:
1. A VM sends an IP packet to its virtio/ENA NIC (`eth0`).
2. The hypervisor's **virtual switch / Nitro card** intercepts the packet, looks up the VPC routing table and Security Group conntrack table in hardware/kernel space, and **encapsulates** the packet inside a **VXLAN/GENEVE-like UDP overlay header** addressed to the destination hypervisor's physical underlay IP.
3. Because cloud VPCs emulate L3 routing on top of an SDN overlay, **L2 broadcast/multicast (ARP flooding)** is suppressed; the SDN control plane answers ARP requests locally at the hypervisor.
4. **IMDSv2 (Instance Metadata Service)**: Hypervisors intercept link-local `169.254.169.254` HTTP requests and enforce session-token headers (`X-aws-ec2-metadata-token`) plus IP TTL=1 (`PUT` token) to prevent SSRF attacks from stealing IAM role credentials.

### 5.2 Hybrid Routing Mechanics (IPsec + BGP + ECMP)
- **Site-to-Site IPsec (RFC 4301 / 7296)**: Negotiates **IKEv2** Phase 1 (control plane, UDP `500`/`4500` NAT-T) and Phase 2 **ESP** (data plane, IP protocol `50` or UDP-encapsulated `4500`) Security Associations (SAs).
- **Route-Based VPN vs. Policy-Based VPN**: Route-based VPNs use **VTI (Virtual Tunnel Interface)** so standard routing daemons (`FRR`/`bgpd`) run **eBGP** over the tunnel, enabling automatic failover and **ECMP** across multiple tunnels.
- **Direct Connect + VPN Failover**: Prefer Direct Connect over IPsec VPN using **AS-Path prepending** (shorter AS path on Direct Connect) or **Local Preference** (higher on Direct Connect) rather than relying solely on longest-prefix match, ensuring symmetric routing.
- **MTU & MSS Clamping**: IPsec ESP + VXLAN encapsulation reduces effective path MTU (typically `1400–1446` bytes). Configure TCP **MSS clamping** (e.g., `1360` bytes) on edge routers to prevent silent black-holing when PMTUD ICMP `Fragmentation Needed` packets are dropped.

---

## 6. Dependencies

| Component | Required Dependencies | Why Required |
| :--- | :--- | :--- |
| **Cloud VPC & Workload** | Non-overlapping CIDR plan, DHCP/DNS resolver (`VPC+2` or `168.63.129.16`), NTP (`169.254.169.123` / Chrony). | Routing tables require unique CIDRs; IAM STS tokens and TLS certs fail if clock skew exceeds 5 minutes. |
| **Hybrid IPsec + BGP** | Public static edge IP, UDP `500`/`4500` + IP proto `50` permitted, `strongSwan` (`swanctl`) or `Libreswan`, `FRR` (`bgpd`), `net.ipv4.ip_forward=1`. | IKEv2 key exchange and NAT-T require UDP `500/4500`; dynamic failover requires BGP keepalives/hold-timers. |
| **IaC Orchestration (Terraform/OpenTofu)** | Remote state backend with locking (e.g., S3 + DynamoDB or GCS + versioning), OIDC/STS CI credentials, provider plugins. | Prevents concurrent `apply` state corruption and eliminates static long-lived secrets in CI runners. |

---

## 7. Command-Line Interface

### 7.1 `aws` CLI (VPC & IAM Inspection — 13-Dimension Analysis)
1. **Binary identity**: `/usr/local/bin/aws` (AWS CLI v2, standalone Python-bundled binary).
2. **Purpose & problem solved**: Unified CLI for AWS control-plane APIs (VPCs, route tables, Transit Gateways, IAM, STS).
3. **Syntax grammar**: `aws [global-options] <service> <operation> [parameters]` (e.g., `aws ec2 describe-route-tables`).
4. **Options & modifiers**: `--region`, `--profile`, `--output json|table|text|yaml`, `--query` (JMESPath filtering), `--filters`, `--dry-run`.
5. **Input**: CLI flags, `file://` JSON payloads, env vars (`AWS_PROFILE`, `AWS_REGION`, `AWS_ACCESS_KEY_ID`/`AWS_SESSION_TOKEN`).
6. **Output**: JSON by default on `stdout`; API errors on `stderr`.
7. **Side effects**: Control-plane mutations (creating subnets, modifying routes, attaching policies) unless read-only `describe-*`/`get-*` or `--dry-run` is used.
8. **Permissions**: Governed by the authenticated IAM Principal's policies (e.g., `ec2:Describe*`, `iam:SimulatePrincipalPolicy`).
9. **Exit status**: `0` success; `255` AWS service/API error; `2` CLI syntax/parameter error; `252` unknown command.
10. **Verification**: `aws sts get-caller-identity` (confirms active IAM identity), `aws ec2 describe-vpcs`, `aws ec2 describe-vpn-connections`.
11. **Error diagnosis**:
    - `AccessDenied` / `UnauthorizedOperation`: Missing IAM permission or blocked by SCP/Permission Boundary.
    - `DryRunOperation`: Request would have succeeded without `--dry-run`.
12. **Discovery**: `aws help`, `aws ec2 help`, `aws ec2 describe-route-tables help`.
13. **Distribution/version notes**: Always prefer AWS CLI v2 (supports SSO/OIDC natively) over legacy v1 distro packages (`apt install awscli`).

### 7.2 `swanctl` (strongSwan IPsec — 13-Dimension Analysis)
1. **Binary identity**: `/usr/sbin/swanctl`; package `strongswan-swanctl` (Debian/Ubuntu) or `strongswan` (RHEL/EPEL).
2. **Purpose & problem solved**: Controls the strongSwan `charon` IKEv2 daemon via VICI socket (`/var/run/charon.vici`), loading IPsec configs and inspecting live SAs.
3. **Syntax grammar**: `swanctl --<command> [options]`
4. **Options & modifiers**: `--load-all` (load conns/secrets), `--list-sas` (active IKE/ESP SAs), `--list-conns`, `--initiate --child <name>`, `--terminate --ike <name>`.
5. **Input**: `/etc/swanctl/swanctl.conf` and `/etc/swanctl/conf.d/*.conf`.
6. **Output**: SA state (`ESTABLISHED`, `INSTALLED`, packet/byte counters, SPIs) on `stdout`; VICI/parse errors on `stderr`.
7. **Side effects**: Establishes/tears down kernel XFRM IPsec Security Associations (`ip xfrm state` / `ip xfrm policy`).
8. **Permissions**: `root` (or user in `charon`/VICI socket group).
9. **Exit status**: `0` success; non-zero on syntax error, unreachable VICI socket, or failed negotiation.
10. **Verification**: `swanctl --list-sas` + `ip xfrm state` + `ip -s link show vti0`.
11. **Error diagnosis**: `no proposal chosen` (IKE/ESP cipher/DH-group mismatch with cloud VPN gateway); `AUTHENTICATION_FAILED` (PSK or IKE ID mismatch).
12. **Discovery**: `man swanctl`, `man swanctl.conf`, `swanctl --help`.
13. **Distribution/version notes**: Replaces legacy `ipsec` (`starter`/`ipsec.conf`) interface in modern Debian 12 and RHEL 9 deployments.

### 7.3 `vtysh` (FRRouting BGP — 13-Dimension Analysis)
1. **Binary identity**: `/usr/bin/vtysh`; package `frr` (Debian/Ubuntu & RHEL).
2. **Purpose & problem solved**: Integrated shell for FRRouting daemons (`zebra`, `bgpd`) to inspect and configure BGP peering with cloud VPN/Direct Connect gateways.
3. **Syntax grammar**: `vtysh -c "<command>"` (batch) or interactive Cisco/IOS-like CLI.
4. **Options & modifiers**: `-c` (execute single command), `-b` (apply `/etc/frr/frr.conf`), `-d <daemon>`.
5. **Input**: `/etc/frr/frr.conf` or interactive TTY.
6. **Output**: BGP neighbor tables, RIB/FIB routes, AS-paths on `stdout`.
7. **Side effects**: Modifies live routing daemons and kernel routing table (`zebra` -> Netlink).
8. **Permissions**: `root` or member of `frrvty` group.
9. **Exit status**: `0` success; non-zero on daemon socket error or invalid syntax.
10. **Verification**: `vtysh -c "show bgp summary"`, `vtysh -c "show ip bgp"`, `ip route show proto bgp`.
11. **Error diagnosis**: BGP state stuck in `Active` or `Connect` (TCP `179` blocked, wrong peer IP, or `ebgp-multihop` missing when peering over loopback).
12. **Discovery**: `man vtysh`, interactive `?` completion.
13. **Distribution/version notes**: Enable `bgpd=yes` in `/etc/frr/daemons` before starting `frr.service`.

---

## 8. Configuration Language

### 8.1 Cloud IAM Policy Language (JSON)
- **Purpose & parser**: Evaluated by cloud authorization engine on every API request.
- **Structure**: JSON object with `Version` (`"2012-10-17"`) and `Statement` array. Each statement contains `Sid`, `Effect` (`"Allow"` | `"Deny"`), `Action` (e.g., `"s3:GetObject"`), `Resource` (ARN), and optional `Condition` (e.g., `IpAddress`, `StringEquals`, `Bool: aws:SecureTransport`).
- **Scope & precedence**: Explicit `Deny` > Explicit `Allow` > Implicit `Deny`. Cross-account access requires *both* the identity policy and the target resource policy to allow the action.
- **Validation**: `aws iam simulate-principal-policy`, IAM Access Analyzer, `cfn-lint` / `checkov`.

### 8.2 Infrastructure as Code — Terraform / OpenTofu HCL
- **Purpose & parser**: Declarative graph-based HCL2 language compiled into a dependency DAG and reconciled against remote state (`terraform.tfstate`).
- **Lexical & syntactic structure**: Blocks (`resource "aws_vpc" "main" { ... }`, `data`, `module`, `variable`, `output`), expressions, string interpolation (`"${var.env}-vpc"`), `#` or `//` comments.
- **Data types**: Primitives (`string`, `number`, `bool`), collections (`list`, `map`, `set`), structural (`object`, `tuple`).
- **Scope & precedence**: Variables resolved via precedence: CLI `-var` / `-var-file` > `*.auto.tfvars` > `terraform.tfvars` > `TF_VAR_*` env vars > `default`.
- **Validation**: `terraform fmt -check`, `terraform validate`, `terraform plan -out=tfplan`.
- **Error behavior**: Fail-closed on syntax/type errors; partial failures during `apply` leave already-created resources recorded in state, requiring idempotent re-run after fixing the failing resource.

---

## 9. Installation and Implementation

### Manual Deployment of a Hybrid IPsec + BGP Edge Gateway (Linux)
Before automating with Terraform/Ansible, build a Linux hybrid router manually to understand kernel XFRM, VTI, and BGP mechanics.

1. **Install Packages**:
   - **Debian/Ubuntu**: `sudo apt-get update && sudo apt-get install -y strongswan-swanctl frr`
   - **RHEL/Rocky**: `sudo dnf install -y epel-release && sudo dnf install -y strongswan frr`

2. **Kernel Forwarding & Sysctl (`/etc/sysctl.d/99-hybrid-router.conf`)**:
   ```ini
   net.ipv4.ip_forward = 1
   net.ipv4.conf.all.rp_filter = 0
   net.ipv4.conf.default.rp_filter = 0
   net.ipv4.conf.eth0.disable_policy = 1
   ```
   *(Disabling `rp_filter` or using loose mode `2` is required for asymmetric multi-tunnel ECMP; `disable_policy` on VTI/physical interfaces prevents double-policy drops.)* Apply with `sudo sysctl --system`.

3. **Create VTI Tunnel Interface**:
   ```bash
   sudo ip link add vti0 type vti local 203.0.113.10 remote 198.51.100.20 key 100
   sudo ip addr add 169.254.10.2/30 dev vti0
   sudo ip link set vti0 mtu 1419 up
   sudo sysctl -w net.ipv4.conf.vti0.disable_policy=1
   ```

4. **Configure `swanctl` (`/etc/swanctl/conf.d/aws-vpn.conf`)**:
   ```hcl
   connections {
     aws-tunnel1 {
       version = 2
       local_addrs  = 203.0.113.10
       remote_addrs = 198.51.100.20
       if_id_in = 100
       if_id_out = 100
       local { auth = psk; id = 203.0.113.10 }
       remote { auth = psk; id = 198.51.100.20 }
       children {
         vti-child {
           local_ts  = 0.0.0.0/0
           remote_ts = 0.0.0.0/0
           esp_proposals = aes256gcm16-prfsha256-ecp256
           dpd_action = restart
         }
       }
     }
   }
   ```

5. **Configure FRR BGP (`/etc/frr/daemons` & `/etc/frr/frr.conf`)**:
   Enable `bgpd=yes` in `/etc/frr/daemons`, then configure `/etc/frr/frr.conf`:
   ```text
   router bgp 65010
    bgp router-id 169.254.10.2
    neighbor 169.254.10.1 remote-as 64512
    !
    address-family ipv4 unicast
     network 10.100.0.0/16
     neighbor 169.254.10.1 route-map OUT-TO-CLOUD out
    exit-address-family
   !
   ip prefix-list ONPREM-NETS seq 10 permit 10.100.0.0/16
   route-map OUT-TO-CLOUD permit 10
    match ip address prefix-list ONPREM-NETS
   ```
   Restart services: `sudo systemctl enable --now strongswan frr` and load SAs with `sudo swanctl --load-all`.

---

## 10. Verification

1. **IPsec Tunnel & XFRM Verification**:
   ```bash
   sudo swanctl --list-sas
   sudo ip xfrm state | grep -E 'src|dst|spi'
   ```
   *Expected*: `ESTABLISHED`, `INSTALLED`, non-zero `bytes_i` / `bytes_o` counters.

2. **BGP Peering & Route Exchange**:
   ```bash
   sudo vtysh -c "show bgp summary"
   ip route show proto bgp
   ```
   *Expected*: Peer `169.254.10.1` in `Established` state (numeric `PfxRcd` count, not `Active`/`Idle`), and cloud VPC CIDR (`10.10.0.0/16`) installed via `dev vti0`.

3. **Cloud Control-Plane & IAM Verification**:
   ```bash
   aws sts get-caller-identity
   aws ec2 describe-route-tables --filters Name=vpc-id,Values=vpc-0123456789abcdef0 --query 'RouteTables[].Routes'
   ```
   *Expected*: Valid ARN/Account; route table shows `10.100.0.0/16` pointing to `tgw-*` or `vgw-*`.

4. **End-to-End Data-Plane & MTU Probe**:
   ```bash
   ping -M do -s 1372 -c 4 10.10.1.50
   ```
   *Expected*: 0% packet loss without fragmentation.

---

## 11. Troubleshooting

### 10-Step Structured Engineering Diagnostic Method
1. **Define symptom**: Control-plane API error (`AccessDenied`), data-plane drop, or BGP route flap?
2. **Establish scope**: Single subnet/ENI, single AZ, single region, or hybrid link?
3. **Verify IAM & SCPs**: Check `aws sts get-caller-identity` and `iam simulate-principal-policy`.
4. **Inspect Cloud Route Tables**: Verify longest-prefix match and target (`igw`, `nat`, `tgw`, `vgw`) on *both* source and destination subnets.
5. **Inspect Stateful & Stateless Firewalls**: Check Security Groups (egress + ingress) and NACLs (both inbound and ephemeral `1024-65535` return).
6. **Verify Hybrid Tunnel (IKE/ESP)**: `swanctl --list-sas`, `journalctl -u strongswan` (NAT-T UDP `4500`, DPD timeouts, proposal mismatch).
7. **Verify BGP Control Plane**: `vtysh -c "show bgp summary"`, prefix-lists, AS-path prepending, and `max-routes` limits.
8. **Check Kernel Forwarding & `rp_filter`**: `sysctl net.ipv4.ip_forward`, `net.ipv4.conf.*.rp_filter`, `ip xfrm state`.
9. **Test MTU / MSS**: `ping -M do -s 1472` vs `1372` and `tcpdump -ni vti0` for dropped oversized TLS packets.
10. **Trace with Cloud Flow Logs / Reachability Analyzer**: Enable VPC Flow Logs (`REJECT` vs `ACCEPT`) to distinguish firewall drops from missing return routes.

### Common Real Failure Modes
| Failure Mode | Symptom | Root Cause | Remediation |
| :--- | :--- | :--- | :--- |
| **Asymmetric Routing / `rp_filter` Drop** | Packets arrive on `vti0` (`tcpdump` sees them), but application never receives them. | Strict `rp_filter=1` drops packets arriving on an interface that isn't the outbound route. | Set `rp_filter=0` or `2` (loose) on VTI interfaces and fix BGP MED/AS-Path symmetry. |
| **NACL Ephemeral Port Blackhole** | Inbound HTTPS (`443`) reaches EC2, but client hangs waiting for response. | NACL is stateless; inbound `443` allowed, but outbound `1024-65535` (or inbound `1024-65535` for outbound calls) denied. | Add explicit ephemeral port allow rule (`1024-65535/tcp`) in NACL. |
| **IPsec MTU Blackhole** | `ping` works, TCP handshake succeeds, but TLS handshake or large HTTP responses stall. | ESP + overlay overhead exceeds 1500B and ICMP `Frag Needed` is filtered. | Clamp TCP MSS to `1360` on edge router / `nftables` (`tcp flags syn tcp option maxseg size set 1360`). |
| **NAT Gateway Cross-AZ Egress Shock** | Unexpectedly high monthly cloud network bill. | Private instances in AZ-a routing to a NAT GW in AZ-b, or S3/DynamoDB traffic traversing NAT GW instead of Gateway VPC Endpoints. | Deploy one NAT GW per AZ and enable Gateway VPC Endpoints for S3/DynamoDB. |

---

## 12. Security

1. **Zero Standing Static Credentials**: Replace long-lived IAM user access keys with **OIDC federation** (GitHub Actions / Kubernetes IRSA / Workload Identity) and **IMDSv2** (`HttpTokens=required`).
2. **Least Privilege & Guardrails**: Enforce Organization **SCPs** (deny disabling CloudTrail, deny public S3 buckets, restrict regions) and **Permission Boundaries** on developer-created roles.
3. **Private Connectivity**: Use **PrivateLink / VPC Endpoints** so database, KMS, and object-storage traffic never traverses the public internet.
4. **Hybrid Encryption**: Direct Connect / ExpressRoute circuits are physically private at L1/L2, **not encrypted** by default; layer **MACsec** (802.1AE) on the fiber link or **IPsec** over Direct Connect for end-to-end confidentiality.
5. **IaC State Security**: Encrypt remote Terraform state at rest (KMS), restrict read access via IAM (state files often contain sensitive outputs), and run automated policy-as-code (`OPA`/`checkov`) in CI.

---

## 13. Advanced Engineering

### FinOps & Architectural Cost Trade-offs
Cloud network and compute pricing heavily penalizes naive distributed designs:
- **Cross-AZ & Cross-Region Data Transfer**: Replication traffic (Kafka `acks=all` across 3 AZs, multi-AZ DBs, cross-region active-active) incurs per-GB transfer fees. Minimize cross-AZ chatter using **topology-aware routing** (e.g., Kubernetes `TopologyAwareHints`, Kafka `rack.awareness` / `client.rack` follower fetching).
- **NAT Gateway vs. VPC Endpoints**: NAT Gateways charge per-hour *plus* per-GB processed. Routing high-volume S3/ECR pulls through S3 Gateway Endpoints eliminates NAT processing charges entirely.
- **Compute Commitments**: Combine **Savings Plans / Reserved Instances** for baseline steady-state capacity with **Spot / Preemptible** instances (with graceful `SIGTERM` 2-minute interruption handlers) for stateless batch and autoscaling tiers.
- **Anycast vs. GeoDNS**: Use BGP Anycast for DDoS absorption and sub-second PoP failover; remember that stateful TCP connections can break if BGP routes flap mid-flow unless the edge uses **Maglev/consistent-hashing** across backend PoP servers.

---

## 14. Laboratory

### Lab L2-A: Multi-Subnet VPC, NACL Fault Injection, and Hybrid BGP/IPsec Simulation

1. **Learning Objective**: Build a segmented network topology (simulated via Linux network namespaces or cloud VPC + Terraform), validate routing/firewall isolation, and diagnose injected NACL/MTU/BGP faults.
2. **Required Knowledge**: `ip netns`, `nftables`, `strongSwan`/`vtysh`, CIDR subnetting, cloud VPC route/SG/NACL semantics.
3. **Required Environment**: Linux host (VM) with `iproute2`, `nftables`, `frr`, `tcpdump`, and optionally an AWS/GCP sandbox account.
4. **Topology**:
   ```
   [Client NS: 203.0.113.2] <--> [Edge/IGW NS] <--> [Public Subnet: 10.10.1.0/24]
                                                          |
                                                    (NACL + Router)
                                                          |
                                                    [Private Subnet: 10.10.2.0/24]
   ```
5. **Addressing & Naming Plan**:
   - `ns-client`: `203.0.113.2/24` | `ns-router` (VPC Router/NACL): `203.0.113.1/24`, `10.10.1.1/24`, `10.10.2.1/24` | `ns-app`: `10.10.2.10/24`.
6. **Initial Conditions**: Clean Linux VM with `ip_forward=1` inside `ns-router`.
7. **Tasks**:
   - Step 1: Create the 3 namespaces and `veth` pairs connecting them, assigning IPs and default routes.
   - Step 2: Implement a **stateless NACL** in `ns-router` using `nftables` that allows inbound TCP `443` to `10.10.2.10` and outbound ephemeral `1024-65535`.
   - Step 3: Start a test listener (`python3 -m http.server 443` or `nc -l 443`) in `ns-app` and verify connectivity from `ns-client`.
   - Step 4: Execute the two fault injections below.
8. **Expected Behavior**:
   - Baseline: `nc -zv 10.10.2.10 443` from `ns-client` succeeds.
   - Under Fault 1 & 2: Connection stalls at `SYN_SENT` or large transfers hang.
9. **Verification Commands & Expected Outputs**:
   ```bash
   sudo ip netns exec ns-client curl -v http://10.10.2.10:443
   # Expected: HTTP 200 OK
   ```
10. **Failure Scenarios (Fault Injection)**:
    - **Fault 1 (Stateless NACL Misconfiguration)**: Remove the outbound ephemeral `1024-65535` allow rule in `ns-router`'s `nftables` chain. Observe `SYN` arriving at `ns-app` and `SYN-ACK` being dropped at `ns-router`.
    - **Fault 2 (MTU Blackhole)**: Lower the `veth` MTU on the intermediate link to `1300` (`ip netns exec ns-router ip link set veth-app mtu 1300`) and drop ICMP `type destination-unreachable code fragmentation-needed`. Attempt a 4KB HTTP response.
11. **Systematic Troubleshooting Guide**:
    - Run `sudo ip netns exec ns-router tcpdump -ni any tcp port 443` to see asymmetric/dropped `SYN-ACK`.
    - Run `sudo ip netns exec ns-router nft list ruleset` to inspect stateless NACL counters.
    - Test path MTU with `sudo ip netns exec ns-client ping -M do -s 1400 10.10.2.10`.
12. **Cleanup and Recovery**:
    - Restore the ephemeral `1024-65535` rule, restore MTU to `1500` (or add TCP MSS clamping `1260`), or delete namespaces (`sudo ip netns del ns-client ns-router ns-app`).
13. **Further Experiments**:
    - Provision the exact same 3-tier VPC + Transit Gateway + S3 Gateway Endpoint in Terraform and run `terraform plan` to inspect the dependency DAG.

---

## 15. Assessment

| Level | Focus | Assessment Task / Question |
| :--- | :--- | :--- |
| **Level 1 (Foundational)** | Concepts & Vocabulary | Contrast a **Security Group** and a **Network ACL** across statefulness, attachment point, rule evaluation, and explicit deny support. |
| **Level 2 (Operational)** | CLI & Inspection | Use `swanctl --list-sas` and `vtysh -c "show bgp summary"` to determine whether a hybrid VPN failure is in IKEv2/IPsec (L3/crypto) or BGP (control plane). |
| **Level 3 (Implementation)** | Configuration & Deployment | Write an IAM Policy JSON statement allowing an EC2 instance role to read objects only from `arn:aws:s3:::sea-prod-data/*` and only over TLS (`aws:SecureTransport = true`). |
| **Level 4 (Diagnostics)** | Troubleshooting | A hybrid Direct Connect + backup IPsec VPN setup works, but outbound traffic uses Direct Connect while inbound traffic returns via IPsec VPN, causing firewall drops. Diagnose and fix the BGP routing asymmetry. |
| **Level 5 (Architecture)** | Trade-off Design | Architect a multi-region active-active web platform serving EU and US users with RPO < 5s, RTO < 30s, and strict FinOps controls on cross-region egress. Justify your Anycast/DNS, database replication, and VPC endpoint choices. |

---

## 16. References

1. Rekhter, Y., Li, T., & Hares, S. (2006). *A Border Gateway Protocol 4 (BGP-4)*. IETF RFC 4271.
2. Abley, J., & Lindqvist, K. (2006). *Operation of Anycast Services*. IETF RFC 4786.
3. McPherson, D., et al. (2014). *Architectural Considerations of IP Anycast*. IETF RFC 7094.
4. Kent, S., & Seo, K. (2005). *Security Architecture for the Internet Protocol (IPsec)*. IETF RFC 4301.
5. Kaufman, C., et al. (2014). *Internet Key Exchange Protocol Version 2 (IKEv2)*. IETF RFC 7296.
6. Mahalingam, M., et al. (2014). *Virtual eXtensible Local Area Network (VXLAN)*. IETF RFC 7348.
7. Rekhter, Y., et al. (1996). *Address Allocation for Private Internets*. IETF RFC 1918.
8. Official Documentation: [AWS VPC & Transit Gateway Documentation](https://docs.aws.amazon.com/vpc/), [AWS IAM Documentation](https://docs.aws.amazon.com/iam/), [strongSwan Documentation](https://docs.strongswan.org/), [FRRouting User Guide](https://docs.frrouting.org/), [OpenTofu / Terraform HCL Language](https://developer.hashicorp.com/terraform/language).
9. Linux `man-pages`: `ip-netns(8)`, `ip-xfrm(8)`, `nft(8)`, `sysctl.conf(5)`.
