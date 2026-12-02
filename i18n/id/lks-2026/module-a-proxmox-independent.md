---
i18n:
  source: lks-2026/module-a-proxmox-independent.md
  source_hash: 0969d30feeae
  status: translated
---

# LKS 2026 Modul A: Panduan Mandiri Rekayasa Proxmox VE

**Bidang Lomba:** LKS ITNSA 2026 — Modul A (Lingkungan Linux)  
**Status:** Lengkap & Teraudit  
**Platform Hipervisor:** Proxmox VE (Debian 12 KVM/QEMU, Linux Bridge `vmbr0`–`vmbr4`, VirtIO `ens18`–`ens21`)

---

## 1. Network Topology & Virtual Hardware Architecture

Dalam topologi kompetisi LKS ITNSA 2026, lab beroperasi di empat broadcast domain Layer 2 terisolasi yang divirtualisasikan sebagai Linux bridge pada node hipervisor Proxmox VE, ditambah satu bridge uplink fisik (`vmbr0`).

### Linux Bridge Proxmox (`vmbr0`–`vmbr4`)

| Proxmox Bridge | Label Jaringan | Subnet / CIDR | IP Host / Gateway | Peran Keamanan & Lingkup Layanan |
| :--- | :--- | :--- | :--- | :--- |
| **`vmbr0`** | **WAN Uplink** | *(LAN Lab / Rumah)* | *(IP Node Proxmox, mis. `192.168.100.22/24`)* | Uplink NIC fisik (`enp1s0`) untuk manajemen Proxmox dan NAT upstream opsional saat instalasi paket. |
| **`vmbr1`** | **NET-MGMT** | `172.20.0.0/24` | `172.20.0.1/24` (Proxmox) | **Jaringan Penilaian & Admin Wajib.** SSH/SCP out-of-band dan harness evaluator pada TCP port `9000`. |
| **`vmbr2`** | **NET-WAN** | `200.200.200.0/24` | `200.200.200.1/24` (GW ISP Simulasi) | Internet publik simulasi (`fw` `.254`, `client` `.100`). **Jangan pasang NIC fisik.** |
| **`vmbr3`** | **NET-INT** | `10.0.1.0/24` | *(Isolasi / Tanpa IP Proxmox)* | LAN enterprise privat (`int-mail` `.10`, dirutekan via `fw` `.254`). |
| **`vmbr4`** | **NET-DMZ** | `10.0.2.0/24` | *(Isolasi / Tanpa IP Proxmox)* | Zona demiliterisasi layanan publik (`web-lb` `.10`, `web-01` `.11`, `web-02` `.12`, dirutekan via `fw` `.254`). |

### Topologi Mesin Virtual (6 VM)

| VMID | Hostname | `ens18` (`vmbr1` MGMT) | `ens19` (Bridge Zona) | `ens20` (`vmbr3` INT) | `ens21` (`vmbr4` DMZ) | Default Gateway | Peran Utama |
| :---: | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **100** | `fw` | `172.20.0.12/24` | `200.200.200.254/24` (`vmbr2`) | `10.0.1.254/24` | `10.0.2.254/24` | `200.200.200.1` | Router, Firewall/NAT/DNAT `nftables`, Server OpenVPN (`tun0` `10.0.10.0/24`) |
| **101** | `int-mail` | `172.20.0.11/24` | `10.0.1.10/24` (`vmbr3`) | — | — | `10.0.1.254` | BIND9 DNS, OpenLDAP, Root CA, Postfix, Dovecot, Roundcube |
| **102** | `web-lb` | `172.20.0.13/24` | `10.0.2.10/24` (`vmbr4`) | — | — | `10.0.2.254` | HAProxy Reverse Proxy (`:80` -> `:443` terminasi TLS) |
| **103** | `web-01` | `172.20.0.14/24` | `10.0.2.11/24` (`vmbr4`) | — | — | `10.0.2.254` | Backend Web Nginx (`:8080`) |
| **104** | `web-02` | `172.20.0.15/24` | `10.0.2.12/24` (`vmbr4`) | — | — | `10.0.2.254` | Backend Web Nginx (`:8080`), target DNS `ansible` |
| **105** | `client` | `172.20.0.16/24` | `200.200.200.100/24` (`vmbr2`) | — | — | `200.200.200.254` | Workstation Eksternal, Klien OpenVPN, Verifikasi E2E |

> [!IMPORTANT]
> **Aturan Pemetaan NIC VirtIO:**  
> Hanya `fw` (VMID 100) yang memiliki empat NIC (`ens18`–`ens21`). Semua VM lainnya (`int-mail`, `web-lb`, `web-01`, `web-02`, `client`) hanya memiliki **dua NIC**: `net0` (`vmbr1` -> `ens18` untuk MGMT) dan `net1` (bridge zona masing-masing -> `ens19`). Selalu gunakan **VirtIO (paravirtualized)** dan biarkan kotak centang **Firewall** Proxmox **tidak dicentang** (`firewall=0`) pada setiap NIC VM agar `nftables` di dalam `fw` menjadi satu-satunya firewall otoritatif.

> [!CRITICAL]
> **Invarian Sistem Penilaian:**  
> Sistem penilaian otomatis terhubung ke seluruh enam VM melalui **`NET-MGMT` (`172.20.0.0/24`)** pada **TCP port `9000`**. Jangan pernah memblokir atau membuang (drop) paket masuk yang ditujukan untuk TCP port `9000` pada antarmuka atau chain firewall mana pun.

### Empat Lapisan Jaringan Berbeda & Konektivitas Internet

Pemula sering bingung bagaimana lalu lintas mengalir antara Proxmox, VM firewall, VM internal, dan klien VPN:

1. **Jaringan Host Proxmox (`vmbr0`–`vmbr4`):** Hipervisor memiliki semua bridge tersebut. `vmbr1`–`vmbr4` **tidak terhubung ke NIC fisik**. Karena itu, `vmbr2` (`200.200.200.0/24`) adalah *WAN simulasi terisolasi*, bukan internet nyata.
2. **Jaringan VM Firewall (`fw`):** `fw` merutekan lalu lintas antara `NET-WAN` (`ens19`), `NET-INT` (`ens20`), `NET-DMZ` (`ens21`), dan `tun0` (`10.0.10.0/24`), sambil menerapkan filter `nftables`, DNAT, dan masquerade NAT pada `ens19`.
3. **Jaringan VM Internal & DMZ (`int-mail`, `web-lb`, `web-01`, `web-02`):** VM ini hanya memiliki satu default gateway yang mengarah ke `fw` (`10.0.1.254` atau `10.0.2.254`). VM ini **tidak pernah** menggunakan default gateway pada `ens18` (`NET-MGMT`).
4. **Jaringan Klien OpenVPN (`client`):** `client` berada di `NET-WAN` (`200.200.200.100/24`) dengan gateway `200.200.200.254` (`fw`). Saat tunnel VPN terhubung, `tun0` mendapat IP di `10.0.10.0/24` dan merutekan `10.0.1.0/24` serta `10.0.2.0/24` melalui `tun0`.

> [!WARNING]
> **Akses Internet di Balik Bridge WAN Terisolasi:**  
> Mengonfigurasi `masquerade` pada `fw` (`ens19`) menerjemahkan lalu lintas internal ke `200.200.200.254`, **tetapi tidak otomatis menjangkau internet nyata** karena `vmbr2` terisolasi di host Proxmox. Untuk menginstal paket melalui `apt`, gunakan **salah satu** metode host Proxmox berikut saat membangun lab:
> - **Opsi A (NAT Host Proxmox dari `vmbr2` ke `vmbr0`):** Aktifkan `net.ipv4.ip_forward=1` pada host Proxmox dan masquerade `200.200.200.0/24` keluar melalui `vmbr0` (dengan `200.200.200.1/24` terpasang pada `vmbr2` di host Proxmox).
> - **Opsi B (NAT Sementara `vmbr1` atau ISO/Mirror Debian Lokal):** NAT sementara `172.20.0.0/24` keluar melalui `vmbr0` selama provisioning, atau pasang ISO Debian 12 lokal / `apt-cacher-ng`.
>
> **Jangan pernah** membilas (flush) aturan firewall host Proxmox secara membabi buta (`iptables -F` / `nft flush ruleset`) pada hipervisor.

---

## 2. Step 1: Base Network Configuration, SSH & File Transfer Prep

Konfigurasikan hostname, alamat IP statis, default gateway, dan resolusi DNS secara bersih pada seluruh 6 VM Debian 12 sebelum memasang layanan.

### Atur Hostname & `/etc/hosts` (Semua 6 VM)

Pada **setiap** VM, atur FQDN-nya (ganti `<hostname>` dengan `fw`, `int-mail`, `web-lb`, `web-01`, `web-02`, atau `client`):

```bash
sudo hostnamectl set-hostname <hostname>.nusantara.id
```

Buka `/etc/hosts` pada **setiap** VM dan pastikan `127.0.1.1` memetakan ke FQDN-nya (krusial untuk OpenLDAP dan Postfix):

```ini
127.0.0.1       localhost
127.0.1.1       <hostname>.nusantara.id <hostname>
```

### Konfigurasikan `fw.nusantara.id` (VMID 100)

Buka `/etc/network/interfaces` pada `fw`:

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

#### Aktifkan Kernel IPv4 Packet Forwarding (khusus `fw`)

Buka `/etc/sysctl.d/99-forward.conf` pada `fw`:

```ini
net.ipv4.ip_forward = 1
```

Terapkan jaringan dan parameter kernel pada `fw`:

```bash
sudo sysctl --system
sudo systemctl restart networking
ip -4 addr show
```

### Konfigurasikan `int-mail.nusantara.id` (VMID 101)

Buka `/etc/network/interfaces` pada `int-mail`:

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

### Konfigurasikan `web-lb.nusantara.id` (VMID 102)

Buka `/etc/network/interfaces` pada `web-lb`:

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

### Konfigurasikan `web-01.nusantara.id` (VMID 103)

Buka `/etc/network/interfaces` pada `web-01`:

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

### Konfigurasikan `web-02.nusantara.id` (VMID 104)

Buka `/etc/network/interfaces` pada `web-02`:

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

### Konfigurasikan `client.nusantara.id` (VMID 105)

Buka `/etc/network/interfaces` pada `client`:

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

Terapkan dan verifikasi pada setiap VM:

```bash
sudo systemctl restart networking
ip -4 addr show
ip route show
```

> [!NOTE]
> **Perilaku `dns-nameservers` pada Debian 12:**  
> `ifupdown` hanya memproses `dns-nameservers` secara otomatis jika `resolvconf` terpasang. Jika `/etc/resolv.conf` tidak diperbarui setelah me-restart `networking`, pasang `resolvconf` (`sudo apt-get install -y resolvconf`) atau atur `nameserver 10.0.1.10` (atau `200.200.200.254` pada `client`) di `/etc/resolv.conf`.

### Akses SSH & Pengaturan Pengguna Admin Biasa (Semua 6 VM)

Jangan aktifkan `PermitRootLogin yes` melalui SSH. Sebagai gantinya, gunakan pengguna biasa dengan hak `sudo` (`sysadmin`) melalui `NET-MGMT` (`172.20.0.0/24`) untuk administrasi dan transfer berkas `scp`.

Pada **setiap VM**, pastikan `openssh-server` terpasang dan buat pengguna `sysadmin` (jika belum dibuat saat instalasi Debian):

```bash
sudo apt-get update && sudo apt-get install -y openssh-server sudo
sudo useradd -m -s /bin/bash sysadmin
sudo passwd sysadmin
sudo usermod -aG sudo sysadmin
```

Buat **pasangan kunci autentikasi SSH** pada `int-mail` (sebagai `sysadmin`) untuk mengirim sertifikat ke `web-lb`, `fw`, dan `client`:

```bash
ssh-keygen -t ed25519 -C "sysadmin@int-mail"
ssh-copy-id sysadmin@172.20.0.12   # fw
ssh-copy-id sysadmin@172.20.0.13   # web-lb
ssh-copy-id sysadmin@172.20.0.16   # client
```

> [!IMPORTANT]
> **SSH Host Keys vs. SSH Authentication Keys:**  
> - **SSH Host Keys** (`/etc/ssh/ssh_host_ed25519_key*`) mengidentifikasi *server* agar klien dapat memverifikasi bahwa mereka terhubung ke host yang asli. Jangan pernah menyalin host key antar-VM.  
> - **SSH Authentication Keys** (`~/.ssh/id_ed25519` dan `~/.ssh/authorized_keys`) mengidentifikasi *pengguna* untuk login tanpa kata sandi dan transfer `scp`.

---

## 3. Step 2: Core Infrastructure Services on `int-mail.nusantara.id`

Server `int-mail` (`10.0.1.10`) meng-host DNS otoritatif/rekursif, identitas OpenLDAP, Root CA enterprise, serta stack mail Postfix + Dovecot + Roundcube.

### Authoritative & Recursive DNS (BIND9)

Pasang paket BIND9 pada `int-mail`:

```bash
sudo apt-get update && sudo apt-get install -y bind9 bind9utils dnsutils
```

#### A. Konfigurasi Opsi Global (`/etc/bind/named.conf.options`)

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

- `forwarders`: Resolver rekursif publik untuk domain eksternal di luar `nusantara.id`.
- `allow-recursion`: Membatasi kueri rekursif hanya untuk subnet internal, DMZ, VPN, dan WAN simulasi.

#### B. Deklarasi Zona Lokal (`/etc/bind/named.conf.local`)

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

#### C. Zona Forward (`/etc/bind/db.nusantara.id`)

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

#### D. Zona Reverse

Buka `/etc/bind/db.10.0.1`:

```bind
$TTL    604800
@       IN      SOA     int-mail.nusantara.id. admin.nusantara.id. (
                              2026040501 ; Serial
                              604800 86400 2419200 604800 )
@       IN      NS      int-mail.nusantara.id.
10      IN      PTR     int-mail.nusantara.id.
```

Buka `/etc/bind/db.10.0.2`:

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

Validasi, aktifkan, dan verifikasi BIND9:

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

### Centralized Identity Service (OpenLDAP `slapd`) & Overlay `memberOf`

Pasang OpenLDAP pada `int-mail`:

```bash
sudo apt-get install -y slapd ldap-utils
```

Jika `slapd` belum dikonfigurasi dengan `dc=nusantara,dc=id` saat instalasi, konfigurasi ulang sekarang:

```bash
sudo dpkg-reconfigure slapd
```

Atur DNS domain name ke `nusantara.id`, organization ke `PT Nusantara Digital Services`, backend database `MDB`, dan masukkan `<LDAP_ADMIN_PASSWORD>` Anda.

#### A. Aktifkan Overlay `memberOf` dan `refint`

Postfix dan Dovecot memfilter pengguna mail menggunakan `(memberOf=cn=mail,ou=groups,dc=nusantara,dc=id)`. **Debian tidak mengaktifkan `memberof` secara default.**

> [!IMPORTANT]
> **`member` vs. `memberOf`:**  
> - `member` adalah atribut standar yang disimpan pada **entri grup** (`cn=mail,ou=groups,dc=nusantara,dc=id`).  
> - `memberOf` adalah atribut backlink operasional dinamis yang dipelihara pada **entri pengguna** (`uid=boaz,ou=users,dc=nusantara,dc=id`) oleh overlay `memberof` OpenLDAP.  
> - Overlay ini hanya memperbarui `memberOf` untuk perubahan grup yang dilakukan **setelah** overlay diaktifkan.

Buat `/root/memberof-overlay.ldif`:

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

Terapkan overlay ke `cn=config`:

```bash
sudo ldapmodify -Q -Y EXTERNAL -H ldapi:/// -f /root/memberof-overlay.ldif
```

#### B. Impor Struktur Direktori

Buat `/root/ldap-structure.ldif` (ganti `<LAB_PASSWORD>` dengan kata sandi lab pilihan Anda, atau buat hash SSHA melalui `slappasswd` untuk produksi):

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

Impor dan verifikasi entri serta overlay `memberOf`:

```bash
sudo ldapadd -x -D "cn=admin,dc=nusantara,dc=id" -W -f /root/ldap-structure.ldif
ldapsearch -x -D "uid=svc-mail,ou=services,dc=nusantara,dc=id" -W \
    -b "ou=users,dc=nusantara,dc=id" "(memberOf=cn=mail,ou=groups,dc=nusantara,dc=id)" uid mail memberOf
```

**Hasil yang Diharapkan:** `ldapsearch` mengembalikan `uid=boaz` dan `uid=budi` dengan `memberOf: cn=mail,ou=groups,dc=nusantara,dc=id`.

---

### Private Certificate Authority (OpenSSL PKI) pada `int-mail`

Buat struktur direktori CA yang dilindungi pada `int-mail`:

```bash
sudo mkdir -p /opt/grading/ca/private
sudo chmod 700 /opt/grading/ca/private
```

#### A. Hasilkan Sertifikat Root CA

Buka `/opt/grading/ca/ca.cnf`:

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

Hasilkan kunci dan sertifikat Root CA:

```bash
sudo openssl genrsa -out /opt/grading/ca/private/ca.key 4096
sudo chmod 600 /opt/grading/ca/private/ca.key
sudo openssl req -x509 -new -nodes -key /opt/grading/ca/private/ca.key \
    -sha256 -days 3650 -config /opt/grading/ca/ca.cnf \
    -out /opt/grading/ca/ca.pem
```

> [!CAUTION]
> **Lindungi `ca.key`:** `/opt/grading/ca/private/ca.key` **tidak boleh** keluar dari `int-mail.nusantara.id`. Hanya distribusikan sertifikat publik `/opt/grading/ca/ca.pem` ke VM dan klien lain.

#### B. Hasilkan dan Tandatangani Sertifikat Server Web, Mail, dan OpenVPN

1. **Sertifikat Web (`/opt/grading/ca/web.cnf`)** — Digunakan oleh `web-lb`:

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

2. **Sertifikat Mail (`/opt/grading/ca/mail.cnf`)** — Digunakan oleh `int-mail` (Postfix, Dovecot, Apache2):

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

3. **Sertifikat Server OpenVPN (`/opt/grading/ca/vpn.cnf`)** — Digunakan oleh `fw`:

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

Verifikasi seluruh rantai sertifikat dan SAN pada `int-mail`, lalu pasang Root CA secara lokal:

```bash
sudo openssl verify -CAfile /opt/grading/ca/ca.pem /opt/grading/ca/web.pem /opt/grading/ca/mail.pem /opt/grading/ca/vpn.pem
sudo openssl x509 -in /opt/grading/ca/vpn.pem -noout -text | grep -A2 "Subject Alternative Name"

sudo cp /opt/grading/ca/ca.pem /usr/local/share/ca-certificates/nusantara-ca.crt
sudo update-ca-certificates
```

---

### Matriks Transfer Berkas Sertifikat & Kunci (Melalui `NET-MGMT`)

Semua sertifikat dibuat di `int-mail` (`172.20.0.11`) dan harus ditransfer secara aman menggunakan `scp` melalui `NET-MGMT` sebelum mengonfigurasi `web-lb`, `fw`, dan `client`.

| Artefak | VM & Path Sumber | VM & Path Tujuan | Kepemilikan & Izin |
| :--- | :--- | :--- | :--- |
| Root CA (`ca.pem`) | `int-mail`: `/opt/grading/ca/ca.pem` | `web-lb`: `/usr/local/share/ca-certificates/nusantara-ca.crt` | `root:root` (`0644`) |
| Sertifikat & Kunci Web | `int-mail`: `/opt/grading/ca/web.pem`, `private/web.key` | `web-lb`: `/etc/haproxy/certs/web.pem`, `web.key` | `root:root` (`0644` / `0600`) |
| Root CA + Sertifikat/Kunci VPN | `int-mail`: `ca.pem`, `vpn.pem`, `private/vpn.key` | `fw`: `/etc/openvpn/server/{ca.pem,vpn.pem,vpn.key}` | `root:root` (`0644` / `0644` / `0600`) |
| Root CA (`ca.pem`) | `int-mail`: `/opt/grading/ca/ca.pem` | `client`: `/usr/local/share/ca-certificates/nusantara-ca.crt` | `root:root` (`0644`) |

Jalankan di `int-mail` untuk menyiapkan salinan sementara bagi `sysadmin`, transfer via `scp`, lalu pindahkan ke direktori milik `root` pada masing-masing VM tujuan:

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

Tetapkan izin dan verifikasi pada setiap VM tujuan:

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

### Infrastruktur Server Mail (Postfix + Dovecot + Roundcube) pada `int-mail`

Pasang seluruh paket mail, web, PHP, dan SQLite pada `int-mail`:

```bash
sudo apt-get install -y postfix postfix-ldap dovecot-core dovecot-imapd dovecot-ldap \
    apache2 php libapache2-mod-php php-sqlite3 sqlite3 roundcube roundcube-sqlite3
```

Buat pengguna sistem virtual mailbox (`vmail`) dan direktori penyimpanan mail:

```bash
sudo groupadd -g 5000 vmail
sudo useradd -g vmail -u 5000 vmail -d /var/vmail -m -s /usr/sbin/nologin
sudo mkdir -p /var/vmail/nusantara.id
sudo chown -R vmail:vmail /var/vmail
sudo chmod 770 /var/vmail
```

#### A. Konfigurasi Dovecot LDAP, Lokasi Mail, SSL & Socket SASL

1. Buka `/etc/dovecot/dovecot-ldap.conf.ext` (ganti `<LAB_PASSWORD>`):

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

Kunci izin berkas:

```bash
sudo chmod 600 /etc/dovecot/dovecot-ldap.conf.ext
```

2. Aktifkan autentikasi LDAP di `/etc/dovecot/conf.d/10-auth.conf` (beri komentar pada `auth-system.conf.ext` dan aktifkan `auth-ldap.conf.ext`):

```ini
disable_plaintext_auth = yes
auth_mechanisms = plain login
#!include auth-system.conf.ext
!include auth-ldap.conf.ext
```

3. Atur jalur Maildir di `/etc/dovecot/conf.d/10-mail.conf`:

```ini
mail_location = maildir:/var/vmail/nusantara.id/%n/Maildir
mail_privileged_group = vmail
```

4. Konfigurasikan SSL Dovecot di `/etc/dovecot/conf.d/10-ssl.conf`:

```ini
ssl = required
ssl_cert = </opt/grading/ca/mail.pem
ssl_key = </opt/grading/ca/private/mail.key
```

5. Sediakan socket SASL Postfix di `/etc/dovecot/conf.d/10-master.conf` di dalam blok `service auth`:

```ini
service auth {
  unix_listener /var/spool/postfix/private/auth {
    mode = 0660
    user = postfix
    group = postfix
  }
}
```

#### B. Konfigurasi Lookup LDAP Virtual Postfix, `main.cf`, dan Submission (`587`)

Buka `/etc/postfix/ldap-users.cf` (ganti `<LAB_PASSWORD>`):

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

Amankan `/etc/postfix/ldap-users.cf`:

```bash
sudo chmod 640 /etc/postfix/ldap-users.cf
sudo chgrp postfix /etc/postfix/ldap-users.cf
```

Buka `/etc/postfix/main.cf`:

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

Aktifkan SMTP Submission (`587`) di `/etc/postfix/master.cf`:

```ini
submission inet n       -       y       -       -       smtpd
  -o syslog_name=postfix/submission
  -o smtpd_tls_security_level=encrypt
  -o smtpd_sasl_auth_enable=yes
  -o smtpd_client_restrictions=permit_sasl_authenticated,reject
```

Validasi dan jalankan ulang Dovecot dan Postfix:

```bash
sudo doveconf -n > /dev/null
sudo postfix check
sudo postmap -q boaz.salossa@nusantara.id ldap:/etc/postfix/ldap-users.cf
sudo systemctl enable --now dovecot postfix
sudo systemctl restart dovecot postfix
sudo ss -lntup | grep -E ':(25|587|143|993)'
```

**Hasil yang Diharapkan:** `postmap` menampilkan `boaz/Maildir/`, dan `ss` menunjukkan Postfix mendengarkan pada `:25` dan `:587` serta Dovecot pada `:143` dan `:993`.

#### C. Konfigurasi Lengkap Webmail Roundcube (SQLite + Apache2 HTTPS)

Roundcube menyediakan webmail berbasis peramban (`https://int-mail.nusantara.id/roundcube`) dengan SQLite untuk preferensi/kontak pengguna, Dovecot IMAP (`143` STARTTLS) untuk membaca email, dan Postfix Submission (`587` STARTTLS) untuk mengirim email.

1. **Inisialisasi Basis Data SQLite:**

```bash
sudo mkdir -p /var/lib/roundcube/db
sudo chown -R www-data:www-data /var/lib/roundcube/db
sudo chmod 750 /var/lib/roundcube/db
sudo -u www-data sqlite3 /var/lib/roundcube/db/roundcube.db < /usr/share/roundcube/SQL/sqlite.initial.sql
sudo chmod 640 /var/lib/roundcube/db/roundcube.db
```

2. **Buat `des_key` 24 karakter dan konfigurasikan `/etc/roundcube/config.inc.php`:**

```bash
openssl rand -base64 18
```

Buka `/etc/roundcube/config.inc.php` dan atur:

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

- `%u` dan `%p`: Memerintahkan Roundcube meneruskan kredensial LDAP pengguna yang masuk (`boaz` / `<LAB_PASSWORD>`) ke SASL Postfix pada port `587`.

3. **Konfigurasi VirtualHost HTTPS Apache2 (`/etc/apache2/sites-available/roundcube-ssl.conf`):**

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

Aktifkan modul Apache, site, dan verifikasi sintaks:

```bash
sudo a2enmod ssl rewrite
sudo a2enconf roundcube
sudo a2ensite roundcube-ssl
sudo apache2ctl configtest
sudo systemctl enable --now apache2
sudo systemctl restart apache2
```

4. **Verifikasi Roundcube & Alur Mail LDAP:**

```bash
curl -sI https://int-mail.nusantara.id/roundcube | head -n 5
```

- **Alur Autentikasi:** Pengguna masuk ke Roundcube dengan `uid` (`boaz` atau `budi`) -> Roundcube terhubung via STARTTLS ke Dovecot (`143`) -> Dovecot melakukan bind ke OpenLDAP (`uid=boaz,ou=users,dc=nusantara,dc=id`) dan memeriksa `memberOf=cn=mail,ou=groups,dc=nusantara,dc=id`. Saat mengirim email, Roundcube mengirim via STARTTLS ke Postfix (`587`) -> Postfix mendelegasikan SASL ke Dovecot (`private/auth`).

---

## 4. Step 3: Web Application Cluster & Load Balancing

### Server Web Backend (`web-01` dan `web-02`)

Pasang Nginx pada **kedua** server `web-01` (`10.0.2.11`) dan `web-02` (`10.0.2.12`):

```bash
sudo apt-get update && sudo apt-get install -y nginx
```

Buka `/etc/nginx/sites-available/default` pada kedua server:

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

Buat halaman backend yang berbeda:
- Pada `web-01`: tulis `Hello from web-01` ke `/var/www/html/index.html`.
- Pada `web-02`: tulis `Hello from web-02` ke `/var/www/html/index.html`.

Validasi dan jalankan Nginx pada keduanya:

```bash
sudo nginx -t
sudo systemctl enable --now nginx
sudo systemctl restart nginx
sudo ss -lntup | grep ':8080'
```

---

### Load Balancer & Terminasi TLS (`web-lb.nusantara.id`)

Pasang HAProxy pada `web-lb` (`10.0.2.10`):

```bash
sudo apt-get update && sudo apt-get install -y haproxy
```

Gabungkan `/etc/haproxy/certs/web.pem` dan `/etc/haproxy/certs/web.key` yang telah ditransfer menjadi satu bundle PEM:

```bash
sudo sh -c 'cat /etc/haproxy/certs/web.pem /etc/haproxy/certs/web.key > /etc/haproxy/certs/web-bundle.pem'
sudo chmod 600 /etc/haproxy/certs/web-bundle.pem
sudo chown root:root /etc/haproxy/certs/web-bundle.pem
```

Buka `/etc/haproxy/haproxy.cfg`:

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

Validasi dan jalankan HAProxy:

```bash
sudo haproxy -c -f /etc/haproxy/haproxy.cfg
sudo systemctl enable --now haproxy
sudo systemctl restart haproxy
sudo ss -lntup | grep -E ':(80|443|8404)'
```

---

## 5. Step 4: Edge Firewall & OpenVPN Gateway on `fw.nusantara.id`

### Konfigurasi Server OpenVPN (`fw`)

Pasang OpenVPN pada `fw` dan pastikan `/etc/openvpn/server/{ca.pem,vpn.pem,vpn.key}` sudah ditransfer pada Step 2:

```bash
sudo apt-get update && sudo apt-get install -y openvpn
ls -la /etc/openvpn/server/
```

Hasilkan parameter Diffie-Hellman:

```bash
sudo openssl dhparam -out /etc/openvpn/server/dh.pem 2048
```

Buat akun pengguna Linux untuk autentikasi PAM (ganti kata sandi dengan kata sandi lab Anda):

```bash
sudo useradd -m -s /bin/bash boaz
sudo passwd boaz
```

Buka `/etc/openvpn/server/server.conf`:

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

Jalankan dan verifikasi OpenVPN:

```bash
sudo systemctl enable --now openvpn-server@server
sudo ss -unlp | grep ':1194'
```

---

### Stateful Firewall & NAT (`/etc/nftables.conf` pada `fw`)

Buka `/etc/nftables.conf`:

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

- **Chain `input`:** Melindungi `fw` itu sendiri (`policy drop`), mengizinkan loopback, lalu lintas balasan (`ct state established,related`), ICMP, port penilaian `9000`, SSH dari zona tepercaya, dan OpenVPN UDP `1194` pada `ens19`.
- **Chain `forward`:** Menyaring lalu lintas terutekan yang *melewati* `fw`. Mengizinkan lalu lintas balasan, akses keluar INT/DMZ ke WAN, HTTP/HTTPS ter-DNAT ke `web-lb`, DNS ke `int-mail`, serta akses VPN split-tunnel ke `10.0.1.0/24` dan `10.0.2.0/24`.
- **`prerouting` / `postrouting`:** Menulis ulang IP tujuan untuk layanan publik masuk (`DNAT`) dan IP sumber untuk subnet privat keluar (`masquerade`).

Validasi dan terapkan `nftables`:

```bash
sudo nft -c -f /etc/nftables.conf
sudo systemctl enable --now nftables
sudo systemctl restart nftables
sudo nft list ruleset
```

### Memahami Endpoint WAN & Akses Laptop Fisik Opsional

Bedakan keempat alamat ini secara jelas:
- **IP WAN Simulasi (`200.200.200.254`):** Terpasang pada `ens19` `fw` di `vmbr2` yang terisolasi. Dapat dijangkau oleh VM `client` (`200.200.200.100`).
- **IP LAN Host Proxmox (mis. `192.168.100.22`):** Terpasang pada `vmbr0` di LAN rumah/lab Anda.
- **IP Publik ISP:** Tidak ada pada lab Proxmox terisolasi.
- **Endpoint Klien OpenVPN:** Dalam topologi LKS, VM `client` terhubung ke `fw.nusantara.id` (`200.200.200.254:1194`).

> [!NOTE]
> **[OPSIONAL] Menghubungkan Laptop Fisik di LAN Rumah (Di Luar Topologi LKS):**  
> Jika Anda ingin laptop fisik di LAN rumah (`192.168.100.0/24`) terhubung ke OpenVPN pada `fw` tanpa IP publik, tambahkan aturan DNAT pada **host Proxmox** (dengan asumsi `vmbr2` memiliki `200.200.200.1/24` dan `ip_forward=1`):
> ```bash
> iptables -t nat -A PREROUTING -i vmbr0 -p udp --dport 1194 -j DNAT --to-destination 200.200.200.254:1194
> iptables -t nat -A POSTROUTING -d 200.200.200.254 -p udp --dport 1194 -j MASQUERADE
> ```
> Lalu pada laptop fisik, atur `remote 192.168.100.22 1194` dalam profil `.ovpn` terpisah. **Jangan** gunakan ini sebagai pengganti VM `client` (`105`) saat penilaian LKS.

---

## 6. Step 5: Workstation Client & End-to-End Operational Verification

VM `client.nusantara.id` (VMID `105`) adalah workstation Debian 12 pada `NET-WAN` (`200.200.200.100/24`) yang mensimulasikan pengguna jarak jauh eksternal (berbeda dari laptop fisik Anda).

### Konfigurasi Workstation Client (`client.nusantara.id`)

Pasang paket klien dan utilitas verifikasi yang diperlukan:

```bash
sudo apt-get update && sudo apt-get install -y openvpn resolvconf curl dnsutils swaks ca-certificates
```

Buat pengguna `boaz` dan berikan hak `sudo`:

```bash
sudo useradd -m -s /bin/bash -c "Boaz Salossa" boaz
sudo passwd boaz
sudo usermod -aG sudo boaz
```

Buka `/etc/sudoers.d/boaz`:

```sudoers
boaz ALL=(ALL) NOPASSWD: ALL
```

Atur izin:

```bash
sudo chmod 440 /etc/sudoers.d/boaz
```

Pastikan `/usr/local/share/ca-certificates/nusantara-ca.crt` sudah ditransfer dari `int-mail` dan dipercaya sistem:

```bash
ls -la /usr/local/share/ca-certificates/nusantara-ca.crt
```

#### Buat Profil & Kredensial Klien OpenVPN

Buat `/etc/openvpn/auth/user.txt` (ganti `<LAB_PASSWORD>` dengan kata sandi `boaz` di `fw`):

```bash
sudo mkdir -p /etc/openvpn/auth /etc/openvpn/client
sudo tee /etc/openvpn/auth/user.txt > /dev/null <<'EOF'
boaz
<LAB_PASSWORD>
EOF
sudo chmod 600 /etc/openvpn/auth/user.txt
```

Buka `/etc/openvpn/client/client.ovpn`:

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

### Daftar Periksa Verifikasi Operasional

#### 1. Verifikasi WAN Publik (Sebelum Koneksi VPN)

Eksekusi pada `client.nusantara.id`:

```bash
for i in $(seq 1 4); do
    curl -sI https://www.nusantara.id | grep -iE 'HTTP/|via-proxy'
    curl -s https://www.nusantara.id
done
```

**Hasil yang Diharapkan:** `HTTP/1.1 200 OK`, `via-proxy: web-lb.nusantara.id`, bergantian `Hello from web-01` dan `Hello from web-02` tanpa `-k`.

#### 2. Bangun Tunnel OpenVPN

```bash
sudo openvpn --config /etc/openvpn/client/client.ovpn --daemon
sleep 5
ip -4 addr show dev tun0
ip route show dev tun0
```

**Hasil yang Diharapkan:** `tun0` menerima `10.0.10.x/24` dan merutekan `10.0.1.0/24` serta `10.0.2.0/24` melalui `tun0`.

#### 3. Verifikasi Jaringan Privat, Mail & Webmail (Melalui Tunnel VPN)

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

**Hasil yang Diharapkan:**
- `dig` mengembalikan `10.0.2.10` dan `10.0.1.10`.
- `curl` berhasil dengan `HTTP/1.1 200 OK` tanpa `-k`.
- `swaks` selesai dengan `250 2.0.0 Ok: queued as ...`.
- Roundcube (`https://int-mail.nusantara.id/roundcube`) dapat login sebagai `boaz` dan menampilkan pesan terkirim/diterima dengan `budi`.

---

## 7. Step 6: Break It, Diagnose It, Fix It (Failure Engineering)

### Failure Scenario 1: Evaluation System Lockout (Port 9000 Diblokir)

- **Gejala:** Mesin penilaian melaporkan timeout atau connection refused pada `NET-MGMT` (`172.20.0.0/24`).
- **Akar Masalah:** `/etc/nftables.conf` pada `fw` membuang TCP `9000` di chain `input` atau `forward`.
- **Diagnostik:** Jalankan `sudo nft list chain inet filter input` dan `sudo nft list chain inet filter forward`.
- **Perbaikan:** Tambahkan `tcp dport 9000 accept` ke kedua chain, validasi dengan `sudo nft -c -f /etc/nftables.conf`, lalu muat ulang `sudo systemctl restart nftables`.
- **Verifikasi:** `sudo nft list ruleset | grep 9000`.

### Failure Scenario 2: Penolakan Verifikasi TLS pada Klien

- **Gejala:** `curl https://www.nusantara.id` gagal dengan `curl: (60) SSL certificate problem: unable to get local issuer certificate`.
- **Akar Masalah:** Sertifikat Root CA (`ca.pem`) belum dipasang ke trust store sistem `client`.
- **Diagnostik:** `openssl s_client -connect 200.200.200.254:443 -servername www.nusantara.id` dan `ls /usr/local/share/ca-certificates/nusantara-ca.crt`.
- **Perbaikan:** Transfer `ca.pem` dari `int-mail` ke `/usr/local/share/ca-certificates/nusantara-ca.crt` pada `client` lalu jalankan `sudo update-ca-certificates`.
- **Verifikasi:** `curl -sI https://www.nusantara.id` mengembalikan `200 OK` tanpa `-k`.

### Failure Scenario 3: Autentikasi atau Pengiriman Mail Gagal (`memberOf` / Socket SASL Hilang)

- **Gejala:** `swaks` mengembalikan `535 5.7.8 Error: authentication failed` atau Postfix memantulkan email untuk `boaz.salossa@nusantara.id` dengan `User unknown in virtual mailbox table`.
- **Akar Masalah:** Overlay `memberof` OpenLDAP belum diaktifkan sebelum menambahkan `cn=mail`, atau socket `/var/spool/postfix/private/auth` Dovecot tidak ada.
- **Diagnostik:** Jalankan `ldapsearch -x -D "uid=svc-mail,ou=services,dc=nusantara,dc=id" -W -b "ou=users,dc=nusantara,dc=id" "(memberOf=cn=mail,ou=groups,dc=nusantara,dc=id)"` dan `ls -la /var/spool/postfix/private/auth`.
- **Perbaikan:** Aktifkan overlay `memberof` (dan tambahkan ulang anggota grup jika perlu) serta konfigurasikan `service auth` di `/etc/dovecot/conf.d/10-master.conf`, lalu restart `dovecot` dan `postfix`.
- **Verifikasi:** `sudo postmap -q boaz.salossa@nusantara.id ldap:/etc/postfix/ldap-users.cf` mengembalikan `boaz/Maildir/`.

### Failure Scenario 4: Tidak Ada Akses Internet di Balik `vmbr2` Terisolasi

- **Gejala:** `apt-get update` timeout pada `int-mail`, `web-01`, atau `fw` meskipun `masquerade` di `fw` sudah aktif.
- **Akar Masalah:** `vmbr2` (`NET-WAN`) tidak memiliki uplink fisik; `fw` melakukan masquerade ke `200.200.200.254`, yang tidak bisa keluar dari host Proxmox tanpa NAT/routing tingkat host menuju `vmbr0`.
- **Diagnostik:** Jalankan `ip route` dan `ping -c 2 200.200.200.1` pada `fw`, lalu periksa `vmbr2` dan `ip_forward` pada host Proxmox.
- **Perbaikan:** Konfigurasikan `vmbr2` (`200.200.200.1/24`) di host Proxmox dengan `ip_forward=1` dan `POSTROUTING MASQUERADE` keluar via `vmbr0` (atau gunakan ISO offline / NAT build `vmbr1`).
- **Verifikasi:** `ping -c 2 8.8.8.8` berhasil dari `int-mail` dan `fw`.

### Failure Scenario 5: Klien OpenVPN Gagal pada `update-resolv-conf`

- **Gejala:** `openvpn` langsung keluar dengan `Cannot open /etc/openvpn/update-resolv-conf` atau kueri DNS gagal melalui `tun0`.
- **Akar Masalah:** Paket `resolvconf` belum terpasang di `client`, atau skrip `up/down` tidak dapat memperbarui `/etc/resolv.conf`.
- **Diagnostik:** Periksa `ls -l /etc/openvpn/update-resolv-conf` dan `cat /etc/resolv.conf`.
- **Perbaikan:** Pasang `sudo apt-get install -y resolvconf` pada `client` lalu restart OpenVPN.
- **Verifikasi:** `dig int-mail.nusantara.id +short` mengembalikan `10.0.1.10` saat `tun0` aktif.

### Matriks Verifikasi Penerimaan Akhir

| Komponen | VM Target | Perintah Verifikasi | Hasil yang Diharapkan |
| :--- | :--- | :--- | :--- |
| **DNS** | `int-mail` / `client` | `dig @10.0.1.10 www.int.nusantara.id +short` | `10.0.2.10` |
| **OpenLDAP** | `int-mail` | `ldapsearch -x ... "(memberOf=cn=mail,...)"` | `boaz` & `budi` dikembalikan |
| **PKI / HTTPS** | `client` | `curl -sI https://www.nusantara.id` | `HTTP/1.1 200 OK` (tanpa `-k`) |
| **HAProxy** | `client` | `curl -s https://www.nusantara.id` (loop) | Bergantian `web-01` / `web-02` |
| **SMTP (587)** | `client` | `swaks --server int-mail.nusantara.id --port 587 --tls` | `250 2.0.0 Ok: queued` |
| **IMAP (993)** | `client` | `curl --url imaps://int-mail.nusantara.id:993/INBOX` | Menampilkan daftar folder mailbox |
| **Roundcube** | `client` | `curl -sI https://int-mail.nusantara.id/roundcube` | `HTTP/1.1 200 OK` + login webmail |
| **OpenVPN** | `client` / `fw` | `ip -4 addr show dev tun0` | `10.0.10.x/24` terpasang |
| **NAT & Routing** | `int-mail` | `ip route && ping -c 2 200.200.200.254` | Menjangkau `fw` via `10.0.1.254` |
| **Internet** | `int-mail` | `ping -c 2 8.8.8.8` (saat NAT host aktif) | `0% packet loss` |
