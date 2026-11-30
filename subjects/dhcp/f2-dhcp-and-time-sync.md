# F2: Dynamic Host Configuration Protocol (DHCP) and Time Synchronization (NTP / Chrony)

**Domain:** F — DNS, DHCP, Time Sync, Cryptography & PKI  
**Status:** Complete  
**Prerequisites:** Ethernet/MAC addressing, IPv4 subnetting, UDP broadcast/unicast, systemd service management.

---

## 1. The Engineering Challenge: Automated Host Bootstrapping and Temporal Integrity

In an enterprise network, computing hosts cannot rely entirely on static configuration. When a new physical workstation, hypervisor node, or virtual machine boots in the internal subnet (`10.0.1.0/24`), it begins with no IP address, no default gateway, no DNS resolvers, and an uncalibrated hardware clock.

Configuring every host manually causes two critical failure modes:
1. **Human Configuration Drift & IP Collisions:** Manual assignment in environments with tens or hundreds of devices inevitably produces duplicate IP assignments, incorrect subnet masks, or stale gateway pointers that disconnect hosts.
2. **Clock Drift and Cryptographic Disruption:** The quartz crystal oscillators on commodity server motherboards drift by 10 to 100 parts per million (ppm), accumulating between 1 and 9 seconds of clock skew every single day. Unsynchronized clocks immediately break:
   - **TLS / HTTPS / X.509 PKI:** Certificates are rejected because client or server clocks fall outside the `notBefore` and `notAfter` validity windows.
   - **Authentication Systems:** Kerberos tickets enforce a strict 5-minute skew window; Time-based One-Time Passwords (TOTP) fail when client and server timestamps mismatch.
   - **Distributed State & Storage:** Raft and Paxos consensus algorithms, database Multi-Version Concurrency Control (MVCC) engines, and distributed log aggregation rely on consistent timestamps.

Our operational mission in this lesson:
- Build an enterprise DHCP server using **ISC Kea** (`kea-dhcp4`) on Debian 12 at `10.0.1.10` to automatically configure clients on `10.0.1.0/24`.
- Configure a dynamic lease pool (`10.0.1.100` to `10.0.1.200`) providing subnet mask `255.255.255.0`, default gateway `10.0.1.254`, DNS resolver `10.0.1.10`, search domain `nusantara.id`, and NTP server `10.0.1.10`.
- Implement a static hardware reservation mapping MAC `52:54:00:12:34:56` directly to `10.0.1.50`.
- Build an enterprise NTP time server using **Chrony** (`chronyd`) on `10.0.1.10` synchronizing with upstream sources, disciplining the local clock monotonically, and serving time to internal clients.
- Verify lease acquisition, inspect socket states, monitor wire traffic, and diagnose real-world operational failures.

---

## 2. Step 1: Install Kea DHCPv4 and Chrony Services

Log in to the management server `10.0.1.10` as an administrator:

```bash
sudo apt-get update && sudo apt-get install -y kea-dhcp4-server chrony
```

### Understand the command and packages

- `sudo`: Elevates execution privileges to root, required to write configuration files in `/etc/kea` and `/etc/chrony` and register systemd units.
- `apt-get update`: Refreshes local repository package index caches against Debian mirror repositories to ensure verified package releases.
- `apt-get install -y`: Installs designated packages without requesting manual confirmation on stdin (`-y`).
- `kea-dhcp4-server`: The modern ISC Kea IPv4 DHCP daemon (`kea-dhcp4`), designed with modular architecture, strict JSON configuration, and high-performance lease engines.
- `chrony`: The time synchronization suite consisting of the daemon `chronyd` and the control CLI `chronyc`. Chrony converges clocks faster than legacy `ntpd`, handles intermittent connectivity gracefully, and safely disciplines the Linux kernel clock.

Check that the installed services are registered in systemd:

```bash
systemctl is-active chrony
```

`is-active` queries systemd and prints the current runtime state (`active` or `inactive`), exiting with return code 0 if active.

---

## 3. Step 2: Configure Kea DHCPv4 Server (/etc/kea/kea-dhcp4.conf)

ISC Kea uses a structured JSON configuration. Open `/etc/kea/kea-dhcp4.conf` in your editor:

```bash
sudo nano /etc/kea/kea-dhcp4.conf
```

Replace the file contents with this complete configuration:

```json
{
  "Dhcp4": {
    "interfaces-config": {
      "interfaces": [ "eth0" ]
    },
    "lease-database": {
      "type": "memfile",
      "persist": true,
      "name": "/var/lib/kea/kea-leases4.csv"
    },
    "valid-lifetime": 3600,
    "renew-timer": 1800,
    "rebind-timer": 3150,
    "subnet4": [
      {
        "id": 1,
        "subnet": "10.0.1.0/24",
        "pools": [
          {
            "pool": "10.0.1.100 - 10.0.1.200"
          }
        ],
        "option-data": [
          {
            "name": "routers",
            "data": "10.0.1.254"
          },
          {
            "name": "domain-name-servers",
            "data": "10.0.1.10"
          },
          {
            "name": "domain-name",
            "data": "nusantara.id"
          },
          {
            "name": "ntp-servers",
            "data": "10.0.1.10"
          }
        ],
        "reservations": [
          {
            "hw-address": "52:54:00:12:34:56",
            "ip-address": "10.0.1.50",
            "hostname": "client01"
          }
        ]
      }
    ]
  }
}
```

### Understand what you just configured line by line

**First: Top-Level Wrapper and Interface Binding**

```json
{
  "Dhcp4": {
    "interfaces-config": {
      "interfaces": [ "eth0" ]
    },
```

- `"Dhcp4"`: Root configuration object required by ISC Kea to encapsulate all IPv4 DHCP service directives.
- `"interfaces-config"`: Defines how the daemon interacts with network interfaces.
- `"interfaces": [ "eth0" ]`: Specifies the exact network interface on which Kea listens for incoming DHCP traffic. Because unconfigured DHCP clients transmit broadcast frames with source IP `0.0.0.0`, Kea opens raw packet sockets (`AF_PACKET`) directly on the specified interface to capture Ethernet broadcast frames.

**Second: Persistent Lease Database**

```json
    "lease-database": {
      "type": "memfile",
      "persist": true,
      "name": "/var/lib/kea/kea-leases4.csv"
    },
```

- `"type": "memfile"`: Instructs Kea to store active leases in an in-memory hash table for high-speed lookups while flushing state changes to disk.
- `"persist": true`: Guarantees that leases are written to persistent storage so active leases survive daemon restarts and host reboots without issuing duplicate IPs.
- `"name": "/var/lib/kea/kea-leases4.csv"`: The absolute file path where the CSV lease database is maintained on the filesystem.

**Third: Global Timers**

```json
    "valid-lifetime": 3600,
    "renew-timer": 1800,
    "rebind-timer": 3150,
```

- `"valid-lifetime": 3600`: The total lease duration in seconds (1 hour). After this time expires, if the client has not renewed, the IP address is reclaimed by the server.
- `"renew-timer": 1800`: Timer T1 (50% of lease time). At 1800 seconds, the client sends a unicast `DHCPREQUEST` directly to `10.0.1.10` to renew its existing lease.
- `"rebind-timer": 3150`: Timer T2 (87.5% of lease time). If the original DHCP server fails to respond during T1, the client enters the rebinding state and broadcasts a `DHCPREQUEST` to any reachable DHCP server on the segment.

**Fourth: Subnet Definition and Dynamic Pool**

```json
    "subnet4": [
      {
        "id": 1,
        "subnet": "10.0.1.0/24",
        "pools": [
          {
            "pool": "10.0.1.100 - 10.0.1.200"
          }
        ],
```

- `"subnet4"`: Array of IPv4 subnets managed by the server.
- `"id": 1`: A mandatory, unique numeric identifier for this subnet across the entire Kea configuration.
- `"subnet": "10.0.1.0/24"`: The network prefix matching incoming client requests on `eth0` or forwarded by relay agents (`giaddr`).
- `"pools"`: Defines dynamic IP allocation ranges. Here, addresses from `10.0.1.100` through `10.0.1.200` (inclusive, 101 available addresses) are assigned dynamically to unreserved clients.

**Fifth: Network Options (DHCP TLVs)**

```json
        "option-data": [
          {
            "name": "routers",
            "data": "10.0.1.254"
          },
          {
            "name": "domain-name-servers",
            "data": "10.0.1.10"
          },
          {
            "name": "domain-name",
            "data": "nusantara.id"
          },
          {
            "name": "ntp-servers",
            "data": "10.0.1.10"
          }
        ],
```

- `"name": "routers"`: DHCP Option 3. Specifies the default gateway IP (`10.0.1.254`) installed into the client's routing table.
- `"name": "domain-name-servers"`: DHCP Option 6. Sets the primary DNS recursive resolver (`10.0.1.10`) for the client.
- `"name": "domain-name"`: DHCP Option 15. Injects the default DNS search domain (`nusantara.id`), enabling short hostname resolution like `ping int-mail`.
- `"name": "ntp-servers"`: DHCP Option 42. Tells clients to synchronize their system clocks with our NTP server at `10.0.1.10`.

**Sixth: Static Host Reservation**

```json
        "reservations": [
          {
            "hw-address": "52:54:00:12:34:56",
            "ip-address": "10.0.1.50",
            "hostname": "client01"
          }
        ]
```

- `"reservations"`: Array of fixed address bindings tied to physical hardware properties.
- `"hw-address": "52:54:00:12:34:56"`: The client's Ethernet Layer 2 MAC address.
- `"ip-address": "10.0.1.50"`: The dedicated IP address assigned whenever this MAC requests a lease. Notice that `10.0.1.50` is placed **outside** the dynamic pool range (`10.0.1.100 - 10.0.1.200`) to guarantee deterministic separation between static infrastructure and dynamic hosts.
- `"hostname": "client01"`: Optional hostname injected into the client configuration.

---

## 4. Step 3: Validate, Apply, and Verify Kea Sockets

Before restarting any service, validate the configuration file offline using Kea's built-in syntax checker:

```bash
sudo kea-dhcp4 -t /etc/kea/kea-dhcp4.conf
```

### Understand the verification command

- `kea-dhcp4`: The executable binary for the IPv4 DHCP daemon.
- `-t`: Test mode flag. Instructs Kea to parse the JSON file, validate schema types, confirm CIDR boundaries, and ensure pool ranges are valid without binding sockets or starting background processes.
- Expected output: The command logs informational output culminating in `DHCP4_CONFIG_COMPLETE` or `Syntax check successful`, exiting with status code 0.

Now restart and enable the service:

```bash
sudo systemctl restart kea-dhcp4-server
sudo systemctl enable kea-dhcp4-server
```

Verify that the daemon is actively bound to UDP port 67:

```bash
sudo ss -ulnp | grep :67
```

- `ss`: Modern utility to inspect network sockets.
- `-u`: Filter for UDP sockets.
- `-l`: Show only listening sockets.
- `-n`: Display numeric ports and IP addresses instead of resolving service names.
- `-p`: Show the process name and PID owning each socket.
- Expected output: `UNCONN ... 0.0.0.0:67 ... users:(("kea-dhcp4",pid=...,fd=...))` confirming Kea is listening for incoming DHCP discovery broadcasts.

---

## 5. Step 4: Configure Chrony Time Server (/etc/chrony/chrony.conf)

Now configure the time synchronization server. Open `/etc/chrony/chrony.conf`:

```bash
sudo nano /etc/chrony/chrony.conf
```

Replace the file with this clean, production configuration:

```conf
pool 2.debian.pool.ntp.org iburst maxsources 4

driftfile /var/lib/chrony/chrony.drift

makestep 1.0 3

rtcsync

allow 10.0.1.0/24

local stratum 10
```

### Understand what you just configured line by line

**First: Upstream NTP Sources**

```conf
pool 2.debian.pool.ntp.org iburst maxsources 4
```

- `pool`: Specifies an NTP pool DNS hostname that resolves to multiple geographically diverse NTP servers.
- `2.debian.pool.ntp.org`: The official Debian NTP pool providing public Stratum 1 and Stratum 2 time sources.
- `iburst`: Crucial optimization keyword. When `chronyd` starts, it sends a burst of 4 to 8 queries spaced 2 seconds apart instead of waiting for standard polling intervals (typically 64 seconds). This allows the daemon to calculate initial clock offset and network round-trip delay within seconds of boot.
- `maxsources 4`: Restricts the daemon to retaining at most 4 active peers from the pool, preventing memory and socket waste.

**Second: Oscillator Drift and Clock Disciplining**

```conf
driftfile /var/lib/chrony/chrony.drift

makestep 1.0 3

rtcsync
```

- `driftfile`: Specifies the location where `chronyd` writes the measured drift rate (in parts per million, ppm) of the local hardware oscillator. On subsequent reboots, Chrony reads this file immediately to compensate for crystal flaws even before reaching network peers.
- `makestep 1.0 3`: Controls **stepping** versus **slewing**.
  - Under normal operation, `chronyd` **slews** the clock: it smoothly adjusts the kernel tick rate so that time moves faster or slower without ever jumping backward. Slewing preserves monotonicity required by databases and lock managers.
  - The parameter `1.0 3` specifies: If the clock offset exceeds `1.0` second during the first `3` clock updates after startup, step (jump) the clock instantaneously to match reference time. After 3 updates, Chrony strictly slews, preventing destructive time backward-jumps while the system is serving live traffic.
- `rtcsync`: Enables automatic kernel synchronization of the Hardware Real-Time Clock (`/dev/rtc0`) every 11 minutes when time is locked.

**Third: Serving Time to Internal Clients**

```conf
allow 10.0.1.0/24

local stratum 10
```

- `allow 10.0.1.0/24`: Opens the NTP listening socket (UDP port 123) to receive client queries originating from our internal LAN subnet. By default, `chronyd` acts strictly as an NTP client. Specifying `allow` enables server mode for authorized subnets. Never specify `allow all` on public-facing internet nodes to prevent NTP amplification attacks.
- `local stratum 10`: Designates our server as an isolated authoritative time source at Stratum 10 if all upstream internet connections fail. This ensures that internal clients on `10.0.1.0/24` remain synchronized with each other even during upstream wide-area network outages.

---

## 6. Step 5: Validate and Apply Chrony Configuration

Validate configuration file syntax and restart the daemon:

```bash
sudo chronyd -p
```

- `chronyd -p`: Parses `/etc/chrony/chrony.conf` and prints the active configuration to stdout, exiting with an error status if syntax or directive names are invalid.

Restart and enable the Chrony daemon:

```bash
sudo systemctl restart chrony
sudo systemctl enable chrony
```

Verify that Chrony has bound UDP port 123:

```bash
sudo ss -ulnp | grep :123
```

Check the active time synchronization status using `chronyc`:

```bash
chronyc -n sources -v
```

### Understand the diagnostic output

- `chronyc`: The administrative command-line interface for the Chrony daemon.
- `-n`: Disables reverse DNS lookup for IP addresses. If your DNS server is experiencing issues or your clock skew is large, reverse DNS queries will hang. Always pass `-n` during testing and troubleshooting.
- `sources`: Queries `chronyd` for the list of active NTP peers and servers.
- `-v`: Verbose flag that prints a column header legend explaining output fields.

Example expected output:

```
MS Name/IP address         Stratum Poll Reach LastRx Last sample
===============================================================================
^* 162.159.200.1                 3   6   377    12   -85us[ -120us] +/-   14ms
^+ 103.111.45.6                  2   6   377    14   +420us[ +420us] +/-   22ms
```

- `M` (Mode): `^` indicates an NTP server peer.
- `S` (State):
  - `*`: Current primary synchronized source used to discipline the local clock.
  - `+`: Combined source included in the weighted mathematical calculation.
  - `-`: Excluded source (outlier or high network jitter).
  - `?`: Unreachable or unvalidated source.
- `Stratum`: Distance from reference clock (Stratum 1 = direct atomic/GPS clock).
- `Reach`: 8-bit octal shift register recording results of the last 8 polls. `377` in octal is binary `11111111`, meaning all 8 recent polling attempts succeeded without packet loss.
- `Last sample`: Current measured offset and margin of error.

Inspect the overall system clock status:

```bash
chronyc tracking
```

Verify that `Leap status` reports `Normal` and `System time` reports an offset under a few milliseconds.

---

## 7. Step 6: Test Client Network Bootstrapping and Time Sync

Now move to a client machine (`client01`) connected to the same Layer 2 segment (`10.0.1.0/24`).

### Capture DHCP traffic on the server

Before running the client request, open a secondary terminal on the server `10.0.1.10` and monitor packet flow:

```bash
sudo tcpdump -ni eth0 port 67 or port 68 -vv
```

- `tcpdump`: Packet analysis utility.
- `-n`: Do not resolve IP addresses to hostnames.
- `-i eth0`: Listen on the network interface connected to the client LAN.
- `port 67 or port 68`: Capture standard BOOTP/DHCP client and server UDP ports.
- `-vv`: High verbosity output displaying DHCP message types, transaction IDs (`xid`), and option values.

### Trigger DHCP on the client

On `client01`, trigger a new lease request:

```bash
sudo dhclient -v eth0
```

- `dhclient`: Standard ISC DHCP client utility.
- `-v`: Verbose mode, printing each stage of the acquisition handshake to stdout.

Observe the 4-step **DORA** handshake printed in `tcpdump` and `dhclient`:
1. `DHCPDISCOVER`: Client broadcasts from `0.0.0.0:68` to `255.255.255.255:67` requesting configuration parameters.
2. `DHCPOFFER`: Server `10.0.1.10` responds offering the configured IP address and options.
3. `DHCPREQUEST`: Client broadcasts confirming acceptance of `10.0.1.10`'s offer.
4. `DHCPACK`: Server acknowledges the lease, committing it to persistent storage.

Verify that the client received the expected network configuration:

```bash
ip -4 addr show eth0
ip route show
cat /etc/resolv.conf
```

Check the active lease database on the server `10.0.1.10`:

```bash
cat /var/lib/kea/kea-leases4.csv
```

The CSV file will list `address,hwaddr,client_id,valid_lifetime,expire,subnet_id`, confirming the lease is safely written to disk.

### Verify Client Time Synchronization

On `client01`, verify that Chrony or `timedatectl` points to our NTP server `10.0.1.10`:

```bash
chronyc -n sources -v
```

The output must show `^* 10.0.1.10` with state `*` and `Reach` converging to `377`.

---

## 8. Step 7: Break It, Diagnose It, Fix It

### Failure Scenario 1: Kea Fails to Start Due to JSON Trailing Comma

**The Injected Fault:**  
An administrator edits `/etc/kea/kea-dhcp4.conf` and leaves a trailing comma after the last item in the options array:

```json
        "option-data": [
          {
            "name": "routers",
            "data": "10.0.1.254"
          },
        ]
```

**The Observable Symptom:**  
Restarting the service fails immediately:

```
systemctl restart kea-dhcp4-server
Job for kea-dhcp4-server.service failed because the control process exited with error code.
```

**Diagnostic Procedure:**  
Run Kea's test mode to locate the exact syntax error:

```bash
sudo kea-dhcp4 -t /etc/kea/kea-dhcp4.conf
```

Kea prints the exact failure line and character column:
```
ERROR [kea-dhcp4.dhcp4/...] DHCP4_CONFIG_SYNTAX_ERROR: JSON syntax error: /etc/kea/kea-dhcp4.conf:24:9: Extra comma or missing closing bracket
```

**The Fix:**  
Remove the trailing comma on line 23. JSON strictly forbids trailing commas after the final element of an array or object. Retest with `kea-dhcp4 -t` and restart the service.

---

### Failure Scenario 2: Chrony Client Reports Unreachable Source (^? and Reach 0)

**The Injected Fault:**  
A firewall rule drops incoming UDP traffic on port 123, or the server's `chrony.conf` omits the `allow 10.0.1.0/24` directive.

**The Observable Symptom:**  
On `client01`, `chronyc -n sources` displays:

```
MS Name/IP address         Stratum Poll Reach LastRx Last sample
===============================================================================
^? 10.0.1.10                     0   6     0      -     +0ns[   +0ns] +/-    0ns
```

`^?` means unreachable or unsynchronized, and `Reach = 0` indicates zero packets received from the server.

**Diagnostic Procedure:**  
1. On server `10.0.1.10`, test if `chrony.conf` allows the client subnet:
   ```bash
   grep allow /etc/chrony/chrony.conf
   ```
2. Verify that firewall allows incoming UDP port 123:
   ```bash
   sudo nft list ruleset | grep 123
   ```
3. Test packet reception on server using tcpdump while client queries:
   ```bash
   sudo tcpdump -ni eth0 udp port 123
   ```
   If client packets arrive but the server never responds, the daemon is dropping queries due to missing `allow` rules.

**The Fix:**  
Add `allow 10.0.1.0/24` to `/etc/chrony/chrony.conf` on `10.0.1.10` and reload the service:

```bash
sudo systemctl reload chrony
```

---

### Failure Scenario 3: Unauthorized makestep Attempt by Unprivileged User

**The Injected Fault:**  
An unprivileged script runs `chronyc makestep` without `sudo`:

```bash
chronyc makestep
```

**The Observable Symptom:**  
The command fails with error:
```
501 Not authorised
```

**Diagnostic Procedure:**  
Inspect how `chronyc` communicates with `chronyd`:
- Read-only commands (like `sources` and `tracking`) can query `127.0.0.1:323` over UDP.
- State-mutating commands (like `makestep` or `burst`) modify the Linux kernel clock and must communicate over the Unix domain socket `/run/chrony/chronyd.sock`. This socket is protected with root-only permissions (`0660` owned by root).

**The Fix:**  
Always execute state-mutating Chrony administrative commands with root privileges:

```bash
sudo chronyc makestep
```

---

### Failure Scenario 4: Rogue DHCP Server Causing IP Address Collisions

**The Injected Fault:**  
A misconfigured test VM on the same bridge runs an unauthorized `dnsmasq` instance handing out addresses from `192.168.1.0/24`.

**The Observable Symptom:**  
Clients occasionally receive an incorrect gateway (`192.168.1.1`) and lose internet and DNS connectivity.

**Diagnostic Procedure:**  
Run `tcpdump` during client discovery:

```bash
sudo tcpdump -ni eth0 port 67 or port 68 -vv
```

Look for the `DHCPOFFER` packets. Two separate offers will appear with different `Server-ID` values:
- Offer 1: `Server-ID: 10.0.1.10`
- Offer 2: `Server-ID: 192.168.1.5` (Rogue server identified!)

**The Fix:**  
Locate the offending machine using its Layer 2 MAC address from the Ethernet header of the rogue offer, stop the unauthorized daemon, and configure DHCP Snooping on the managed switch to drop DHCP server messages from untrusted access ports.

---

## 9. Step 8: Practical Engineering Challenge

To prove full mastery of enterprise DHCP and time synchronization, implement this configuration independently:

1. **Expand Kea DHCPv4 to Support DMZ Subnet (`10.0.2.0/24`):**
   - In `/etc/kea/kea-dhcp4.conf`, add a second subnet object under `subnet4` with `id: 2`.
   - Subnet: `10.0.2.0/24`.
   - Dynamic allocation pool: `10.0.2.100 - 10.0.2.150`.
   - Default router: `10.0.2.254`.
   - DNS resolver: `10.0.1.10`.
   - Search domain: `nusantara.id`.
   - NTP server: `10.0.1.10`.
2. **Authorize DMZ in Chrony:**
   - In `/etc/chrony/chrony.conf`, add `allow 10.0.2.0/24`.
3. **Verification Criteria:**
   - `sudo kea-dhcp4 -t /etc/kea/kea-dhcp4.conf` passes with zero errors.
   - `systemctl reload kea-dhcp4-server` and `systemctl reload chrony` succeed cleanly.
   - A host in DMZ receives an address from pool `10.0.2.100 - 10.0.2.150` and synchronizes time with `10.0.1.10`.
