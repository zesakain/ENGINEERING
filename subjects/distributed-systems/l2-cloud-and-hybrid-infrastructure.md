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
1. **Elasticity & Capital Efficiency:** Provisions compute and network capacity via API in seconds rather than 8–12 week hardware procurement cycles.
2. **Multi-Tenant Isolation:** Runs untrusted workloads on shared physical hypervisors and underlay networks with strict cryptographic and virtualized L2/L3 isolation.
3. **Global Reach & Blast-Radius Containment:** Isolates faults to Availability Zones (AZs) and Regions while routing users to the nearest healthy edge Point of Presence (PoP).
4. **Hybrid Continuity:** Bridges legacy on-premises data centers, regulated workloads, and cloud-native services over deterministic, encrypted, or dedicated private circuits.

### Why That Problem Exists
Multi-tenant data centers cannot give tenants raw L2 broadcast access to physical Top-of-Rack (ToR) switches or physical firewall appliances per customer. Instead, cloud providers decouple the **virtual overlay network** (VXLAN/GENEVE-like encapsulation, SDN flow tables) from the **physical underlay**, and replace physical network perimeters with **identity-centric control planes (IAM)** and **stateful virtual firewalls (Security Groups)**.

### Alternatives and Historical Motivation
- **Colocation + Bare-Metal Provisioning:** Predictable unit economics at massive steady-state scale, but slow elasticity and high operational overhead for global Anycast/multi-region presence.
- **On-Premises Private Cloud (OpenStack / VMware VCF):** Brings cloud-like APIs on-premises, but still constrained by physical capacity ceilings and hardware lifecycle management.
- **Public Cloud + Hybrid Interconnect:** Combines elastic public cloud APIs with dedicated private links (Direct Connect / ExpressRoute) and BGP/IPsec for regulated or latency-sensitive on-premises systems.

---

## 2. History and Terminology

### Historical Evolution
- **2006–2009 — IaaS & VPC Emergence:** AWS launched EC2/S3 (2006) initially on a flat shared network ("EC2-Classic"), then introduced **Amazon VPC** (2009) to provide isolated RFC 1918 subnets, route tables, and VPN gateways.
- **2010–2015 — SDN Overlays & Cloud IAM:** Providers replaced hardware L2/L3 appliances with custom SDN controllers (e.g., AWS Nitro/Hyperplane, Google Andromeda, Azure VFP) and fine-grained JSON/RBAC IAM with temporary STS credentials.
- **2016–Present — Transit Hubs, Anycast & FinOps:** Transit Gateways replaced $O(N^2)$ VPC peering meshes; cloud providers deployed global Anycast edge networks (CloudFront, Cloudflare, GCP Global LB); **FinOps** emerged as a discipline as variable cloud egress and idle capacity overtook hardware CapEx.

### Cloud Architecture and Hybrid Networking Primitives
Engineering scalable hybrid infrastructure requires understanding software-defined cloud networking and authorization boundaries:
- **Cloud Service Responsibility Tiers (`IaaS` / `PaaS` / `SaaS`)**: The shared responsibility spectrum. Infrastructure as a Service manages physical hardware and virtualization; Platform as a Service abstracts OS maintenance and runtime scaling; Software as a Service manages end-to-end application delivery.
- **Software-Defined Virtual Networks (`VPC` / `VNet`)**: Isolated logical Layer 3 overlay networks (such as AWS Virtual Private Cloud or Azure Virtual Network) providing isolated RFC 1918 CIDR blocks, software routing tables, and gateway endpoints decoupled from physical underlying hardware.
- **Availability Zones (`AZ`)**: One or more physically separated data centers within a metropolitan Region featuring independent power grids, cooling infrastructure, and network fabrics, interconnected via high-bandwidth, sub-2ms latency fiber links.
- **Egress Routing Mechanisms (`IGW` vs. `NAT GW`)**: An Internet Gateway (`IGW`) provides 1:1 stateless mapping between public and private IP addresses for public subnets. A NAT Gateway (`NAT GW`) provides stateful outbound SNAT for private subnets, shielding backend workloads from unsolicited inbound internet traffic.
- **Hub-and-Spoke Interconnects (`TGW`)**: Transit Gateways function as regional Layer 3 virtual routers, interconnecting thousands of VPCs, on-premises data centers, and VPN endpoints without the combinatorial complexity of full-mesh VPC peering.
- **Perimeter vs. Network Filtering (`SG` vs. `NACL`)**: Security Groups (`SG`) are stateful firewalls attached directly to elastic network interfaces (`ENI`), evaluating allow-only rules. Network Access Control Lists (`NACL`) are stateless packet filters applied at subnet boundaries evaluating ordered allow and deny rules.
- **Identity Federation & Token Services (`IAM` / `STS`)**: Cloud identity frameworks. Security Token Services issue short-lived cryptographic credentials (`AssumeRole`) via OpenID Connect (`OIDC`) federation, eliminating static long-lived API access keys.
- **Dedicated Hybrid Interconnects (`Direct Connect` / `ExpressRoute`)**: Physical private circuits terminating into cloud edge routers using IEEE 802.1Q VLAN trunking and dynamic BGP peering, bypassing the public internet for deterministic latency and high throughput.
- **Global Anycast Routing**: Routing architectures where geographically distributed edge PoPs advertise identical BGP prefixes, allowing upstream internet routers to steer clients to the nearest topological point of presence.
- **Disaster Bounds & FinOps Disciplines**: Recovery Point Objectives (`RPO`) and Recovery Time Objectives (`RTO`) establish resilience boundaries. Cloud financial operations (`FinOps`) aligns architectural decisions with unit cost economics and egress efficiency.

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
- **CIDR Planning:** Allocate non-overlapping RFC 1918 blocks (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`) across regions, environments, and on-premises networks. Overlapping CIDRs break Transit Gateway routing and require complex NAT translation.
- **Public vs. Private Subnets:** Determined solely by the **Route Table**:
  - *Public Subnet:* Default route `0.0.0.0/0 -> Internet Gateway (IGW)`. Instances require a public IPv4/IPv6 to communicate externally.
  - *Private Subnet:* Default route `0.0.0.0/0 -> NAT Gateway` (for outbound-only internet) or no `0.0.0.0/0` route (fully isolated).
- **Security Groups vs. NACLs:**
  - **Security Groups:** Stateful (return traffic automatically permitted), evaluate all rules together (allow-only), can reference other Security Group IDs (dynamic membership).
  - **NACLs:** Stateless (must explicitly allow both inbound *and* ephemeral return ports `1024-65535`), evaluated in ascending rule-number order, support explicit `DENY` rules.

### 3.3 Cloud IAM Fundamentals
Modern cloud IAM evaluates authorization using a **Default Deny -> Explicit Deny -> Explicit Allow** model:
1. **Authentication:** Verifies the principal (IAM Role, OIDC federated identity, Workload Identity). Long-lived static access keys are an anti-pattern; use **STS temporary credentials** (`AssumeRole` / IMDSv2).
2. **Authorization:** Evaluates Identity-based policies, Resource-based policies (e.g., S3 bucket policy, KMS key policy), **Permission Boundaries**, and **Service Control Policies (SCPs)** at the organization level. An explicit `Deny` anywhere overrides all `Allow` statements.

### 3.4 Anycast BGP, ECMP, and Consistent Hashing
- **GeoDNS / Latency-Based DNS:** Authoritative DNS returns different A/AAAA records based on client resolver IP/EDNS Client Subnet (ECS). Subject to DNS TTL caching delays during failover.
- **BGP Anycast & ECMP:** Multiple edge PoPs announce the same `/24` IPv4 (or `/48` IPv6) prefix via BGP. Internet routers select the nearest PoP using the **BGP Best-Path Selection** tie-breaker chain:
  1. Highest **Local Preference** (intra-AS) $\rightarrow$ 2. Shortest **AS-Path** $\rightarrow$ 3. Lowest **Origin** (`IGP < EGP < Incomplete`) $\rightarrow$ 4. Lowest **MED** (Multi-Exit Discriminator) $\rightarrow$ 5. **eBGP** preferred over iBGP $\rightarrow$ 6. Lowest **IGP metric** to next-hop $\rightarrow$ 7. Lowest **Router ID**.
  When multiple equal-cost paths exist, routers apply **ECMP (Equal-Cost Multi-Path)** 5-tuple hashing:
  $$\text{path\_index} = \text{hash}(\text{src\_ip},\; \text{dst\_ip},\; \text{proto},\; \text{src\_port},\; \text{dst\_port}) \bmod N$$
  *Why Stateful TCP Needs Consistent Hashing (Maglev):* With naive modulo hashing ($\bmod N$), if $N$ changes from $10$ to $9$ (a router/backend fails or BGP flaps), $\sim 90\%$ of flows re-hash to different backends and drop TCP state (`RST`). **Consistent hashing** (such as Google's **Maglev** lookup table) ensures only $\sim 1/N$ flows move when a backend changes, preserving TCP connections across topology updates.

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
4. **IMDSv2 (Instance Metadata Service):** Hypervisors intercept link-local `169.254.169.254` HTTP requests and enforce session-token headers (`X-aws-ec2-metadata-token`) plus IP TTL=1 (`PUT` token) to prevent SSRF attacks from stealing IAM role credentials.

### 5.2 Hybrid Routing Mechanics (IPsec + BGP + MTU Math)
- **Site-to-Site IPsec (RFC 4301 / 7296):** Negotiates **IKEv2** Phase 1 (control plane, UDP `500`/`4500` NAT-T) and Phase 2 **ESP** (data plane, IP protocol `50` or UDP-encapsulated `4500`) Security Associations (SAs).
- **Direct Connect + VPN Failover:** Prefer Direct Connect over IPsec VPN using **AS-Path prepending** (shorter AS path on Direct Connect) or **Local Preference** (higher on Direct Connect) rather than relying solely on longest-prefix match, ensuring symmetric routing.
- **MTU & MSS Clamping Math:**
  Standard Ethernet MTU is `1500` bytes. IPsec ESP with NAT-T adds:
  $$20\text{B (outer IP)} + 8\text{B (UDP 4500)} + 8\text{B (ESP hdr)} + 8\text{B (IV)} + \le 15\text{B (padding)} + 16\text{B (GCM ICV)} \approx 75\text{ bytes}$$
  Thus effective tunnel MTU is $\sim 1419\text{–}1425\text{ bytes}$. Subtracting `20B IP + 20B TCP` gives a safe **TCP MSS clamp of `1360` bytes** (`1360 + 40 = 1400 < 1419`), preventing silent black-holing when intermediate firewalls drop ICMP `Fragmentation Needed`.

---

## 6. Dependencies

| Component | Required Dependencies | Why Required |
| :--- | :--- | :--- |
| **Cloud VPC & Workload** | Non-overlapping CIDR plan, DHCP/DNS resolver (`VPC+2` or `168.63.129.16`), NTP (`169.254.169.123` / Chrony). | Routing tables require unique CIDRs; IAM STS tokens and TLS certs fail if clock skew exceeds 5 minutes. |
| **Hybrid IPsec + BGP** | Public static edge IP, UDP `500`/`4500` + IP proto `50` permitted, `strongSwan` (`swanctl`) or `Libreswan`, `FRR` (`bgpd`), `net.ipv4.ip_forward=1`. | IKEv2 key exchange and NAT-T require UDP `500/4500`; dynamic failover requires BGP keepalives/hold-timers. |
| **IaC Orchestration (Terraform/OpenTofu)** | Remote state backend with locking (e.g., S3 + DynamoDB or GCS + versioning), OIDC/STS CI credentials, provider plugins. | Prevents concurrent `apply` state corruption and eliminates static long-lived secrets in CI runners. |

---

## 7. Command-Line Interface

### 7.1 `swanctl` — Full 10-Part Command Pedagogy

- **A. Problem & Motivation:** Legacy `ipsec` (`ipsec.conf`/`starter`) tools mixed configuration syntax with coarse status dumps. Modern Linux strongSwan separates the `charon` IKEv2 daemon from `swanctl`, which communicates over the binary **VICI** (Versatile IKE Control Interface) socket to atomically load configs, inspect Security Associations (SAs), and diagnose Phase 1/Phase 2 negotiation failures.
- **B. Command Identity:** `/usr/sbin/swanctl` (`strongswan-swanctl` on Debian/Ubuntu; `strongswan` on RHEL/EPEL).
- **C. Syntax Grammar:** `swanctl --<command> [options]`
- **D. Token-by-Token Explanation:**
  ```bash
  sudo swanctl --list-sas --ike aws-tunnel1
  ```
  - `swanctl`: Invokes the VICI client CLI.
  - `--list-sas`: Queries `charon` for all active IKEv2 (Phase 1) and CHILD_SA / ESP (Phase 2) tunnels.
  - `--ike aws-tunnel1`: Filters output to the named IKE connection `aws-tunnel1` (defined in `/etc/swanctl/conf.d/*.conf`).
- **E. Engineering Decision Analysis (IPsec VTI vs. GRE over IPsec vs. Policy-Based VPN):**
  - **Policy-Based VPN:** Uses static XFRM traffic selectors (`local_ts = 10.100.0.0/16`, `remote_ts = 10.10.0.0/16`). Cannot run dynamic routing protocols (BGP) or ECMP cleanly.
  - **GRE over IPsec:** Encapsulates IP inside GRE (adds 4–24 bytes extra overhead) and then encrypts the GRE packet in IPsec Transport Mode. Supports multicast/OSPF, but wastes MTU.
  - **Route-Based IPsec VTI (Virtual Tunnel Interface — Preferred for Cloud):** Uses `0.0.0.0/0` wildcard traffic selectors bound to a kernel `vti0` interface via `if_id_in`/`if_id_out` XFRM marks. Standard routing daemons (`FRR`/`bgpd`) run eBGP directly over `vti0` with **zero GRE overhead** and native **ECMP** across dual tunnels.
- **F. Input/Output Semantics:** Reads `/etc/swanctl/swanctl.conf` and `/etc/swanctl/conf.d/*.conf`; prints SA states (`ESTABLISHED`, `INSTALLED`), SPIs, and `bytes_i`/`bytes_o` counters to `stdout`; VICI/parse errors to `stderr`.
- **G. Reproducible Execution & Observation:**
  ```bash
  sudo swanctl --load-all          # Atomically loads conns + PSKs/certs
  sudo swanctl --list-sas          # Verify ESTABLISHED & INSTALLED
  sudo ip xfrm state               # Cross-verify kernel SPIs and cipher suites
  ```
- **H. Variations & Counterexamples:**
  - *Variation:* `sudo swanctl --initiate --child vti-child` (manually brings up a tunnel instead of waiting for `dpd_action=start` or interesting traffic).
  - *Counterexample:* Editing `/etc/swanctl/conf.d/*.conf` and running `systemctl restart strongswan` instead of `swanctl --load-all`—drops all active tunnels unnecessarily.
- **I. Verification & Troubleshooting:**
  - `no proposal chosen` → IKE/ESP cipher, PRF, or DH-group mismatch with the cloud VPN gateway.
  - `AUTHENTICATION_FAILED` → Pre-shared key (PSK) or IKE identity (`local.id` behind NAT) mismatch.
- **J. Discovery & Transfer:** `man swanctl`, `man swanctl.conf`, `swanctl --help`.

### 7.2 `vtysh` — Full 10-Part Command Pedagogy

- **A. Problem & Motivation:** FRRouting splits routing protocols into separate Linux daemons (`zebra` for kernel Netlink RIB/FIB, `bgpd` for BGP). `vtysh` provides a single unified Cisco/IOS-style CLI to inspect BGP neighbor states, prefix-lists, AS-paths, and live routes without restarting daemons.
- **B. Command Identity:** `/usr/bin/vtysh` (package `frr` on Debian/Ubuntu & RHEL).
- **C. Syntax Grammar:** `vtysh -c "<command>"` (batch/scripted) or `vtysh` (interactive TTY).
- **D. Token-by-Token Explanation:**
  ```bash
  sudo vtysh -c "show bgp ipv4 unicast neighbors 169.254.10.1 received-routes"
  ```
  - `vtysh`: Invokes the FRR integrated shell.
  - `-c "..."`: Executes a single non-interactive command and exits (ideal for scripts and verification).
  - `show bgp ipv4 unicast`: Queries `bgpd` for the IPv4 unicast address family.
  - `neighbors 169.254.10.1 received-routes`: Displays all prefixes advertised by the cloud VGW/TGW peer *before* inbound `route-map` filtering (requires `soft-reconfiguration inbound` or BGP Route Refresh).
- **E. Engineering Decision Analysis (BGP Dynamic Routing vs. Static Routes):**
  - **Static Routes:** Simple for a single link, but cannot detect silent upstream black-holes or automatically fail over between Direct Connect and backup IPsec VPN.
  - **eBGP:** Detects peer failure via hold-timers (`keepalive 10s`, `hold 30s`) or BFD (sub-second), supports active/active **ECMP** across dual VPN tunnels, and controls symmetry via **AS-Path prepending** and **Local Preference**.
- **F. Input/Output Semantics:** Reads `/etc/frr/frr.conf`; outputs BGP neighbor tables, RIB/FIB entries, and AS-paths to `stdout`. Exit `0` on success; non-zero on daemon socket error or invalid syntax.
- **G. Reproducible Execution & Observation:**
  ```bash
  sudo vtysh -c "show bgp summary"
  ip route show proto bgp          # Confirm zebra installed BGP routes into kernel FIB
  ```
- **H. Variations & Counterexamples:**
  - *Variation:* `sudo vtysh -c "clear bgp 169.254.10.1 soft in"` (non-disruptive route-map re-evaluation without tearing down the TCP `179` session).
  - *Counterexample:* Running `clear bgp *` (hard reset) in production—tears down all BGP sessions and drops traffic during reconvergence.
- **I. Verification & Troubleshooting:** Neighbor stuck in `Active` or `Connect` → TCP `179` blocked by firewall/NACL, wrong peer IP, or missing `ebgp-multihop` when peering over loopbacks.
- **J. Discovery & Transfer:** `man vtysh`, interactive `?` completion.

---

### Quick Reference (13-Dimension Summaries)
- **`aws` CLI:** `/usr/local/bin/aws` (AWS CLI v2); `aws [global] <svc> <op> [params]`; `--region`, `--profile`, `--output`, `--query` (JMESPath), `--dry-run`; exit `0` ok, `255` API err, `2` syntax; `aws sts get-caller-identity`; `aws help`.
- **`swanctl`:** `/usr/sbin/swanctl`; `swanctl --<cmd>`; `--load-all`, `--list-sas`, `--initiate`, `--terminate`; `/etc/swanctl/conf.d/*.conf`; `root`/VICI group; `man swanctl`.
- **`vtysh`:** `/usr/bin/vtysh` (`frr`); `vtysh -c "<cmd>"`; `/etc/frr/frr.conf`; `root`/`frrvty` group; `man vtysh`.

---

## 8. Configuration Language

### 8.1 AWS IAM Policy Language (Character-Level & Semantic Analysis)
- **Parser:** Strict RFC 8259 JSON parser evaluated by the AWS IAM authorization engine on every API request.
- **Character-Level Rules:**
  - **Strict JSON:** Keys and string values **must** use double quotes (`"..."`; single quotes `'...'` are syntax errors). **Trailing commas** after the last element of an object `{...}` or array `[...]` are **forbidden** and fail validation. **Comments** (`#` or `//`) are **forbidden**.
  - **ARN 6-Part Colon Syntax:** `arn:partition:service:region:account-id:resource` (e.g., `arn:aws:s3:::sea-prod-data/*`—note empty `region` and `account-id` for S3 bucket ARNs).
  - **Wildcards & Policy Variables:** `*` matches zero or more characters; `?` matches a single character. Policy variables use `${...}` (e.g., `${aws:username}`).
- **Semantic Rules (Evaluation Order & Precedence):**
  1. **Implicit Deny** by default.
  2. **Explicit `Deny`** in *any* applicable policy (SCP, Resource Policy, Permission Boundary, Identity Policy, Session Policy) **immediately terminates evaluation with `Deny`**—it can never be overridden by an `Allow`.
  3. **Guardrail Intersection:** For an IAM Principal to succeed, the action must be allowed by the **intersection** of: Organization SCP $\cap$ Permission Boundary $\cap$ Identity Policy (or Resource Policy within the same account; cross-account requires *both* Identity and Resource policies to allow).
- **Validation:** `aws iam simulate-principal-policy`, IAM Access Analyzer, `checkov`.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowReadProdBucket",
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:ListBucket"
      ],
      "Resource": [
        "arn:aws:s3:::sea-prod-data",
        "arn:aws:s3:::sea-prod-data/*"
      ]
    },
    {
      "Sid": "DenyInsecureTransport",
      "Effect": "Deny",
      "Action": "s3:*",
      "Resource": "arn:aws:s3:::sea-prod-data/*",
      "Condition": {
        "Bool": {
          "aws:SecureTransport": "false"
        }
      }
    }
  ]
}
```
*Note how `DenyInsecureTransport` overrides `AllowReadProdBucket` whenever `aws:SecureTransport` is `"false"` (plaintext HTTP).*

### 8.2 Infrastructure as Code — Terraform / OpenTofu HCL
- **Purpose & parser:** Declarative graph-based HCL2 language compiled into a dependency DAG and reconciled against remote state (`terraform.tfstate`).
- **Lexical & syntactic structure:** Blocks (`resource "aws_vpc" "main" { ... }`, `data`, `module`, `variable`, `output`), expressions, string interpolation (`"${var.env}-vpc"`), `#` or `//` comments.
- **Data types:** Primitives (`string`, `number`, `bool`), collections (`list`, `map`, `set`), structural (`object`, `tuple`).
- **Scope & precedence:** Variables resolved via precedence: CLI `-var` / `-var-file` > `*.auto.tfvars` > `terraform.tfvars` > `TF_VAR_*` env vars > `default`.
- **Validation:** `terraform fmt -check`, `terraform validate`, `terraform plan -out=tfplan`.
- **Error behavior:** Fail-closed on syntax/type errors; partial failures during `apply` leave already-created resources recorded in state, requiring idempotent re-run after fixing the failing resource.

---

## 9. Installation and Implementation

### Manual Deployment of a Hybrid IPsec + BGP Edge Gateway (Linux)
Before automating with Terraform/Ansible, build a Linux hybrid router manually to understand kernel XFRM, VTI, and BGP mechanics.

1. **Install Packages:**
   - **Debian/Ubuntu:** `sudo apt-get update && sudo apt-get install -y strongswan-swanctl frr`
   - **RHEL/Rocky:** `sudo dnf install -y epel-release && sudo dnf install -y strongswan frr`

2. **Kernel Forwarding & Sysctl (`/etc/sysctl.d/99-hybrid-router.conf`):**
   ```ini
   net.ipv4.ip_forward = 1
   net.ipv4.conf.all.rp_filter = 0
   net.ipv4.conf.default.rp_filter = 0
   net.ipv4.conf.eth0.disable_policy = 1
   ```
   *(Disabling `rp_filter` or using loose mode `2` is required for asymmetric multi-tunnel ECMP; `disable_policy` on VTI/physical interfaces prevents double-policy drops.)* Apply with `sudo sysctl --system`.

3. **Create VTI Tunnel Interface:**
   ```bash
   sudo ip link add vti0 type vti local 203.0.113.10 remote 198.51.100.20 key 100
   sudo ip addr add 169.254.10.2/30 dev vti0
   sudo ip link set vti0 mtu 1419 up
   sudo sysctl -w net.ipv4.conf.vti0.disable_policy=1
   ```

4. **Configure `swanctl` (`/etc/swanctl/conf.d/aws-vpn.conf`):**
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

5. **Configure FRR BGP (`/etc/frr/daemons` & `/etc/frr/frr.conf`):**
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

1. **IPsec Tunnel & XFRM Verification:**
   ```bash
   sudo swanctl --list-sas
   sudo ip xfrm state | grep -E 'src|dst|spi'
   ```
   *Expected:* `ESTABLISHED`, `INSTALLED`, non-zero `bytes_i` / `bytes_o` counters.

2. **BGP Peering & Route Exchange:**
   ```bash
   sudo vtysh -c "show bgp summary"
   ip route show proto bgp
   ```
   *Expected:* Peer `169.254.10.1` in `Established` state (numeric `PfxRcd` count, not `Active`/`Idle`), and cloud VPC CIDR (`10.10.0.0/16`) installed via `dev vti0`.

3. **Cloud Control-Plane & IAM Verification:**
   ```bash
   aws sts get-caller-identity
   aws ec2 describe-route-tables --filters Name=vpc-id,Values=vpc-0123456789abcdef0 --query 'RouteTables[].Routes'
   ```
   *Expected:* Valid ARN/Account; route table shows `10.100.0.0/16` pointing to `tgw-*` or `vgw-*`.

4. **End-to-End Data-Plane & MTU Probe:**
   ```bash
   ping -M do -s 1372 -c 4 10.10.1.50
   ```
   *Expected:* 0% packet loss without fragmentation.

---

## 11. Troubleshooting

### 10-Step Structured Engineering Diagnostic Method
1. **Define symptom:** Control-plane API error (`AccessDenied`), data-plane drop, or BGP route flap?
2. **Establish scope:** Single subnet/ENI, single AZ, single region, or hybrid link?
3. **Verify IAM & SCPs:** Check `aws sts get-caller-identity` and `iam simulate-principal-policy`.
4. **Inspect Cloud Route Tables:** Verify longest-prefix match and target (`igw`, `nat`, `tgw`, `vgw`) on *both* source and destination subnets.
5. **Inspect Stateful & Stateless Firewalls:** Check Security Groups (egress + ingress) and NACLs (both inbound and ephemeral `1024-65535` return).
6. **Verify Hybrid Tunnel (IKE/ESP):** `swanctl --list-sas`, `journalctl -u strongswan` (NAT-T UDP `4500`, DPD timeouts, proposal mismatch).
7. **Verify BGP Control Plane:** `vtysh -c "show bgp summary"`, prefix-lists, AS-path prepending, and `max-routes` limits.
8. **Check Kernel Forwarding & `rp_filter`:** `sysctl net.ipv4.ip_forward`, `net.ipv4.conf.*.rp_filter`, `ip xfrm state`.
9. **Test MTU / MSS:** `ping -M do -s 1472` vs `1372` and `tcpdump -ni vti0` for dropped oversized TLS packets.
10. **Trace with Cloud Flow Logs / Reachability Analyzer:** Enable VPC Flow Logs (`REJECT` vs `ACCEPT`) to distinguish firewall drops from missing return routes.

### Common Real Failure Modes
| Failure Mode | Symptom | Root Cause | Remediation |
| :--- | :--- | :--- | :--- |
| **Asymmetric Routing / `rp_filter` Drop** | Packets arrive on `vti0` (`tcpdump` sees them), but application never receives them. | Strict `rp_filter=1` drops packets arriving on an interface that isn't the outbound route. | Set `rp_filter=0` or `2` (loose) on VTI interfaces and fix BGP MED/AS-Path symmetry. |
| **NACL Ephemeral Port Blackhole** | Inbound HTTPS (`443`) reaches EC2, but client hangs waiting for response. | NACL is stateless; inbound `443` allowed, but outbound `1024-65535` (or inbound `1024-65535` for outbound calls) denied. | Add explicit ephemeral port allow rule (`1024-65535/tcp`) in NACL. |
| **IPsec MTU Blackhole** | `ping` works, TCP handshake succeeds, but TLS handshake or large HTTP responses stall. | ESP + overlay overhead exceeds 1500B and ICMP `Frag Needed` is filtered. | Clamp TCP MSS to `1360` on edge router / `nftables` (`tcp flags syn tcp option maxseg size set 1360`). |
| **NAT Gateway Cross-AZ Egress Shock** | Unexpectedly high monthly cloud network bill. | Private instances in AZ-a routing to a NAT GW in AZ-b, or S3/DynamoDB traffic traversing NAT GW instead of Gateway VPC Endpoints. | Deploy one NAT GW per AZ and enable Gateway VPC Endpoints for S3/DynamoDB. |

---

## 12. Security

1. **Zero Standing Static Credentials:** Replace long-lived IAM user access keys with **OIDC federation** (GitHub Actions / Kubernetes IRSA / Workload Identity) and **IMDSv2** (`HttpTokens=required`).
2. **Least Privilege & Guardrails:** Enforce Organization **SCPs** (deny disabling CloudTrail, deny public S3 buckets, restrict regions) and **Permission Boundaries** on developer-created roles.
3. **Private Connectivity:** Use **PrivateLink / VPC Endpoints** so database, KMS, and object-storage traffic never traverses the public internet.
4. **Hybrid Encryption:** Direct Connect / ExpressRoute circuits are physically private at L1/L2, **not encrypted** by default; layer **MACsec** (802.1AE) on the fiber link or **IPsec** over Direct Connect for end-to-end confidentiality.
5. **IaC State Security:** Encrypt remote Terraform state at rest (KMS), restrict read access via IAM (state files often contain sensitive outputs), and run automated policy-as-code (`OPA`/`checkov`) in CI.

---

## 13. Advanced Engineering

### FinOps & Architectural Cost Trade-offs
Cloud network and compute pricing heavily penalizes naive distributed designs:
- **Cross-AZ & Cross-Region Data Transfer:** Replication traffic (Kafka `acks=all` across 3 AZs, multi-AZ DBs, cross-region active-active) incurs per-GB transfer fees. Minimize cross-AZ chatter using **topology-aware routing** (e.g., Kubernetes `TopologyAwareHints`, Kafka `rack.awareness` / `client.rack` follower fetching).
- **NAT Gateway vs. VPC Endpoints:** NAT Gateways charge per-hour *plus* per-GB processed. Routing high-volume S3/ECR pulls through S3 Gateway Endpoints eliminates NAT processing charges entirely.
- **Compute Commitments:** Combine **Savings Plans / Reserved Instances** for baseline steady-state capacity with **Spot / Preemptible** instances (with graceful `SIGTERM` 2-minute interruption handlers) for stateless batch and autoscaling tiers.
- **Anycast vs. GeoDNS:** Use BGP Anycast for DDoS absorption and sub-second PoP failover; remember that stateful TCP connections can break if BGP routes flap mid-flow unless the edge uses **Maglev/consistent-hashing** across backend PoP servers.

---

## 14. Laboratory

### Lab L2-A: Multi-Subnet VPC, NACL Fault Injection, and Hybrid BGP/IPsec Simulation

1. **Learning Objective:** Build a segmented network topology (simulated via Linux network namespaces or cloud VPC + Terraform), validate routing/firewall isolation, and diagnose injected NACL/MTU/BGP faults.
2. **Required Knowledge:** `ip netns`, `nftables`, `strongSwan`/`vtysh`, CIDR subnetting, cloud VPC route/SG/NACL semantics.
3. **Required Environment:** Linux host (VM) with `iproute2`, `nftables`, `frr`, `tcpdump`, and optionally an AWS/GCP sandbox account.
4. **Topology:**
   ```text
   [Client NS: 203.0.113.2] <--> [Edge/IGW NS] <--> [Public Subnet: 10.10.1.0/24]
                                                          |
                                                    (NACL + Router)
                                                          |
                                                    [Private Subnet: 10.10.2.0/24]
   ```
5. **Addressing & Naming Plan:**
   - `ns-client`: `203.0.113.2/24` | `ns-router` (VPC Router/NACL): `203.0.113.1/24`, `10.10.1.1/24`, `10.10.2.1/24` | `ns-app`: `10.10.2.10/24`.
6. **Initial Conditions:** Clean Linux VM with `ip_forward=1` inside `ns-router`.
7. **Tasks:**
   - Step 1: Create the 3 namespaces and `veth` pairs connecting them, assigning IPs and default routes.
   - Step 2: Implement a **stateless NACL** in `ns-router` using `nftables` that allows inbound TCP `443` to `10.10.2.10` and outbound ephemeral `1024-65535`.
   - Step 3: Start a test listener (`python3 -m http.server 443` or `nc -l 443`) in `ns-app` and verify connectivity from `ns-client`.
   - Step 4: Execute the two fault injections below.
8. **Expected Behavior:**
   - Baseline: `nc -zv 10.10.2.10 443` from `ns-client` succeeds.
   - Under Fault 1 & 2: Connection stalls at `SYN_SENT` or large transfers hang.
9. **Verification Commands & Expected Outputs:**
   ```bash
   sudo ip netns exec ns-client curl -v http://10.10.2.10:443
   # Expected: HTTP 200 OK
   ```
10. **Failure Scenarios (Fault Injection):**
    - **Fault 1 (Stateless NACL Misconfiguration):** Remove the outbound ephemeral `1024-65535` allow rule in `ns-router`'s `nftables` chain. Observe `SYN` arriving at `ns-app` and `SYN-ACK` being dropped at `ns-router`.
    - **Fault 2 (MTU Blackhole):** Lower the `veth` MTU on the intermediate link to `1300` (`ip netns exec ns-router ip link set veth-app mtu 1300`) and drop ICMP `type destination-unreachable code fragmentation-needed`. Attempt a 4KB HTTP response.
11. **Systematic Troubleshooting Guide:**
    - Run `sudo ip netns exec ns-router tcpdump -ni any tcp port 443` to see asymmetric/dropped `SYN-ACK`.
    - Run `sudo ip netns exec ns-router nft list ruleset` to inspect stateless NACL counters.
    - Test path MTU with `sudo ip netns exec ns-client ping -M do -s 1400 10.10.2.10`.
12. **Cleanup and Recovery:**
    - Restore the ephemeral `1024-65535` rule, restore MTU to `1500` (or add TCP MSS clamping `1260`), or delete namespaces (`sudo ip netns del ns-client ns-router ns-app`).
13. **Further Experiments:**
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
4. Eisenbud, D. E., et al. (2016). *Maglev: A Fast and Reliable Software Network Load Balancer*. USENIX NSDI '16.
5. Kent, S., & Seo, K. (2005). *Security Architecture for the Internet Protocol (IPsec)*. IETF RFC 4301.
6. Kaufman, C., et al. (2014). *Internet Key Exchange Protocol Version 2 (IKEv2)*. IETF RFC 7296.
7. Mahalingam, M., et al. (2014). *Virtual eXtensible Local Area Network (VXLAN)*. IETF RFC 7348.
8. Rekhter, Y., et al. (1996). *Address Allocation for Private Internets*. IETF RFC 1918.
9. Official Documentation: [AWS VPC & Transit Gateway Documentation](https://docs.aws.amazon.com/vpc/), [AWS IAM Documentation](https://docs.aws.amazon.com/iam/), [strongSwan Documentation](https://docs.strongswan.org/), [FRRouting User Guide](https://docs.frrouting.org/), [OpenTofu / Terraform HCL Language](https://developer.hashicorp.com/terraform/language).
10. Linux `man-pages`: `ip-netns(8)`, `ip-xfrm(8)`, `nft(8)`, `sysctl.conf(5)`.
