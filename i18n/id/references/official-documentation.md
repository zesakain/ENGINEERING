---
i18n:
  source: references/official-documentation.md
  source_hash: 530080e11a2e
  status: translated
---

# Indeks Dokumentasi Resmi (Domain A–M)

Katalog referensi ini **dokumentasi resmi utama dan upstream** dan **halaman `man` Linux lokal** dipetakan ke Domain Systems Engineering Academy (SEA) A–M. Semua URL dan bagian manual yang tercantum di sini adalah sumber upstream yang resmi.

> **Prinsip Verifikasi:** Lebih memilih halaman `man` lokal (`man <section> <topic>`) dan manual referensi upstream dibandingkan postingan blog pihak ketiga, karena default distribusi dan perilaku kernel berkembang di seluruh rilis.

---

## Bagian Halaman Manual Linux (Referensi Universal)

| Bagian | Isi | Contoh |
| :--- | :--- | :--- |
| **1** | Program yang dapat dieksekusi dan perintah shell | `bash(1)`, `ss` (dalam 8), `find(1)`, `tar(1)`, `journalctl(1)`, `git(1)` |
| **2** | Panggilan sistem (titik masuk kernel) | `fork(2)`, `execve(2)`, `open(2)`, `epoll_wait(2)`, `sendfile(2)` |
| **3** | Panggilan perpustakaan (misalnya, `glibc`) | `getaddrinfo(3)`, `malloc(3)`, `pam(3)` |
| **4** | File khusus (`/dev/*`) | `null(4)`, `random(4)`, `tun(4)` |
| **5** | Format file dan file konfigurasi | `sshd_config(5)`, `systemd.service(5)`, `resolv.conf(5)`, `fstab(5)`, `named.conf(5)` |
| **7** | Ikhtisar, konvensi, dan protokol | `ip(7)`, `tcp(7)`, `netfilter` / `socket(7)`, `namespaces(7)`, `cgroups(7)`, `capabilities(7)` |
| **8** | Perintah administrasi sistem | `ip(8)`, `ss(8)`, `nft(8)`, `systemctl(1)`/`systemd(1)`, `iptables(8)`, `auditctl(8)` |

---

## Domain A: Sistem Komputer & Domain B: Internal Linux

| Komponen | Dokumentasi Resmi | Halaman Manusia Kunci |
| :--- | :--- | :--- |
| **Kernel Linux** | [Dokumentasi Kernel Linux](https://docs.kernel.org/) | `syscalls(2)`, `proc(5)`, `sysfs(5)`, `cgroups(7)`, `namespaces(7)` |
| **Halaman manual Linux** | [Proyek halaman manual Linux (man7.org)](https://man7.org/linux/man-pages/) | `intro(1)`, `intro(2)`, `elf(5)`, `ld.so(8)`, `capabilities(7)` |
| **sistemd** | [Dokumentasi systemd (freedesktop.org)](https://www.freedesktop.org/wiki/Software/systemd/) | `systemd(1)`, `systemd.unit(5)`, `systemd.service(5)`, `systemd.exec(5)`, `journalctl(1)` |
| **PAM & NSS** | [Dokumentasi Linux-PAM](http://www.linux-pam.org/Linux-PAM-html/) | `pam(8)`, `pam.conf(5)`, `nsswitch.conf(5)` |

---

## Domain C: Administrasi Linux

| Distribusi / Alat | Dokumentasi Resmi | Halaman Manusia Kunci |
| :--- | :--- | :--- |
| **Debian** | [Dokumentasi Debian](https://www.debian.org/doc/) / [Referensi Debian](https://www.debian.org/doc/manuals/debian-reference/) | `apt(8)`, `dpkg(1)`, `interfaces(5)` |
| **Server Ubuntu** | [Dokumentasi Server Ubuntu](https://ubuntu.com/server/docs) | `netplan(5)`, `ufw(8)` |
| **RHEL / Linux Perusahaan** | [Dokumentasi Red Hat Enterprise Linux](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/) | `dnf(8)`, `nmcli(1)`, `rpm(8)` |
| **BukaSSH** | [Halaman Panduan OpenSSH](https://www.openssh.com/manual.html) | `ssh(1)`, `sshd(8)`, `sshd_config(5)`, `ssh-keygen(1)` |
| **Kroni (NTP)** | [Dokumentasi Kroni](https://chrony-project.org/documentation.html) | `chronyd(8)`, `chronyc(1)`, `chrony.conf(5)` |
| **LVM2** | [LVM2 / Dokumen Red Hat Logical Volume Manager](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/configuring_and_managing_logical_volumes/index) | `lvm(8)`, `lvcreate(8)`, `vgcreate(8)`, `pvcreate(8)` |

---

## Domain D: Jaringan & Domain E: Firewall & Pemrosesan Paket

| Komponen | Dokumentasi Resmi | Halaman Manusia Kunci |
| :--- | :--- | :--- |
| **iproute2** | [Dokumen Jaringan Kernel Linux](https://docs.kernel.org/networking/index.html) | `ip(8)`, `ip-link(8)`, `ip-address(8)`, `ip-route(8)`, `ip-rule(8)`, `ss(8)`, `tc(8)` |
| **Netfilter / nftables** | [Wiki nftables](https://wiki.nftables.org/) / [Dokumentasi Netfilter](https://www.netfilter.org/documentation/) | `nft(8)`, `conntrack(8)`, `iptables(8)` |
| **tcpdump / libpcap** | [Dokumentasi tcpdump & libpcap](https://www.tcpdump.org/manpages/) | `tcpdump(8)`, `pcap-filter(7)` |
| **Penjaga Kawat** | [Dokumentasi WireGuard](https://www.wireguard.com/) | `wg(8)`, `wg-quick(8)` |
| **Perutean FRR (BGP/OSPF)** | [Dokumentasi FRRouting](https://docs.frrouting.org/) | `frr(1)`, `bgpd(8)`, `ospfd(8)`, `vtysh(1)` |

---

## Domain F: Jaringan Inti & Layanan Infrastruktur

| Layanan | Dokumentasi Resmi | Halaman Panduan Utama / Validator CLI |
| :--- | :--- | :--- |
| **Mengikat 9 (DNS)** | [Manual Referensi Administrator BIND 9](https://bind9.readthedocs.io/) | `named(8)`, `named.conf(5)`, `dig(1)`, `delv(1)`, `named-checkconf(8)`, `named-checkzone(8)` |
| **ISC Kea (DHCP)** | [Manual Referensi Administrator Kea](https://kea.readthedocs.io/) | `kea-dhcp4(8)`, `kea-dhcp6(8)`, `kea-ctrl-agent(8)` |
| **BukaLDAP** | [Panduan Administrator Perangkat Lunak OpenLDAP](https://www.openldap.org/doc/admin26/) | `slapd(8)`, `slapd-config(5)`, `slapd.access(5)`, `ldapsearch(1)`, `slaptest(8)` |
| **OpenSSL (PKI/TLS)** | [Dokumentasi OpenSSL](https://docs.openssl.org/) | `openssl(1ssl)`, `openssl-x509(1ssl)`, `openssl-req(1ssl)`, `openssl-s_client(1ssl)`, `x509v3_config(5ssl)` |
| **Langkah Kecil `step-ca`** | [Dokumentasi Smallstep](https://smallstep.com/docs/) | `step(1)`, `step-ca(1)` |
| **Postfix (MTA)** | [Dokumentasi Postfix](https://www.postfix.org/documentation.html) | `postfix(1)`, `postconf(5)`, `smtpd(8)`, `master(5)`, `postqueue(1)` |
| **Tempat Tidur Merpati (IMAP/SASL)** | [Dokumentasi Dovecot](https://doc.dovecot.org/) | `dovecot(1)`, `doveadm(1)`, `doveconf(1)` |
| **Rspamd** | [Dokumentasi RSpamd](https://rspamd.com/doc/) | `rspamd(8)`, `rspamc(1)`, `rspamadm(1)` |
| **Nginx** | [Dokumentasi Nginx](https://nginx.org/en/docs/) | `nginx(8)` (`nginx -t`, `nginx -T`) |
| **HAProksi** | [Dokumentasi HAProxy](https://docs.haproxy.org/) | `haproxy(1)` (`haproxy -c -f`) |

---

## Domain G: Otomatisasi & Infrastruktur sebagai Kode

| Alat | Dokumentasi Resmi | Catatan |
| :--- | :--- | :--- |
| **GNU Pesta** | [Manual Referensi GNU Bash](https://www.gnu.org/software/bash/manual/) | `bash(1)` |
| **Mungkin** | [Dokumentasi yang Mungkin](https://docs.ansible.com/) | `ansible-playbook(1)`, `ansible-doc(1)`, `ansible-vault(1)` |
| **OpenTofu** | [Dokumentasi OpenTofu](https://opentofu.org/docs/) | IaC multi-penyedia deklaratif |

---

## Domain H: Virtualisasi & Kontainer

| Peron | Dokumentasi Resmi | Halaman Manusia Kunci |
| :--- | :--- | :--- |
| **QEMU / KVM** | [Dokumentasi QEMU](https://www.qemu.org/docs/master/) / [Kernel KVM Docs](https://docs.kernel.org/virt/kvm/index.html) | `qemu-system-x86_64(1)`, `qemu-img(1)` |
| **libvirt** | [Dokumentasi libvirt](https://libvirt.org/docs.html) | `virsh(1)`, `libvirtd(8)` |
| **Manusia Pod** | [Dokumentasi Podman](https://docs.podman.io/) | `podman(1)`, `podman-network(1)`, `Containerfile(5)` |
| **Kubernetes** | [Dokumentasi Kubernetes](https://kubernetes.io/docs/) | Referensi `kubectl`, kubeadm, spesifikasi CNI/CSI |

---

## Domain I: Penyimpanan & Basis Data

| Sistem | Dokumentasi Resmi | Halaman / Alat Utama |
| :--- | :--- | :--- |
| **PostgreSQL** | [Dokumentasi PostgreSQL](https://www.postgresql.org/docs/) | `psql(1)`, `pg_dump(1)`, `pg_basebackup(1)`, `pg_ctl(1)` |
| **OpenZFS** | [Dokumentasi OpenZFS](https://openzfs.github.io/openzfs-docs/) | `zfs(8)`, `zpool(8)` |
| **NFS/Samba** | [Dokumen NFS Linux](https://docs.kernel.org/filesystems/nfs/index.html) / [Samba Wiki](https://wiki.samba.org/) | `exports(5)`, `mount.nfs(8)`, `smb.conf(5)` |

---

## Domain J: Rekayasa Keamanan

| Alat/Kerangka | Dokumentasi Resmi | Halaman Manusia Kunci |
| :--- | :--- | :--- |
| **Audit Linux (`auditd`)** | [Dokumen Ruang Pengguna Audit Linux](https://github.com/linux-audit/audit-documentation) | `auditd(8)`, `auditctl(8)`, `ausearch(8)`, `audit.rules(7)` |
| **SELinux** | [Proyek SELinux / Dokumen RHEL SELinux](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/using_selinux/index) | `selinux(8)`, `semanage(8)`, `restorecon(8)` |
| **AppArmor** | [Wiki AppArmor](https://gitlab.com/apparmor/apparmor/-/wikis/home) | `apparmor(7)`, `aa-status(8)`, `aa-enforce(8)` |

---

## Domain K: Observabilitas & Keandalan

| Alat | Dokumentasi Resmi | Halaman Manusia Kunci |
| :--- | :--- | :--- |
| **Prometheus** | [Dokumentasi Prometheus](https://prometheus.io/docs/introduction/overview/) | PromQL, Manajer Peringatan, `node_exporter` |
| **Grafana** | [Dokumentasi Grafana](https://grafana.com/docs/) | Dasbor, Peringatan, Loki |
| **Linux `perf` / eBPF** | [Wiki Kernel Linux `perf`](https://perf.wiki.kernel.org/) / [Dokumen Kernel BPF](https://docs.kernel.org/bpf/index.html) | `perf(1)`, `bpf(2)` |

---

## Domain L: Sistem Terdistribusi & Cloud & Domain M: Kontrol Versi & Operasi

| Alat / Topik | Dokumentasi Resmi | Halaman Manusia Kunci |
| :--- | :--- | :--- |
| **Git** | [Dokumentasi Git](https://git-scm.com/doc) | `git(1)`, `giteveryday(7)`, `git-rebase(1)` |
| **Catatan Keputusan Arsitektur** | [Organisasi GitHub ADR](https://adr.github.io/) | Format MADR / Michael Nygard ADR |
