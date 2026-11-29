---
i18n_shared: true
---

# Bilingual Technical Glossary / Glosarium Teknis Dwibahasa

> **EN:** This single glossary is shared by the English and Indonesian sites, so terminology never diverges. English technical terms are preserved whenever translating would create ambiguity.
> **ID:** Glosarium tunggal ini dipakai bersama oleh situs bahasa Inggris dan Indonesia agar terminologi tidak berbeda. Istilah teknis bahasa Inggris dipertahankan bila terjemahan berpotensi menimbulkan ambiguitas.

**Entry fields / Isi entri:** English term · Indonesian equivalent · Definisi (ID) · Definition (EN) · Context · Related · Example.
Rule / Aturan: command names, directives, protocol names, paths, and product names are **never translated**.

---

## Kernel

| Field | Content |
| :--- | :--- |
| **English term** | Kernel |
| **Indonesian equivalent** | Kernel (inti sistem operasi) — istilah Inggris dipertahankan |
| **Definisi (ID)** | Komponen utama operating system yang berjalan dengan hak istimewa penuh (Ring 0) dan mengelola CPU, memory, devices, processes, serta interaksi antara software dan hardware. |
| **Definition (EN)** | The core of the operating system, running in privileged CPU mode (Ring 0), managing CPU, memory, devices, processes and mediating all software access to hardware. |
| **Context** | Loaded into RAM by the bootloader; user programs reach it through system calls. |
| **Related** | User space, System call, Process, Driver |
| **Example** | `uname -r` prints the running kernel release; the image is `/boot/vmlinuz-*`. |

## User space

| Field | Content |
| :--- | :--- |
| **English term** | User space |
| **Indonesian equivalent** | Ruang pengguna (user space) |
| **Definisi (ID)** | Area memory tempat program biasa berjalan tanpa hak istimewa, terisolasi satu sama lain, dan hanya dapat mengakses hardware melalui kernel. |
| **Definition (EN)** | The unprivileged memory region where regular programs run, isolated from each other and from hardware except via the kernel. |
| **Context** | Ring 3 on x86; a violation produces a `Segmentation fault`. |
| **Related** | Kernel, System call, Process |
| **Example** | `bash`, `nginx` and `python3` all execute in user space. |

## System call

| Field | Content |
| :--- | :--- |
| **English term** | System call (syscall) |
| **Indonesian equivalent** | Panggilan sistem (system call) |
| **Definisi (ID)** | Antarmuka resmi yang dipakai program user space untuk meminta layanan kernel, misalnya membuka file atau mengirim paket jaringan. |
| **Definition (EN)** | The formal interface through which a user-space program requests a privileged service from the kernel. |
| **Context** | Crossing from Ring 3 to Ring 0. |
| **Related** | Kernel, Process, File descriptor |
| **Example** | `strace ls` shows `openat`, `read`, `write` calls. |

## Process

| Field | Content |
| :--- | :--- |
| **English term** | Process |
| **Indonesian equivalent** | Proses |
| **Definisi (ID)** | Instance program yang sedang berjalan, lengkap dengan address space, status eksekusi, dan resource yang dikelola kernel; diidentifikasi oleh PID. |
| **Definition (EN)** | A running instance of a program with its own address space, execution state and kernel-managed resources, identified by a PID. |
| **Context** | Listed in the kernel process table and `/proc/<PID>/`. |
| **Related** | PID, Thread, Daemon, systemd |
| **Example** | `ps aux` lists processes. |

## Daemon

| Field | Content |
| :--- | :--- |
| **English term** | Daemon (service) |
| **Indonesian equivalent** | Daemon / layanan latar belakang |
| **Definisi (ID)** | Process yang berjalan di latar belakang tanpa terminal interaktif untuk menyediakan suatu layanan, seperti web server atau SSH. |
| **Definition (EN)** | A background process, detached from any interactive terminal, that provides a service such as a web or SSH server. |
| **Context** | Supervised by `systemd`; configured by files in `/etc`. |
| **Related** | systemd, Unit file, Configuration file |
| **Example** | `systemctl status ssh` |

## systemd

| Field | Content |
| :--- | :--- |
| **English term** | systemd |
| **Indonesian equivalent** | systemd (tidak diterjemahkan; nama produk) |
| **Definisi (ID)** | System and service manager yang berjalan sebagai PID 1, memulai layanan secara paralel dan memantau process melalui cgroups. |
| **Definition (EN)** | The system and service manager running as PID 1, starting services in parallel and tracking processes via cgroups. |
| **Context** | Controlled with `systemctl`, logs via `journalctl`. |
| **Related** | Daemon, Unit file, cgroup |
| **Example** | `sudo systemctl restart nginx` |

## Shell

| Field | Content |
| :--- | :--- |
| **English term** | Shell |
| **Indonesian equivalent** | Shell (penerjemah perintah) |
| **Definisi (ID)** | Program yang membaca perintah yang Anda ketik di terminal, menafsirkannya, lalu menjalankan program yang sesuai. |
| **Definition (EN)** | A command interpreter that reads typed commands, parses them and executes the corresponding programs. |
| **Context** | `bash` is the default on Debian/Ubuntu; distinct from the terminal emulator window. |
| **Related** | Terminal, Pipe, Exit code |
| **Example** | `echo $SHELL` |

## Pipe

| Field | Content |
| :--- | :--- |
| **English term** | Pipe (`|`) |
| **Indonesian equivalent** | Pipa (pipe) |
| **Definisi (ID)** | Mekanisme yang menghubungkan stdout satu process ke stdin process berikutnya melalui buffer di kernel. |
| **Definition (EN)** | A unidirectional kernel byte stream connecting the stdout of one process to the stdin of another. |
| **Context** | Both processes run concurrently. |
| **Related** | stdin/stdout/stderr, Redirection |
| **Example** | `dmesg | grep -i error | head -n 5` |

## Exit code

| Field | Content |
| :--- | :--- |
| **English term** | Exit code (exit status) |
| **Indonesian equivalent** | Kode keluar (exit code) |
| **Definisi (ID)** | Angka 0–255 yang dikembalikan sebuah process saat selesai; 0 berarti berhasil, selain 0 berarti galat. |
| **Definition (EN)** | An integer 0–255 returned by a process on termination; 0 means success, non-zero means failure. |
| **Context** | Read in Bash through `$?`. |
| **Related** | Shell, Script |
| **Example** | `ls /nonexistent; echo $?` |

## Filesystem Hierarchy Standard

| Field | Content |
| :--- | :--- |
| **English term** | FHS (Filesystem Hierarchy Standard) |
| **Indonesian equivalent** | Standar Hierarki Sistem Berkas (FHS) |
| **Definisi (ID)** | Standar yang menentukan letak direktori dan file pada Linux, misalnya konfigurasi di `/etc` dan log di `/var/log`. |
| **Definition (EN)** | The specification defining the directory layout of Linux distributions. |
| **Context** | One tree rooted at `/`; no drive letters. |
| **Related** | Path, Mount point |
| **Example** | `/etc/hosts`, `/var/log/syslog` |

## Permission

| Field | Content |
| :--- | :--- |
| **English term** | File permissions |
| **Indonesian equivalent** | Hak akses file (permission) |
| **Definisi (ID)** | Bit read/write/execute untuk owner, group, dan others yang menentukan siapa boleh mengakses file atau direktori. |
| **Definition (EN)** | Read/write/execute bits for owner, group and others controlling access to a file or directory. |
| **Context** | Shown by `ls -l`, changed with `chmod`/`chown`. |
| **Related** | Owner, Group, Octal mode |
| **Example** | `chmod 600 id_ed25519` |

## Bit and Byte

| Field | Content |
| :--- | :--- |
| **English term** | Bit / Byte |
| **Indonesian equivalent** | Bit / Byte (1 byte = 8 bit) |
| **Definisi (ID)** | Bit adalah satuan informasi terkecil (0 atau 1); byte adalah kelompok 8 bit yang dapat menyimpan 256 nilai. |
| **Definition (EN)** | A bit is the smallest unit of information (0 or 1); a byte is 8 bits, holding 256 distinct values. |
| **Context** | Network speed in bits/s, storage in bytes. |
| **Related** | Binary, Hexadecimal, ASCII |
| **Example** | `echo -n "HELLO" | xxd` |

## CPU

| Field | Content |
| :--- | :--- |
| **English term** | CPU (Central Processing Unit) |
| **Indonesian equivalent** | Unit pemrosesan pusat (CPU) |
| **Definisi (ID)** | Chip yang menjalankan instruksi program melalui siklus fetch, decode, execute, dan writeback. |
| **Definition (EN)** | The processor executing program instructions through the fetch–decode–execute–writeback cycle. |
| **Context** | Registers, cache levels, clock speed. |
| **Related** | ALU, Register, Cache |
| **Example** | `lscpu` |

## RAM

| Field | Content |
| :--- | :--- |
| **English term** | RAM (Random Access Memory) |
| **Indonesian equivalent** | Memori akses acak (RAM) |
| **Definisi (ID)** | Memory volatil yang cepat untuk program dan data yang sedang dipakai; isinya hilang saat daya mati. |
| **Definition (EN)** | Fast volatile memory holding running programs and data; contents are lost without power. |
| **Context** | Between CPU caches and persistent storage. |
| **Related** | Swap, Cache, Memory hierarchy |
| **Example** | `free -h` |

## UEFI

| Field | Content |
| :--- | :--- |
| **English term** | UEFI / BIOS |
| **Indonesian equivalent** | Firmware UEFI / BIOS |
| **Definisi (ID)** | Perangkat lunak tertanam pada motherboard yang menginisialisasi hardware (POST) lalu menyerahkan kendali ke bootloader. |
| **Definition (EN)** | Motherboard firmware that initialises hardware (POST) and hands control to the bootloader. |
| **Context** | Runs before GRUB and the kernel. |
| **Related** | Bootloader, GRUB, POST |
| **Example** | `ls /sys/firmware/efi` exists on UEFI boots. |

## IP address

| Field | Content |
| :--- | :--- |
| **English term** | IP address |
| **Indonesian equivalent** | Alamat IP |
| **Definisi (ID)** | Label numerik logis (32 bit pada IPv4, 128 bit pada IPv6) untuk network interface agar dapat dirutekan antar jaringan. |
| **Definition (EN)** | A logical numeric label (32-bit IPv4, 128-bit IPv6) assigned to a network interface for routing between networks. |
| **Context** | Layer 3. |
| **Related** | Subnet, CIDR, Gateway, MAC address |
| **Example** | `ip a` shows `10.0.1.10/24`. |

## MAC address

| Field | Content |
| :--- | :--- |
| **English term** | MAC address |
| **Indonesian equivalent** | Alamat MAC |
| **Definisi (ID)** | Pengenal fisik 48 bit pada network interface yang dipakai pada link lokal (Layer 2). |
| **Definition (EN)** | A 48-bit hardware identifier of a network interface used on the local link (Layer 2). |
| **Context** | Replaced at every router hop. |
| **Related** | ARP, Ethernet, Switch |
| **Example** | `ip link` shows `52:54:00:12:34:56`. |

## CIDR

| Field | Content |
| :--- | :--- |
| **English term** | CIDR / subnet mask |
| **Indonesian equivalent** | Notasi CIDR / subnet mask |
| **Definisi (ID)** | Penulisan prefix jaringan `/n` yang menyatakan berapa bit awal alamat IP adalah bagian network. |
| **Definition (EN)** | `/n` prefix notation stating how many leading bits of an IP address identify the network. |
| **Context** | `/24` = `255.255.255.0` = 254 usable hosts. |
| **Related** | Subnetting, Gateway, Broadcast |
| **Example** | `10.0.1.10/24` is local to `10.0.1.0/24`. |

## TCP / UDP

| Field | Content |
| :--- | :--- |
| **English term** | TCP / UDP |
| **Indonesian equivalent** | TCP / UDP (nama protokol, tidak diterjemahkan) |
| **Definisi (ID)** | TCP andal, berorientasi koneksi, dengan retransmisi dan flow control; UDP tanpa koneksi, ringan, tanpa jaminan pengiriman. |
| **Definition (EN)** | TCP is reliable, connection-oriented with retransmission and flow control; UDP is connectionless, lightweight and best-effort. |
| **Context** | Layer 4; ports identify services. |
| **Related** | Port, Socket, Handshake |
| **Example** | `ss -tulpn` |

## DNS

| Field | Content |
| :--- | :--- |
| **English term** | DNS (Domain Name System) |
| **Indonesian equivalent** | Sistem Nama Domain (DNS) |
| **Definisi (ID)** | Sistem penamaan hierarkis yang menerjemahkan nama seperti `mail.corp.internal` menjadi alamat IP dan data lain (MX, PTR, TXT). |
| **Definition (EN)** | A hierarchical naming system mapping names such as `mail.corp.internal` to IP addresses and other records. |
| **Context** | Port 53; BIND9 (`named`). |
| **Related** | Resolver, Zone, Record |
| **Example** | `dig @10.0.1.10 mail.corp.internal A` |

## Firewall

| Field | Content |
| :--- | :--- |
| **English term** | Firewall (nftables) |
| **Indonesian equivalent** | Firewall (penyaring paket) |
| **Definisi (ID)** | Subsistem Netfilter di kernel yang mengizinkan, menolak, atau membuang paket berdasarkan aturan. |
| **Definition (EN)** | The kernel Netfilter subsystem that accepts, rejects or drops packets according to rules. |
| **Context** | `/etc/nftables.conf`. |
| **Related** | NAT, conntrack, Chain |
| **Example** | `nft list ruleset` |

## Reverse proxy

| Field | Content |
| :--- | :--- |
| **English term** | Reverse proxy / load balancer |
| **Indonesian equivalent** | Reverse proxy / penyeimbang beban (load balancer) |
| **Definisi (ID)** | Server perantara yang menerima permintaan klien dan meneruskannya ke backend, dapat melakukan TLS termination dan distribusi beban. |
| **Definition (EN)** | An intermediary receiving client requests and forwarding them to backends, providing TLS termination and load distribution. |
| **Context** | Nginx, HAProxy. |
| **Related** | Backend, TLS, Health check |
| **Example** | `proxy_pass http://backend_cluster;` |

## LDAP

| Field | Content |
| :--- | :--- |
| **English term** | LDAP |
| **Indonesian equivalent** | LDAP (layanan direktori) |
| **Definisi (ID)** | Protokol akses direktori hierarkis (DIT) untuk identitas terpusat, sehingga satu akun dipakai oleh banyak layanan. |
| **Definition (EN)** | A protocol for hierarchical directory access (DIT) providing centralised identity across services. |
| **Context** | OpenLDAP `slapd`, ports 389/636. |
| **Related** | DN, Bind, Schema |
| **Example** | `ldapsearch -x -H ldap://10.0.1.10 -b "dc=corp,dc=internal"` |

## Network Namespace (netns)

| Field | Content |
| :--- | :--- |
| **English term** | Network Namespace (`netns`) |
| **Indonesian equivalent** | Ruang Nama Jaringan (Network Namespace) |
| **Definisi (ID)** | Fitur isolasi kernel Linux yang menyediakan tumpukan jaringan virtual independen (antarmuka, tabel perutean, soket, aturan firewall) untuk proses tertentu. |
| **Definition (EN)** | A Linux kernel isolation feature providing an independent virtual network stack (interfaces, routing tables, sockets, firewall rules) for a set of processes. |
| **Context** | Fundamental building block of container networking (Docker/Podman/Kubernetes) and isolated network testing. |
| **Related** | cgroups, veth pair, Linux bridge, iptables/nftables |
| **Example** | `ip netns add blue && ip link add veth0 type veth peer name veth1 netns blue` |

## veth pair (Virtual Ethernet)

| Field | Content |
| :--- | :--- |
| **English term** | Virtual Ethernet Pair (`veth`) |
| **Indonesian equivalent** | Pasangan Ethernet Virtual (`veth`) |
| **Definisi (ID)** | Perangkat jaringan virtual Linux yang bertindak seperti kabel Ethernet dua ujung; paket yang masuk di satu ujung akan keluar di ujung lainnya. |
| **Definition (EN)** | A paired Linux virtual network device acting like a bidirectional virtual patch cable; packets entering one peer emerge from the other. |
| **Context** | Interconnecting network namespaces to host bridges or peer namespaces. |
| **Related** | Network Namespace, Linux Bridge, Open vSwitch |
| **Example** | `ip link set veth1 netns blue && ip netns exec blue ip addr add 10.0.1.2/24 dev veth1` |

## Linux Bridge (`br0` / `vmbr`)

| Field | Content |
| :--- | :--- |
| **English term** | Linux Bridge (`bridge-utils` / `ip link add type bridge`) |
| **Indonesian equivalent** | Bridge Linux (Sakelar Jaringan Perangkat Lunak) |
| **Definisi (ID)** | Perangkat lunak kernel Layer 2 yang meniru sakelar Ethernet fisik, meneruskan frame antar antarmuka slave berdasarkan tabel alamat MAC. |
| **Definition (EN)** | A Layer 2 virtual software switch in the Linux kernel forwarding Ethernet frames between attached slave interfaces using a MAC address learning table (FDB). |
| **Context** | Proxmox VE hypervisors (`vmbr0`–`vmbr4`) and virtual machine tap device aggregation. |
| **Related** | Layer 2, MAC Table, VLAN filtering, tap device |
| **Example** | `ip link add name br0 type bridge && ip link set eth0 master br0` |

## BIND9 Named Zone

| Field | Content |
| :--- | :--- |
| **English term** | Authoritative DNS Zone (BIND9) |
| **Indonesian equivalent** | Zona DNS Otoritatif (BIND9) |
| **Definisi (ID)** | Basis data tekstual terstruktur berisi catatan rekaman DNS (SOA, NS, A, MX, TXT) yang dikelola secara definitif untuk suatu domain tertentu oleh daemon `named`. |
| **Definition (EN)** | A authoritative database partition containing canonical DNS resource records (SOA, NS, A, PTR, MX) managed by BIND9 (`named`) for a specific domain tree. |
| **Context** | Enterprise and internet name resolution configured in `/etc/bind/named.conf.local` and zone files. |
| **Related** | SOA record, Resource Record (RR), Reverse DNS (in-addr.arpa) |
| **Example** | `named-checkzone corp.internal /etc/bind/zones/db.corp.internal` |

## Dovecot IMAP/LMTP

| Field | Content |
| :--- | :--- |
| **English term** | Dovecot (Mail Delivery Agent / IMAP Server) |
| **Indonesian equivalent** | Dovecot (Server Pengambilan Surat & Agen Pengiriman) |
| **Definisi (ID)** | Perangkat lunak sumber terbuka aman yang menyediakan akses kotak surat IMAP/POP3 bagi klien dan menerima email dari MTA melalui protokol LMTP. |
| **Definition (EN)** | A secure open-source Mail Delivery Agent (MDA) and IMAP/POP3 server providing mailbox synchronization for client applications and receiving mail via LMTP. |
| **Context** | Integrated with Postfix and OpenLDAP in modern enterprise Linux mail stacks. |
| **Related** | Postfix, Maildir, IMAP, LMTP, SASL |
| **Example** | `doveadm auth test admin@corp.internal` |

## Ansible Idempotency

| Field | Content |
| :--- | :--- |
| **English term** | Idempotency (Ansible) |
| **Indonesian equivalent** | Idempotensi (Ansible) |
| **Definisi (ID)** | Karakteristik operasi otomasi di mana eksekusi berulang menghasilkan status akhir sistem yang persis sama tanpa modifikasi atau efek samping yang tidak diinginkan jika status sudah terpenuhi. |
| **Definition (EN)** | The property of an automation operation where running it multiple times produces the identical desired system state with zero unintended changes or side effects on subsequent runs. |
| **Context** | Infrastructure-as-code state enforcement in production configuration management. |
| **Related** | Declarative configuration, Ansible playbook, Drift detection |
| **Example** | An Ansible task reporting `ok=1 changed=0` on second execution. |
