# Progressive Labs: Levels 1 to 10

**Prerequisites**: [Stage 0: Digital Literacy](stage-00-digital-computer-literacy.md) (for Level 1); progressive stages apply per tier (Level 2 requires Stage 2, Levels 5–10 require Stages 4–7)  
**Goal**: Build practical hands-on confidence progressively from inspecting your existing workstation (Level 1) to deploying a complete multi-VM enterprise architecture (Level 10).  
**Capstone**: [LKS 2026 Linear Engineering Pathway](../lks-2026/index.md) · **Reference**: [Progressive Technical Glossary](progressive-glossary.md)

---

## Laboratory Overview & Difficulty Progression

```mermaid
graph LR
    subgraph Phase1["Tier 1: Host & OS Literacy"]
        L1["Level 1: Workstation Observer"] --> L2["Level 2: Filesystem Playground"]
        L2 --> L3["Level 3: Permissions Lab"]
        L3 --> L4["Level 4: Bash Automations"]
    end

    subgraph Phase2["Tier 2: Single VM & Services"]
        L4 --> L5["Level 5: First Linux VM"]
        L5 --> L6["Level 6: SSH & Networking"]
        L6 --> L7["Level 7: First Web Server"]
    end

    subgraph Phase3["Tier 3: Multi-Node Enterprise"]
        L7 --> L8["Level 8: Two-Node Network"]
        L8 --> L9["Level 9: 3-Tier Mini Stack"]
        L9 --> L10["Level 10: Full Enterprise (LKS)"]
    end

    style Phase1 fill:#171C24,stroke:#6366F1,stroke-width:1px,color:#E6EAF0
    style Phase2 fill:#171C24,stroke:#10B981,stroke-width:1px,color:#E6EAF0
    style Phase3 fill:#11151B,stroke:#F59E0B,stroke-width:2px,color:#E6EAF0
```

---

## Level 1: Observing Your Workstation (Zero-Risk Read-Only Lab)

### Objective
Inspect your computer's CPU, memory, storage devices, and operating system kernel without modifying or risking any system files.

### Step-by-Step Instructions
Open a terminal and run the following inspection commands:

```bash
# 1. View operating system release and kernel version
uname -a
cat /etc/os-release

# 2. Inspect CPU architecture and cores
lscpu | grep -E "Model name|CPU\(s\):|Thread|MHz"

# 3. Inspect available RAM and swap memory
free -h

# 4. View storage drives and partitions
lsblk
df -hT
```

### Verification & Evidence
- Can you identify your CPU core count?
- What percentage of your root partition (`/`) is currently consumed?
- If `free -h` shows `Swap: 0B` or a non-zero value, what does that indicate?

---

## Level 2: The Filesystem Playground

### Objective
Create a safe sandbox directory structure, practice relative and absolute path navigation, copy files, inspect logs, and safely clean up.

### Step-by-Step Instructions
```bash
# 1. Create a dedicated sandbox folder inside your home directory
mkdir -p ~/sea-sandbox/tier1/subfolder
cd ~/sea-sandbox

# 2. Create plain-text files with content
echo "System Engineering Academy Sandbox" > project.txt
echo "Debug line 1: system normal" >> project.txt
echo "Debug line 2: simulated error" >> project.txt

# 3. Practice copying and moving
cp project.txt tier1/project.bak
mv tier1/project.bak tier1/subfolder/archived.txt

# 4. Search and inspect
grep "error" project.txt
cat tier1/subfolder/archived.txt

# 5. Verify the tree structure
ls -R ~/sea-sandbox
```

### Verification & Cleanup
```bash
# Remove the sandbox safely
rm -rf ~/sea-sandbox
```

---

## Level 3: Permissions & Multi-User Simulation

### Objective
Understand how Linux permissions isolate users, test permission denial errors, and use `chmod` and `chown`.

### Step-by-Step Instructions
```bash
# 1. Create a directory to test
mkdir -p /tmp/permission-lab
cd /tmp/permission-lab

# 2. Create a confidential file
echo "Top secret company data" > secret.txt

# 3. View default permissions
ls -l secret.txt
# Notice: -rw-r--r-- (readable by everyone on the machine)

# 4. Restrict to owner-only read/write (octal 600)
chmod 600 secret.txt
ls -l secret.txt
# Output: -rw------- 1 user user ... secret.txt

# 5. Make a script executable
echo '#!/bin/bash' > test.sh
echo 'echo "Permission Lab Successful"' >> test.sh
chmod 755 test.sh
./test.sh
```

### Self-Check
Try reading `secret.txt` as another user (or simulate with `sudo -u nobody cat secret.txt`). Notice the `Permission denied` error.

---

## Level 4: Writing Your First Automation Scripts

### Objective
Write a reusable Bash script that automates system health monitoring with conditionals, exit codes, and output formatting.

### Step-by-Step Instructions
Create `~/system-audit.sh` with `nano`:

```bash
#!/usr/bin/env bash
# System Health Diagnostic Script
set -euo pipefail

echo "========================================"
echo " SYSTEM HEALTH CHECK: $(date)"
echo " Host: $(hostname) | Kernel: $(uname -r)"
echo "========================================"

# Check root disk usage
DISK_USAGE=$(df / | awk 'NR==2 {print $5}' | tr -d '%')
echo -n "Checking root disk space: ${DISK_USAGE}% used... "
if [ "${DISK_USAGE}" -gt 90 ]; then
    echo "[CRITICAL - OVER 90%]"
else
    echo "[OK]"
fi

# Check available memory
AVAIL_RAM=$(free -m | awk 'NR==2 {print $7}')
echo "Available Memory: ${AVAIL_RAM} MB"

# Check if SSH daemon is active
if systemctl is-active --quiet ssh || systemctl is-active --quiet sshd; then
    echo "SSH Service: [RUNNING]"
else
    echo "SSH Service: [STOPPED / NOT FOUND]"
fi
echo "========================================"
```

Make it executable and run it:
```bash
chmod +x ~/system-audit.sh
~/system-audit.sh
```

---

## Level 5: Single-Machine Virtualization (First Linux VM)

### Objective
Install a virtualization hypervisor (VirtualBox, KVM/QEMU, or Proxmox VE) and install a clean, minimal Debian 12 virtual machine without a graphical desktop.

### Key Milestones
1. Download official Debian 12 netinst ISO (`debian-12.x.x-amd64-netinst.iso`).
2. Allocate VM resources:
   - 1 vCPU
   - 1024 MB (1 GB) RAM
   - 10 GB Disk
3. During installation:
   - Hostname: `lab-node01`
   - Uncheck "Debian desktop environment" and "GNOME".
   - Check only "SSH server" and "standard system utilities".
4. Complete installation and boot to login prompt.

---

## Level 6: Host-to-VM Networking & SSH Key Authentication

### Objective
Establish network communication between your physical computer (host) and your virtual machine (guest) via SSH key authentication.

### Step-by-Step Instructions
1. Configure host-only or bridged network adapter on the VM.
2. Log into VM console and inspect assigned IP:
   ```bash
   ip a
   ```
3. Generate an Ed25519 SSH keypair on your physical host (if not already present):
   ```bash
   ssh-keygen -t ed25519 -C "admin@academy"
   ```
4. Copy public key to the VM:
   ```bash
   ssh-copy-id user@<VM-IP-ADDRESS>
   ```
5. Log in from host terminal without password:
   ```bash
   ssh user@<VM-IP-ADDRESS>
   ```

---

## Level 7: Deploying Your First Production Service (Nginx)

### Objective
Install, configure, test, and verify an Nginx web server on your virtual machine.

### Step-by-Step Instructions
```bash
# 1. Inside the VM, install Nginx
sudo apt update && sudo apt install -y nginx

# 2. Create a custom production landing page
sudo tee /var/www/html/index.html << 'EOF'
<!DOCTYPE html>
<html>
<head><title>SEA Lab Node 01</title></head>
<body style="background:#0B0D10; color:#E6EAF0; font-family:sans-serif; text-align:center; padding-top:50px;">
    <h1>Systems Engineering Academy</h1>
    <p>Level 7 Web Server Operational</p>
</body>
</html>
EOF

# 3. Verify listening socket
ss -tulpn | grep :80

# 4. Test HTTP response locally
curl -I http://localhost
```
Open a browser on your physical machine and navigate to `http://<VM-IP-ADDRESS>`. You should see the Obsidian dark page.

---

## Level 8: Connecting Two Virtual Machines (Client & Server)

### Objective
Create a simulated two-node network: `vm-server` and `vm-client`. Route traffic between them and filter access using `nftables`.

```mermaid
flowchart LR
    C["vm-client<br/>10.0.1.100/24"] <-->|Isolated Virtual Switch (vmbr1 / Host-Only)| S["vm-server<br/>10.0.1.10/24<br/>Nginx (:80) + SSH (:22)"]

    style C fill:#171C24,stroke:#6366F1,stroke-width:2px,color:#E6EAF0
    style S fill:#171C24,stroke:#10B981,stroke-width:2px,color:#E6EAF0
```

### Steps:
1. Clone your VM to create `vm-client`.
2. Configure static IPs on both nodes on subnet `10.0.1.0/24`.
3. Ping from `vm-client` to `vm-server`:
   ```bash
   ping -c 3 10.0.1.10
   ```
4. On `vm-server`, block ping requests with `nftables`:
   ```bash
   sudo nft add table inet filter
   sudo nft add chain inet filter input { type filter hook input priority 0 \; policy accept \; }
   sudo nft add rule inet filter input ip protocol icmp drop
   ```
5. Re-run ping from `vm-client`. Confirm packets are dropped, while `curl http://10.0.1.10` continues to work.

---

## Level 9: Mini Three-Tier Stack (DNS, Web, and Database)

### Objective
Deploy a multi-tier service architecture across your virtual nodes:
1. **Tier 1 (Name Resolution)**: Authoritative DNS (`bind9`) resolving `app.internal`.
2. **Tier 2 (Application Server)**: Nginx web server proxying to PHP-FPM.
3. **Tier 3 (Database)**: MariaDB database server accepting authenticated connections only from the web server subnet.

### Verification:
```bash
# Query the DNS server
dig @10.0.1.10 app.internal +short

# Verify database connection from application node
mariadb -h 10.0.1.20 -u appuser -p -e "SHOW DATABASES;"
```

---

## Level 10: The Full Enterprise Network (LKS 2026 Capstone)

### Objective
Graduate to the complete **LKS 2026 Test Project Architecture** hosted on Proxmox VE.

```mermaid
graph TD
    Host["Proxmox Host<br/>vmbr0: 192.168.100.22/24<br/>(Physical Uplink enp1s0)"]
    FW["Gateway Firewall (fw)<br/>WAN: 200.200.200.254 (vmbr2)<br/>INT: 10.0.1.254 (vmbr3)<br/>DMZ: 10.0.2.254 (vmbr4)<br/>MGMT: 172.20.0.12 (vmbr1)"]

    subgraph InternalLAN["vmbr3 (NET-INT: 10.0.1.0/24)"]
        Mail["int-mail<br/>10.0.1.10<br/>LDAP, BIND9, Postfix/Dovecot"]
    end

    subgraph DMZ["vmbr4 (NET-DMZ: 10.0.2.0/24)"]
        LB["web-lb (10.0.2.10)"]
        W1["web-01 (10.0.2.11)"]
        W2["web-02 (10.0.2.12)"]
    end

    subgraph SimulatedWAN["vmbr2 (NET-WAN: 200.200.200.0/24)"]
        Client["client<br/>200.200.200.100<br/>WireGuard Peer"]
    end

    Host --- FW
    FW --- InternalLAN
    FW --- DMZ
    FW --- SimulatedWAN

    style Host fill:#171C24,stroke:#A1AAB8,stroke-width:1px,color:#E6EAF0
    style FW fill:#11151B,stroke:#EF4444,stroke-width:2px,color:#E6EAF0
    style InternalLAN fill:#171C24,stroke:#6366F1,stroke-width:1px,color:#E6EAF0
    style DMZ fill:#171C24,stroke:#10B981,stroke-width:1px,color:#E6EAF0
    style SimulatedWAN fill:#171C24,stroke:#F59E0B,stroke-width:1px,color:#E6EAF0
```

### Proxmox Bridge Architecture
- `vmbr0`: Physical host uplink `enp1s0` (`192.168.100.22/24`, Gateway `192.168.100.1`).
- `vmbr1` (`INT-MGMT`): Host `172.20.0.1/24`, VMs out-of-band management interface (`172.20.0.0/24`).
- `vmbr2` (`NET-WAN`): Host `200.200.200.1/24`, simulated external public WAN (`200.200.200.0/24`).
- `vmbr3` (`NET-INT`): Internal isolated enterprise LAN (`10.0.1.0/24`, no host IP).
- `vmbr4` (`NET-DMZ`): Demilitarized zone web farm (`10.0.2.0/24`, no host IP).

### Your Next Step
You are now ready to begin the complete production implementation. Enter the **[LKS 2026 Linear Engineering Pathway](../lks-2026/index.md)** and begin with **[Milestone M00: Base Host Preparation](../lks-2026/milestones/m00-proxmox-virtual-infra.md)**.
