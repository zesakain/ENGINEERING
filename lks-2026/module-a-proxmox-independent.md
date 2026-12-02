# LKS 2026 Module A: Independent Proxmox VE Engineering Guide

**Track:** LKS ITNSA 2026 — Module A (Linux Environment)  
**Status:** Complete & Audited  
**Hypervisor Platform:** Proxmox VE (Debian 12 KVM/QEMU, Linux Bridges `vmbr0`–`vmbr4`, VirtIO `ens18`–`ens21`)

---

## 1. Network Topology & Virtual Hardware Architecture

In the LKS ITNSA 2026 competition topology, the lab operates across four isolated Layer 2 broadcast domains virtualized as Linux bridges on the Proxmox VE hypervisor node, plus one physical uplink bridge (`vmbr0`).

### Proxmox Linux Bridges (`vmbr0`–`vmbr4`)

| Proxmox Bridge | Network Label | Subnet / CIDR | Host / Gateway IP | Security Role & Service Scope |
| :--- | :--- | :--- | :--- | :--- |
| **`vmbr0`** | **WAN Uplink** | *(Lab / Home LAN)* | *(Proxmox Node IP, e.g., `192.168.100.22/24`)* | Physical NIC (`enp1s0`) uplink for Proxmox management and optional upstream NAT during package installation. |
| **`vmbr1`** | **NET-MGMT** | `172.20.0.0/24` | `172.20.0.1/24` (Proxmox) | **Mandatory Grading & Admin Network.** Out-of-band SSH/SCP and evaluator harness on TCP port `9000`. |
| **`vmbr2`** | **NET-WAN** | `200.200.200.0/24` | `200.200.200.1/24` (Simulated ISP GW) | Simulated public internet (`fw` `.254`, `client` `.100`). **Do not attach a physical NIC.** |
| **`vmbr3`** | **NET-INT** | `10.0.1.0/24` | *(Isolated / No Proxmox IP)* | Private enterprise LAN (`int-mail` `.10`, routed via `fw` `.254`). |
| **`vmbr4`** | **NET-DMZ** | `10.0.2.0/24` | *(Isolated / No Proxmox IP)* | Public service demilitarized zone (`web-lb` `.10`, `web-01` `.11`, `web-02` `.12`, routed via `fw` `.254`). |

### Virtual Machine Topology (6 VMs)

| VMID | Hostname | `ens18` (`vmbr1` MGMT) | `ens19` (Zone Bridge) | `ens20` (`vmbr3` INT) | `ens21` (`vmbr4` DMZ) | Default Gateway | Primary Role |
| :---: | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **100** | `fw` | `172.20.0.12/24` | `200.200.200.254/24` (`vmbr2`) | `10.0.1.254/24` | `10.0.2.254/24` | `200.200.200.1` | Router, `nftables` Firewall/NAT/DNAT, OpenVPN Server (`tun0` `10.0.10.0/24`) |
| **101** | `int-mail` | `172.20.0.11/24` | `10.0.1.10/24` (`vmbr3`) | — | — | `10.0.1.254` | BIND9 DNS, OpenLDAP, Root CA, Postfix, Dovecot, Roundcube |
| **102** | `web-lb` | `172.20.0.13/24` | `10.0.2.10/24` (`vmbr4`) | — | — | `10.0.2.254` | HAProxy Reverse Proxy (`:80` -> `:443` TLS termination) |
| **103** | `web-01` | `172.20.0.14/24` | `10.0.2.11/24` (`vmbr4`) | — | — | `10.0.2.254` | Nginx Web Backend (`:8080`) |
| **104** | `web-02` | `172.20.0.15/24` | `10.0.2.12/24` (`vmbr4`) | — | — | `10.0.2.254` | Nginx Web Backend (`:8080`), `ansible` DNS target |
| **105** | `client` | `172.20.0.16/24` | `200.200.200.100/24` (`vmbr2`) | — | — | `200.200.200.254` | External Workstation, OpenVPN Client, E2E Verification |

> [!IMPORTANT]
> **VirtIO NIC Mapping Rule:**  
> Only `fw` (VMID 100) has four NICs (`ens18`–`ens21`). All other VMs (`int-mail`, `web-lb`, `web-01`, `web-02`, `client`) have **two NICs**: `net0` (`vmbr1` -> `ens18` for MGMT) and `net1` (their assigned zone bridge -> `ens19`). Always use **VirtIO (paravirtualized)** and leave the Proxmox **Firewall** checkbox **unchecked** (`firewall=0`) on every VM NIC so `nftables` inside `fw` is the sole authoritative firewall.

> [!CRITICAL]
> **Grading System Invariant:**  
> The automated assessment system connects to all six VMs over **`NET-MGMT` (`172.20.0.0/24`)** on **TCP port `9000`**. Never block or drop inbound packets destined for TCP port `9000` on any interface or firewall chain.

### Four Distinct Networking Layers & Internet Connectivity

Beginners often confuse how traffic flows between Proxmox, the firewall VM, internal VMs, and the VPN client:

1. **Proxmox Host Networking (`vmbr0`–`vmbr4`):** The hypervisor owns the bridges. `vmbr1`–`vmbr4` have **no physical NIC attached**. Therefore, `vmbr2` (`200.200.200.0/24`) is an *isolated simulated WAN*, not the real internet.
2. **Firewall VM Networking (`fw`):** `fw` routes between `NET-WAN` (`ens19`), `NET-INT` (`ens20`), `NET-DMZ` (`ens21`), and `tun0` (`10.0.10.0/24`), applying `nftables` filtering, DNAT, and masquerade NAT on `ens19`.
3. **Internal & DMZ VM Networking (`int-mail`, `web-lb`, `web-01`, `web-02`):** These VMs have a single default gateway pointing to `fw` (`10.0.1.254` or `10.0.2.254`). They **never** have a default gateway on `ens18` (`NET-MGMT`).
4. **OpenVPN Client Networking (`client`):** `client` sits on `NET-WAN` (`200.200.200.100/24`) with gateway `200.200.200.254` (`fw`). When the VPN tunnel connects, `tun0` receives an IP in `10.0.10.0/24` and routes to `10.0.1.0/24` and `10.0.2.0/24` via `tun0`.

> [!WARNING]
> **Internet Access Behind an Isolated WAN Bridge:**  
> Configuring `masquerade` on `fw` (`ens19`) translates internal traffic to `200.200.200.254`, **but it does not automatically reach the real internet** because `vmbr2` is isolated on the Proxmox host. To install packages via `apt`, use **one** of these sanctioned Proxmox host methods during build time:
> - **Option A (Proxmox Host NAT from `vmbr2` to `vmbr0`):** Enable `net.ipv4.ip_forward=1` on the Proxmox host and masquerade `200.200.200.0/24` out `vmbr0` (with `200.200.200.1/24` assigned to `vmbr2` on the Proxmox host).
> - **Option B (Temporary `vmbr1` NAT or Local Debian ISO/Mirror):** Temporarily NAT `172.20.0.0/24` out `vmbr0` during provisioning, or attach a local Debian 12 ISO / `apt-cacher-ng`.
>
> **Never** blindly flush Proxmox host firewall rules (`iptables -F` / `nft flush ruleset`) on the hypervisor.

---

## 2. Step 1: Base Network Configuration, SSH & File Transfer Prep

Configure hostnames, static IP addresses, default gateways, and DNS resolution cleanly on all 6 Debian 12 VMs before installing services.

### Set Hostnames & `/etc/hosts` (All 6 VMs)

On **each** VM, set its FQDN (replace `<hostname>` with `fw`, `int-mail`, `web-lb`, `web-01`, `web-02`, or `client`):

```bash
sudo hostnamectl set-hostname <hostname>.nusantara.id
```

Open `/etc/hosts` on **each** VM and ensure `127.0.1.1` maps to its FQDN (critical for OpenLDAP and Postfix):

```ini
127.0.0.1       localhost
127.0.1.1       <hostname>.nusantara.id <hostname>
```

### Configure `fw.nusantara.id` (VMID 100)

Open `/etc/network/interfaces` on `fw`:

```ini
auto lo
iface lo inet loopback

# MGMT Interface - Assessment & Admin Access
auto ens18
iface ens18 inet static
    address 172.20.0.12/24

# WAN Interface - Simulated Public Internet
auto ens19
iface ens19 inet static
    address 200.200.200.254/24
    gateway 200.200.200.1
    dns-nameservers 8.8.8.8

# INT Interface - Gateway for Internal LAN
auto ens20
iface ens20 inet static
    address 10.0.1.254/24

# DMZ Interface - Gateway for Web Cluster
auto ens21
iface ens21 inet static
    address 10.0.2.254/24
```

#### Enable Kernel IPv4 Packet Forwarding (`fw` only)

Open `/etc/sysctl.d/99-forward.conf` on `fw`:

```ini
net.ipv4.ip_forward = 1
```

Apply networking and kernel parameters on `fw`:

```bash
sudo sysctl --system
sudo systemctl restart networking
ip -4 addr show
```

### Configure `int-mail.nusantara.id` (VMID 101)

Open `/etc/network/interfaces` on `int-mail`:

```ini
auto lo
iface lo inet loopback

# MGMT Interface
auto ens18
iface ens18 inet static
    address 172.20.0.11/24

# Internal LAN Interface
auto ens19
iface ens19 inet static
    address 10.0.1.10/24
    gateway 10.0.1.254
    dns-nameservers 10.0.1.10
```

### Configure `web-lb.nusantara.id` (VMID 102)

Open `/etc/network/interfaces` on `web-lb`:

```ini
auto lo
iface lo inet loopback

# MGMT Interface
auto ens18
iface ens18 inet static
    address 172.20.0.13/24

# DMZ Interface
auto ens19
iface ens19 inet static
    address 10.0.2.10/24
    gateway 10.0.2.254
    dns-nameservers 10.0.1.10
```

### Configure `web-01.nusantara.id` (VMID 103)

Open `/etc/network/interfaces` on `web-01`:

```ini
auto lo
iface lo inet loopback

# MGMT Interface
auto ens18
iface ens18 inet static
    address 172.20.0.14/24

# DMZ Interface
auto ens19
iface ens19 inet static
    address 10.0.2.11/24
    gateway 10.0.2.254
    dns-nameservers 10.0.1.10
```

### Configure `web-02.nusantara.id` (VMID 104)

Open `/etc/network/interfaces` on `web-02`:

```ini
auto lo
iface lo inet loopback

# MGMT Interface
auto ens18
iface ens18 inet static
    address 172.20.0.15/24

# DMZ Interface
auto ens19
iface ens19 inet static
    address 10.0.2.12/24
    gateway 10.0.2.254
    dns-nameservers 10.0.1.10
```

### Configure `client.nusantara.id` (VMID 105)

Open `/etc/network/interfaces` on `client`:

```ini
auto lo
iface lo inet loopback

# MGMT Interface
auto ens18
iface ens18 inet static
    address 172.20.0.16/24

# Simulated WAN Interface
auto ens19
iface ens19 inet static
    address 200.200.200.100/24
    gateway 200.200.200.254
    dns-nameservers 200.200.200.254
```

Apply and verify on each VM:

```bash
sudo systemctl restart networking
ip -4 addr show
ip route show
```

> [!NOTE]
> **Debian 12 `dns-nameservers` Behavior:**  
> `ifupdown` only processes `dns-nameservers` automatically if `resolvconf` is installed. If `/etc/resolv.conf` does not update after restarting `networking`, install `resolvconf` (`sudo apt-get install -y resolvconf`) or set `nameserver 10.0.1.10` (or `200.200.200.254` on `client`) in `/etc/resolv.conf`.

### SSH Access & Ordinary Admin User Setup (All 6 VMs)

Do **not** enable `PermitRootLogin yes` over SSH. Instead, use an ordinary user with `sudo` privileges (`sysadmin`) over `NET-MGMT` (`172.20.0.0/24`) for administration and `scp` file transfers.

On **every VM**, ensure `openssh-server` is installed and create the `sysadmin` user (if not already created during Debian installation):

```bash
sudo apt-get update && sudo apt-get install -y openssh-server sudo
sudo useradd -m -s /bin/bash sysadmin
sudo passwd sysadmin
sudo usermod -aG sudo sysadmin
```

Generate an **SSH authentication keypair** on `int-mail` (as `sysadmin`) to push certificates to `web-lb`, `fw`, and `client`:

```bash
ssh-keygen -t ed25519 -C "sysadmin@int-mail"
ssh-copy-id sysadmin@172.20.0.12   # fw
ssh-copy-id sysadmin@172.20.0.13   # web-lb
ssh-copy-id sysadmin@172.20.0.16   # client
```

> [!IMPORTANT]
> **SSH Host Keys vs. SSH Authentication Keys:**  
> - **SSH Host Keys** (`/etc/ssh/ssh_host_ed25519_key*`) identify the *server* so clients verify they are connecting to the real host. Never copy host keys between VMs.  
> - **SSH Authentication Keys** (`~/.ssh/id_ed25519` and `~/.ssh/authorized_keys`) identify the *user* for passwordless login and `scp` transfers.

---

## 3. Step 2: Core Infrastructure Services on `int-mail.nusantara.id`

Server `int-mail` (`10.0.1.10`) hosts authoritative/recursive DNS, OpenLDAP identity, the enterprise Root CA, and the Postfix + Dovecot + Roundcube mail stack.

### Authoritative & Recursive DNS (BIND9)

Install BIND9 packages on `int-mail`:

```bash
sudo apt-get update && sudo apt-get install -y bind9 bind9utils dnsutils
```

#### A. Configure Global Options (`/etc/bind/named.conf.options`)

```conf
options {
    directory "/var/cache/bind";

    forwarders {
        8.8.8.8;
        1.1.1.1;
    };

    dnssec-validation no;

    listen-on port 53 {
        127.0.0.1;
        10.0.1.10;
    };
    listen-on-v6 { none; };

    allow-query { any; };
    allow-recursion {
        127.0.0.1;
        10.0.1.0/24;
        10.0.2.0/24;
        10.0.10.0/24;
        200.200.200.0/24;
    };
};
```

- `forwarders`: Public recursive resolvers for external domains outside `nusantara.id`.
- `allow-recursion`: Restricts recursive lookups to internal, DMZ, VPN, and simulated WAN subnets.

#### B. Declare Local Zones (`/etc/bind/named.conf.local`)

```conf
zone "nusantara.id" {
    type master;
    file "/etc/bind/db.nusantara.id";
};

zone "1.0.10.in-addr.arpa" {
    type master;
    file "/etc/bind/db.10.0.1";
};

zone "2.0.10.in-addr.arpa" {
    type master;
    file "/etc/bind/db.10.0.2";
};
```

#### C. Author Forward Zone (`/etc/bind/db.nusantara.id`)

```bind
$TTL    604800
@       IN      SOA     int-mail.nusantara.id. admin.nusantara.id. (
                              2026040501 ; Serial
                              604800     ; Refresh
                              86400      ; Retry
                              2419200    ; Expire
                              604800 )   ; Negative Cache TTL
;
@           IN  NS      int-mail.nusantara.id.
@           IN  MX 10   int-mail.nusantara.id.

; Infrastructure Host A Records
fw          IN  A       200.200.200.254
www         IN  A       200.200.200.254
int-mail    IN  A       10.0.1.10
web-lb      IN  A       10.0.2.10
web-01      IN  A       10.0.2.11
web-02      IN  A       10.0.2.12
ansible     IN  A       10.0.2.12

; Canonical Name Aliases
ldap        IN  CNAME   int-mail.nusantara.id.
www.int     IN  CNAME   web-lb.nusantara.id.
```

#### D. Author Reverse Zones

Open `/etc/bind/db.10.0.1`:

```bind
$TTL    604800
@       IN      SOA     int-mail.nusantara.id. admin.nusantara.id. (
                              2026040501 ; Serial
                              604800 86400 2419200 604800 )
@       IN      NS      int-mail.nusantara.id.
10      IN      PTR     int-mail.nusantara.id.
```

Open `/etc/bind/db.10.0.2`:

```bind
$TTL    604800
@       IN      SOA     int-mail.nusantara.id. admin.nusantara.id. (
                              2026040501 ; Serial
                              604800 86400 2419200 604800 )
@       IN      NS      int-mail.nusantara.id.
10      IN      PTR     web-lb.nusantara.id.
11      IN      PTR     web-01.nusantara.id.
12      IN      PTR     web-02.nusantara.id.
```

Validate, enable, and verify BIND9:

```bash
sudo named-checkconf
sudo named-checkzone nusantara.id /etc/bind/db.nusantara.id
sudo named-checkzone 1.0.10.in-addr.arpa /etc/bind/db.10.0.1
sudo named-checkzone 2.0.10.in-addr.arpa /etc/bind/db.10.0.2

sudo systemctl enable --now named
sudo systemctl restart named
sudo ss -lntup | grep ':53'
dig @10.0.1.10 www.nusantara.id +short
dig @10.0.1.10 -x 10.0.1.10 +short
```

---

### Centralized Identity Service (OpenLDAP `slapd`) & `memberOf` Overlay

Install OpenLDAP on `int-mail`:

```bash
sudo apt-get install -y slapd ldap-utils
```

If `slapd` was not configured with `dc=nusantara,dc=id` during installation, reconfigure it now:

```bash
sudo dpkg-reconfigure slapd
```

Set DNS domain name to `nusantara.id`, organization to `PT Nusantara Digital Services`, database backend `MDB`, and enter your `<LDAP_ADMIN_PASSWORD>`.

#### A. Enable the `memberOf` and `refint` Overlays

Postfix and Dovecot filter mail users using `(memberOf=cn=mail,ou=groups,dc=nusantara,dc=id)`. **Debian does not enable `memberof` by default.**

> [!IMPORTANT]
> **`member` vs. `memberOf`:**  
> - `member` is a standard attribute stored on the **group entry** (`cn=mail,ou=groups,dc=nusantara,dc=id`).  
> - `memberOf` is a dynamic operational backlink attribute maintained on **user entries** (`uid=boaz,ou=users,dc=nusantara,dc=id`) by the OpenLDAP `memberof` overlay.  
> - The overlay only updates `memberOf` for group changes made **after** the overlay is enabled.

Create `/root/memberof-overlay.ldif`:

```ldif
dn: cn=module{0},cn=config
changetype: modify
add: olcModuleLoad
olcModuleLoad: memberof
olcModuleLoad: refint

dn: olcOverlay=memberof,olcDatabase={1}mdb,cn=config
changetype: add
objectClass: olcOverlayConfig
objectClass: olcMemberOf
olcOverlay: memberof
olcMemberOfDangling: ignore
olcMemberOfRefInt: TRUE
olcMemberOfGroupOC: groupOfNames
olcMemberOfMemberAD: member
olcMemberOfMemberOfAD: memberOf

dn: olcOverlay=refint,olcDatabase={1}mdb,cn=config
changetype: add
objectClass: olcOverlayConfig
objectClass: olcRefintConfig
olcOverlay: refint
olcRefintAttribute: memberof member manager owner
```

Apply the overlay to `cn=config`:

```bash
sudo ldapmodify -Q -Y EXTERNAL -H ldapi:/// -f /root/memberof-overlay.ldif
```

#### B. Import Directory Structure

Create `/root/ldap-structure.ldif` (replace `<LAB_PASSWORD>` with your chosen lab password, or generate SSHA hashes via `slappasswd` for production):

```ldif
dn: ou=users,dc=nusantara,dc=id
objectClass: organizationalUnit
ou: users

dn: ou=groups,dc=nusantara,dc=id
objectClass: organizationalUnit
ou: groups

dn: ou=services,dc=nusantara,dc=id
objectClass: organizationalUnit
ou: services

dn: uid=boaz,ou=users,dc=nusantara,dc=id
objectClass: inetOrgPerson
objectClass: posixAccount
objectClass: shadowAccount
cn: Boaz Salossa
sn: Salossa
uid: boaz
uidNumber: 10001
gidNumber: 5000
homeDirectory: /home/boaz
loginShell: /bin/bash
mail: boaz.salossa@nusantara.id
userPassword: <LAB_PASSWORD>

dn: uid=budi,ou=users,dc=nusantara,dc=id
objectClass: inetOrgPerson
objectClass: posixAccount
objectClass: shadowAccount
cn: Budi Sudarsono
sn: Sudarsono
uid: budi
uidNumber: 10002
gidNumber: 5000
homeDirectory: /home/budi
loginShell: /bin/bash
mail: budi.sudarsono@nusantara.id
userPassword: <LAB_PASSWORD>

dn: cn=mail,ou=groups,dc=nusantara,dc=id
objectClass: groupOfNames
cn: mail
member: uid=boaz,ou=users,dc=nusantara,dc=id
member: uid=budi,ou=users,dc=nusantara,dc=id

dn: uid=svc-mail,ou=services,dc=nusantara,dc=id
objectClass: inetOrgPerson
cn: Mail Service Account
sn: Service
uid: svc-mail
userPassword: <LAB_PASSWORD>
```

Import and verify both the entries and the `memberOf` overlay:

```bash
sudo ldapadd -x -D "cn=admin,dc=nusantara,dc=id" -W -f /root/ldap-structure.ldif
ldapsearch -x -D "uid=svc-mail,ou=services,dc=nusantara,dc=id" -W \
    -b "ou=users,dc=nusantara,dc=id" "(memberOf=cn=mail,ou=groups,dc=nusantara,dc=id)" uid mail memberOf
```

**Expected Result:** `ldapsearch` returns both `uid=boaz` and `uid=budi` with `memberOf: cn=mail,ou=groups,dc=nusantara,dc=id`.

---

### Private Certificate Authority (OpenSSL PKI) on `int-mail`

Create the protected CA directory structure on `int-mail`:

```bash
sudo mkdir -p /opt/grading/ca/private
sudo chmod 700 /opt/grading/ca/private
```

#### A. Generate the Root CA Certificate

Open `/opt/grading/ca/ca.cnf`:

```ini
[req]
distinguished_name = dn
x509_extensions = v3_ca
prompt = no

[dn]
C = ID
ST = Jawa Tengah
L = Surakarta
O = PT Nusantara Digital Services
OU = IT Infrastructure
CN = Nusantara Root CA

[v3_ca]
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid:always,issuer
basicConstraints = critical, CA:TRUE
keyUsage = critical, cRLSign, keyCertSign
```

Generate the Root CA key and certificate:

```bash
sudo openssl genrsa -out /opt/grading/ca/private/ca.key 4096
sudo chmod 600 /opt/grading/ca/private/ca.key
sudo openssl req -x509 -new -nodes -key /opt/grading/ca/private/ca.key \
    -sha256 -days 3650 -config /opt/grading/ca/ca.cnf \
    -out /opt/grading/ca/ca.pem
```

> [!CAUTION]
> **Protect `ca.key`:** `/opt/grading/ca/private/ca.key` must **never** leave `int-mail.nusantara.id`. Only distribute the public `/opt/grading/ca/ca.pem` certificate to other VMs and clients.

#### B. Generate and Sign Web, Mail, and OpenVPN Server Certificates

1. **Web Certificate (`/opt/grading/ca/web.cnf`)** — Consumed by `web-lb`:

```ini
[req]
default_bits = 2048
prompt = no
default_md = sha256
distinguished_name = dn
req_extensions = req_ext

[dn]
C = ID
O = PT Nusantara Digital Services
CN = www.nusantara.id

[req_ext]
subjectAltName = @alt_names
extendedKeyUsage = serverAuth

[alt_names]
DNS.1 = www.nusantara.id
DNS.2 = www.int.nusantara.id
```

```bash
sudo openssl genrsa -out /opt/grading/ca/private/web.key 2048
sudo chmod 600 /opt/grading/ca/private/web.key
sudo openssl req -new -key /opt/grading/ca/private/web.key \
    -out /opt/grading/ca/private/web.csr -config /opt/grading/ca/web.cnf
sudo openssl x509 -req -in /opt/grading/ca/private/web.csr \
    -CA /opt/grading/ca/ca.pem -CAkey /opt/grading/ca/private/ca.key -CAcreateserial \
    -out /opt/grading/ca/web.pem -days 825 -sha256 \
    -extfile /opt/grading/ca/web.cnf -extensions req_ext
```

2. **Mail Certificate (`/opt/grading/ca/mail.cnf`)** — Consumed by `int-mail` (Postfix, Dovecot, Apache2):

```ini
[req]
default_bits = 2048
prompt = no
default_md = sha256
distinguished_name = dn
req_extensions = req_ext

[dn]
C = ID
O = PT Nusantara Digital Services
CN = int-mail.nusantara.id

[req_ext]
subjectAltName = @alt_names
extendedKeyUsage = serverAuth

[alt_names]
DNS.1 = int-mail.nusantara.id
```

```bash
sudo openssl genrsa -out /opt/grading/ca/private/mail.key 2048
sudo chmod 600 /opt/grading/ca/private/mail.key
sudo openssl req -new -key /opt/grading/ca/private/mail.key \
    -out /opt/grading/ca/private/mail.csr -config /opt/grading/ca/mail.cnf
sudo openssl x509 -req -in /opt/grading/ca/private/mail.csr \
    -CA /opt/grading/ca/ca.pem -CAkey /opt/grading/ca/private/ca.key -CAcreateserial \
    -out /opt/grading/ca/mail.pem -days 825 -sha256 \
    -extfile /opt/grading/ca/mail.cnf -extensions req_ext
```

3. **OpenVPN Server Certificate (`/opt/grading/ca/vpn.cnf`)** — Consumed by `fw`:

```ini
[req]
default_bits = 2048
prompt = no
default_md = sha256
distinguished_name = dn
req_extensions = req_ext

[dn]
C = ID
O = PT Nusantara Digital Services
CN = fw.nusantara.id

[req_ext]
subjectAltName = @alt_names
extendedKeyUsage = serverAuth

[alt_names]
DNS.1 = fw.nusantara.id
IP.1 = 200.200.200.254
```

```bash
sudo openssl genrsa -out /opt/grading/ca/private/vpn.key 2048
sudo chmod 600 /opt/grading/ca/private/vpn.key
sudo openssl req -new -key /opt/grading/ca/private/vpn.key \
    -out /opt/grading/ca/private/vpn.csr -config /opt/grading/ca/vpn.cnf
sudo openssl x509 -req -in /opt/grading/ca/private/vpn.csr \
    -CA /opt/grading/ca/ca.pem -CAkey /opt/grading/ca/private/ca.key -CAcreateserial \
    -out /opt/grading/ca/vpn.pem -days 825 -sha256 \
    -extfile /opt/grading/ca/vpn.cnf -extensions req_ext
```

Verify all certificate chains and SANs on `int-mail`, and install the Root CA locally:

```bash
sudo openssl verify -CAfile /opt/grading/ca/ca.pem /opt/grading/ca/web.pem /opt/grading/ca/mail.pem /opt/grading/ca/vpn.pem
sudo openssl x509 -in /opt/grading/ca/vpn.pem -noout -text | grep -A2 "Subject Alternative Name"

sudo cp /opt/grading/ca/ca.pem /usr/local/share/ca-certificates/nusantara-ca.crt
sudo update-ca-certificates
```

---

### Certificate & Key File Transfer Matrix (Over `NET-MGMT`)

All certificates are generated on `int-mail` (`172.20.0.11`) and must be transferred securely via `scp` over `NET-MGMT` before configuring `web-lb`, `fw`, and `client`.

| Artifact | Source VM & Path | Destination VM & Path | Ownership & Mode |
| :--- | :--- | :--- | :--- |
| Root CA (`ca.pem`) | `int-mail`: `/opt/grading/ca/ca.pem` | `web-lb`: `/usr/local/share/ca-certificates/nusantara-ca.crt` | `root:root` (`0644`) |
| Web Cert & Key | `int-mail`: `/opt/grading/ca/web.pem`, `private/web.key` | `web-lb`: `/etc/haproxy/certs/web.pem`, `web.key` | `root:root` (`0644` / `0600`) |
| Root CA + VPN Cert/Key | `int-mail`: `ca.pem`, `vpn.pem`, `private/vpn.key` | `fw`: `/etc/openvpn/server/{ca.pem,vpn.pem,vpn.key}` | `root:root` (`0644` / `0644` / `0600`) |
| Root CA (`ca.pem`) | `int-mail`: `/opt/grading/ca/ca.pem` | `client`: `/usr/local/share/ca-certificates/nusantara-ca.crt` | `root:root` (`0644`) |

Run on `int-mail` to stage public-readable copies for `sysadmin`, transfer via `scp`, and then install into root-owned directories on each destination VM:

```bash
# On int-mail (stage temporary transfer bundle; NEVER include ca.key)
mkdir -p ~/pki-transfer
sudo cp /opt/grading/ca/ca.pem /opt/grading/ca/web.pem /opt/grading/ca/private/web.key \
    /opt/grading/ca/vpn.pem /opt/grading/ca/private/vpn.key ~/pki-transfer/
sudo chown -R sysadmin:sysadmin ~/pki-transfer

# Transfer to web-lb (172.20.0.13)
scp ~/pki-transfer/ca.pem ~/pki-transfer/web.pem ~/pki-transfer/web.key sysadmin@172.20.0.13:~/

# Transfer to fw (172.20.0.12)
scp ~/pki-transfer/ca.pem ~/pki-transfer/vpn.pem ~/pki-transfer/vpn.key sysadmin@172.20.0.12:~/

# Transfer to client (172.20.0.16)
scp ~/pki-transfer/ca.pem sysadmin@172.20.0.16:~/

# Clean up staging directory on int-mail
rm -rf ~/pki-transfer
```

Finalize permissions and verify on each destination VM:

```bash
# On web-lb:
sudo mkdir -p /etc/haproxy/certs
sudo mv ~/web.pem ~/web.key /etc/haproxy/certs/
sudo mv ~/ca.pem /usr/local/share/ca-certificates/nusantara-ca.crt
sudo chown root:root /etc/haproxy/certs/web.pem /etc/haproxy/certs/web.key /usr/local/share/ca-certificates/nusantara-ca.crt
sudo chmod 644 /etc/haproxy/certs/web.pem /usr/local/share/ca-certificates/nusantara-ca.crt
sudo chmod 600 /etc/haproxy/certs/web.key
sudo update-ca-certificates
sudo openssl verify /etc/haproxy/certs/web.pem

# On fw:
sudo mkdir -p /etc/openvpn/server
sudo mv ~/ca.pem ~/vpn.pem ~/vpn.key /etc/openvpn/server/
sudo chown root:root /etc/openvpn/server/ca.pem /etc/openvpn/server/vpn.pem /etc/openvpn/server/vpn.key
sudo chmod 644 /etc/openvpn/server/ca.pem /etc/openvpn/server/vpn.pem
sudo chmod 600 /etc/openvpn/server/vpn.key
sudo openssl verify -CAfile /etc/openvpn/server/ca.pem /etc/openvpn/server/vpn.pem

# On client:
sudo mv ~/ca.pem /usr/local/share/ca-certificates/nusantara-ca.crt
sudo chown root:root /usr/local/share/ca-certificates/nusantara-ca.crt
sudo chmod 644 /usr/local/share/ca-certificates/nusantara-ca.crt
sudo update-ca-certificates
```

---

### Mail Server Infrastructure (Postfix + Dovecot + Roundcube) on `int-mail`

Install all mail, web, PHP, and SQLite packages on `int-mail`:

```bash
sudo apt-get install -y postfix postfix-ldap dovecot-core dovecot-imapd dovecot-ldap \
    apache2 php libapache2-mod-php php-sqlite3 sqlite3 roundcube roundcube-sqlite3
```

Create the virtual mailbox system user (`vmail`) and mail storage root:

```bash
sudo groupadd -g 5000 vmail
sudo useradd -g vmail -u 5000 vmail -d /var/vmail -m -s /usr/sbin/nologin
sudo mkdir -p /var/vmail/nusantara.id
sudo chown -R vmail:vmail /var/vmail
sudo chmod 770 /var/vmail
```

#### A. Configure Dovecot LDAP, Mail Location, SSL & SASL Socket

1. Open `/etc/dovecot/dovecot-ldap.conf.ext` (replace `<LAB_PASSWORD>`):

```ini
hosts = 127.0.0.1
dn = uid=svc-mail,ou=services,dc=nusantara,dc=id
dnpass = <LAB_PASSWORD>
auth_bind = yes
auth_bind_userdn = uid=%n,ou=users,dc=nusantara,dc=id
ldap_version = 3
base = ou=users,dc=nusantara,dc=id
scope = subtree

user_attrs = =uid=5000, =gid=5000, =home=/var/vmail/nusantara.id/%n, =mail=maildir:/var/vmail/nusantara.id/%n/Maildir
user_filter = (&(objectClass=inetOrgPerson)(uid=%n)(memberOf=cn=mail,ou=groups,dc=nusantara,dc=id))

pass_attrs = uid=user,userPassword=password
pass_filter = (&(objectClass=inetOrgPerson)(uid=%n)(memberOf=cn=mail,ou=groups,dc=nusantara,dc=id))
```

Lock permissions:

```bash
sudo chmod 600 /etc/dovecot/dovecot-ldap.conf.ext
```

2. Enable LDAP auth in `/etc/dovecot/conf.d/10-auth.conf` (comment out `auth-system.conf.ext` and uncomment `auth-ldap.conf.ext`):

```ini
disable_plaintext_auth = yes
auth_mechanisms = plain login
#!include auth-system.conf.ext
!include auth-ldap.conf.ext
```

3. Set Maildir path in `/etc/dovecot/conf.d/10-mail.conf`:

```ini
mail_location = maildir:/var/vmail/nusantara.id/%n/Maildir
mail_privileged_group = vmail
```

4. Configure Dovecot SSL in `/etc/dovecot/conf.d/10-ssl.conf`:

```ini
ssl = required
ssl_cert = </opt/grading/ca/mail.pem
ssl_key = </opt/grading/ca/private/mail.key
```

5. Expose the Postfix SASL socket in `/etc/dovecot/conf.d/10-master.conf` inside `service auth`:

```ini
service auth {
  unix_listener /var/spool/postfix/private/auth {
    mode = 0660
    user = postfix
    group = postfix
  }
}
```

#### B. Configure Postfix Virtual LDAP Lookup, `main.cf`, and Submission (`587`)

Open `/etc/postfix/ldap-users.cf` (replace `<LAB_PASSWORD>`):

```ini
server_host = 127.0.0.1
search_base = ou=users,dc=nusantara,dc=id
bind = yes
bind_dn = uid=svc-mail,ou=services,dc=nusantara,dc=id
bind_pw = <LAB_PASSWORD>
query_filter = (&(objectClass=inetOrgPerson)(|(mail=%s)(uid=%u))(memberOf=cn=mail,ou=groups,dc=nusantara,dc=id))
result_attribute = uid
result_format = %s/Maildir/
```

Secure `/etc/postfix/ldap-users.cf`:

```bash
sudo chmod 640 /etc/postfix/ldap-users.cf
sudo chgrp postfix /etc/postfix/ldap-users.cf
```

Open `/etc/postfix/main.cf`:

```ini
smtpd_banner = $myhostname ESMTP
biff = no
append_dot_mydomain = no
compatibility_level = 3.6

myhostname = int-mail.nusantara.id
mydomain = nusantara.id
myorigin = $mydomain
mydestination = localhost
relayhost =
mynetworks = 127.0.0.0/8 10.0.1.0/24 10.0.2.0/24 10.0.10.0/24
inet_interfaces = all
inet_protocols = ipv4

virtual_mailbox_domains = nusantara.id
virtual_mailbox_base = /var/vmail/nusantara.id
virtual_mailbox_maps = ldap:/etc/postfix/ldap-users.cf
virtual_minimum_uid = 5000
virtual_uid_maps = static:5000
virtual_gid_maps = static:5000

smtpd_tls_cert_file = /opt/grading/ca/mail.pem
smtpd_tls_key_file = /opt/grading/ca/private/mail.key
smtpd_tls_security_level = may
smtp_tls_security_level = may

smtpd_sasl_type = dovecot
smtpd_sasl_path = private/auth
smtpd_sasl_auth_enable = yes
smtpd_recipient_restrictions = permit_mynetworks, permit_sasl_authenticated, reject_unauth_destination
```

Enable SMTP Submission (`587`) in `/etc/postfix/master.cf`:

```ini
submission inet n       -       y       -       -       smtpd
  -o syslog_name=postfix/submission
  -o smtpd_tls_security_level=encrypt
  -o smtpd_sasl_auth_enable=yes
  -o smtpd_client_restrictions=permit_sasl_authenticated,reject
```

Validate and restart Dovecot and Postfix:

```bash
sudo doveconf -n > /dev/null
sudo postfix check
sudo postmap -q boaz.salossa@nusantara.id ldap:/etc/postfix/ldap-users.cf
sudo systemctl enable --now dovecot postfix
sudo systemctl restart dovecot postfix
sudo ss -lntup | grep -E ':(25|587|143|993)'
```

**Expected Result:** `postmap` outputs `boaz/Maildir/`, and `ss` shows Postfix listening on `:25` and `:587` and Dovecot on `:143` and `:993`.

#### C. Complete Roundcube Webmail Configuration (SQLite + Apache2 HTTPS)

Roundcube provides browser-based webmail (`https://int-mail.nusantara.id/roundcube`) backed by SQLite for user preferences/contacts, Dovecot IMAP (`143` STARTTLS) for reading mail, and Postfix Submission (`587` STARTTLS) for sending mail.

1. **Initialize the SQLite Database:**

```bash
sudo mkdir -p /var/lib/roundcube/db
sudo chown -R www-data:www-data /var/lib/roundcube/db
sudo chmod 750 /var/lib/roundcube/db
sudo -u www-data sqlite3 /var/lib/roundcube/db/roundcube.db < /usr/share/roundcube/SQL/sqlite.initial.sql
sudo chmod 640 /var/lib/roundcube/db/roundcube.db
```

2. **Generate a 24-character `des_key` and configure `/etc/roundcube/config.inc.php`:**

```bash
openssl rand -base64 18
```

Open `/etc/roundcube/config.inc.php` and set:

```php
<?php
$config['db_dsnw'] = 'sqlite:////var/lib/roundcube/db/roundcube.db?mode=0640';
$config['imap_host'] = 'tls://int-mail.nusantara.id:143';
$config['smtp_host'] = 'tls://int-mail.nusantara.id:587';
$config['smtp_user'] = '%u';
$config['smtp_pass'] = '%p';
$config['support_url'] = '';
$config['product_name'] = 'Nusantara Webmail';
$config['des_key'] = '<PASTE_24_CHAR_KEY_HERE>';
$config['mail_domain'] = 'nusantara.id';
$config['plugins'] = array('archive', 'zipdownload');
```

- `%u` and `%p`: Instructs Roundcube to pass the logged-in user's LDAP credentials (`boaz` / `<LAB_PASSWORD>`) to Postfix SASL on port `587`.

3. **Configure Apache2 HTTPS VirtualHost (`/etc/apache2/sites-available/roundcube-ssl.conf`):**

```apache
<VirtualHost *:80>
    ServerName int-mail.nusantara.id
    Redirect permanent / https://int-mail.nusantara.id/roundcube
</VirtualHost>

<VirtualHost *:443>
    ServerName int-mail.nusantara.id
    DocumentRoot /var/lib/roundcube/public_html

    SSLEngine on
    SSLCertificateFile /opt/grading/ca/mail.pem
    SSLCertificateKeyFile /opt/grading/ca/private/mail.key

    ErrorLog ${APACHE_LOG_DIR}/roundcube-error.log
    CustomLog ${APACHE_LOG_DIR}/roundcube-access.log combined
</VirtualHost>
```

Enable Apache modules, site, and verify syntax:

```bash
sudo a2enmod ssl rewrite
sudo a2enconf roundcube
sudo a2ensite roundcube-ssl
sudo apache2ctl configtest
sudo systemctl enable --now apache2
sudo systemctl restart apache2
```

4. **Verify Roundcube & LDAP Mail Flow:**

```bash
curl -sI https://int-mail.nusantara.id/roundcube | head -n 5
```

- **Authentication Flow:** User logs into Roundcube with `uid` (`boaz` or `budi`) -> Roundcube connects via STARTTLS to Dovecot (`143`) -> Dovecot binds to OpenLDAP (`uid=boaz,ou=users,dc=nusantara,dc=id`) and checks `memberOf=cn=mail,ou=groups,dc=nusantara,dc=id`. When sending email, Roundcube submits via STARTTLS to Postfix (`587`) -> Postfix delegates SASL to Dovecot (`private/auth`).

---

## 4. Step 3: Web Application Cluster & Load Balancing

### Backend Web Servers (`web-01` and `web-02`)

Install Nginx on **both** `web-01` (`10.0.2.11`) and `web-02` (`10.0.2.12`):

```bash
sudo apt-get update && sudo apt-get install -y nginx
```

Open `/etc/nginx/sites-available/default` on both servers:

```nginx
server {
    listen 8080 default_server;
    server_name _;
    root /var/www/html;
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

Create distinct backend pages:
- On `web-01`: write `Hello from web-01` to `/var/www/html/index.html`.
- On `web-02`: write `Hello from web-02` to `/var/www/html/index.html`.

Validate and start Nginx on both:

```bash
sudo nginx -t
sudo systemctl enable --now nginx
sudo systemctl restart nginx
sudo ss -lntup | grep ':8080'
```

---

### Load Balancer & TLS Termination (`web-lb.nusantara.id`)

Install HAProxy on `web-lb` (`10.0.2.10`):

```bash
sudo apt-get update && sudo apt-get install -y haproxy
```

Combine the transferred `/etc/haproxy/certs/web.pem` and `/etc/haproxy/certs/web.key` into a single PEM bundle:

```bash
sudo sh -c 'cat /etc/haproxy/certs/web.pem /etc/haproxy/certs/web.key > /etc/haproxy/certs/web-bundle.pem'
sudo chmod 600 /etc/haproxy/certs/web-bundle.pem
sudo chown root:root /etc/haproxy/certs/web-bundle.pem
```

Open `/etc/haproxy/haproxy.cfg`:

```haproxy
global
    log /dev/log local0
    log /dev/log local1 notice
    chroot /var/lib/haproxy
    stats socket /run/haproxy/admin.sock mode 660 level admin
    user haproxy
    group haproxy
    daemon
    ssl-default-bind-ciphersuites TLS_AES_128_GCM_SHA256:TLS_AES_256_GCM_SHA384:TLS_CHACHA20_POLY1305_SHA256
    ssl-default-bind-options ssl-min-ver TLSv1.2 no-tls-tickets

defaults
    log     global
    mode    http
    option  httplog
    option  dontlognull
    timeout connect 5000ms
    timeout client  50000ms
    timeout server  50000ms

frontend http_front
    bind *:80
    http-request redirect scheme https code 301

frontend https_front
    bind *:443 ssl crt /etc/haproxy/certs/web-bundle.pem
    http-response set-header via-proxy web-lb.nusantara.id
    default_backend web_servers

backend web_servers
    balance roundrobin
    option httpchk GET /
    server web-01 10.0.2.11:8080 check
    server web-02 10.0.2.12:8080 check

# Optional: HAProxy Statistics Interface (accessible from INT/VPN/DMZ)
listen stats
    bind *:8404
    mode http
    stats enable
    stats uri /stats
    stats refresh 10s
```

Validate and start HAProxy:

```bash
sudo haproxy -c -f /etc/haproxy/haproxy.cfg
sudo systemctl enable --now haproxy
sudo systemctl restart haproxy
sudo ss -lntup | grep -E ':(80|443|8404)'
```

---

## 5. Step 4: Edge Firewall & OpenVPN Gateway on `fw.nusantara.id`

### OpenVPN Server Configuration (`fw`)

Install OpenVPN on `fw` and verify `/etc/openvpn/server/{ca.pem,vpn.pem,vpn.key}` were transferred in Step 2:

```bash
sudo apt-get update && sudo apt-get install -y openvpn
ls -la /etc/openvpn/server/
```

Generate Diffie-Hellman parameters:

```bash
sudo openssl dhparam -out /etc/openvpn/server/dh.pem 2048
```

Create the Linux user account for PAM authentication (replace password with your lab password):

```bash
sudo useradd -m -s /bin/bash boaz
sudo passwd boaz
```

Open `/etc/openvpn/server/server.conf`:

```ini
port 1194
proto udp
dev tun

ca /etc/openvpn/server/ca.pem
cert /etc/openvpn/server/vpn.pem
key /etc/openvpn/server/vpn.key
dh /etc/openvpn/server/dh.pem

topology subnet
server 10.0.10.0 255.255.255.0

push "route 10.0.1.0 255.255.255.0"
push "route 10.0.2.0 255.255.255.0"
push "dhcp-option DNS 10.0.1.10"
push "dhcp-option DOMAIN nusantara.id"

plugin /usr/lib/x86_64-linux-gnu/openvpn/plugins/openvpn-plugin-auth-pam.so login
verify-client-cert none
username-as-common-name

keepalive 10 120
cipher AES-256-GCM
persist-key
persist-tun
status /var/log/openvpn-status.log
verb 3
```

Start and verify OpenVPN:

```bash
sudo systemctl enable --now openvpn-server@server
sudo ss -unlp | grep ':1194'
```

---

### Stateful Firewall & NAT (`/etc/nftables.conf` on `fw`)

Open `/etc/nftables.conf`:

```nft
#!/usr/sbin/nft -f
flush ruleset

table inet filter {
    chain input {
        type filter hook input priority filter; policy drop;

        iifname "lo" accept
        ct state established,related accept
        ip protocol icmp accept

        # MANDATORY FOR EVALUATION: TCP 9000 Grading Daemon
        tcp dport 9000 accept

        # Management SSH from MGMT, INT, DMZ, and VPN
        iifname { "ens18", "ens20", "ens21", "tun0" } tcp dport 22 accept

        # OpenVPN Ingress (UDP 1194) from WAN
        iifname "ens19" udp dport 1194 accept
    }

    chain forward {
        type filter hook forward priority filter; policy drop;

        ct state established,related accept
        ip protocol icmp accept

        # MANDATORY FOR EVALUATION: TCP 9000
        tcp dport 9000 accept

        # Egress Internet Access from INT and DMZ to WAN
        iifname { "ens20", "ens21" } oifname "ens19" accept

        # Port Forwarding: HTTP/HTTPS from WAN to web-lb (10.0.2.10)
        iifname "ens19" oifname "ens21" ip daddr 10.0.2.10 tcp dport { 80, 443 } accept

        # DNS to int-mail (10.0.1.10) from WAN, DMZ, and VPN
        iifname { "ens19", "ens21", "tun0" } oifname "ens20" ip daddr 10.0.1.10 udp dport 53 accept
        iifname { "ens19", "ens21", "tun0" } oifname "ens20" ip daddr 10.0.1.10 tcp dport 53 accept

        # Split-Tunnel OpenVPN Clients (10.0.10.0/24) accessing INT and DMZ
        iifname "tun0" ip saddr 10.0.10.0/24 oifname "ens20" ip daddr 10.0.1.0/24 accept
        iifname "tun0" ip saddr 10.0.10.0/24 oifname "ens21" ip daddr 10.0.2.0/24 accept
    }

    chain output {
        type filter hook output priority filter; policy accept;
    }
}

table ip nat {
    chain prerouting {
        type nat hook prerouting priority dstnat; policy accept;

        # DNAT Public Web -> web-lb (10.0.2.10)
        iifname "ens19" ip daddr 200.200.200.254 tcp dport { 80, 443 } dnat to 10.0.2.10

        # DNAT Public DNS -> int-mail (10.0.1.10)
        iifname "ens19" ip daddr 200.200.200.254 udp dport 53 dnat to 10.0.1.10
        iifname "ens19" ip daddr 200.200.200.254 tcp dport 53 dnat to 10.0.1.10
    }

    chain postrouting {
        type nat hook postrouting priority srcnat; policy accept;

        # Masquerade outbound traffic from INT, DMZ, and VPN to WAN
        ip saddr { 10.0.1.0/24, 10.0.2.0/24, 10.0.10.0/24 } oifname "ens19" masquerade
    }
}
```

- **`input` chain:** Protects `fw` itself (`policy drop`), permitting loopback, return traffic (`ct state established,related`), ICMP, grading port `9000`, SSH from trusted zones, and OpenVPN UDP `1194` on `ens19`.
- **`forward` chain:** Filters routed traffic passing *through* `fw`. Permits return traffic, INT/DMZ outbound to WAN, DNAT'd HTTP/HTTPS to `web-lb`, DNS to `int-mail`, and split-tunnel VPN access to `10.0.1.0/24` and `10.0.2.0/24`.
- **`prerouting` / `postrouting`:** Rewrites destination IPs for inbound public services (`DNAT`) and source IPs for outbound private subnets (`masquerade`).

Validate and apply `nftables`:

```bash
sudo nft -c -f /etc/nftables.conf
sudo systemctl enable --now nftables
sudo systemctl restart nftables
sudo nft list ruleset
```

### Understanding WAN Endpoints & Optional Physical Laptop Access

Distinguish these four addresses clearly:
- **Simulated WAN IP (`200.200.200.254`):** Assigned to `fw` `ens19` on isolated `vmbr2`. Reachable by `client` VM (`200.200.200.100`).
- **Proxmox Host LAN IP (e.g., `192.168.100.22`):** Assigned to `vmbr0` on your home/lab LAN.
- **Public ISP IP:** Not present in an isolated Proxmox lab.
- **OpenVPN Client Endpoint:** In the LKS topology, `client` VM connects to `fw.nusantara.id` (`200.200.200.254:1194`).

> [!NOTE]
> **[OPTIONAL] Connecting a Physical Laptop on Home LAN (Outside LKS Topology):**  
> If you want a physical laptop on your home LAN (`192.168.100.0/24`) to connect to OpenVPN on `fw` without a public IP, add a DNAT rule on the **Proxmox host** (assuming `vmbr2` has `200.200.200.1/24` and `ip_forward=1`):
> ```bash
> iptables -t nat -A PREROUTING -i vmbr0 -p udp --dport 1194 -j DNAT --to-destination 200.200.200.254:1194
> iptables -t nat -A POSTROUTING -d 200.200.200.254 -p udp --dport 1194 -j MASQUERADE
> ```
> Then on the physical laptop, set `remote 192.168.100.22 1194` in a separate `.ovpn` profile. Do **not** use this in place of `client` VM (`105`) during LKS evaluation.

---

## 6. Step 5: Workstation Client & End-to-End Operational Verification

The `client.nusantara.id` VM (VMID `105`) is a Debian 12 workstation on `NET-WAN` (`200.200.200.100/24`) simulating an external remote user (distinct from your physical laptop).

### Configure Workstation Client (`client.nusantara.id`)

Install required client and verification packages:

```bash
sudo apt-get update && sudo apt-get install -y openvpn resolvconf curl dnsutils swaks ca-certificates
```

Create user `boaz` and grant `sudo`:

```bash
sudo useradd -m -s /bin/bash -c "Boaz Salossa" boaz
sudo passwd boaz
sudo usermod -aG sudo boaz
```

Open `/etc/sudoers.d/boaz`:

```sudoers
boaz ALL=(ALL) NOPASSWD: ALL
```

Set permissions:

```bash
sudo chmod 440 /etc/sudoers.d/boaz
```

Verify that `/usr/local/share/ca-certificates/nusantara-ca.crt` was transferred from `int-mail` and trusted:

```bash
ls -la /usr/local/share/ca-certificates/nusantara-ca.crt
```

#### Author OpenVPN Client Profile & Credentials

Create `/etc/openvpn/auth/user.txt` (replace `<LAB_PASSWORD>` with `boaz`'s password on `fw`):

```bash
sudo mkdir -p /etc/openvpn/auth /etc/openvpn/client
sudo tee /etc/openvpn/auth/user.txt > /dev/null <<'EOF'
boaz
<LAB_PASSWORD>
EOF
sudo chmod 600 /etc/openvpn/auth/user.txt
```

Open `/etc/openvpn/client/client.ovpn`:

```ini
client
dev tun
proto udp
remote fw.nusantara.id 1194
resolv-retry infinite
nobind
persist-key
persist-tun

ca /usr/local/share/ca-certificates/nusantara-ca.crt
remote-cert-tls server
auth-user-pass /etc/openvpn/auth/user.txt

script-security 2
up /etc/openvpn/update-resolv-conf
down /etc/openvpn/update-resolv-conf

cipher AES-256-GCM
verb 3
```

---

### Operational Verification Checklist

#### 1. Public WAN Verification (Prior to VPN Connection)

Execute on `client.nusantara.id`:

```bash
for i in $(seq 1 4); do
    curl -sI https://www.nusantara.id | grep -iE 'HTTP/|via-proxy'
    curl -s https://www.nusantara.id
done
```

**Expected Result:** `HTTP/1.1 200 OK`, `via-proxy: web-lb.nusantara.id`, alternating `Hello from web-01` and `Hello from web-02` without `-k`.

#### 2. Establish OpenVPN Tunnel

```bash
sudo openvpn --config /etc/openvpn/client/client.ovpn --daemon
sleep 5
ip -4 addr show dev tun0
ip route show dev tun0
```

**Expected Result:** `tun0` receives `10.0.10.x/24` and routes `10.0.1.0/24` and `10.0.2.0/24` via `tun0`.

#### 3. Private Network, Mail & Webmail Verification (Across VPN Tunnel)

```bash
# Verify internal DNS resolution
dig www.int.nusantara.id +short
dig int-mail.nusantara.id +short

# Test internal HTTPS without TLS warnings
curl -sI https://www.int.nusantara.id | grep -iE 'HTTP/|via-proxy'
curl -sI https://int-mail.nusantara.id/roundcube | head -n 5

# Test authenticated SMTP submission over TLS 587
swaks --to budi.sudarsono@nusantara.id \
      --from boaz.salossa@nusantara.id \
      --server int-mail.nusantara.id \
      --port 587 \
      --tls \
      --auth LOGIN \
      --auth-user boaz \
      --auth-password '<LAB_PASSWORD>' \
      --header "Subject: LKS 2026 Verification" \
      --body "End-to-end integration verified successfully."

# Test IMAPS login (port 993)
curl -k --url "imaps://int-mail.nusantara.id:993/INBOX" --user "boaz:<LAB_PASSWORD>" --list-only
```

**Expected Result:**
- `dig` returns `10.0.2.10` and `10.0.1.10`.
- `curl` succeeds with `HTTP/1.1 200 OK` without `-k`.
- `swaks` finishes with `250 2.0.0 Ok: queued as ...`.
- Roundcube (`https://int-mail.nusantara.id/roundcube`) logs in as `boaz` and displays sent/received messages with `budi`.

---

## 7. Step 6: Break It, Diagnose It, Fix It (Failure Engineering)

### Failure Scenario 1: Evaluation System Lockout (Blocked Port 9000)

- **Symptom:** Assessment engine reports timeout or connection refused on `NET-MGMT` (`172.20.0.0/24`).
- **Root Cause:** `/etc/nftables.conf` on `fw` drops TCP `9000` in `input` or `forward`.
- **Diagnostic:** Run `sudo nft list chain inet filter input` and `sudo nft list chain inet filter forward`.
- **Fix:** Add `tcp dport 9000 accept` to both chains, validate with `sudo nft -c -f /etc/nftables.conf`, and reload `sudo systemctl restart nftables`.
- **Verify:** `sudo nft list ruleset | grep 9000`.

### Failure Scenario 2: TLS Verification Rejection on Client

- **Symptom:** `curl https://www.nusantara.id` fails with `curl: (60) SSL certificate problem: unable to get local issuer certificate`.
- **Root Cause:** Root CA certificate (`ca.pem`) was not installed in `client`'s system trust store.
- **Diagnostic:** `openssl s_client -connect 200.200.200.254:443 -servername www.nusantara.id` and `ls /usr/local/share/ca-certificates/nusantara-ca.crt`.
- **Fix:** Transfer `ca.pem` from `int-mail` to `/usr/local/share/ca-certificates/nusantara-ca.crt` on `client` and run `sudo update-ca-certificates`.
- **Verify:** `curl -sI https://www.nusantara.id` returns `200 OK` without `-k`.

### Failure Scenario 3: Mail Auth or Delivery Fails (`memberOf` / SASL Socket Missing)

- **Symptom:** `swaks` returns `535 5.7.8 Error: authentication failed` or Postfix bounces mail for `boaz.salossa@nusantara.id` with `User unknown in virtual mailbox table`.
- **Root Cause:** Either the OpenLDAP `memberof` overlay was not enabled before adding `cn=mail`, or Dovecot's `/var/spool/postfix/private/auth` socket is missing.
- **Diagnostic:** Run `ldapsearch -x -D "uid=svc-mail,ou=services,dc=nusantara,dc=id" -W -b "ou=users,dc=nusantara,dc=id" "(memberOf=cn=mail,ou=groups,dc=nusantara,dc=id)"` and `ls -la /var/spool/postfix/private/auth`.
- **Fix:** Enable `memberof` overlay (and re-add group members if needed) and configure `service auth` in `/etc/dovecot/conf.d/10-master.conf`, then restart `dovecot` and `postfix`.
- **Verify:** `sudo postmap -q boaz.salossa@nusantara.id ldap:/etc/postfix/ldap-users.cf` returns `boaz/Maildir/`.

### Failure Scenario 4: No Internet Access Behind Isolated `vmbr2`

- **Symptom:** `apt-get update` times out on `int-mail`, `web-01`, or `fw` even though `fw` has `masquerade` enabled.
- **Root Cause:** `vmbr2` (`NET-WAN`) has no physical uplink; `fw` masquerades to `200.200.200.254`, which cannot leave the Proxmox host without host-level NAT/routing to `vmbr0`.
- **Diagnostic:** Run `ip route` and `ping -c 2 200.200.200.1` on `fw`, then check `vmbr2` and `ip_forward` on the Proxmox host.
- **Fix:** Configure Proxmox host `vmbr2` (`200.200.200.1/24`) with `ip_forward=1` and `POSTROUTING MASQUERADE` out `vmbr0` (or use offline ISO/`vmbr1` build NAT).
- **Verify:** `ping -c 2 8.8.8.8` succeeds from `int-mail` and `fw`.

### Failure Scenario 5: OpenVPN Client Fails on `update-resolv-conf`

- **Symptom:** `openvpn` exits immediately with `Cannot open /etc/openvpn/update-resolv-conf` or DNS queries fail over `tun0`.
- **Root Cause:** `resolvconf` package is missing on `client`, or `up/down` script cannot update `/etc/resolv.conf`.
- **Diagnostic:** Check `ls -l /etc/openvpn/update-resolv-conf` and `cat /etc/resolv.conf`.
- **Fix:** Install `sudo apt-get install -y resolvconf` on `client` and restart OpenVPN.
- **Verify:** `dig int-mail.nusantara.id +short` returns `10.0.1.10` while `tun0` is up.

### Final Acceptance Verification Matrix

| Component | Target VM | Verification Command | Expected Outcome |
| :--- | :--- | :--- | :--- |
| **DNS** | `int-mail` / `client` | `dig @10.0.1.10 www.int.nusantara.id +short` | `10.0.2.10` |
| **OpenLDAP** | `int-mail` | `ldapsearch -x ... "(memberOf=cn=mail,...)"` | `boaz` & `budi` returned |
| **PKI / HTTPS** | `client` | `curl -sI https://www.nusantara.id` | `HTTP/1.1 200 OK` (no `-k`) |
| **HAProxy** | `client` | `curl -s https://www.nusantara.id` (loop) | Alternates `web-01` / `web-02` |
| **SMTP (587)** | `client` | `swaks --server int-mail.nusantara.id --port 587 --tls` | `250 2.0.0 Ok: queued` |
| **IMAP (993)** | `client` | `curl --url imaps://int-mail.nusantara.id:993/INBOX` | Lists mailbox folders |
| **Roundcube** | `client` | `curl -sI https://int-mail.nusantara.id/roundcube` | `HTTP/1.1 200 OK` + webmail login |
| **OpenVPN** | `client` / `fw` | `ip -4 addr show dev tun0` | `10.0.10.x/24` assigned |
| **NAT & Routing** | `int-mail` | `ip route && ping -c 2 200.200.200.254` | Reaches `fw` via `10.0.1.254` |
| **Internet** | `int-mail` | `ping -c 2 8.8.8.8` (when host NAT active) | `0% packet loss` |
