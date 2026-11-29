# Official Documentation Index (Domains A–M)

This reference catalogues **primary, upstream official documentation** and **local Linux `man` pages** mapped to Systems Engineering Academy (SEA) Domains A–M. All URLs and manual sections listed here are authoritative upstream sources.

> **Verification Principle:** Prefer local `man` pages (`man <section> <topic>`) and upstream reference manuals over third-party blog posts, as distribution defaults and kernel behavior evolve across releases.

---

## Linux Manual Page Sections (Universal Reference)

| Section | Contents | Examples |
| :--- | :--- | :--- |
| **1** | Executable programs and shell commands | `bash(1)`, `ss` (in 8), `find(1)`, `tar(1)`, `journalctl(1)`, `git(1)` |
| **2** | System calls (kernel entry points) | `fork(2)`, `execve(2)`, `open(2)`, `epoll_wait(2)`, `sendfile(2)` |
| **3** | Library calls (e.g., `glibc`) | `getaddrinfo(3)`, `malloc(3)`, `pam(3)` |
| **4** | Special files (`/dev/*`) | `null(4)`, `random(4)`, `tun(4)` |
| **5** | File formats and configuration files | `sshd_config(5)`, `systemd.service(5)`, `resolv.conf(5)`, `fstab(5)`, `named.conf(5)` |
| **7** | Overviews, conventions, and protocols | `ip(7)`, `tcp(7)`, `netfilter` / `socket(7)`, `namespaces(7)`, `cgroups(7)`, `capabilities(7)` |
| **8** | System administration commands | `ip(8)`, `ss(8)`, `nft(8)`, `systemctl(1)`/`systemd(1)`, `iptables(8)`, `auditctl(8)` |

---

## Domain A: Computer Systems & Domain B: Linux Internals

| Component | Official Documentation | Key Man Pages |
| :--- | :--- | :--- |
| **Linux Kernel** | [The Linux Kernel Documentation](https://docs.kernel.org/) | `syscalls(2)`, `proc(5)`, `sysfs(5)`, `cgroups(7)`, `namespaces(7)` |
| **Linux man-pages** | [Linux man-pages Project (man7.org)](https://man7.org/linux/man-pages/) | `intro(1)`, `intro(2)`, `elf(5)`, `ld.so(8)`, `capabilities(7)` |
| **systemd** | [systemd Documentation (freedesktop.org)](https://www.freedesktop.org/wiki/Software/systemd/) | `systemd(1)`, `systemd.unit(5)`, `systemd.service(5)`, `systemd.exec(5)`, `journalctl(1)` |
| **PAM & NSS** | [Linux-PAM Documentation](http://www.linux-pam.org/Linux-PAM-html/) | `pam(8)`, `pam.conf(5)`, `nsswitch.conf(5)` |

---

## Domain C: Linux Administration

| Distribution / Tool | Official Documentation | Key Man Pages |
| :--- | :--- | :--- |
| **Debian** | [Debian Documentation](https://www.debian.org/doc/) / [Debian Reference](https://www.debian.org/doc/manuals/debian-reference/) | `apt(8)`, `dpkg(1)`, `interfaces(5)` |
| **Ubuntu Server** | [Ubuntu Server Documentation](https://ubuntu.com/server/docs) | `netplan(5)`, `ufw(8)` |
| **RHEL / Enterprise Linux** | [Red Hat Enterprise Linux Documentation](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/) | `dnf(8)`, `nmcli(1)`, `rpm(8)` |
| **OpenSSH** | [OpenSSH Manual Pages](https://www.openssh.com/manual.html) | `ssh(1)`, `sshd(8)`, `sshd_config(5)`, `ssh-keygen(1)` |
| **Chrony (NTP)** | [Chrony Documentation](https://chrony-project.org/documentation.html) | `chronyd(8)`, `chronyc(1)`, `chrony.conf(5)` |
| **LVM2** | [LVM2 / Red Hat Logical Volume Manager Docs](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/configuring_and_managing_logical_volumes/index) | `lvm(8)`, `lvcreate(8)`, `vgcreate(8)`, `pvcreate(8)` |

---

## Domain D: Networking & Domain E: Firewall & Packet Processing

| Component | Official Documentation | Key Man Pages |
| :--- | :--- | :--- |
| **iproute2** | [Linux Kernel Networking Docs](https://docs.kernel.org/networking/index.html) | `ip(8)`, `ip-link(8)`, `ip-address(8)`, `ip-route(8)`, `ip-rule(8)`, `ss(8)`, `tc(8)` |
| **Netfilter / nftables** | [nftables Wiki](https://wiki.nftables.org/) / [Netfilter Documentation](https://www.netfilter.org/documentation/) | `nft(8)`, `conntrack(8)`, `iptables(8)` |
| **tcpdump / libpcap** | [tcpdump & libpcap Documentation](https://www.tcpdump.org/manpages/) | `tcpdump(8)`, `pcap-filter(7)` |
| **WireGuard** | [WireGuard Documentation](https://www.wireguard.com/) | `wg(8)`, `wg-quick(8)` |
| **FRRouting (BGP/OSPF)** | [FRRouting Documentation](https://docs.frrouting.org/) | `frr(1)`, `bgpd(8)`, `ospfd(8)`, `vtysh(1)` |

---

## Domain F: Core Network & Infrastructure Services

| Service | Official Documentation | Key Man Pages / CLI Validators |
| :--- | :--- | :--- |
| **BIND 9 (DNS)** | [BIND 9 Administrator Reference Manual](https://bind9.readthedocs.io/) | `named(8)`, `named.conf(5)`, `dig(1)`, `delv(1)`, `named-checkconf(8)`, `named-checkzone(8)` |
| **ISC Kea (DHCP)** | [Kea Administrator Reference Manual](https://kea.readthedocs.io/) | `kea-dhcp4(8)`, `kea-dhcp6(8)`, `kea-ctrl-agent(8)` |
| **OpenLDAP** | [OpenLDAP Software Administrator's Guide](https://www.openldap.org/doc/admin26/) | `slapd(8)`, `slapd-config(5)`, `slapd.access(5)`, `ldapsearch(1)`, `slaptest(8)` |
| **OpenSSL (PKI/TLS)** | [OpenSSL Documentation](https://docs.openssl.org/) | `openssl(1ssl)`, `openssl-x509(1ssl)`, `openssl-req(1ssl)`, `openssl-s_client(1ssl)`, `x509v3_config(5ssl)` |
| **Smallstep `step-ca`** | [Smallstep Documentation](https://smallstep.com/docs/) | `step(1)`, `step-ca(1)` |
| **Postfix (MTA)** | [Postfix Documentation](https://www.postfix.org/documentation.html) | `postfix(1)`, `postconf(5)`, `smtpd(8)`, `master(5)`, `postqueue(1)` |
| **Dovecot (IMAP/SASL)** | [Dovecot Documentation](https://doc.dovecot.org/) | `dovecot(1)`, `doveadm(1)`, `doveconf(1)` |
| **Rspamd** | [Rspamd Documentation](https://rspamd.com/doc/) | `rspamd(8)`, `rspamc(1)`, `rspamadm(1)` |
| **Nginx** | [Nginx Documentation](https://nginx.org/en/docs/) | `nginx(8)` (`nginx -t`, `nginx -T`) |
| **HAProxy** | [HAProxy Documentation](https://docs.haproxy.org/) | `haproxy(1)` (`haproxy -c -f`) |

---

## Domain G: Automation & Infrastructure as Code

| Tool | Official Documentation | Notes |
| :--- | :--- | :--- |
| **GNU Bash** | [GNU Bash Reference Manual](https://www.gnu.org/software/bash/manual/) | `bash(1)` |
| **Ansible** | [Ansible Documentation](https://docs.ansible.com/) | `ansible-playbook(1)`, `ansible-doc(1)`, `ansible-vault(1)` |
| **OpenTofu** | [OpenTofu Documentation](https://opentofu.org/docs/) | Declarative multi-provider IaC |

---

## Domain H: Virtualization & Containers

| Platform | Official Documentation | Key Man Pages |
| :--- | :--- | :--- |
| **QEMU / KVM** | [QEMU Documentation](https://www.qemu.org/docs/master/) / [Kernel KVM Docs](https://docs.kernel.org/virt/kvm/index.html) | `qemu-system-x86_64(1)`, `qemu-img(1)` |
| **libvirt** | [libvirt Documentation](https://libvirt.org/docs.html) | `virsh(1)`, `libvirtd(8)` |
| **Podman** | [Podman Documentation](https://docs.podman.io/) | `podman(1)`, `podman-network(1)`, `Containerfile(5)` |
| **Kubernetes** | [Kubernetes Documentation](https://kubernetes.io/docs/) | `kubectl` reference, kubeadm, CNI/CSI specs |

---

## Domain I: Storage & Databases

| System | Official Documentation | Key Man Pages / Tools |
| :--- | :--- | :--- |
| **PostgreSQL** | [PostgreSQL Documentation](https://www.postgresql.org/docs/) | `psql(1)`, `pg_dump(1)`, `pg_basebackup(1)`, `pg_ctl(1)` |
| **OpenZFS** | [OpenZFS Documentation](https://openzfs.github.io/openzfs-docs/) | `zfs(8)`, `zpool(8)` |
| **NFS / Samba** | [Linux NFS Docs](https://docs.kernel.org/filesystems/nfs/index.html) / [Samba Wiki](https://wiki.samba.org/) | `exports(5)`, `mount.nfs(8)`, `smb.conf(5)` |

---

## Domain J: Security Engineering

| Tool / Framework | Official Documentation | Key Man Pages |
| :--- | :--- | :--- |
| **Linux Audit (`auditd`)** | [Linux Audit Userspace Docs](https://github.com/linux-audit/audit-documentation) | `auditd(8)`, `auditctl(8)`, `ausearch(8)`, `audit.rules(7)` |
| **SELinux** | [SELinux Project / RHEL SELinux Docs](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/using_selinux/index) | `selinux(8)`, `semanage(8)`, `restorecon(8)` |
| **AppArmor** | [AppArmor Wiki](https://gitlab.com/apparmor/apparmor/-/wikis/home) | `apparmor(7)`, `aa-status(8)`, `aa-enforce(8)` |

---

## Domain K: Observability & Reliability

| Tool | Official Documentation | Key Man Pages |
| :--- | :--- | :--- |
| **Prometheus** | [Prometheus Documentation](https://prometheus.io/docs/introduction/overview/) | PromQL, Alertmanager, `node_exporter` |
| **Grafana** | [Grafana Documentation](https://grafana.com/docs/) | Dashboards, Alerting, Loki |
| **Linux `perf` / eBPF** | [Linux Kernel `perf` Wiki](https://perf.wiki.kernel.org/) / [Kernel BPF Docs](https://docs.kernel.org/bpf/index.html) | `perf(1)`, `bpf(2)` |

---

## Domain L: Distributed & Cloud Systems & Domain M: Version Control & Ops

| Tool / Topic | Official Documentation | Key Man Pages |
| :--- | :--- | :--- |
| **Git** | [Git Documentation](https://git-scm.com/doc) | `git(1)`, `giteveryday(7)`, `git-rebase(1)` |
| **Architecture Decision Records** | [ADR GitHub Organization](https://adr.github.io/) | MADR / Michael Nygard ADR format |
