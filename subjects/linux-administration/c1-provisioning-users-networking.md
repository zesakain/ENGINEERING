# C1: System Provisioning, User Authentication, and Network Configuration

**Domain:** C — Linux System Administration & Core Infrastructure  
**Status:** Complete  
**Prerequisites:** Shell navigation (`b1`), systemd service management (`b4`), basic IPv4 addressing (`d2`).

---

## 1. The Engineering Challenge: Deterministic System Provisioning and Access Control

When deploying a fleet of headless Linux servers into an enterprise datacenter or private cloud, an administrator cannot perform manual ad-hoc installations. Servers must boot with deterministic network configurations, non-root administrative identities governed by strict sudoers policies, secure SSH access, and centralized time synchronization.

A misconfigured sudoers rule (`NOPASSWD: ALL` without command boundaries) turns any unprivileged service account into an instant privilege escalation vector. A syntax error in `/etc/network/interfaces` or `/etc/netplan/` isolates a production node from the network upon reboot, requiring out-of-band console access or physical intervention. An unsynchronized system clock invalidates TLS certificates, breaks Kerberos/LDAP authentication tokens, and scrambles distributed database transactions.

Our operational mission in this lesson:
- Provision a production Debian 12 server at `10.0.1.10`.
- Create structured administrative and service accounts with cryptographic password hashing (SHA-512 / yescrypt) and SSH public key authentication.
- Configure granular sudoers authorization rules via drop-in files in `/etc/sudoers.d/`.
- Configure dual-stack static IP networking using the canonical `/etc/network/interfaces` engine.
- Establish high-precision time synchronization with `chrony` against enterprise NTP servers.
- Inject provisioning defects, diagnose network and sudo lockouts, and remediate them.

---

## 2. Step 1: Install System Administration and Time Sync Packages

Log in to the server `10.0.1.10` and install the system administration toolchain:

```bash
sudo apt-get update && sudo apt-get install -y sudo chrony ifupdown iproute2 libpam-pwquality
```

### Understand the packages installed

- `sudo`: Allows authorized users to execute individual commands as superuser (`root`) while logging all executions to syslog.
- `chrony`: A versatile Network Time Protocol (NTP) client and server designed to keep the system clock synchronized with microsecond accuracy.
- `ifupdown`: Traditional Debian network interface management package providing `ifup` and `ifdown`.
- `iproute2`: Modern Linux networking utility suite providing `ip` (replacing legacy `ifconfig`, `route`, `arp`).
- `libpam-pwquality`: PAM module that enforces password complexity policies (length, character classes, dictionary checks).

---

## 3. Step 2: Configure Granular Administrative Access (/etc/sudoers.d/01-sysops)

Never modify the core `/etc/sudoers` file directly with standard text editors. Always deploy modular configuration drop-ins inside `/etc/sudoers.d/` and validate them with `visudo`.

Create the file `/etc/sudoers.d/01-sysops`:

```bash
sudo nano /etc/sudoers.d/01-sysops
```

Put this exact configuration into the file:

```sudoers
# /etc/sudoers.d/01-sysops - Granular administrative access policy

# Define command aliases for operational duties
Cmnd_Alias NETWORKING = /usr/sbin/ip, /usr/sbin/ifup, /usr/sbin/ifdown, /usr/bin/systemctl restart networking
Cmnd_Alias SERVICES   = /usr/bin/systemctl status *, /usr/bin/systemctl restart *, /usr/bin/systemctl reload *
Cmnd_Alias LOGS       = /usr/bin/journalctl, /usr/bin/tail -f /var/log/*

# Grant members of the 'sysops' group permission to manage services and networking without full root
%sysops ALL=(ALL:ALL) SERVICES, NETWORKING, LOGS

# Dedicated automation deployer account with passwordless service reload privileges
deployer ALL=(root) NOPASSWD: /usr/bin/systemctl reload nginx, /usr/bin/systemctl reload named

# Set strict operational environment defaults
Defaults env_reset
Defaults secure_path="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
Defaults log_output
Defaults logfile="/var/log/sudo.log"
```

### Understand what you just configured line by line

- `Cmnd_Alias NETWORKING = ...`: Defines an alias grouping specific administrative executables. When granting privileges, restricting users to command aliases prevents them from invoking arbitrary binaries (such as `/usr/bin/bash` or `vim`) which could be escaped to an unrestricted root shell.
- `%sysops ALL=(ALL:ALL) SERVICES, NETWORKING, LOGS`:
  - `%sysops`: Indicates the rule applies to any user belonging to the Linux supplementary group `sysops`.
  - `ALL=`: The rule applies on all hosts.
  - `(ALL:ALL)`: The user can execute commands as any user and any group.
  - `SERVICES, NETWORKING, LOGS`: Restricts execution strictly to the commands listed in those aliases.
- `deployer ALL=(root) NOPASSWD: ...`: Grants user `deployer` permission to run only `systemctl reload nginx` and `systemctl reload named` as root without prompting for a password. This allows automated CI/CD deployment pipelines to reload services safely without hardcoding root passwords.
- `Defaults env_reset`: Resets the environment variables to a minimal safe set, preventing attackers from injecting malicious shared libraries via `LD_PRELOAD` or manipulating shell execution paths.
- `Defaults secure_path="..."`: Forces all commands invoked via `sudo` to use this hardcoded, trusted `$PATH`.
- `Defaults logfile="/var/log/sudo.log"`: Records every sudo execution attempt (including user, timestamp, terminal, working directory, and command arguments) into a tamper-evident audit log.

Validate the sudoers drop-in before applying:

```bash
sudo visudo -cf /etc/sudoers.d/01-sysops
```

### Understand the validation command

- `visudo`: The dedicated compiler and syntax validator for sudoers files.
- `-c`: Check-only mode. Does not edit the file; merely parses and validates syntax.
- `-f <path>`: Specifies the exact configuration file to check. If valid, it prints `/etc/sudoers.d/01-sysops: parsed OK` and exits with code 0.

Ensure strict file permissions:

```bash
sudo chmod 0440 /etc/sudoers.d/01-sysops
```

Sudo will actively ignore any drop-in file in `/etc/sudoers.d/` if it is world-writable or has permissions looser than `0440`.

---

## 4. Step 3: Configure Dual-Stack Static IP Networking (/etc/network/interfaces)

Debian systems use `/etc/network/interfaces` to define static, DHCP, and virtual network adapters.

Open `/etc/network/interfaces`:

```bash
sudo nano /etc/network/interfaces
```

Put this exact configuration into the file:

```conf
# /etc/network/interfaces - Production dual-stack interface configuration

# Loopback interface
auto lo
iface lo inet loopback

# Primary Ethernet Interface (Internal Production Subnet)
auto eth0
iface eth0 inet static
    address 10.0.1.10/24
    gateway 10.0.1.254
    dns-nameservers 10.0.1.10 1.1.1.1
    dns-search nusantara.id
    mtu 1500

# IPv6 Configuration on Primary Interface
iface eth0 inet6 static
    address 2001:db8:1::10/64
    gateway 2001:db8:1::1
    dns-nameservers 2001:db8:1::10 2606:4700:4700::1111
```

### Understand what you just configured line by line

- `auto lo` and `auto eth0`: Tells the `ifupdown` subsystem to automatically bring up the `lo` and `eth0` interfaces when the system boots or when `systemctl restart networking` is invoked.
- `iface eth0 inet static`: Declares that `eth0` uses the IPv4 protocol suite (`inet`) with manually assigned addressing (`static`) rather than dynamic discovery (`dhcp`).
- `address 10.0.1.10/24`: Assigns IPv4 address `10.0.1.10` with a 24-bit subnet mask (`255.255.255.0`), defining the usable host range as `10.0.1.1` to `10.0.1.254`.
- `gateway 10.0.1.254`: Defines the default router (the firewall internal interface) where packets destined for external subnets are forwarded.
- `dns-nameservers 10.0.1.10 1.1.1.1`: Directs `resolvconf` to write these DNS resolvers into `/etc/resolv.conf`.
- `dns-search nusantara.id`: Sets the search domain. When a user requests a short hostname (e.g., `ping int-mail`), the resolver appends `.nusantara.id` to produce the fully qualified domain name.
- `mtu 1500`: Sets the Maximum Transmission Unit to 1500 bytes (standard Ethernet frame payload limit).
- `iface eth0 inet6 static`: Declares the static IPv6 addressing stanza.
- `address 2001:db8:1::10/64`: Assigns a global unicast IPv6 address with a `/64` standard prefix.
- `gateway 2001:db8:1::1`: Default IPv6 gateway.

Apply the network configuration and verify the kernel routing table:

```bash
sudo systemctl restart networking
ip -4 addr show dev eth0
ip route show
```

Expected output:
```
inet 10.0.1.10/24 brd 10.0.1.255 scope global eth0
default via 10.0.1.254 dev eth0 onlink
10.0.1.0/24 dev eth0 proto kernel scope link src 10.0.1.10
```

---

## 5. Step 4: Configure Enterprise Time Synchronization (/etc/chrony/chrony.conf)

An accurate hardware and system clock is mandatory for security logging, TLS verification, and distributed consensus.

Open `/etc/chrony/chrony.conf`:

```bash
sudo nano /etc/chrony/chrony.conf
```

Put this configuration into the file:

```conf
# /etc/chrony/chrony.conf - Enterprise NTP client configuration

# Upstream NTP pool and servers
server 0.id.pool.ntp.org iburst
server 1.id.pool.ntp.org iburst
server time.cloudflare.com iburst

# Record the rate at which the system clock gains or loses time
driftfile /var/lib/chrony/chrony.drift

# Allow the system clock to be stepped in the first three updates if its offset is larger than 1 second
makestep 1.0 3

# Serve time to local authorized network clients
allow 10.0.1.0/24

# Stop serving time if upstream drift cannot be determined
maxdrift 100

# Specify directory for log files
logdir /var/log/chrony
```

### Understand what you just configured line by line

- `server ... iburst`: Specifies an upstream time server. The `iburst` option tells chrony to send a burst of 4–8 packets upon startup rather than a single packet, allowing the daemon to calculate clock offset and frequency drift within seconds of boot.
- `driftfile /var/lib/chrony/chrony.drift`: Stores the calculated frequency drift of the local system crystal oscillator. On reboot, chrony reads this file immediately to compensate for hardware clock skew before receiving any network packets.
- `makestep 1.0 3`: Normally, NTP gradually slews (speeds up or slows down) the system clock to avoid sudden time jumps that disrupt running databases. If the clock offset exceeds `1.0` second during the first `3` updates after boot, chrony steps (instantly jumps) the clock to the true time.
- `allow 10.0.1.0/24`: Configures this server to act as a local NTP server for other internal nodes on the `10.0.1.0/24` subnet.

Restart chrony and verify tracking:

```bash
sudo systemctl restart chrony
chronyc tracking && chronyc sources -v
```

Expected output:
```
Reference ID    : ... (time.cloudflare.com)
Stratum         : 2
Ref time (UTC)  : ...
System time     : 0.000012345 seconds slow of NTP time
Last offset     : -0.000004567 seconds
RMS offset      : 0.000010000 seconds
Frequency       : 12.345 ppm slow
```

---

## 6. Step 5: Break It, Diagnose It, Fix It (Failure Engineering)

---

### Failure Scenario 1: Sudoers Syntax Error Blocks Administrative Access

**The Injected Fault:**  
An engineer manually edits a file in `/etc/sudoers.d/` and leaves an unclosed parenthesis or invalid keyword:

```bash
echo "operator ALL=(ALL BADSYNTAX: /bin/ls" | sudo tee /etc/sudoers.d/99-bad
```

**The Observable Symptom:**  
The next attempt to use `sudo` produces a syntax error:

```bash
sudo -i
```

Output:
```
>>> /etc/sudoers.d/99-bad: syntax error near line 1 <<<
sudo: parse error in /etc/sudoers.d/99-bad near line 1
sudo: no valid sudoers sources found, quitting
sudo: unable to initialize policy plugin
```

**The Diagnostic Procedure:**  
1. If the current root shell is still open, do NOT close it!
2. Run `visudo -c` to pinpoint the defective file and line number:
   ```bash
   visudo -c
   ```
   Output confirms: `/etc/sudoers.d/99-bad: parse error in line 1`.

**The Fix:**  
Remove or fix the malformed drop-in file:

```bash
rm -f /etc/sudoers.d/99-bad
```

Verify that sudo functions properly again:

```bash
sudo -v
```

*Lesson:* Always use `visudo -cf /path/to/drop-in` before placing configuration files in `/etc/sudoers.d/`.

---

### Failure Scenario 2: Duplicate Default Gateway Causes Intermittent Routing Drops

**The Injected Fault:**  
A secondary network interface `/etc/network/interfaces.d/eth1` is configured with its own `gateway` directive:

```bash
sudo tee /etc/network/interfaces.d/eth1 << 'EOF' > /dev/null
auto eth1
iface eth1 inet static
    address 10.0.2.10/24
    gateway 10.0.2.254
EOF
sudo ifup eth1
```

**The Observable Symptom:**  
Outbound connections to the WAN become erratic or fail completely. Outbound packets routed via `eth1` are dropped by the firewall because NAT or stateful connection tracking expects outbound traffic to originate from the primary link.

**The Diagnostic Procedure:**  
1. Inspect the kernel routing table:
   ```bash
   ip route show
   ```
   Output shows two conflicting default routes:
   ```
   default via 10.0.1.254 dev eth0 onlink
   default via 10.0.2.254 dev eth1 onlink
   ```
2. Understand that Linux allows only one primary default gateway unless policy routing (`ip rule`) or multipath equal-cost multi-path (ECMP) routing is explicitly designed.

**The Fix:**  
Remove the duplicate `gateway` directive from `eth1`. Secondary interfaces should only specify `address` and `netmask` (or CIDR), leaving the default gateway solely on `eth0`:

```bash
sudo sed -i '/gateway 10.0.2.254/d' /etc/network/interfaces.d/eth1
sudo ip route del default via 10.0.2.254 dev eth1
ip route show
```

Output confirms a single clean default gateway via `10.0.1.254`.

---

## 7. Practical Mastery Challenge & Acceptance Criteria

Write an automated user provisioning script `/usr/local/bin/provision-engineer.sh` that safely creates new engineering user accounts:

1. **Requirements:**
   - Accepts username as `$1` and SSH public key string as `$2`.
   - Creates the user account with a locked password, user-private group, and bash shell.
   - Creates `~/.ssh/authorized_keys` with strict permissions (`0700` directory, `0600` file).
   - Adds the user to the `sysops` group so they inherit command-limited administrative privileges.
   - Logs the provisioning event to `/var/log/provisioning.log`.

### Script Implementation

```bash
sudo nano /usr/local/bin/provision-engineer.sh
```

Put this script into the file:

```bash
#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 2 ]; then
    echo "Usage: $0 <username> <ssh-public-key-string>" >&2
    exit 1
fi

USERNAME="$1"
SSH_KEY="$2"
LOG_FILE="/var/log/provisioning.log"

if id "$USERNAME" >/dev/null 2>&1; then
    echo "[ERROR] User $USERNAME already exists!" >&2
    exit 1
fi

# Ensure sysops group exists
getent group sysops >/dev/null || groupadd sysops

# Create user account
useradd -m -s /bin/bash -G sysops "$USERNAME"
passwd -l "$USERNAME" >/dev/null

# Install SSH public key
USER_HOME=$(eval echo "~$USERNAME")
mkdir -p "$USER_HOME/.ssh"
echo "$SSH_KEY" > "$USER_HOME/.ssh/authorized_keys"
chown -R "$USERNAME:$USERNAME" "$USER_HOME/.ssh"
chmod 700 "$USER_HOME/.ssh"
chmod 600 "$USER_HOME/.ssh/authorized_keys"

echo "[$(date)] Provisioned user $USERNAME into group sysops with authorized_keys" >> "$LOG_FILE"
echo "Successfully provisioned $USERNAME."
exit 0
```

Make the script executable:

```bash
sudo chmod 750 /usr/local/bin/provision-engineer.sh
```

Execute a test run:

```bash
sudo /usr/local/bin/provision-engineer.sh testdev "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIExampleKey testdev@nusantara.id"
id testdev && ls -ld ~testdev/.ssh
```

Clean up the test account:

```bash
sudo userdel -r testdev
```
