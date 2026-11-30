# LKS 2026 Module A: Independent Proxmox VE Engineering Guide

**Track:** LKS ITNSA 2026 — Module A (Linux Environment)  
**Status:** Complete  
**Hypervisor Platform:** Proxmox VE (Debian KVM/QEMU, Linux Bridges `vmbr1`–`vmbr4`, VirtIO `ens18`–`ens21`)

---

## 1. Network Topology & Virtual Hardware Architecture

In the LKS ITNSA 2026 competition topology, systems operate across four isolated Layer 2 broadcast domains virtualized as Linux bridges on the Proxmox VE hypervisor node:

| Proxmox Bridge | Network Label | Subnet / CIDR | Gateway / Host IP | Security Role & Service Scope |
| :--- | :--- | :--- | :--- | :--- |
| **`vmbr0`** | **WAN Uplink** | *(Lab Internet)* | *(Proxmox Node IP)* | Upstream internet transit for downloading base Debian packages. |
| **`vmbr1`** | **NET-MGMT** | `172.20.0.0/24` | `172.20.0.1/24` | **Mandatory Grading Network.** Evaluator automated test harness via TCP port `9000`. |
| **`vmbr2`** | **NET-WAN** | `200.200.200.0/24` | `200.200.200.1/24` | Simulated public internet (`fw` `.254`, `client` `.100`). |
| **`vmbr3`** | **NET-INT** | `10.0.1.0/24` | *(Isolated / No IP)* | Private enterprise LAN (`int-mail` `.10`, routed via `fw` `.254`). |
| **`vmbr4`** | **NET-DMZ** | `10.0.2.0/24` | *(Isolated / No IP)* | Public service demilitarized zone (`web-lb` `.10`, `web-01` `.11`, `web-02` `.12`). |

> [!CRITICAL]
> **Grading System Invariant:**  
> The automated assessment system connects to all six servers over **`NET-MGMT` (`172.20.0.0/24`)** on **TCP port `9000`**. Never block or drop inbound packets destined for TCP port `9000` on any interface or firewall chain.

Each virtual machine must be provisioned with **VirtIO (paravirtualized)** network interfaces mapped sequentially to bridges (`net0` -> `vmbr1`, `net1` -> `vmbr2`, `net2` -> `vmbr3`, `net3` -> `vmbr4`), mapping to guest interface names `ens18`, `ens19`, `ens20`, and `ens21`.

---

## 2. Step 1: Base Network Configuration & System Invariants

Configure static IP assignments, default gateways, and hostname resolution directly in the system configuration files without using shell piping shortcuts.

### Configure `fw.nusantara.id` Interfaces

Open `/etc/network/interfaces`:

```ini
auto lo
iface lo inet loopback

# MGMT Interface - Assessment System Access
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

#### Understand the Network Directives
- `auto <interface>`: Tells `ifupdown` to bring the network device up during operating system initialization.
- `iface <interface> inet static`: Specifies that the IPv4 protocol family is statically configured without DHCP client negotiation.
- `address <ip/mask>`: Assigns the primary IPv4 address and subnet mask prefix to the interface.
- `gateway 200.200.200.1`: Establishes the default next-hop gateway on the WAN segment for upstream internet transit.

### Enable Kernel IPv4 Packet Forwarding

Open `/etc/sysctl.d/99-forward.conf`:

```ini
net.ipv4.ip_forward = 1
```

Apply the kernel parameter:

```bash
sudo sysctl --system
```
- `sysctl --system`: Reloads all system control configuration files in `/etc/sysctl.d/` and writes values to the active Linux kernel memory without requiring a server reboot.

### Configure `int-mail.nusantara.id` Interfaces

Open `/etc/network/interfaces`:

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

Apply and inspect:

```bash
sudo systemctl restart networking
ip -4 addr show dev ens19
```

---

## 3. Step 2: Core Infrastructure Services on int-mail.nusantara.id

The `int-mail` server hosts authoritative DNS, centralized LDAP identity, the enterprise Certificate Authority, the complete mail stack, and Ansible orchestration.

### Authoritative & Recursive DNS (BIND9)

Install the BIND9 package suite:

```bash
sudo apt-get update && sudo apt-get install -y bind9 bind9utils dnsutils
```

#### A. Configure Global Options

Open `/etc/bind/named.conf.options`:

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

- `directory "/var/cache/bind"`: Defines BIND9's runtime working directory for temporary zone files and statistics.
- `forwarders`: Specifies public recursive resolvers for upstream domain queries outside `nusantara.id`.
- `dnssec-validation no`: Disables DNSSEC validation to prevent lookup drops for local enterprise test domains.
- `allow-recursion`: Restricts recursive resolver queries to internal, DMZ, VPN, and assessment ranges, preventing open resolver abuse.

#### B. Declare Local Zones

Open `/etc/bind/named.conf.local`:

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

Open `/etc/bind/db.nusantara.id`:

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

- `SOA`: Start of Authority record establishing `int-mail.nusantara.id.` as primary source and `admin.nusantara.id.` as admin email.
- `MX 10 int-mail.nusantara.id.`: Mail Exchanger record routing corporate email to Postfix on `10.0.1.10`.
- `www` points to WAN gateway `200.200.200.254` (forwarded via DNAT to `web-lb`).
- `www.int` aliases directly to `web-lb.nusantara.id` for private VPN client access.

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

Validate and start the service:

```bash
sudo named-checkconf
sudo named-checkzone nusantara.id /etc/bind/db.nusantara.id
sudo named-checkzone 1.0.10.in-addr.arpa /etc/bind/db.10.0.1
sudo named-checkzone 2.0.10.in-addr.arpa /etc/bind/db.10.0.2

sudo systemctl restart named
sudo ss -lntup | grep ':53'
```

---

### Centralized Identity Service (OpenLDAP `slapd`)

Install OpenLDAP utilities:

```bash
sudo apt-get install -y slapd ldap-utils
```

Create the directory information tree definition:

Open `/root/ldap-structure.ldif`:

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
userPassword: Skill39!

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
userPassword: Skill39!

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
userPassword: Skill39!
```

Import the directory tree:

```bash
sudo ldapadd -x -D "cn=admin,dc=nusantara,dc=id" -W -f /root/ldap-structure.ldif
```
- `-x`: Uses simple authentication instead of SASL.
- `-D`: Specifies the administrative Bind DN.
- `-W`: Prompts for the LDAP admin password securely from stdin.
- `-f`: Reads entry records from the specified LDIF file.

---

### Private Certificate Authority (OpenSSL PKI)

Create the protected key directory:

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

Execute certificate generation:

```bash
sudo openssl genrsa -out /opt/grading/ca/private/ca.key 4096
sudo openssl req -x509 -new -nodes -key /opt/grading/ca/private/ca.key \
    -sha256 -days 3650 -config /opt/grading/ca/ca.cnf \
    -out /opt/grading/ca/ca.pem
```
- `genrsa`: Generates an RSA private key.
- `4096`: Specifies key length in bits for long-term root security.
- `req -x509`: Creates a self-signed root certificate authority directly.
- `-days 3650`: Establishes 10-year validity for the root certificate.

#### B. Generate and Sign Server Certificates

Create configuration for Web SAN (`web.cnf`):

Open `/opt/grading/ca/web.cnf`:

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

Generate key and sign `web.pem`:

```bash
sudo openssl genrsa -out /opt/grading/ca/private/web.key 2048

sudo openssl req -new -key /opt/grading/ca/private/web.key \
    -out /opt/grading/ca/private/web.csr -config /opt/grading/ca/web.cnf

sudo openssl x509 -req -in /opt/grading/ca/private/web.csr \
    -CA /opt/grading/ca/ca.pem -CAkey /opt/grading/ca/private/ca.key -CAcreateserial \
    -out /opt/grading/ca/web.pem -days 825 -sha256 \
    -extfile /opt/grading/ca/web.cnf -extensions req_ext
```

Create configuration for Mail SAN (`mail.cnf`):

Open `/opt/grading/ca/mail.cnf`:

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

Generate key and sign `mail.pem`:

```bash
sudo openssl genrsa -out /opt/grading/ca/private/mail.key 2048

sudo openssl req -new -key /opt/grading/ca/private/mail.key \
    -out /opt/grading/ca/private/mail.csr -config /opt/grading/ca/mail.cnf

sudo openssl x509 -req -in /opt/grading/ca/private/mail.csr \
    -CA /opt/grading/ca/ca.pem -CAkey /opt/grading/ca/private/ca.key -CAcreateserial \
    -out /opt/grading/ca/mail.pem -days 825 -sha256 \
    -extfile /opt/grading/ca/mail.cnf -extensions req_ext
```

Install Root CA to the local Linux trust store:

```bash
sudo cp /opt/grading/ca/ca.pem /usr/local/share/ca-certificates/nusantara-ca.crt
sudo update-ca-certificates
```

---

### Mail Server Infrastructure (Postfix + Dovecot + Roundcube)

Install the mail services:

```bash
sudo apt-get install -y postfix postfix-ldap dovecot-core dovecot-imapd dovecot-ldap \
    apache2 php libapache2-mod-php php-sqlite3 roundcube roundcube-sqlite3
```

Create the virtual mailbox system user:

```bash
sudo groupadd -g 5000 vmail
sudo useradd -g vmail -u 5000 vmail -d /var/vmail -m -s /usr/sbin/nologin
sudo chmod 770 /var/vmail
```

#### A. Configure Dovecot LDAP Authentication

Open `/etc/dovecot/dovecot-ldap.conf.ext`:

```ini
hosts = 127.0.0.1
dn = uid=svc-mail,ou=services,dc=nusantara,dc=id
dnpass = Skill39!
auth_bind = yes
auth_bind_userdn = uid=%n,ou=users,dc=nusantara,dc=id
ldap_version = 3
base = ou=users,dc=nusantara,dc=id
scope = subtree

user_attrs = =uid=5000, =gid=5000, =home=/var/vmail/nusantara.id/%n, =mail=maildir:/var/vmail/nusantara.id/%n/Maildir
user_filter = (&(objectClass=inetOrgPerson)(uid=%n)(memberOf=cn=mail,ou=groups,dc=nusantara,dc=id))

pass_attrs = uid=user,userPassword=password
pass_filter = (&(objectClass=inetOrgPerson)(uid=%n))
```

Lock file permissions:

```bash
sudo chmod 600 /etc/dovecot/dovecot-ldap.conf.ext
```

#### B. Configure Dovecot SSL

Open `/etc/dovecot/conf.d/10-ssl.conf`:

```ini
ssl = required
ssl_cert = </opt/grading/ca/mail.pem
ssl_key = </opt/grading/ca/private/mail.key
```

#### C. Configure Postfix Virtual LDAP Lookup

Open `/etc/postfix/ldap-users.cf`:

```ini
server_host = 127.0.0.1
search_base = ou=users,dc=nusantara,dc=id
bind = yes
bind_dn = uid=svc-mail,ou=services,dc=nusantara,dc=id
bind_pw = Skill39!
query_filter = (&(objectClass=inetOrgPerson)(mail=%s)(memberOf=cn=mail,ou=groups,dc=nusantara,dc=id))
result_attribute = uid
result_format = %s/Maildir/
```

Secure the LDAP lookup file:

```bash
sudo chmod 640 /etc/postfix/ldap-users.cf
sudo chgrp postfix /etc/postfix/ldap-users.cf
```

#### D. Configure Postfix Main Settings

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

#### E. Enable SMTP Submission (Port 587)

Append to `/etc/postfix/master.cf`:

```ini
submission inet n       -       y       -       -       smtpd
  -o syslog_name=postfix/submission
  -o smtpd_tls_security_level=encrypt
  -o smtpd_sasl_auth_enable=yes
  -o smtpd_client_restrictions=permit_sasl_authenticated,reject
```

Restart and verify services:

```bash
sudo systemctl restart dovecot postfix
sudo ss -lntup | grep -E ':(25|587|143|993)'
```

---

## 4. Step 3: Web Application Cluster & Load Balancing

### Backend Web Servers (`web-01` and `web-02`)

Install Nginx on both backend servers:

```bash
sudo apt-get update && sudo apt-get install -y nginx
```

Open `/etc/nginx/sites-available/default`:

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

- On `web-01`: Write `Hello from web-01` to `/var/www/html/index.html`.
- On `web-02`: Write `Hello from web-02` to `/var/www/html/index.html`.

Restart Nginx:

```bash
sudo nginx -t
sudo systemctl restart nginx
sudo ss -lntup | grep ':8080'
```

---

### Load Balancer & TLS Termination (`web-lb.nusantara.id`)

Install HAProxy:

```bash
sudo apt-get update && sudo apt-get install -y haproxy
```

Combine the web certificate and private key into a single bundle:

```bash
sudo mkdir -p /etc/haproxy/certs
sudo cat /opt/grading/ca/web.pem /opt/grading/ca/private/web.key | sudo tee /etc/haproxy/certs/web-bundle.pem
sudo chmod 600 /etc/haproxy/certs/web-bundle.pem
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
    server web-01 10.0.2.11:8080 check
    server web-02 10.0.2.12:8080 check
```

Validate and start HAProxy:

```bash
sudo haproxy -c -f /etc/haproxy/haproxy.cfg
sudo systemctl restart haproxy
sudo ss -lntup | grep -E ':(80|443)'
```

---

## 5. Step 4: Edge Firewall & OpenVPN Gateway on fw.nusantara.id

### OpenVPN Server Configuration

Install OpenVPN:

```bash
sudo apt-get update && sudo apt-get install -y openvpn
```

Generate Diffie-Hellman parameters:

```bash
sudo openssl dhparam -out /etc/openvpn/server/dh.pem 2048
```

Create the Linux user for PAM authentication:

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

Start the OpenVPN daemon:

```bash
sudo systemctl enable --now openvpn-server@server
sudo ss -unlp | grep ':1194'
```

---

### Stateful Firewall & NAT (`/etc/nftables.conf`)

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

        # Port Forwarding: DNS from WAN to int-mail (10.0.1.10)
        ip daddr 10.0.1.10 udp dport 53 accept
        ip daddr 10.0.1.10 tcp dport 53 accept

        # OpenVPN Clients (10.0.10.0/24) accessing INT and DMZ subnets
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

Apply and inspect firewall rules:

```bash
sudo nft -c -f /etc/nftables.conf
sudo systemctl restart nftables
sudo nft list ruleset
```

---

## 6. Step 5: Workstation Client & End-to-End Operational Verification

### Configure Workstation Client (`client.nusantara.id`)

Create the user account and sudo privileges:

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

#### Author OpenVPN Client Profile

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

Store credentials in `/etc/openvpn/auth/user.txt` (two lines: `boaz` and `Skill39!`), set permissions to `0600`.

---

### Operational Verification Checklist

#### 1. Public WAN Verification (Prior to VPN Connection)

Execute from `client.nusantara.id`:

```bash
for i in $(seq 1 4); do
    curl -sI https://www.nusantara.id | grep -iE 'HTTP/|via-proxy'
    curl -s https://www.nusantara.id
done
```

**Expected Results:**
- Response code: `HTTP/1.1 200 OK`.
- Header present: `via-proxy: web-lb.nusantara.id`.
- Alternating output: `Hello from web-01` and `Hello from web-02`.

#### 2. Establish OpenVPN Tunnel

```bash
sudo openvpn --config /etc/openvpn/client/client.ovpn &
sleep 5
ip -4 addr show dev tun0
```
- Interface `tun0` must obtain an IP address in `10.0.10.0/24`.

#### 3. Private Network Verification (Across VPN Tunnel)

```bash
# Verify internal DNS resolution
dig www.int.nusantara.id +short
dig int-mail.nusantara.id +short

# Test internal HTTPS without TLS warnings
curl -sI https://www.int.nusantara.id | grep -iE 'HTTP/|via-proxy'

# Test authenticated SMTP submission over TLS 587
swaks --to boaz.salossa@nusantara.id \
      --from boaz.salossa@nusantara.id \
      --server int-mail.nusantara.id \
      --port 587 \
      --tls \
      --auth LOGIN \
      --auth-user boaz \
      --auth-password Skill39! \
      --header "Subject: LKS 2026 Verification" \
      --body "End-to-end integration verified successfully."
```

**Expected Results:**
- `dig` returns internal DMZ/LAN IP addresses (`10.0.2.10`, `10.0.1.10`).
- `curl` succeeds without `-k` flag due to trusted local CA.
- `swaks` completes with server response `250 2.0.0 Ok: queued as ...`.

---

## 7. Step 6: Break It, Diagnose It, Fix It (Failure Engineering)

---

### Failure Scenario 1: Evaluation System Lockout (Blocked Port 9000)

**The Injected Fault:**  
An engineer hardens `/etc/nftables.conf` on the firewall but forgets to include TCP port `9000` in the input or forward chain.

**The Observable Symptom:**  
The grading engine reports timeout or connection refused when probing nodes over `NET-MGMT` (`172.20.0.0/24`).

**The Diagnostic Procedure:**  
1. Run `nft list chain inet filter input` and `nft list chain inet filter forward`.
2. Observe packet drop counters incrementing when port 9000 packets arrive.

**The Fix:**  
Ensure both `input` and `forward` chains explicitly contain:
```nft
tcp dport 9000 accept
```
Reload rules with `sudo nft -f /etc/nftables.conf`.

---

### Failure Scenario 2: TLS Verification Rejection on Client

**The Injected Fault:**  
A developer queries `https://www.nusantara.id` and receives `curl: (60) SSL certificate problem: unable to get local issuer certificate`.

**The Diagnostic Procedure:**  
1. Test with OpenSSL s_client:
   ```bash
   openssl s_client -connect 200.200.200.254:443 -servername www.nusantara.id
   ```
2. Verify if the Root CA certificate `/usr/local/share/ca-certificates/nusantara-ca.crt` is installed.

**The Fix:**  
Copy `/opt/grading/ca/ca.pem` from `int-mail` to `/usr/local/share/ca-certificates/nusantara-ca.crt` on the client, and run `sudo update-ca-certificates`.
