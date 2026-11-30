---
i18n:
  source: lks-2026/milestones/m00-proxmox-virtual-infra.md
  source_hash: ccda928a573b
  status: translated
---

# Tonggak Pencapaian 00: Proxmox VE & Infrastruktur Lab Tervirtualisasi

## A. Tujuan Pembelajaran

Pada akhir pencapaian ini, Anda akan dapat:

1. Bedakan hypervisor Tipe 1 (bare-metal) dan Tipe 2 (yang dihosting) dan jelaskan bagaimana Linux KVM (`kvm.ko`, `kvm_intel.ko`/`kvm_amd.ko`) dikombinasikan dengan emulasi perangkat ruang pengguna QEMU mengimplementasikan virtualisasi berbantuan perangkat keras.
2. Rancang dan konfigurasikan sakelar virtual jembatan Linux (`vmbr0` hingga `vmbr4`) pada Proxmox VE 8.x untuk memisahkan uplink host fisik (`vmbr0`), Manajemen (`vmbr1` / `INT-MGMT`), WAN Eksternal (`vmbr2` / `NET-WAN`), Internal (`vmbr3` / `NET-INT`), dan bidang jaringan Demiliterisasi (`vmbr4` / `NET-DMZ`).
3. Menyediakan, mengkonfigurasi, dan mengelola siklus hidup keenam mesin virtual Debian 12 (Bookworm) (`fw`, `int-mail`, `web-lb`, `web-01`, `web-02`, `client` di bawah `nusantara.id`) menggunakan `qm`, File konfigurasi `pvesh`, `bridge`, dan Proxmox.
4. Menerapkan snapshot VM dan prosedur rollback untuk membuat titik pemulihan deterministik sebelum perubahan sistem atau jaringan.

---

## B.Prasyarat

- **Perangkat Keras**: CPU host x86_64 dengan ekstensi virtualisasi perangkat keras yang diaktifkan di UEFI/BIOS (`Intel VT-x` + `EPT` atau `AMD-V` + `RVI`), RAM minimum 16 GB (direkomendasikan 32 GB untuk 6 VM bersamaan), ruang disk kosong 100 GB (kumpulan `local-lvm` atau ZFS).
- **Host OS**: Proxmox VE 8.x diinstal pada bare metal (berdasarkan Debian 12 Bookworm, kernel Linux 6.5/6.8) dengan NIC fisik `enp1s0`.
- **Media ISO**: Debian 12 (`debian-12.x.x-amd64-netinst.iso`) diunggah ke `/var/lib/vz/template/iso/` (`local:iso/`).
- **Akses**: Akses shell root pada host Proxmox VE (konsol fisik atau SSH melalui `192.168.100.22`).

---

## C. Landasan Konseptual

### Mengapa Memvirtualisasikan Lab Perusahaan?

Membangun topologi jaringan perusahaan (firewall/VPN perimeter, email internal/DNS/LDAP, penyeimbang beban HAProxy, backend Nginx ganda, dan klien WAN eksternal) pada perangkat keras fisik memerlukan enam server, beberapa sakelar VLAN terkelola, dan pemasangan kabel fisik. Virtualisasi meruntuhkan topologi fisik ini menjadi komputasi, penyimpanan, dan peralihan Lapisan 2 yang ditentukan perangkat lunak sambil mempertahankan **kernel, tumpukan jaringan, dan perilaku OS yang identik** di dalam setiap tamu.

### Tipe 1 vs. Tipe 2 Hypervisor

| Dimensi | Tipe 1 (Bare-Logam) | Tipe 2 (Dihosting) |
| :--- | :--- | :--- |
| **Lapisan Eksekusi** | Berjalan langsung pada perangkat keras fisik (mode root Ring -1 / VMX) | Berjalan sebagai aplikasi di atas OS host (misalnya, VirtualBox di Windows) |
| **Penjadwalan & Memori** | Hypervisor menjadwalkan vCPU dan mengalokasikan RAM fisik secara langsung | Penjadwal OS host memperlakukan vCPU tamu sebagai proses normal yang bersaing dengan aplikasi desktop |
| **I/O Overhead** | Minimal; cincin `virtio` yang diparavirtualisasi atau passthrough PCI langsung | Lebih tinggi; melintasi host OS VFS, tumpukan jaringan desktop, dan sakelar konteks tambahan |
| **Contoh** | Proxmox VE (KVM), VMware ESXi, Xen | Oracle VirtualBox, Stasiun Kerja VMware |

**Proxmox VE** adalah platform hypervisor Tipe 1 berbasis Debian. Kernel Linux sendiri menjadi hypervisor melalui subsistem **KVM (Mesin Virtual berbasis Kernel)**, sementara **QEMU** berjalan di ruang pengguna per VM untuk mengemulasi chipset motherboard (`q35`), bus PCIe, dan perangkat `virtio`.

### Isolasi Bidang Jaringan melalui Jembatan Linux (`vmbr0`–`vmbr4`)

**Jembatan Linux** (modul kernel `bridge.ko`) bertindak sebagai saklar Ethernet Lapisan 2 perangkat lunak di dalam kernel host Proxmox. Memisahkan uplink fisik, bidang manajemen, bidang WAN, LAN internal, dan DMZ ke dalam lima jembatan berbeda menjamin isolasi lalu lintas deterministik:

| Jembatan | Alias ​​/ Zona | Subnet (CIDR) | IP Host Proxmox | Peran & Titik Akhir Terlampir |
| :--- | :--- | :--- | :--- | :--- |
| `vmbr0` | Tautan Fisik | `192.168.100.0/24` | `192.168.100.22/24` atau format warisan `address 192.168.100.22` dengan `netmask 255.255.255.0` (GW `192.168.100.1`) | Dijembatani ke NIC fisik `enp1s0`; Proxmox Web UI (`:8006`), host SSH, dan akses lab upstream |
| `vmbr1` | `INT-MGMT` | `172.20.0.0/24` | `172.20.0.1/24` | Manajemen VM out-of-band & bidang penilaian `TCP 9000`; VM `.11`–`.16` (`net0` / `ens18`) |
| `vmbr2` | `NET-WAN` | `200.200.200.0/24` | `200.200.200.1/24` | Simulasi WAN eksternal (`fw` `.254`, `client` `.100`) |
| `vmbr3` | `NET-INT` | `10.0.1.0/24` | **Tidak ada** (`inet manual`) | LAN internal perusahaan yang terisolasi (`fw` `.254`, `int-mail` `.10`) |
| `vmbr4` | `NET-DMZ` | `10.0.2.0/24` | **Tidak ada** (`inet manual`) | Zona demiliterisasi terisolasi (`fw` `.254`, `web-lb` `.10`, `web-01` `.11`, `web-02` `.12`) |

> [!CATATAN]
> **Pengorbanan Teknik — Mengapa `vmbr3` (`NET-INT`) dan `vmbr4` (`NET-DMZ`) Tidak Memiliki IP Host**:
> Menetapkan IP host ke `NET-INT` atau `NET-DMZ` akan melampirkan tumpukan IP host Proxmox langsung ke zona keamanan internal. Jika `ip_forward` diaktifkan pada host, hypervisor akan secara diam-diam merutekan antara `INT` dan `DMZ`, melewati `fw.nusantara.id`. Mempertahankan `vmbr3` dan `vmbr4` sebagai jembatan khusus `inet manual` Lapisan 2 menerapkan isolasi zona yang ketat. Sementara itu, `vmbr1` (`172.20.0.1/24`) memberikan kemampuan manajemen out-of-band host ke semua VM, dan `vmbr2` (`200.200.200.1/24`) menyediakan jangkar pengujian/uplink sisi WAN opsional.
> *(Catatan: `10.0.10.0/24` dicadangkan untuk subnet VPN OpenVPN `tun0` yang diakhiri pada `fw.nusantara.id` di Milestone 10 dan tidak memerlukan jembatan Proxmox.)*

### Topologi Enam VM LKS 2026

| VMID | Nama host | Peran | vCPU | RAM | Disk | `net0` (`ens18`) | NIC Pesawat Data |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `100` | `fw.nusantara.id` | Router Multi-rumah, Firewall `nftables`, OpenVPN | 2 | 1024MB | 16GB | `vmbr1` (`172.20.0.12`) | `net1`=`vmbr3` (`INT` `.254`), `net2`=`vmbr4` (`DMZ` `.254`), `net3`=`vmbr2` (`WAN` `.254`) |
| `101` | `int-mail.nusantara.id` | DNS Internal (BIND9), OpenLDAP, Root CA, Postfix/Dovecot | 2 | 4096MB | 32GB | `vmbr1` (`172.20.0.11`) | `net1`=`vmbr3` (`INT` `10.0.1.10`) |
| `102` | `web-lb.nusantara.id` | Proksi Terbalik DMZ HAProxy & Terminator TLS | 2 | 1024MB | 16GB | `vmbr1` (`172.20.0.13`) | `net1`=`vmbr4` (`DMZ` `10.0.2.10`) |
| `103` | `web-01.nusantara.id` | Backend Web DMZ Nginx 1 | 1 | 1024MB | 16GB | `vmbr1` (`172.20.0.14`) | `net1`=`vmbr4` (`DMZ` `10.0.2.11`) |
| `104` | `web-02.nusantara.id` | Backend Web DMZ Nginx 2 | 1 | 1024MB | 16GB | `vmbr1` (`172.20.0.15`) | `net1`=`vmbr4` (`DMZ` `10.0.2.12`) |
| `105` | `client.nusantara.id` | Simulasi Klien WAN Eksternal | 1 | 1024MB | 16GB | `vmbr1` (`172.20.0.16`) | `net1`=`vmbr2` (`WAN` `200.200.200.100`) |

---

## D. Mekanisme Internal

### 1. Virtualisasi Perangkat Keras KVM (VMX Root vs. Non-Root)

Ketika QEMU memulai VM dengan `-enable-kvm`, ia akan membuka `/dev/kvm` dan mengeluarkan panggilan sistem `ioctl()`:
1. `KVM_CREATE_VM`: Mengalokasikan konteks VM dan slot memori fisik tamu (`EPT` / Extended Page Tables).
2. `KVM_CREATE_VCPU`: Membuat thread kernel per vCPU.
3. `KVM_RUN`: Transisi CPU fisik dari **VMX Root Mode** (kernel host) ke **VMX Non-Root Mode** (guest kernel/userspace) melalui instruksi `VMLAUNCH`/`VMRESUME`.

Instruksi tamu dijalankan secara asli pada CPU fisik hingga peristiwa istimewa terjadi (misalnya, akses port I/O, MMIO, `HLT`, atau interupsi eksternal). Hal ini memicu **VM Exit** kembali ke KVM. Jika KVM dapat menanganinya di dalam kernel (misalnya, pengatur waktu APIC), maka KVM akan segera melanjutkannya; jika memerlukan perangkat keras yang ditiru (misalnya, penulisan disk virtual), KVM kembali ke thread ruang pengguna QEMU.

### 2. Paravirtualisasi VirtIO & Perangkat TAP

Meniru perangkat keras lama (`e1000` NIC, disk `IDE`) menyebabkan ribuan VM Exit yang mahal per detik. Sebagai gantinya, kami menggunakan **VirtIO** (`virtio-net-pci`, `virtio-scsi-pci`):
- Tamu dan host berbagi **virtqueues** tanpa kunci (buffer cincin di RAM tamu).
- Untuk jaringan, setiap VM NIC didukung pada host Proxmox oleh **perangkat TAP** (`tap100i0`, `tap100i1`, dll.) yang diperbudak ke jembatan Linux (`vmbr1`–`vmbr4`).
- Modul kernel `vhost_net` memproses paket virtqueue secara langsung di ruang kernel host, melewati ruang pengguna QEMU di jalur data.
- Biarkan opsi Proxmox per-NIC `firewall=0` tidak dicentang sehingga `nftables` di dalam `fw.nusantara.id` adalah satu-satunya firewall resmi.

### 3. QCOW2 / LVM-Thin Copy-on-Write & Snapshot

Saat menyimpan disk VM pada penyimpanan direktori LVM-thin (`local-lvm`) atau `qcow2` yang disediakan secara tipis, snapshot mempertahankan status disk pada suatu waktu tanpa menduplikasi seluruh disk:
- **LVM-thin**: Mengalokasikan 64 KB potongan sesuai permintaan; mengambil snapshot akan membekukan tabel pemetaan bongkahan saat ini sebagai asal hanya-baca dan mengarahkan penulisan baru ke bongkahan yang baru dialokasikan.
- **QCOW2**: Menyimpan referensi file pendukung dan tabel pencarian cluster L1/L2; snapshot merekam status VM internal (RAM + perangkat mendaftar jika `vmstate` diaktifkan) dan penunjuk cluster.

---

## E. Arsitektur

```mermaid
flowchart TB
    EXT["Physical LAN / Gateway (192.168.100.1)"]
    subgraph HOST["Proxmox VE Host (Type 1 KVM Hypervisor - 192.168.100.22)"]
        direction TB
        NIC["Physical NIC: enp1s0"]
        subgraph BRIDGES["Linux Bridges (Layer 2 Virtual Switches)"]
            VMBR0["vmbr0: Uplink (192.168.100.22/24)"]
            VMBR1["vmbr1: INT-MGMT (172.20.0.1/24)"]
            VMBR2["vmbr2: NET-WAN (200.200.200.1/24)"]
            VMBR3["vmbr3: NET-INT (10.0.1.0/24 - No Host IP)"]
            VMBR4["vmbr4: NET-DMZ (10.0.2.0/24 - No Host IP)"]
        end

        VM100["VM 100: fw.nusantara.id"]
        VM101["VM 101: int-mail.nusantara.id"]
        VM102["VM 102: web-lb.nusantara.id"]
        VM103["VM 103: web-01.nusantara.id"]
        VM104["VM 104: web-02.nusantara.id"]
        VM105["VM 105: client.nusantara.id"]

        EXT --- NIC --- VMBR0

        VM100 --- VMBR1
        VM100 --- VMBR3
        VM100 --- VMBR4
        VM100 --- VMBR2

        VM101 --- VMBR1
        VM101 --- VMBR3

        VM102 --- VMBR1
        VM102 --- VMBR4

        VM103 --- VMBR1
        VM103 --- VMBR4

        VM104 --- VMBR1
        VM104 --- VMBR4

        VM105 --- VMBR1
        VM105 --- VMBR2
    end
```


---

## F. Primitif Virtualisasi dan Jaringan
Membangun lab multi-tier skala enterprise di Proxmox VE menuntut penguasaan bagaimana Linux mengoordinasikan modul hypervisor dengan fabric jaringan tervirtualisasi:
- **Kernel-based Virtual Machine (`KVM`)**: Modul hypervisor Linux inti (`kvm.ko`). Dengan memanfaatkan ekstensi virtualisasi CPU perangkat keras (`Intel VT-x` atau `AMD-V`), KVM memungkinkan kernel mengeksekusi kode mesin virtual tamu langsung pada kecepatan prosesor asli tanpa interpretasi biner perangkat lunak.
- **Quick Emulator (`QEMU`)**: Proses userspace yang dipasangkan dengan KVM. Saat KVM menjadwalkan instruksi vCPU, QEMU mengemulasikan chipset motherboard, bus PCI, firmware (`BIOS`/`UEFI`), dan perangkat periferal tervirtualisasi, mengekspos soket manajemen untuk orkestrasi.
- **Virtual Machine Manager CLI (`qm`)**: Utilitas CLI otoritatif Proxmox VE untuk mengorkestrasi siklus hidup mesin virtual (`qm create`, `qm set`, `qm start`, `qm snapshot`), yang secara langsung memperbarui file konfigurasi kluster `/etc/pve/qemu-server/<vmid>.conf`.
- **Proxmox API Shell (`pvesh`)**: Antarmuka terminal langsung untuk menanyakan dan mengubah endpoint REST API internal Proxmox (`/nodes/{node}/qemu`, `/storage`), memungkinkan skrip provisioning otomatis tanpa memerlukan panggilan curl HTTP mentah.
- **Bridge Perangkat Lunak In-Kernel (`Linux Bridge` / `vmbr`)**: Instans switching Ethernet Layer 2 yang dibuat oleh driver kernel `bridge.ko`. Setiap `vmbrX` memelihara Forwarding Database (`FDB`) dalam memori, mempelajari alamat MAC sumber dan mengalihkan frame dengan bersih antara uplink fisik dan endpoint mesin virtual.
- **Virtual Network Taps (`TAP Device`)**: Antarmuka jaringan perangkat lunak dinamis (`tap<vmid>i<nic>`) yang dibuat oleh kernel saat VM melakukan boot. Perangkat TAP bertindak sebagai kabel patch Layer 2 tanpa buffer yang mengikat NIC virtual QEMU ke bridge Linux yang ditentukan.
- **Paravirtualized I/O (`VirtIO`)**: Standar industri terbuka untuk perangkat virtual berkinerja tinggi (`virtio-net`, `virtio-scsi`). Dengan menggunakan ring buffer memori bersama antara driver kernel host dan tamu, VirtIO sepenuhnya melewati emulasi register perangkat keras yang lambat.
- **Virtual Machine Identifier (`VMID`)**: Bilangan bulat unik kluster (`100`–`999999999`) yang ditetapkan ke setiap VM. VMID menjadi jangkar untuk nama file konfigurasi, namespace aturan firewall, tag volume disk, dan konvensi penamaan antarmuka TAP.

---

## G. Anatomi Komando

Setiap perintah utama dalam pencapaian ini dianalisis di seluruh **10 Bagian Pedagogi Perintah (A–J)**.

### Perintah 1: `qm` (Manajer Mesin Virtual QEMU/KVM)

#### A. Masalah & Motivasi
Managing six multi-homed VMs with identical VirtIO storage controllers, CPU instruction sets, and exact bridge mappings through a browser UI is slow, error-prone, and non-reproducible. `qm` memberikan kontrol CLI yang deterministik dan dapat dituliskan atas pembuatan VM, lampiran perangkat keras, siklus hidup, dan snapshot.

#### B. Identitas Perintah
- **Biner**: `/usr/sbin/qm` (bagian dari paket `qemu-server` di Proxmox VE).
- **Implementation**: Perl CLI wrapper around `PVE::QemuServer` and the local Proxmox API Unix/REST handlers, writing directly to `/etc/pve/qemu-server/<vmid>.conf` via `pmxcfs` and spawning `qemu-system-x86_64` via `systemd` scopes.
- **Hak Istimewa**: Membutuhkan `root` (atau Proxmox ACL `VM.Allocate`, `VM.Config.*`, `VM.PowerMgmt`).

#### C. Tata Bahasa Sintaksis

```text
qm <subcommand> <vmid> [OPTIONS]
qm create <vmid> [--name <str>] [--memory <MiB>] [--cores <N>] [--cpu <model>]
                 [--scsihw <ctrl>] [--scsi<N> <storage>:<size>[,opt=val...]]
                 [--net<N> <model>,bridge=<vmbr>[,opt=val...]]
                 [--ostype <type>] [--cdrom <volid>] [--boot order=<dev1>;<dev2>]
qm snapshot <vmid> <snapname> [--description <text>] [--vmstate <0|1>]
qm rollback <vmid> <snapname>
```


#### D. Penjelasan Token demi Token
Contoh perintah untuk `fw.nusantara.id` (`VMID 100`):

```bash
qm create 100 --name fw.nusantara.id --memory 1024 --cores 2 --cpu x86-64-v2-AES \
  --scsihw virtio-scsi-single --scsi0 local-lvm:16,iothread=1,discard=on \
  --net0 virtio,bridge=vmbr1 --net1 virtio,bridge=vmbr3 \
  --net2 virtio,bridge=vmbr4 --net3 virtio,bridge=vmbr2 \
  --ostype l26 --cdrom local:iso/debian-12.7.0-amd64-netinst.iso --boot order=scsi0\;ide2
```


| Token / Karakter | Kategori | Arti & Efek Shell/Kernel |
| :--- | :--- | :--- |
| `qm` | Biner | Memanggil `/usr/sbin/qm`. |
| `create` | Sub-perintah | Mengalokasikan konfigurasi VM baru di `/etc/pve/qemu-server/100.conf` dan menyediakan volume penyimpanan. |
| `100` | Arg Posisi | `VMID` unik (`>= 100`). |
| `--name fw.nusantara.id` | Bendera + Tali | Tanda hubung ganda `--` menandai opsi panjang; titik (`.`) adalah karakter metadata literal. |
| `--memory 1024` | Bendera + Int | Mengalokasikan 1024 MiB RAM tamu (`-m 1024` di QEMU, didukung oleh halaman memori anonim host). |
| `--cores 2` | Bendera + Int | Mengekspos 2 inti vCPU (`-smp 2`), membuat 2 thread vCPU KVM. |
| `--cpu x86-64-v2-AES` | Bendera + Tali | Mengekspos fitur x86_64 v2 modern (SSE4.2, POPCNT, AES-NI) untuk akselerasi OpenVPN/TLS. |
| `--scsihw virtio-scsi-single` | Bendera + Tali | Membuat satu pengontrol VirtIO SCSI per disk sehingga `iothread=1` dapat berjalan di thread khusus. |
| `--scsi0 local-lvm:16,iothread=1,discard=on` | Spesifikasi Penyimpanan | `:` memisahkan kumpulan penyimpanan (`local-lvm`) dari ukuran dalam GiB (`16`); `,` memisahkan sub-opsi `key=value` (`discard=on` mengaktifkan TRIM/UNMAP). |
| `--net0 virtio,bridge=vmbr1` | Spesifikasi Jaringan | Melampirkan NIC `0` (`ens18` di tamu) melalui TAP `tap100i0` ke `vmbr1` (`INT-MGMT`). |
| `--net1 ... --net2 ... --net3 ...` | Spesifikasi Jaringan | Peta `ens19`->`vmbr3` (`NET-INT`), `ens20`->`vmbr4` (`NET-DMZ`), `ens21`->`vmbr2` (`NET-WAN`). |
| `--ostype l26` | Bendera + Tali | Memilih default ACPI/timer/VirtIO kernel Linux 2.6–6.x. |
| `--cdrom local:iso/...iso` | Spesifikasi Media | `:` memisahkan penyimpanan (`local`) dari jalur (`iso/...`); `/` adalah pemisah direktori. |
| `--boot order=scsi0\;ide2` | Urutan Booting | `=` menugaskan `order`; `\;` **meloloskan diri dari `;`** dari Bash sehingga Proxmox menerima `scsi0;ide2` literal. |
| `\` (akhir garis) | Kelanjutan Garis | Memberitahu Bash untuk mengabaikan baris baru dan menggabungkan baris berikutnya menjadi satu perintah. |

#### E. Analisis Keputusan Rekayasa
- **Mengapa `virtio` dan bukan `e1000`?**: `e1000` mengemulasi register Intel PCIe yang diatur di ruang pengguna QEMU, memicu VM Exit pada setiap pembaruan deskriptor. Proses `virtio` + `vhost_net` berdering di ruang kernel dengan latensi ~10x lebih rendah.
- **Mengapa `virtio-scsi-single` + `iothread=1` dan bukan `lsi` default?**: Mencegah I/O disk memblokir loop peristiwa utama QEMU.
- **Mengapa keluar dari `\;`?**: Tanpa `\`, Bash membagi perintah di `;`, menjalankan `qm create ... --boot order=scsi0` dan kemudian gagal di `ide2: command not found`. Membungkus dengan tanda kutip tunggal (`'order=scsi0;ide2'`) adalah alternatif yang sama validnya.

#### F. Semantik I/O
- **Stdin**: Tidak ada (konfirmasi interaktif hanya pada perintah destruktif kecuali `--purge` / `--skiplock` digunakan).
- **Stdout**: Pesan status (`Logical volume "vm-100-disk-0" created.`), tabel VM (`qm list`), atau dump konfigurasi (`qm config 100`).
- **Stderr**: Kesalahan validasi (`400 Parameter verification failed`), konflik kunci, atau kesalahan penyimpanan.
- **Efek Samping**: Menulis `/etc/pve/qemu-server/<vmid>.conf`, membuat LV setipis LVM (`pve/vm-<vmid>-disk-0`), dan membuat/menghancurkan antarmuka TAP (`tap<vmid>i<n>`).
- **Kode Keluar**: `0` jika berhasil; `255` (atau bukan nol) pada parameter yang tidak valid, VMID yang ada, atau penyimpanan habis.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
qm config 100
qm status 100
qm snapshot 100 baseline-clean --description "Fresh Debian 12 install" && qm listsnapshot 100
```

Pengamatan yang diharapkan: `qm config 100` menampilkan `net0: virtio=...,bridge=vmbr1` hingga `net3`, dan `qm listsnapshot 100` menampilkan `-> baseline-clean` di atas `-> current`.

#### H. Variasi & Contoh Kontra
- **Perbarui jembatan**: `qm set 103 --net1 virtio,bridge=vmbr4` (memperbarui konfigurasi dan memindahkan perangkat TAP secara langsung jika VM sedang berjalan).
- **Contoh balasan (Kehilangan data)**: Menjalankan `qm rollback 100 baseline-clean` akan membuang semua penulisan disk yang dilakukan *setelah* `baseline-clean` tanpa disuruh.
- **Contoh tandingan (Merusak)**: `qm destroy 100 --purge` menghapus secara permanen konfigurasi VM dan semua volume LVM terkait.

#### I. Verifikasi & Pemecahan Masalah
- Verifikasi konfigurasi: `qm config 100`
- Verifikasi volume LVM: `lvs | grep vm-100`
- Jika `qm start 100` gagal dengan `bridge 'vmbr3' does not exist`: verifikasi `vmbr3` adalah `UP` melalui `ip link show vmbr3` dan `ifreload -a`.

#### J. Penemuan & Transfer
- `man qm`, `qm help create`, `qm help set`
- Alat terkait: `pct` (wadah LXC di Proxmox), `virsh` (libvirt/KVM di RHEL/Debian tanpa Proxmox).

---

### Perintah 2: `pvesh` (Proxmox VE REST API Shell)

#### A. Masalah & Motivasi
Beberapa operasi Proxmox—seperti menanyakan sumber daya seluruh klaster di JSON, memeriksa antarmuka jaringan node melalui API Proxmox, atau membuat skrip pemeriksaan status massal—diekspos secara seragam melalui Proxmox REST API (`/api2/json/...`) daripada wrapper CLI individual seperti `qm`. `pvesh` memungkinkan para insinyur memanggil dan men-debug REST API yang tepat dari shell.

#### B. Identitas Perintah
- **Biner**: `/usr/bin/pvesh` (bagian dari paket `pve-manager`).
- **Mekanisme**: Terhubung ke `pvedaemon` / `PVE::API2` secara lokal melalui pengiriman Unix/Perl tanpa memerlukan token HTTP saat dijalankan sebagai `root`.

#### C. Tata Bahasa Sintaksis

```text
pvesh <get|set|create|delete|ls> <api_path> [--option value ...] [--output-format json|json-pretty|text]
```


#### D. Penjelasan Token demi Token

```bash
pvesh get /nodes/$(hostname)/qemu --output-format json-pretty
```


| Token / Karakter | Kategori | Arti & Efek |
| :--- | :--- | :--- |
| `pvesh` | Biner | Memanggil shell API Proxmox. |
| `get` | Kata Kerja Metode HTTP | Memetakan ke HTTP `GET` (kueri hanya baca). Kata kerja lainnya: `set` (`PUT`), `create` (`POST`), `delete` (`DELETE`). |
| `/nodes/$(hostname)/qemu` | Jalur Titik Akhir API | `/` memisahkan hierarki sumber daya REST. `$(hostname)` adalah substitusi perintah Bash yang memasukkan nama node Proxmox secara dinamis. |
| `--output-format json-pretty` | Opsi Global | Memformat respons API sebagai JSON yang dapat dibaca manusia (defaultnya adalah tabel ASCII `text`). |

#### E. Analisis Keputusan Rekayasa
- **Kapan menggunakan `pvesh` vs. `qm`**: Gunakan `qm` untuk operasi VM tunggal yang cepat; gunakan `pvesh` saat mengotomatiskan seluruh node, berintegrasi dengan `jq` (`--output-format json`), atau memverifikasi apa yang sebenarnya dilihat oleh UI Web Proxmox (karena UI Web memanggil titik akhir `/api2/json/` yang sama persis).

#### F. Semantik I/O
- **Stdout**: Tabel ASCII yang diformat (`text`) atau JSON (`json` / `json-pretty`) dari objek pengembalian API.
- **Stderr**: Kode kesalahan API gaya HTTP (`400 Bad Request`, `403 Permission check failed`, `501 Not Implemented`).
- **Kode Keluar**: `0` pada HTTP 2xx berhasil; `255` (bukan nol) pada API atau kesalahan parameter.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
pvesh get /nodes/$(hostname)/network --output-format json | grep -E '"iface"|"cidr"|"bridge_ports"'
```

Diharapkan: Menampilkan `vmbr0` (`192.168.100.22/24` atau format warisan `address 192.168.100.22` dengan `netmask 255.255.255.0`), `vmbr1` (`172.20.0.1/24`), `vmbr2` (`200.200.200.1/24`), `vmbr3`, dan `vmbr4`.

#### H. Variasi & Contoh Kontra
- **Jelajahi pohon API**: `pvesh ls /nodes/$(hostname)` mencantumkan titik akhir anak yang tersedia.
- **Contoh tandingan**: Memanggil tahapan `pvesh set /nodes/$(hostname)/network/vmbr3 ...` sambil menunggu perubahan di `/etc/network/interfaces.new` daripada langsung menerapkannya; Anda selanjutnya harus menjalankan `pvesh set /nodes/$(hostname)/network` (PUT) atau `ifreload -a`.

#### I. Verifikasi & Pemecahan Masalah
- Pastikan `pvedaemon` sedang berjalan: `systemctl status pvedaemon`.
- Jika `pvesh` mengembalikan `400`: jalankan `pvesh usage <path>` untuk memeriksa parameter skema yang diperlukan.

#### J. Penemuan & Transfer
-`man pvesh`, `pvesh usage /nodes/{node}/qemu`
- Transfer langsung ke panggilan `curl` eksternal / Kemungkinan `uri` terhadap `https://192.168.100.22:8006/api2/json/...`.

---

### Perintah 3: `bridge` (Inspeksi Jembatan Lapisan 2 `iproute2`)

#### A. Masalah & Motivasi
Ketika VM tidak dapat menjangkau peer atau gateway-nya, `qm config` Proxmox hanya memberi tahu Anda apa yang *harus* dikonfigurasi—bukan apakah switch `bridge.ko` kernel benar-benar memiliki port TAP yang diperbudak dalam status `FORWARDING` atau telah mempelajari alamat MAC tamu. `bridge` menanyakan tabel Netlink Layer 2 kernel Linux secara langsung.

#### B. Identitas Perintah
- **Biner**: `/usr/sbin/bridge` (bagian dari paket `iproute2` di Debian/Proxmox dan RHEL).
- **Mekanisme**: Mengirim pesan `AF_NETLINK` (`NETLINK_ROUTE`: `RTM_GETLINK`, `RTM_GETNEIGH` dengan `AF_BRIDGE`) ke kernel.

#### C. Tata Bahasa Sintaksis

```text
bridge [OPTIONS] { link | fdb | mdb | vlan } { show | add | del | set } [dev DEV] [br BRDEV]
```


#### D. Penjelasan Token demi Token

```bash
bridge -color link show && bridge fdb show br vmbr4
```


| Token / Karakter | Kategori | Arti & Efek Kernel |
| :--- | :--- | :--- |
| `bridge` | Biner | `/usr/sbin/bridge` (`iproute2`). |
| `-color` | Pilihan | Mewarnai status antarmuka (`UP` hijau, `DOWN` merah) pada TTY. |
| `link show` | Objek + Aksi | Kueri atribut tautan `AF_BRIDGE`: menunjukkan setiap port yang diperbudak (`enp1s0`, `tap100i0`), `master <vmbr>`-nya, dan port STP `state` (`forwarding`, `blocking`, `disabled`). |
| `&&` | Operator Cangkang | Jalankan perintah kedua hanya jika perintah pertama keluar dari `0`. |
| `fdb show br vmbr4` | Objek + Filter | Kueri Database Penerusan kernel (tabel MAC) difilter untuk menjembatani `vmbr4` (`NET-DMZ`). |

#### E. Analisis Keputusan Rekayasa
- **Mengapa `bridge` dan bukan `brctl`?**: `brctl` (`bridge-utils`) menggunakan panggilan `ioctl`/`sysfs` yang tidak digunakan lagi dan dihapus/tidak dipelihara di Debian/RHEL modern. `bridge` menggunakan Netlink, mendukung jembatan sadar VLAN (`bridge vlan show`), dan mengekspos status STP per port dan pengatur waktu penuaan FDB.

#### F. Semantik I/O
- **Stdout**: Daftar port (`2: enp1s0: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 master vmbr0 state forwarding ...`) dan entri FDB MAC (`52:54:00:xx:xx:xx dev tap103i1 master vmbr4`).
- **Stderr**: Kesalahan Netlink jika jembatan/perangkat tidak ada (`Device "vmbr9" does not exist.`).
- **Kode Keluar**: `0` jika berhasil; `1` atau `255` pada argumen tidak valid/perangkat hilang.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
bridge link show | grep tap100
```

Diharapkan: Empat jalur TAP (`tap100i0` `master vmbr1`, `tap100i1` `master vmbr3`, `tap100i2` `master vmbr4`, `tap100i3` `master vmbr2`), semuanya dalam `state forwarding`.

#### H. Variasi & Contoh Kontra
- **Periksa pemfilteran VLAN**: `bridge vlan show` (memverifikasi PVID yang tidak diberi tag/ditandai jika `bridge-vlan-aware yes` pernah diaktifkan).
- **Contoh tandingan**: Menjalankan `bridge fdb show` *tanpa* `br <vmbr>` membuang entri FDB di semua bridge dan NIC fisik, membuatnya mudah untuk salah membaca switch mana yang mempelajari MAC.

#### I. Verifikasi & Pemecahan Masalah
- Jika port TAP menunjukkan `state disabled` atau `NO-CARRIER`: periksa `link_down=1` di `qm config <vmid>` atau status NIC tamu.
- Jika MAC tamu hilang dari `bridge fdb show br vmbr4`: tamu belum mengirimkan frame apa pun (atau NIC-nya terpasang ke jembatan yang salah).

#### J. Penemuan & Transfer
- `man bridge`, `bridge help`
- Identik di Debian, Ubuntu, dan RHEL/Rocky Linux.

---

## H. Anatomi Konfigurasi

### 1. Konfigurasi Jaringan Host Proxmox: `/etc/network/interfaces`

#### Anatomi Tingkat Karakter
`ifupdown2` mem-parsing `/etc/network/interfaces` baris demi baris menggunakan bait berbasis lekukan:

```text
auto lo
iface lo inet loopback

iface enp1s0 inet manual

auto vmbr0
iface vmbr0 inet static
    address 192.168.100.22/24
    gateway 192.168.100.1
    bridge-ports enp1s0
    bridge-stp off
    bridge-fd 0
# Host Uplink: Physical NIC enp1s0, Proxmox Web UI (:8006) & SSH

auto vmbr1
iface vmbr1 inet manual
    # wait: vmbr1 has host IP 172.20.0.1/24 -> use static!
```

Mari kita tulis konfigurasi valid yang tepat:

```text
auto lo
iface lo inet loopback

iface enp1s0 inet manual

auto vmbr0
iface vmbr0 inet static
    address 192.168.100.22/24
    gateway 192.168.100.1
    bridge-ports enp1s0
    bridge-stp off
    bridge-fd 0
# Host Uplink (enp1s0): Proxmox Web UI (:8006), host SSH, upstream lab access

auto vmbr1
iface vmbr1 inet static
    address 172.20.0.1/24
    bridge-ports none
    bridge-stp off
    bridge-fd 0
# INT-MGMT: Out-of-band VM management & TCP 9000 assessment (VMs .11-.16)

auto vmbr2
iface vmbr2 inet static
    address 200.200.200.1/24
    bridge-ports none
    bridge-stp off
    bridge-fd 0
# NET-WAN: Simulated external WAN (fw .254, client .100)

auto vmbr3
iface vmbr3 inet manual
    bridge-ports none
    bridge-stp off
    bridge-fd 0
# NET-INT: Internal corporate LAN 10.0.1.0/24 (no host IP; fw .254, int-mail .10)

auto vmbr4
iface vmbr4 inet manual
    bridge-ports none
    bridge-stp off
    bridge-fd 0
# NET-DMZ: Demilitarized zone 10.0.2.0/24 (no host IP; fw .254, web-lb .10, web-01 .11, web-02 .12)
```


| Karakter / Token | Peran Leksikal | Aturan & Jebakan yang Tepat |
| :--- | :--- | :--- |
| `#` | Komentar | Harus muncul di awal baris (atau setelah spasi); semuanya ke `\n` diabaikan. |
| Spasi terdepan (4 spasi atau `\t`) | Kelanjutan Stanza | Baris yang menjorok ke dalam adalah milik bait `iface` tepat sebelum itu. Menghapus indentasi akan merusak penguraian! |
| `/` di `192.168.100.22/24` atau format warisan `address 192.168.100.22` dengan `netmask 255.255.255.0` | Pembatas CIDR | Memisahkan alamat IPv4 32-bit dari panjang awalan (`24`). |
| `-` di `bridge-ports` | Tanda Hubung Kunci | `ifupdown2` menormalkan `bridge-ports` dan `bridge_ports` secara identik, tetapi `bridge-*` yang diberi tanda penghubung adalah standar Proxmox VE. |
| Tidak ada `;` atau `{}` | Tata Bahasa Berorientasi Garis | Tidak seperti BIND9 atau `nftables`, `interfaces(5)` menggunakan baris baru dan indentasi—menambahkan `;` menyebabkan kesalahan sintaksis. |

#### Anatomi Tingkat Semantik
- **Parser Lifecycle**: Saat boot (`networking.service`) atau pada `ifreload -a`, `ifupdown2` membuat grafik ketergantungan antarmuka, menampilkan port fisik (`enp1s0`), membuat perangkat jembatan (`vmbr0`–`vmbr4`), memperbudak port, dan mengonfigurasi IPv4/rute melalui Netlink.
- **Cakupan & Prioritas**: `auto <iface>` tingkat atas mendaftarkan antarmuka untuk pengaktifan otomatis; arahan yang menjorok ke bawah `iface <name> inet <method>` hanya berlaku untuk antarmuka itu. Jika `source /etc/network/interfaces.d/*` ada, file drop-in digabungkan; bait `iface` duplikat untuk antarmuka yang sama digabungkan atau diganti secara berurutan (jangan pernah menentukan dua baris `gateway` di seluruh bait!).
- **`static` vs. `manual`**: `static` menetapkan IP Lapisan 3 (`vmbr0`, `vmbr1`, `vmbr2`); `manual` menghadirkan antarmuka jembatan Layer 2 `UP` dengan **zero** Layer 3 IP pada host Proxmox (`vmbr3`, `vmbr4`).
- **Validasi & Efek Runtime**: Selalu jalankan `ifreload -a --dry-run` sebelum `ifreload -a`. Tidak seperti `systemctl restart networking`, `ifreload -a` menghitung perbedaan dan hanya menerapkan stanza yang diubah tanpa menghapus sesi SSH aktif di `vmbr0`.
- **Keamanan**: Menjaga `vmbr3` (`NET-INT`) dan `vmbr4` (`NET-DMZ`) IP-less mencegah hypervisor menjadi router yang tidak diinginkan antar zona internal.

##### Bedah Rekayasa Petunjuk demi Petunjuk (`/etc/network/interfaces`)

1. **`auto <interface>`**
   - **Apa yang dikontrol:** Menandai antarmuka jaringan agar diaktifkan secara otomatis saat boot sistem atau saat perintah `ifup -a` / `ifreload -a` dijalankan.
   - **Nilai yang diterima:** Nama antarmuka (misal `lo`, `vmbr0`, `vmbr1`).
   - **Perilaku bawaan:** Antarmuka tanpa `auto` atau `allow-hotplug` akan tetap mati kecuali diaktifkan secara eksplisit (`ifup vmbr1`).
   - **Mengapa ini penting:** Di Proxmox, semua jembatan virtual (`vmbr0` hingga `vmbr4`) wajib memiliki `auto vmbrX`. Jika terlewat, mesin virtual yang tersambung ke jembatan tersebut akan menyala di dalam switch virtual yang terputus tanpa konektivitas link fisik!

2. **`iface <interface> inet <method>`**
   - **Apa yang dikontrol:** Mendeklarasikan keluarga alamat (`inet` untuk IPv4, `inet6` untuk IPv6) dan metode konfigurasinya.
   - **Metode yang diterima:** `static` (penetapan IP manual), `manual` (menaikkan link Layer 2 tanpa menetapkan IP Layer 3), `dhcp` (meminta IP dari server DHCP), `loopback`.
   - **Mengapa `manual` pada `vmbr3` dan `vmbr4`:** `vmbr3` (`NET-INT` `10.0.1.0/24`) dan `vmbr4` (`NET-DMZ` `10.0.2.0/24`) adalah broadcast domain internal. Host hypervisor Proxmox **tidak boleh menjadi host IP** di zona-zona ini. Dengan `inet manual`, kernel Linux membuat switch bridge Layer 2 yang aktif (`UP`), memungkinkan perangkat tap VM saling berbicara, sementara OS host tidak memiliki alamat IP di subnet tersebut.
   - **Bahaya Kebocoran Routing:** Jika Anda tidak sengaja memberi IP host `10.0.1.1` pada `vmbr3` dan `10.0.2.1` pada `vmbr4`, kernel hypervisor akan merutekan paket langsung antara INT dan DMZ, sepenuhnya melewati firewall `fw.nusantara.id`! `manual` mencegah kebocoran berbahaya ini.

3. **`address <ip>/<cidr>`**
   - **Apa yang dikontrol:** Menetapkan alamat IPv4 utama dan subnet mask ke antarmuka.
   - **Nilai yang diterima:** Notasi CIDR (misal `192.168.100.22/24` atau format warisan `address 192.168.100.22` dengan `netmask 255.255.255.0`).
   - **Mengapa alamat-alamat ini:**
     - `vmbr0`: `192.168.100.22/24` atau format warisan `address 192.168.100.22` dengan `netmask 255.255.255.0` — Uplink manajemen lab fisik.
     - `vmbr1`: `172.20.0.1/24` — Jangkar host untuk manajemen out-of-band VM dan penilaian otomatis pada TCP 9000.
     - `vmbr2`: `200.200.200.1/24` — Jangkar host pada WAN simulasi, memungkinkan skrip penilaian menjangkau `fw` (`200.200.200.254`) dan `client` (`200.200.200.100`).

4. **`gateway <ip>`**
   - **Apa yang dikontrol:** Memasang default gateway (`0.0.0.0/0 via <ip>`) di tabel routing `main` milik kernel host.
   - **Nilai yang diterima:** Alamat IPv4 sah yang dapat dijangkau langsung di dalam subnet antarmuka tersebut.
   - **JEBAKAN FATAL DUAL-GATEWAY:** Tabel routing Linux hanya mendukung **satu default gateway aktif**. Jika Anda menulis `gateway` di `vmbr0` (`192.168.100.1`) dan juga di `vmbr1` (`172.20.0.1`), kernel akan menimpa rute default atau menyebabkan konflik, memutus akses SSH dan Web UI dari jaringan fisik! Pada topologi kita, **hanya `vmbr0` yang memiliki `gateway`**.

5. **`bridge-ports <physical-nic | none>`**
   - **Apa yang dikontrol:** Menjadikan kartu jaringan fisik sebagai slave di dalam software bridge.
   - **Nilai yang diterima:** Nama interface fisik (`enp1s0`), daftar interface, atau `none`.
   - **Mekanisme:** Saat diatur ke `enp1s0`, frame Ethernet fisik dialihkan langsung ke `vmbr0`. Saat diatur ke `none`, bridge bertindak sebagai switch internal virtual murni di dalam memori host.

6. **`bridge-stp off` dan `bridge-fd 0`**
   - **Apa yang dikontrol:** Spanning Tree Protocol (STP) dan Forward Delay.
   - **Nilai yang diterima:** `stp on|off`, `fd <seconds>` (atau `fd <detik>`).
   - **Alasan setelan ini:** Pada hypervisor tunggal dengan bridge virtual terisolasi, perulangan fisik Layer 2 tidak mungkin terjadi. Mematikan STP (`stp off`) menghentikan pembuatan paket BPDU yang tidak perlu. Menyetel `bridge-fd 0` mematikan penundaan 15 detik, memungkinkan antarmuka VM langsung melewatkan paket begitu dinyalakan.

---

#### Variasi Konfigurasi yang Bermakna & Dampak Operasionalnya

1. **Variasi A: Menambahkan bridge pengujian terisolasi (`vmbr5`)**
   - **Konfigurasi:** Tambahkan bait `auto vmbr5` dengan `iface vmbr5 inet manual` dan `bridge-ports none`. Jalankan `ifreload -a`.
   - **Pengujian operasional:** Jalankan `ip link show vmbr5` dan `brctl show vmbr5`.
   - **Hasil:** Switch Layer 2 terisolasi baru dibuat seketika tanpa perlu merestart host atau mengganggu VM yang sedang berjalan.

2. **Variasi B: Menghubungkan NIC fisik kedua ke DMZ**
   - **Konfigurasi:** Ubah `bridge-ports none` pada `vmbr4` menjadi `bridge-ports enp2s0`.
   - **Hasil:** Server fisik atau perangkat keras yang dicolokkan ke port `enp2s0` kini dapat berkomunikasi langsung dengan VM DMZ (`web-lb`, `web-01`, `web-02`) secepat kabel.

---

#### Kesalahan Konfigurasi Representatif dan Diagnosis Runtime

| Cuplikan Konfigurasi Rusak | Jenis Kegagalan Persis | Gejala Diagnostik / Pesan Galat yang Teramati | Akar Masalah & Perbaikan Tepat |
| :--- | :--- | :--- | :--- |
| `gateway 172.20.0.1` di dalam `iface vmbr1` | Tabrakan Routing | Host kehilangan akses internet fisik; `ip route` menampilkan rute `default` bertabrakan via `172.20.0.1`. | Terdapat banyak default gateway di Linux. Solusi: Hapus `gateway` dari `vmbr1`; sisakan hanya satu gateway di uplink `vmbr0`. |
| `bridge-ports enp1s0` hilang pada `vmbr0` | Isolasi Jaringan Total | Web UI Proxmox (`:8006`) dan SSH tidak dapat dijangkau dari jaringan fisik. | Bridge tidak memiliki slave perangkat fisik. Solusi: Tambahkan `bridge-ports enp1s0` di bawah `vmbr0`. |
| `address 10.0.1.1/24` pada `vmbr3` | Kebocoran Keamanan & Bypass Routing | Kernel hypervisor merutekan paket langsung antara INT dan DMZ, melewati `fw.nusantara.id`. | Host diberi IP di zona yang seharusnya terisolasi. Solusi: Ubah `iface vmbr3 inet static` menjadi `inet manual` dan hapus baris `address`. |
| Indentasi hilang sebelum `address` | Galat Sintaks / Parser | `ifreload -a` melaporkan `syntax error: address outside stanza`. | `ifupdown2` mewajibkan indentasi (4 spasi) untuk opsi milik suatu `iface`. Solusi: Beri indentasi pada seluruh arahan bait. |

### 2. Konfigurasi Perangkat Keras VM: `/etc/pve/qemu-server/100.conf`

#### Anatomi Tingkat Karakter

```ini
boot: order=scsi0;ide2
cores: 2
cpu: x86-64-v2-AES
memory: 1024
name: fw.nusantara.id
net0: virtio=BC:24:11:AA:BB:01,bridge=vmbr1
net1: virtio=BC:24:11:AA:BB:02,bridge=vmbr3
net2: virtio=BC:24:11:AA:BB:03,bridge=vmbr4
net3: virtio=BC:24:11:AA:BB:04,bridge=vmbr2
ostype: l26
scsi0: local-lvm:vm-100-disk-0,discard=on,iothread=1,size=16G
scsihw: virtio-scsi-single

[baseline-clean]
# Fresh Debian 12 install
parent:
snaptime: 1732870000
```


| Karakter / Token | Peran Leksikal | Arti |
| :--- | :--- | :--- |
| `:` (online pertama) | Pemisah Nilai-Kunci | Memisahkan properti VM tingkat atas (`net0`, `scsi0`) dari nilainya. |
| `:` (di dalam `scsi0`) | Pembatas Volume Penyimpanan | Pisahkan ID penyimpanan Proxmox (`local-lvm`) dari nama volume (`vm-100-disk-0`). |
| `,` | Pembatas Sub-opsi | Memisahkan atribut `key=value` dalam satu lini perangkat keras. |
| `=` | Penugasan Sub-opsi | Mengikat `bridge=vmbr1`, `iothread=1`, `order=scsi0;ide2`. |
| `;` | Pembatas Daftar | Memisahkan perangkat boot yang dipesan di dalam `order=...` (aman di dalam file, hanya perlu keluar di Bash). |
| `[snapname]` | Tajuk Bagian | Memulai blok konfigurasi snapshot beku yang ditambahkan ke file `.conf` yang sama. |
| `#` | Komentar | Komentar metadata (seperti deskripsi snapshot). |

#### Anatomi Tingkat Semantik
- **Penyimpanan & Sinkronisasi**: `/etc/pve` dipasang oleh `pmxcfs` (Proxmox Cluster File System), sistem file FUSE yang didukung oleh SQLite (`/var/lib/pve-cluster/config.db`). Penulisan bersifat atomik dan direplikasi di seluruh node cluster.
- **Cakupan & Prioritas**: Baris tingkat atas (sebelum bagian `[snapshot]`) menentukan perangkat keras VM yang aktif/tertunda. Garis di bawah `[snapname]` adalah catatan sejarah yang hanya digunakan selama `qm rollback`.
- **Runtime Effect**: Perubahan pada jembatan `net*` dapat diterapkan secara langsung; perubahan pada `memory`, `cores`, atau `cpu` dipentaskan sebagai `[PENDING]` hingga cold stop/start berikutnya (`qm stop && qm start`).
- **Keamanan**: `firewall=1` dihilangkan pada `net*` sehingga `pve-firewall` tidak memasukkan jembatan host `fwbr` yang tersembunyi; `fw.nusantara.id` tetap menjadi satu-satunya titik penegakan kebijakan L3/L4.

---

## I. Implementasi Terpandu

### Pelajaran 1: Verifikasi Virtualisasi Perangkat Keras & Modul Kernel

1. **Memahami**: KVM tidak dapat mengakselerasi VM tanpa tanda virtualisasi CPU (`vmx` untuk Intel, `svm` untuk AMD) dan memuat modul kernel.
2. **Periksa**:
   ```bash
   egrep -c '(vmx|svm)' /proc/cpuinfo
   lsmod | grep kvm
   ```
3. **Amati**: Jumlah CPU bukan nol dan `kvm_intel` atau `kvm_amd` dimuat di atas `kvm`.
4. **Verifikasi**: `ls -l /dev/kvm` menunjukkan perangkat karakter `crw-rw---- 1 root kvm 10, 232`.

### Pelajaran 2: Konfigurasikan Linux Bridge (`vmbr0`–`vmbr4`)

1. **Memahami**: `vmbr0` menjembatani `enp1s0` fisik (`192.168.100.22/24` atau format warisan `address 192.168.100.22` dengan `netmask 255.255.255.0`, GW `192.168.100.1`), `vmbr1` (`INT-MGMT`, `172.20.0.1/24`) dan `vmbr2` (`NET-WAN`, `200.200.200.1/24`) menyediakan manajemen yang dapat dijangkau host/jangkar WAN, sementara `vmbr3` (`NET-INT`) dan `vmbr4` (`NET-DMZ`) tetap menjadi switch Layer 2 tanpa IP.
2. **Implementasikan**: Cadangkan `/etc/network/interfaces` (`cp /etc/network/interfaces /etc/network/interfaces.bak`), tulis konfigurasi dari Bagian H.1, dan uji sebelum menerapkan:
   ```bash
   ifreload -a --dry-run
   ifreload -a
   ```
3. **Amati & Verifikasi**:
   ```bash
   bridge link show
   ip -br addr show type bridge
   ```
   Konfirmasikan:
   -`vmbr0`: `192.168.100.22/24` atau format warisan `address 192.168.100.22` dengan `netmask 255.255.255.0` (`UP`)
   -`vmbr1`: `172.20.0.1/24` (`UP`)
   -`vmbr2`: `200.200.200.1/24` (`UP`)
   - `vmbr3` dan `vmbr4`: `UP` dengan alamat IPv4 **tanpa**.

### Pelajaran 3: Menyediakan Keenam VM (`100`–`105`)

1. **Memahami**: Setiap VM menerima `vmbr1` (`INT-MGMT`) sebagai `net0` (`ens18`) dan jembatan bidang data yang ditetapkan sebagai `net1`+ (`ens19`+).
2. **Implementasi**: Jalankan `qm create` untuk VM `100` (`fw.nusantara.id` — ditunjukkan di Bagian G.1) dan VM `101`–`105`:
   ```bash
   #VM 101: int-mail.nusantara.id (INT-MGMT + NET-INT)
   qm create 101 --name int-mail.nusantara.id --memory 4096 --cores 2 --cpu x86-64-v2-AES \
     --scsihw virtio-scsi-single --scsi0 local-lvm:32,iothread=1,discard=on \
     --net0 virtio,bridge=vmbr1 --net1 virtio,bridge=vmbr3 \
     --ostype l26 --cdrom local:iso/debian-12.7.0-amd64-netinst.iso --boot order=scsi0\;ide2

   #VM 102: web-lb.nusantara.id (INT-MGMT + NET-DMZ)
   qm create 102 --name web-lb.nusantara.id --memory 1024 --cores 2 --cpu x86-64-v2-AES \
     --scsihw virtio-scsi-single --scsi0 local-lvm:16,iothread=1,discard=on \
     --net0 virtio,bridge=vmbr1 --net1 virtio,bridge=vmbr4 \
     --ostype l26 --cdrom local:iso/debian-12.7.0-amd64-netinst.iso --boot order=scsi0\;ide2

   #VM 103: web-01.nusantara.id (INT-MGMT+NET-DMZ)
   qm create 103 --name web-01.nusantara.id --memory 1024 --cores 1 --cpu x86-64-v2-AES \
     --scsihw virtio-scsi-single --scsi0 local-lvm:16,iothread=1,discard=on \
     --net0 virtio,bridge=vmbr1 --net1 virtio,bridge=vmbr4 \
     --ostype l26 --cdrom local:iso/debian-12.7.0-amd64-netinst.iso --boot order=scsi0\;ide2

#VM 104: web-02.nusantara.id (INT-MGMT + NET-DMZ)
   qm create 104 --name web-02.nusantara.id --memory 1024 --cores 1 --cpu x86-64-v2-AES \
     --scsihw virtio-scsi-single --scsi0 local-lvm:16,iothread=1,discard=on \
     --net0 virtio,bridge=vmbr1 --net1 virtio,bridge=vmbr4 \
     --ostype l26 --cdrom local:iso/debian-12.7.0-amd64-netinst.iso --boot order=scsi0\;ide2

   #VM 105: client.nusantara.id (INT-MGMT+NET-WAN)
   qm create 105 --name client.nusantara.id --memory 1024 --cores 1 --cpu x86-64-v2-AES \
     --scsihw virtio-scsi-single --scsi0 local-lvm:16,iothread=1,discard=on \
     --net0 virtio,bridge=vmbr1 --net1 virtio,bridge=vmbr2 \
     --ostype l26 --cdrom local:iso/debian-12.7.0-amd64-netinst.iso --boot order=scsi0\;ide2
   ```
3. **Instal Debian 12**: Mulai setiap VM (`qm start 100`, dll.) dan instal Debian 12 Bookworm melalui konsol dengan:
   - Partisi terpandu (`ext4` di `/dev/sda1`), tanpa lingkungan desktop (hanya **server SSH** dan **utilitas sistem standar**).
   - Keluarkan ISO setelah instalasi (`qm set <vmid> --ide2 none,media=cdrom`).
4. **Foto**:
   ```bash
   for id in 100 101 102 103 104 105; do
     qm snapshot "$id" baseline-clean --description "Fresh Debian 12 Bookworm"
   done
   ```

---

## J. Verifikasi

Jalankan di host Proxmox VE:

```bash
qm list
ip -br addr show type bridge
bridge link show
for id in 100 101 102 103 104 105; do echo "=== VM $id ==="; qm listsnapshot "$id"; done
```


**Diharapkan**:
- Semua 6 VM (`100`–`105`) menunjukkan status `running`.
- `vmbr0` (`192.168.100.22/24` atau format warisan `address 192.168.100.22` dengan `netmask 255.255.255.0`), `vmbr1` (`172.20.0.1/24`), `vmbr2` (`200.200.200.1/24`), `vmbr3` (tanpa IP), `vmbr4` (tanpa IP) semuanya `UP`.
- `bridge link show` mengonfirmasi:
  - `tap100i0`..`tap105i0` -> `master vmbr1` (`INT-MGMT`)
  - `tap100i1`, `tap101i1` -> `master vmbr3` (`NET-INT`)
  - `tap100i2`, `tap102i1`, `tap103i1`, `tap104i1` -> `master vmbr4` (`NET-DMZ`)
  - `tap100i3`, `tap105i1` -> `master vmbr2` (`NET-WAN`)
- Setiap VM memiliki snapshot `baseline-clean`.

---

## K. Injeksi Kegagalan

1. **Kesalahan 1 (Kesalahan Konfigurasi Jembatan)**: Pindahkan `web-01.nusantara.id` (`103`) `net1` ke `vmbr3` (`NET-INT`) alih-alih `vmbr4` (`NET-DMZ`) melalui `qm set 103 --net1 virtio,bridge=vmbr3`. Amati dengan `bridge link show` dan `bridge fdb show br vmbr4` bagaimana `web-01` kehilangan kedekatan Lapisan 2 DMZ ke `web-lb` (`102`).
2. **Kesalahan 2 (Tautan Bawah)**: Setel `link_down=1` pada `fw` (`100`) `net2` (`qm set 100 --net2 virtio,bridge=vmbr4,link_down=1`) untuk menyimulasikan kabel patch DMZ yang dicabut.

---

## L. Pemecahan Masalah

Ikuti metode diagnostik 10 langkah ketika VM gagal melakukan booting atau tidak memiliki konektivitas jaringan:
1. **Tentukan gejala**: Kesalahan sebenarnya atau segmen yang tidak dapat dijangkau.
2. **Periksa status VM**: `qm status <vmid>` dan `qm config <vmid>`.
3. **Periksa log hypervisor**: `journalctl -u pve-qemu -u networking -n 50`.
4. **Verifikasi KVM/CPU**: `lsmod | grep kvm` dan `free -h` (pemeriksaan host OOM killer).
5. **Verifikasi penyimpanan**: `lvs` / `pvesm status` (kolam tipis penuh?).
6. **Periksa jembatan host**: `ip -br link show type bridge` dan `ip -br addr show type bridge`.
7. **Periksa lampiran TAP**: `bridge link show | grep tap<vmid>`.
8. **Periksa status tautan**: Pastikan `link_down=1` tidak disetel di `/etc/pve/qemu-server/<vmid>.conf`.
9. **Uji pembelajaran MAC Lapisan 2**: `bridge fdb show br vmbr4` untuk memverifikasi MAC tamu telah dipelajari.
10. **Terapkan perbaikan & verifikasi**: Konfigurasi/jembatan yang benar, verifikasi `qm start` atau `bridge link show`, dan dokumentasikan akar permasalahan.

---

## M. Periksa Pengetahuan

1. **Level 1 (Ingat)**: Modul kernel apa yang mengubah Linux menjadi hypervisor Tipe 1, dan biner ruang pengguna apa yang mengemulasi perangkat keras VM?
   - *Jawaban*: `kvm.ko` (plus `kvm_intel.ko`/`kvm_amd.ko`) di ruang kernel; `qemu-system-x86_64` di ruang pengguna.
2. **Level 2 (Pemahaman)**: Mengapa `vmbr3` (`NET-INT`) dan `vmbr4` (`NET-DMZ`) harus menggunakan `inet manual` tanpa alamat IP pada host Proxmox?
   - *Jawab*: Menetapkan IP host ke `NET-INT` dan `NET-DMZ` mengekspos hypervisor langsung ke zona internal dan memungkinkan kernel host merutekan keduanya jika `ip_forward` diaktifkan, melewati `fw.nusantara.id`.
3. **Level 3 (Aplikasi)**: Mengapa `--boot order=scsi0\;ide2` memerlukan garis miring terbalik sebelum `;` di Bash?
   - *Jawaban*: `;` yang tidak lolos adalah pemisah perintah Bash; menghindarinya meneruskan `;` literal ke `qm`.
4. **Level 4 (Analisis)**: `web-lb` (`102`) mengalami I/O disk yang lamban dan penggunaan CPU yang tinggi di `qemu-system-x86_64`. Opsi `--scsihw` dan disk mana yang memitigasi hal ini, dan mengapa?
   - *Jawaban*: `--scsihw virtio-scsi-single` dengan `iothread=1`, yang memindahkan pemrosesan cincin VirtIO dari loop peristiwa QEMU utama ke thread terjadwal kernel khusus per disk.
5. **Level 5 (Evaluasi)**: Mengapa pengaturan Proxmox per-NIC `firewall=0` harus tetap dinonaktifkan di `fw`, `int-mail`, `web-*`, dan `client`?
   - *Jawaban*: Mengaktifkan `pve-firewall` tingkat host Proxmox akan membuat jembatan `fwbr` tersembunyi dan menghosting aturan `iptables`/`nftables` yang dapat secara diam-diam menghentikan lalu lintas antar-zona sebelum mencapai `fw.nusantara.id`.

---

## N. Tantangan Praktis

Tanpa menggunakan UI Web Proxmox:
1. Buat VM pengujian sementara (`VMID 199`, RAM 512 MB, disk 4 GB) yang terpasang ke `vmbr1` (`INT-MGMT`).
2. Ambil snapshot bernama `pre-break`, masukkan perubahan disk/konfigurasi yang rusak, verifikasi kegagalannya, dan pulihkan `pre-break` menggunakan `qm rollback`.
3. Nonaktifkan VM `199` dengan `qm destroy 199 --purge` secara menyeluruh dan verifikasi tidak ada sisa volume LVM atau file konfigurasi menggunakan `pvesh get /nodes/$(hostname)/qemu`.

---

## O. Kriteria Penerimaan

- [ ] Host Proxmox memiliki `vmbr0` (`192.168.100.22/24` atau format warisan `address 192.168.100.22` dengan `netmask 255.255.255.0` di `enp1s0`), `vmbr1` (`172.20.0.1/24`), `vmbr2` (`200.200.200.1/24`), `vmbr3` (tanpa IP), dan `vmbr4` (tanpa IP) dikonfigurasi dan `UP` di `/etc/network/interfaces`.
- [ ] `vmbr3` (`NET-INT`) dan `vmbr4` (`NET-DMZ`) memiliki **tidak** alamat IPv4 yang ditetapkan pada host Proxmox.
- [ ] Semua 6 VM (`100`–`105`: `fw`, `int-mail`, `web-lb`, `web-01`, `web-02`, `client`) diinstal dengan Debian 12 Bookworm, CD-ROM dikeluarkan, dan dilekatkan pada jembatan yang telah ditentukan.
- [ ] Setiap VM memiliki snapshot `baseline-clean` yang terverifikasi.

---

## P. Bacaan Lebih Lanjut

- Panduan Administrasi Proxmox VE — *Mesin Virtual QEMU/KVM* & *Konfigurasi Jaringan*: `https://pve.proxmox.com/pve-docs/pve-admin-guide.html`
- Dokumentasi Kernel Linux — *KVM API* (`Documentation/virt/kvm/api.rst`)
- Halaman Linux `man`: `qm(1)`, `pvesh(1)`, `interfaces(5)`, `bridge(8)`, `qemu-system-x86_64(1)`
