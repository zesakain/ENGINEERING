---
i18n:
  source: subjects/virtualization/h1-virtualization-kvm-libvirt.md
  source_hash: 1b8b9bdd6162
  status: translated
---

# H1: Virtualisasi, KVM, QEMU, dan libvirt

**Domain**: H — Virtualisasi dan Kontainer  
**ID Modul**: H1  
**Status**: Selesai  
**Prasyarat**: Kernel Linux & Model Proses, Penyimpanan & Sistem File Linux, Jaringan Linux (`iproute2`, bridge, `nftables`)

---

## 1. Pendahuluan dan Definisi Masalah

### 1.1 Apa Itu Virtualisasi dan Masalah Apa yang Dipecahkannya
Virtualisasi perangkat keras adalah abstraksi komputasi fisik, memori, penyimpanan, dan sumber daya jaringan ke dalam **Mesin Virtual (VM)** yang terisolasi dan ditentukan oleh perangkat lunak. Setiap VM menghadirkan platform perangkat keras independen yang lengkap—CPU virtual (vCPU), RAM yang tampak fisik (memori fisik tamu), bus PCI virtual, pengontrol disk, dan NIC—yang mampu menjalankan sistem operasi tamu yang tidak dimodifikasi (Linux, Windows, BSD) dengan kernelnya sendiri.

Sebelum virtualisasi, server fisik mengalami **kurang dimanfaatkan** (biasanya penggunaan CPU sebesar 5–15%) karena menerapkan beberapa layanan pada satu OS akan menimbulkan konflik ketergantungan, penggabungan domain kesalahan, dan risiko radius ledakan keamanan. Virtualisasi menyelesaikan masalah ini dengan menyediakan:
- **Isolasi tingkat perangkat keras**: Kepanikan kernel atau kompromi root di dalam satu OS tamu tidak membuat crash atau membahayakan host atau VM saudaranya.
- **Konsolidasi beban kerja**: Beberapa OS heterogen berbagi satu host fisik.
- **Abstraksi & portabilitas perangkat keras**: Status VM (gambar disk + definisi perangkat keras XML) dipisahkan dari perangkat keras fisik tertentu, sehingga memungkinkan migrasi langsung dan snapshot.

### 1.2 Hypervisor Tipe 1 vs. Tipe 2 (dan Jika KVM Cocok)
| Karakteristik | Hypervisor Tipe 1 (Bare-Logam) | Hypervisor Tipe 2 (Dihosting) | KVM (Linux Kernel-as-Hypervisor) |
| :--- | :--- | :--- | :--- |
| **Lapisan Eksekusi** | Berjalan langsung pada perangkat keras fisik (Ring 0 / VMX Root). | Berjalan sebagai aplikasi di atas OS host tujuan umum. | Mengubah kernel Linux itu sendiri menjadi hypervisor Tipe 1 melalui `kvm.ko`. |
| **Penjadwalan & Memori** | Hypervisor mengimplementasikan penjadwal dan manajer memorinya sendiri. | Mendelegasikan penjadwalan/memori ke host OS melalui driver kernel. | Menggunakan penjadwal Linux CFS/EEVDF, cgroups, dan subsistem `mm` yang telah teruji pertempuran. |
| **Emulasi Perangkat** | Domain manajemen istimewa (mis., Xen Dom0) atau driver hypervisor. | Proses hypervisor ruang pengguna mengemulasi perangkat. | Proses **QEMU** ruang pengguna per VM menangani emulasi perangkat & I/O. |
| **Contoh** | VMware ESXi, Xen, Microsoft Hyper-V | VirtualBox, Stasiun Kerja VMware | Linux KVM + QEMU + libvirt |

KVM memiliki arsitektur yang unik: ia menghindari pembuatan kembali penjadwal, pengalokasi memori, atau tumpukan driver perangkat keras dengan mengubah Linux menjadi hypervisor bare-metal, sekaligus mendelegasikan emulasi perangkat yang kompleks ke proses QEMU ruang pengguna.

### 1.3 Kompromi Rekayasa: Mesin Virtual (KVM) vs. Kontainer (OCI)
| Dimensi | Mesin Virtual (KVM/QEMU) | Kontainer (Podman/Docker) |
| :--- | :--- | :--- |
| **Batas Isolasi** | Didukung perangkat keras (VT-x/AMD-V, EPT/NPT, kernel tamu terpisah) | Ditegakkan kernel (namespace, cgroups v2, seccomp, kernel host bersama) |
| **Dukungan OS Tamu** | Heterogen (Linux, Windows, BSD, kernel khusus) | Hanya ruang pengguna yang kompatibel dengan kernel host (wadah Linux di Linux) |
| **Latensi & Overhead Startup** | Detik untuk mem-boot kernel tamu; 100-an MiB RAM per kernel tamu | Milidetik (`fork`/`execve`); overhead kernel mendekati nol |
| **Radius Ledakan** | Kepanikan kernel tamu atau kompromi root tetap berada di dalam VM | Kerentanan kernel host (`eBPF`, `netfilter`, `overlayfs`) mempengaruhi semua container |
| **Kasus Penggunaan Terbaik** | Beban kerja multi-penyewa yang tidak tepercaya, OS Windows/lama, laboratorium kernel/jaringan, node pekerja K8 | Layanan mikro, pembuatan CI/CD, aplikasi Linux homogen dengan kepadatan tinggi |

---

## 2. Sejarah dan Terminologi

### 2.1 Evolusi
- **1974 — Persyaratan Virtualisasi Popek dan Goldberg**: Memformalkan kondisi di mana arsitektur CPU dapat divirtualisasikan secara klasik: semua instruksi sensitif harus merupakan subset dari instruksi yang memiliki hak istimewa sehingga instruksi tersebut terperangkap dalam hypervisor.
- **1998–2005 — Terjemahan Biner & Paravirtualisasi**: X86 awal tidak memiliki virtualisasi perangkat keras karena 17 instruksi sensitif (misalnya, `SGDT`, `SIDT`, `POPF`) gagal secara diam-diam di Ring 3, bukannya terjebak. VMware menggunakan terjemahan biner dinamis; Xen menggunakan paravirtualisasi (memodifikasi kernel tamu untuk mengeluarkan hypercall).
- **2005–2006 — Virtualisasi Berbantuan Perangkat Keras**: Intel memperkenalkan **VT-x** (VMX) dan AMD memperkenalkan **AMD-V** (SVM), menambahkan mode hak istimewa ortogonal baru (operasi root vs. non-root) sehingga guest yang tidak dimodifikasi dapat berjalan pada kecepatan asli.
- **2007 — KVM Digabung ke dalam Linux 2.6.20**: Dikembangkan oleh Qumranet (Avi Kivity dkk.), KVM memanfaatkan VT-x/AMD-V dengan modul kernel yang sangat kecil (awalnya ~10.000 LoC).
- **2008–2010 — Terjemahan Alamat Tingkat Kedua (SLAT)**: Intel **EPT** (Tabel Halaman Diperpanjang) dan AMD **NPT** (Tabel Halaman Bersarang) menghilangkan tabel halaman bayangan perangkat lunak, mengurangi overhead virtualisasi memori.
- **libvirt (2005–sekarang)**: Dimulai oleh Red Hat untuk menyediakan C API, daemon, dan skema XML yang stabil yang mengabstraksi Xen, KVM/QEMU, LXC, dan ESXi; baru-baru ini difaktorkan ulang menjadi daemon modular (`virtqemud`, `virtnetworkd`, `virtstoraged`).

### 2.2 Arsitektur Hypervisor dan Mekanisme Virtualisasi
Virtualisasi Linux modern mengoordinasikan ekstensi virtualisasi perangkat keras dengan konteks eksekusi kernel dan emulator userspace:
- **Host vs. Guest Domain**: Host merujuk pada perangkat keras fisik dan kernel Linux asli yang menjalankan modul `kvm.ko`. Guest (disebut sebagai *domain* dalam konvensi `libvirt`) adalah instans mesin virtual terisolasi yang dieksekusi di dalam wadah perangkat keras terlindungi.
- **Thread Eksekusi vCPU**: Prosesor virtual bukanlah loop penerjemah simulasi; pada host, setiap vCPU adalah thread POSIX biasa yang dijadwalkan oleh penjadwal kernel Linux (`CFS` / `EEVDF`) yang menjalankan loop `ioctl(vcpu_fd, KVM_RUN, 0)`.
- **Operasi VMX Root vs. Non-Root**: Mode perangkat keras Intel `VT-x`. Hypervisor host berjalan dalam mode VMX Root dengan otoritas perangkat keras penuh. Guest dieksekusi dalam mode VMX Non-Root, yang menyediakan Ring 0 hingga 3 tervirtualisasi miliknya sendiri sambil mencegah pelarian perangkat keras yang tidak sah.
- **Transisi Perangkat Keras (`VM-Entry` & `VM-Exit`)**: Sebuah VM-Entry (`VMLAUNCH` / `VMRESUME`) memuat status prosesor tamu dari VMCS (Virtual Machine Control Structure) dan menyerahkan eksekusi ke kode guest. Ketika guest mencoba operasi terbatas (seperti memodifikasi `CR3` atau mengeluarkan instruksi port I/O), perangkat keras prosesor memicu VM-Exit, menghentikan eksekusi guest dan kembali ke KVM dalam mode host.
- **Second-Level Address Translation (`SLAT`)**: Virtualisasi memori yang dipercepat perangkat keras yang diimplementasikan melalui Intel `EPT` (Extended Page Tables) atau AMD `NPT` (Nested Page Tables). MMU page walker perangkat keras secara otomatis menerjemahkan Guest Virtual Address (`GVA`) melalui Guest Physical Address (`GPA`) langsung ke Host Physical Address (`HPA`) tanpa intervensi shadow page table perangkat lunak.
- **Kerangka Kerja Paravirtualisasi Virtio**: Standar terbuka (`OASIS`) untuk virtualisasi IO. Daripada meniru register perangkat keras lama IDE atau Realtek, Virtio menggunakan buffer cincin sirkular zero-copy (`vring`) yang dialokasikan di memori bersama guest-host (`virtio-blk`, `virtio-net`) untuk menghadirkan throughput mendekati kecepatan asli.
- **QEMU Machine Protocol (`QMP`)**: Protokol kontrol berbasis JSON dua arah yang beroperasi melalui soket domain Unix, memungkinkan daemon orkestrasi seperti `libvirt` untuk memeriksa, menjeda, memigrasikan, memasang perangkat hotplug, dan mengelola disk pada instans QEMU yang sedang berjalan.

---

## 3. Dasar-dasar

### 3.1 Perangkap dan Tiru vs. Virtualisasi Berbantuan Perangkat Keras
- **Masalah**: Kernel OS tamu diharapkan memiliki Dering 0 (mengeksekusi `HLT`, menulis register tabel halaman `CR3`, mengonfigurasi interupsi). Jika Anda menjalankan kernel tamu di Ring 3 tanpa dukungan perangkat keras, beberapa instruksi x86 gagal secara diam-diam alih-alih terjebak, sehingga merusak isolasi OS.
- **Model Mental**: **Intel VT-x / AMD-V** menambahkan hak istimewa *dimensi kedua*: **VMX Root** (host) vs. **VMX Non-Root** (tamu). Kernel tamu berjalan di *Non-Root Ring 0*—itu *berpikir* memiliki CPU, sementara perangkat keras CPU secara diam-diam mencegat peristiwa sensitif dan menyerahkan kontrol kembali ke KVM (**VM-Exit**).
- **Mekanisme**:
  - **Operasi Root VMX**: Digunakan oleh kernel host (`kvm.ko`) dan ruang pengguna host.
  - **Operasi Non-Root VMX**: Digunakan oleh tamu. Aplikasi tamu berjalan di *Non-Root Ring 3*, menghilangkan masalah kompresi Ring (seperti asumsi `SYSCALL`/`SYSRET` 64-bit).
  - Perangkat keras **VMCS** (Struktur Kontrol Mesin Virtual pada Intel) atau **VMCB** (Blok Kontrol Mesin Virtual pada AMD) menyimpan:
    1. Area status tamu (register, `CR0`/`CR3`/`CR4`, pemilih segmen, `RIP`, `RSP`).
    2. Area status host (dipulihkan secara otomatis pada VM-Exit).
    3. Bidang kontrol eksekusi VM (bitmap yang menentukan peristiwa mana—akses port I/O, `CPUID`, `HLT`, interupsi, pelanggaran EPT—memicu VM-Exit).
- **Mode Kegagalan (VM-Exit Storm)**: Meniru perangkat lama seperti `e1000` NIC atau disk IDE menyebabkan ribuan jebakan `KVM_EXIT_IO`/`KVM_EXIT_MMIO` per detik, mengelompokkan CPU host di ruang pengguna QEMU. Perangkat `virtio` yang diparavirtualisasi menghilangkan sebagian besar VM-Exit melalui buffer cincin memori bersama.

### 3.2 Virtualisasi Memori: GVA → IPK → HPA
OS tamu mengelola tabel halamannya sendiri yang memetakan **Alamat Virtual Tamu (GVA)** ke **Alamat Fisik Tamu (GPA)**. Namun, RAM "fisik" tamu sebenarnya hanyalah alokasi memori virtual (`mmap`) di dalam proses QEMU host, yang didukung oleh **Alamat Fisik Host (HPA)**.

```
+-------------------------------------------------------------------+
|                     Two-Dimensional Page Walk (EPT/NPT)           |
|                                                                   |
|  GVA --[Guest CR3 Page Tables]--> GPA --[Host EPT Pointer]--> HPA |
|                                                                   |
|  Note: Worst-case TLB miss requires (4+1)*(4+1)-1 = 24 memory     |
|  accesses on 4-level paging, mitigated by VPID/ASID & Hugepages.  |
+-------------------------------------------------------------------+
```


Tanpa EPT/NPT, KVM harus mempertahankan **Tabel Halaman Bayangan** dalam perangkat lunak (menandai tabel halaman tamu sebagai hanya baca dan menjebak setiap penulisan tabel halaman tamu—menyebabkan badai VM-Exit yang besar). Dengan **EPT/NPT**, MMU CPU menelusuri kedua tabel halaman di perangkat keras, dan **VPID** (Virtual Processor ID, Intel) / **ASID** (Address Space ID, AMD) menandai entri TLB sehingga pembilasan TLB tidak diperlukan di VM-Entry/VM-Exit.

---

## 4. Arsitektur

### 4.1 Tumpukan Komponen

```mermaid
flowchart TB
    subgraph UserSpace["Host User Space"]
        CLI["virsh / virt-install / Cockpit"]
        LIBVIRT["libvirtd or Modular Daemons<br/>(virtqemud, virtnetworkd, virtstoraged)"]
        subgraph QEMU_PROC["QEMU Process (per VM)"]
            VCPU1["vCPU 0 Thread"]
            VCPU2["vCPU 1 Thread"]
            IO["I/O & Event Loop Thread<br/>(Device Emulation, QMP)"]
        end
    end

    subgraph KernelSpace["Host Linux Kernel"]
        DEVKVM["/dev/kvm (kvm.ko + kvm_intel.ko/kvm_amd.ko)"]
        VHOST["vhost-net / vhost-scsi (Kernel/User dataplane)"]
        NET["Linux Bridge (virbr0/br0) / macvtap / OVS"]
        SCHED["Linux Scheduler, cgroups v2, Memory Manager"]
    end

    HW["Physical Hardware (VT-x/AMD-V, EPT/NPT, IOMMU, NVMe, NIC)"]

    CLI -->|Unix Socket / TLS| LIBVIRT
    LIBVIRT -->|Spawn & QMP JSON| QEMU_PROC
    VCPU1 -->|"ioctl(KVM_RUN)"| DEVKVM
    VCPU2 -->|"ioctl(KVM_RUN)"| DEVKVM
    IO <-->|virtio / eventfd| VHOST
    VHOST <--> NET
    DEVKVM --> SCHED
    DEVKVM --> HW
```


### 4.2 Tanggung Jawab dan Batasan
1.**KVM (`kvm.ko`, `kvm_intel.ko` / `kvm_amd.ko`)**:
   - Mengekspos perangkat karakter `/dev/kvm`.
   - Mengelola VMCS/VMCB, tabel EPT/NPT, APIC virtual/injeksi interupsi, dan mengeksekusi kode tamu melalui `KVM_RUN`.
2.**QEMU (`qemu-system-x86_64`)**:
   - Satu proses OS per VM.
   - Mengalokasikan RAM tamu (`mmap`), memunculkan satu thread POSIX (`pthread`) per vCPU, mengemulasi chipset (Q35/i440fx), bus PCI, BIOS/UEFI (SeaBIOS/OVMF), dan perangkat virtio.
   - Menangani VM-Exit yang tidak dapat dipenuhi oleh KVM di dalam kernel (misalnya, MMIO ke GPU yang ditiru atau pengontrol IDE lama).
3.**libvirt (`libvirtd` / `virtqemud`)**:
   - Bidang manajemen: mem-parsing XML Domain, mengonfigurasi cgroup, label SELinux/AppArmor (sVirt), jaringan virtual, dan kumpulan penyimpanan, lalu meluncurkan QEMU dengan argumen CLI yang tepat dan mengelolanya melalui QMP.
   - **Tidak pernah** berada di jalur data CPU atau I/O tamu. Jika `libvirtd` dimulai ulang, VM yang berjalan akan terus berjalan tanpa gangguan.

---

## 5. Mekanisme Internal

### 5.1 Siklus Hidup Eksekusi `/dev/kvm` (Aliran `ioctl`)
1. QEMU membuka `/dev/kvm` dan memanggil `ioctl(kvm_fd, KVM_CREATE_VM, 0)` → mengembalikan `vm_fd`.
2. QEMU mengalokasikan RAM tamu melalui `mmap(NULL, size, PROT_READ|PROT_WRITE, MAP_PRIVATE|MAP_ANONYMOUS, -1, 0)` dan mendaftarkannya ke `ioctl(vm_fd, KVM_SET_USER_MEMORY_REGION, &region)`.
3. Untuk setiap vCPU, QEMU memunculkan thread, memanggil `ioctl(vm_fd, KVM_CREATE_VCPU, vcpu_id)` → mengembalikan `vcpu_fd`, dan memetakan struct `kvm_run` bersama.
4. Thread vCPU memasuki loop tak terbatas:
   ```c
   sambil (berjalan) {
       ioctl(vcpu_fd, KVM_RUN, 0); // VM-Masuk ke tamu
       beralih (jalankan->exit_reason) {
           case KVM_EXIT_IO: /* menangani port I/O di QEMU */ break;
           case KVM_EXIT_MMIO: /* menangani MMIO di QEMU */ break;
           case KVM_EXIT_HLT: /* tunggu interupsi */ break;
           ...
       }
   }
   ```
5. Saat tamu dijalankan secara normal, thread tetap berada di dalam `ioctl(KVM_RUN)` dalam mode VMX Non-Root. Ketika VM-Exit perangkat keras terjadi, KVM pertama-tama mencoba menanganinya di dalam kernel (misalnya, kesalahan halaman EPT, LAPIC/IOAPIC dalam kernel). Hanya jika penanganan kernel tidak mencukupi, `KVM_RUN` kembali ke ruang pengguna QEMU.

### 5.2 Bidang Data Virtio & `vhost-net`
Meniru NIC perangkat keras nyata (seperti Intel `e1000`) memerlukan penjebakan setiap penulisan register (MMIO/PIO) ke dalam QEMU—menyebabkan ribuan VM-Exit per detik. **Virtio** menggantikannya dengan memori bersama **virtqueues** (`vring`: Tabel Deskriptor, Cincin yang Tersedia, Cincin Bekas):
- Tamu menulis deskriptor paket ke dalam Cincin Tersedia di RAM tamu dan membunyikan bel pintu (VM-Exit ringan tunggal melalui `ioeventfd`).
- Dengan **virtio-net standar**, QEMU membaca cincin dan menulis ke perangkat `tap`.
- Dengan **`vhost-net`** (dalam kernel), thread kernel `vhost_net` membaca virtqueue langsung dari memori tamu melalui `ioeventfd` dan menyuntikkan paket langsung ke perangkat `tap`, melewati ruang pengguna QEMU sepenuhnya untuk lalu lintas bidang data.
- Dengan **`vhost-user`**, virtqueue dipetakan ke proses ruang pengguna lain (misalnya, Buka vSwitch dengan DPDK) untuk pemrosesan paket tanpa penyalinan.

### 5.3 Mode Jaringan Virtual
| Modus | Mekanisme Kernel | Konektivitas | Kasus Penggunaan |
| :--- | :--- | :--- | :--- |
| **NAT (`default`)** | `virbr0` Jembatan Linux + `dnsmasq` + `nftables`/`iptables` MASQUERADE | Pekerjaan keluar; masuk memerlukan penerusan porta; diisolasi dari L2 eksternal. | Laptop, laboratorium uji terisolasi. |
| **Jembatan Linux** | Host NIC fisik yang diperbudak ke `br0`; Ketuk VM `vnetN` terpasang ke `br0`. | VM berada langsung di LAN L2 fisik (mendapat DHCP dari router upstream). | Server produksi, VM memerlukan kehadiran LAN. |
| **Macvtap** | Antarmuka virtual ditumpuk langsung pada NIC fisik (mode `bridge`, `vepa`, `private`, `passthru`). | Akses L2 langsung tanpa jembatan Linux. **Peringatan**: Host tidak dapat berkomunikasi dengan tamu melalui NIC fisik yang sama dalam mode `bridge`. | VM dengan throughput tinggi yang tidak memerlukan lalu lintas host-ke-tamu di NIC tersebut. |
| **Buka vSwitch (OVS)** | Jalur data Kernel OVS + `ovs-vswitchd` | Trunking VLAN, overlay VXLAN/Geneve, OpenFlow SDN, kebijakan QoS. | Cloud multi-penyewa (OpenStack), laboratorium SDN. |

### 5.4 Penyimpanan Virtual: `raw` vs. `qcow2` dan File Cadangan
- **`raw`**: File datar atau perangkat blok tidak terstruktur (LVM LV, ZFS zvol). Nol overhead metadata, performa I/O tertinggi, mendukung alokasi sparse (`truncate`), namun tidak ada snapshot internal atau rantai file pendukung.
- **`qcow2`** (QEMU Copy-On-Write v2/v3): Menyimpan tabel pencarian dua tingkat (L1 → L2 → cluster) yang memetakan offset disk virtual ke offset file. Mendukung:
  - **Penyediaan tipis**: Klaster dialokasikan hanya saat ditulis.
  - **File pendukung**: Gambar emas dasar (`ubuntu-base.qcow2`, hanya baca) dapat mendukung 50 gambar overlay tipis (`vm1.qcow2`, `vm2.qcow2`). Pembacaan jatuh ke file pendukung; menulis hanya pergi ke overlay.
  - **Kompresi & enkripsi AES/LUKS**, dan **snapshot internal**.

---

## 6. Ketergantungan

| Ketergantungan | Komponen | Mengapa Diperlukan |
| :--- | :--- | :--- |
| **CPU VT-x / AMD-V** | Perangkat Keras + BIOS/UEFI | Mengaktifkan instruksi VMX/SVM; harus diaktifkan di firmware (tanda `vmx` atau `svm` di `/proc/cpuinfo`). |
| **Modul Kernel KVM** | `kvm.ko`, `kvm_intel.ko` / `kvm_amd.ko` | Menyediakan antarmuka `/dev/kvm` dan loop virtualisasi perangkat keras. |
| **IOMMU (VT-d / AMD-Vi)** | Perangkat Keras + `intel_iommu=on` / `amd_iommu=on` | Diperlukan untuk passthrough perangkat PCIe/SR-IOV (VFIO) untuk memetakan ulang DMA dengan aman ke memori tamu. |
| **QEMU** | `qemu-system-x86_64` (Debian) / `qemu-kvm` (RHEL) | Emulasi perangkat ruang pengguna, firmware BIOS/UEFI (`seabios`, `ovmf`), `qemu-img`. |
| **libvirt Daemon** | `libvirtd` atau `virtqemud` + `virtnetworkd` + `virtstoraged` | Manajemen siklus hidup, penguraian XML, pengaturan cgroup/sVirt. |
| **Pembantu Jaringan** | `dnsmasq`, `nftables`/`iptables`, `iproute2`, `bridge-utils` | DHCP/DNS dan NAT menyamar untuk jaringan virtual `virbr0`. |
| **Izin** | Keanggotaan dalam grup `libvirt` / `kvm` atau PolicyKit | Pengguna yang tidak memiliki hak istimewa memerlukan akses ke `/var/run/libvirt/libvirt-sock` dan `/dev/kvm`. |

---

## 7. Antarmuka Baris Perintah (Referensi 13 Dimensi + Pedagogi 10 Bagian)

### 7.1 `virsh`

#### Referensi Cepat 13 Dimensi
1. **Identitas biner**: `/usr/bin/virsh`, disediakan oleh `libvirt-clients` (Debian/Ubuntu) atau `libvirt-client` (keluarga RHEL).
2. **Tujuan & masalah terpecahkan**: CLI primer (dan shell interaktif) untuk mengelola domain libvirt, jaringan, kumpulan penyimpanan, volume, dan snapshot tanpa perlu mengedit flag QEMU mentah secara manual.
3. **Tata bahasa sintaksis**: `virsh [global-options] <subcommand> [domain/object] [subcommand-options]` (misalnya, `virsh -c qemu:///system dominfo web01`).
4. **Opsi & pengubah**:
   - `-c, --connect <URI>`: Hypervisor target (`qemu:///system` untuk hak istimewa, `qemu:///session` untuk VM pengguna yang tidak memiliki hak istimewa, `qemu+ssh://host/system` untuk jarak jauh).
   - `--all`: Menyertakan domain tidak aktif/tertutup di `list`.
   - `--live`, `--config`, `--current`: Status berjalan target, XML persisten, atau keduanya.
5. **Input**: Argumen CLI, file XML (`define`, `create`, `attach-device`), atau stdin interaktif saat dipanggil tanpa subperintah.
6. **Output**: Tabel yang dapat dibaca manusia (`list`, `domstats`), XML mentah (`dumpxml`), atau kesalahan diagnostik pada `stderr`.
7. **Efek samping**: Mengubah status QEMU waktu proses (melalui QMP), menulis XML persisten di bawah `/etc/libvirt/qemu/`, membuat/menghancurkan perangkat tap `vnet*` dan irisan cgroup.
8. **Izin**: `qemu:///system` memerlukan `root`, keanggotaan grup `libvirt`, atau otorisasi Polkit (`org.libvirt.unix.manage`). `qemu:///session` dijalankan sebagai pengguna yang memanggil.
9. **Status keluar**: `0` jika berhasil; `1` pada kegagalan perintah (misalnya, domain tidak ditemukan, XML tidak valid, daemon tidak dapat dijangkau).
10. **Verifikasi**: `virsh list --all`, `virsh domstate <vm>`, `ps aux | grep qemu`, `ss -xp | grep libvirt`.
11. **Diagnosis kesalahan**:
    - `error: failed to connect to the hypervisor`: `libvirtd`/`virtqemud` tidak berjalan atau izin soket ditolak.
    - `error: Requested operation is not valid: domain is already running`: Mencoba `start` pada VM aktif.
12. **Penemuan**: `virsh help`, `virsh help <subcommand>`, `man 1 virsh`, `/usr/share/doc/libvirt-doc/`.
13. **Catatan distribusi/versi**: Libvirt yang lebih baru (>= 8.0, RHEL 9, Ubuntu 24.04) mendukung daemon modular (`virtqemud.socket`) bersama dengan `libvirtd.socket` monolitik.

#### Pedagogi Perintah 10 Bagian: `virsh`
- **SEBUAH. Masalah & Motivasi**: Memanggil `qemu-system-x86_64` secara langsung memerlukan 40+ flag rapuh (slot PCI, FD tap, soket QMP, cgroup, label SELinux). `virsh` berbicara dengan `libvirtd`/`virtqemud` melalui soket untuk mengelola siklus hidup VM, hot-plugging, dan persistensi dengan bersih.
- **B. Identitas Perintah**: `/usr/bin/virsh` (`libvirt-clients` / `libvirt-client`).
- **C. Tata Bahasa Sintaks**: `virsh [-c URI] <subcommand> <domain> [options]`
- **D. Penjelasan Token demi Token**:
  ``` pesta
  virsh -c qemu:///system lampirkan-disk web01 /var/lib/libvirt/images/data.qcow2 vdb --subdriver qcow2 --live --config
  ```
  - `-c qemu:///system` — Secara eksplisit terhubung ke daemon hypervisor sistem yang memiliki hak istimewa (bukan pengguna `qemu:///session`, yang tidak memiliki akses jembatan `virbr0`).
  - `attach-disk` — Sub-perintah hot-plugging perangkat blok virtual.
  - `web01` — Targetkan nama domain libvirt.
  - `/var/lib/libvirt/images/data.qcow2` — Jalur file pendukung host.
  - `vdb` — Target perangkat tamu (`vd*` memilih bus `virtio-blk`).
  - `--subdriver qcow2` — Mencegah pemeriksaan format QEMU (memastikan driver `qcow2` digunakan).
  - `--live` — Mengirim QMP `device_add` ke proses QEMU yang sedang berjalan dengan segera.
  - `--config` — Juga menulis XML `<disk>` ke `/etc/libvirt/qemu/web01.xml` sehingga disk dapat bertahan dari reboot VM.
- **E. Analisis Keputusan Rekayasa**: Menghilangkan `--config` membuat disk yang dicolokkan panas hilang pada boot dingin berikutnya; menghilangkan `--live` memperbarui XML hanya untuk boot berikutnya. Menentukan `--live --config` menjaga runtime dan status persisten tetap tersinkronisasi.
- **F. Semantik Input/Output**: Mengirim RPC ke soket Unix `virtqemud`/`libvirtd`; mencetak `Disk attached successfully` ke `stdout` atau QMP/kesalahan izin ke `stderr`.
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi**:
  ``` pesta
  virsh -c qemu:///daftar sistem --semua
  virsh -c qemu:///sistem domblklist web01
  ```
- **H. Variasi & Contoh Kontra**:
  - *Variasi*: `virsh shutdown web01` mengirimkan peristiwa tombol daya ACPI (penonaktifan OS dengan baik); `virsh destroy web01` mengirimkan `SIGKILL` ke QEMU (pematian langsung, **bukan** penghapusan disk!).
  - *Contoh tandingan*: Menjalankan `virsh list` sebagai pengguna yang tidak memiliki hak istimewa tanpa `-c qemu:///system` (atau `LIBVIRT_DEFAULT_URI`) secara default adalah `qemu:///session` dan menampilkan daftar kosong bahkan ketika VM sistem sedang berjalan.
- **SAYA. Verifikasi & Pemecahan Masalah**: Periksa `/var/log/libvirt/qemu/web01.log` untuk kesalahan stderr QEMU dan QMP yang tepat; verifikasi `virsh domblklist web01`.
- **J. Penemuan & Transfer**: `virsh help attach-disk`, `man 1 virsh`.

### 7.2 `qemu-img`

#### Referensi Cepat 13 Dimensi
1. **Identitas biner**: `/usr/bin/qemu-img`, disediakan oleh `qemu-utils` (Debian/Ubuntu) atau `qemu-img` (keluarga RHEL).
2. **Tujuan & masalah terpecahkan**: Membuat, memeriksa, mengonversi, mengubah ukuran, dan memeriksa image disk virtual secara offline.
3. **Tata bahasa sintaksis**: `qemu-img <subcommand> [options] <filename> [size]` (misalnya, `qemu-img create -f qcow2 -F qcow2 -b base.qcow2 vm1.qcow2 20G`).
4. **Opsi & pengubah**:
   - `-f <fmt>`: Format gambar target (`qcow2`, `raw`, `vmdk`, `vdi`).
   - `-F <backing_fmt>`: Format file cadangan secara eksplisit (wajib dalam QEMU modern untuk mencegah kelemahan keamanan pemeriksaan format).
   - `-b <backing_file>`: Jalur ke gambar pendukung hanya-baca.
   - `-O <out_fmt>` (dengan `convert`): Format keluaran.
   - `-o <option=val>`: Opsi khusus format (mis., `preallocation=metadata`, `cluster_size=64k`).
5. **Input**: File image disk atau perangkat blok, tanda CLI.
6. **Output**: Ringkasan yang dapat dibaca manusia atau JSON (`--output=json`) untuk `info` dan `check`; bilah kemajuan (`-p`) pada `convert`/`rebase`.
7. **Efek samping**: Membuat, memodifikasi, atau mengubah ukuran file image disk pada sistem file host. **Peringatan**: Jangan pernah menjalankan operasi tulis (`resize`, `commit`, `rebase`, `snapshot`) pada image yang saat ini dipasang/digunakan oleh VM yang sedang berjalan—ini akan merusak sistem file tamu.
8. **Izin**: Izin sistem file baca/tulis pada direktori gambar target (biasanya `libvirt-qemu:kvm` di Debian atau `qemu:qemu` di RHEL).
9. **Status keluar**: `0` sukses; Kesalahan umum `1`; Kerusakan gambar `2` terdeteksi (`check`); Kebocoran `3` terdeteksi (`check`).
10. **Verifikasi**: `qemu-img info --output=json <img.qcow2>`, `qemu-img check <img.qcow2>`.
11. **Diagnosis kesalahan**:
    - `Backing file specified without backing format`: Tambahkan `-F qcow2` (atau `-F raw`).
    - `Failed to get "write" lock`: Proses QEMU saat ini menyimpan kunci file `fcntl` pada gambar.
12. **Penemuan**: `qemu-img --help`, `man 1 qemu-img`.
13. **Catatan distribusi/versi**: QEMU modern (>= 5.0) menerapkan `-F` eksplisit saat membuat rantai pendukung dan menggunakan penguncian file yang ketat (`locking=on`) untuk mencegah penulisan bersamaan yang tidak disengaja.

#### Pedagogi Perintah 10 Bagian: `qemu-img`
- **SEBUAH. Masalah & Motivasi**: Mengkloning image OS emas 20 GiB untuk 10 VM melalui `cp` membuang 200 GiB disk dan menit I/O. Overlay Copy-on-Write (`qcow2`) memungkinkan 10 VM berbagi satu gambar dasar hanya-baca dalam hitungan detik sambil hanya menyimpan penulisan per-VM.
- **B. Identitas Perintah**: `/usr/bin/qemu-img` (`qemu-utils` / `qemu-img`).
- **C. Tata Bahasa Sintaks**: `qemu-img create -f <fmt> [-F <backing_fmt> -b <backing_file>] <output_file> [size]`
- **D. Penjelasan Token demi Token**:
  ``` pesta
  qemu-img buat -f qcow2 -F qcow2 -b /var/lib/libvirt/images/base.qcow2 /var/lib/libvirt/images/vm01.qcow2 20G
  ```
  - `create` — Sub-perintah untuk membuat image disk baru.
  - `-f qcow2` — Format overlay target (`qcow2`).
  - `-F qcow2` — Format file cadangan secara eksplisit (mencegah serangan penyelidikan format gaya CVE di mana tamu menulis header `qcow2` palsu ke dalam disk `raw`).
  - `-b /var/lib/libvirt/images/base.qcow2` — Jalur gambar dasar hanya-baca.
  - `/var/lib/libvirt/images/vm01.qcow2` — File overlay Kontrak Karya tipis baru (awalnya ~196 KiB).
  - `20G` — Ukuran disk virtual yang disajikan kepada tamu (bisa >= ukuran gambar dasar).
- **E. Analisis Keputusan Rekayasa**: Gunakan jalur absolut untuk `-b` (atau pahami jalur relatif diselesaikan relatif terhadap direktori overlay). Jangan pernah memodifikasi `base.qcow2` saat overlay mana pun mereferensikannya—melakukan hal ini secara diam-diam akan merusak sistem file setiap overlay.
- **F. Semantik Input/Output**: Membaca header `base.qcow2` untuk memverifikasi ukuran/format; menulis header `vm01.qcow2` dan tabel L1 ke disk; mencetak `Formatting '...', fmt=qcow2 ...` ke `stdout`.
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi**:
  ``` pesta
  qemu-img buat -f qcow2 /tmp/base.qcow2 1G
  qemu-img buat -f qcow2 -F qcow2 -b /tmp/base.qcow2 /tmp/ovl.qcow2 2G
  qemu-img info --backing-chain /tmp/ovl.qcow2
  ls -lh /tmp/ovl.qcow2 # ~196K penggunaan disk aktual vs ukuran virtual 2G
  rm -f /tmp/base.qcow2 /tmp/ovl.qcow2
  ```
- **H. Variasi & Contoh Kontra**:
  - *Variasi*: `qemu-img convert -p -O raw vm.qcow2 vm.raw` meratakan rantai pendukung menjadi gambar mentah yang berdiri sendiri.
  - *Contoh tandingan*: Menjalankan `qemu-img resize vm01.qcow2 +10G` saat `vm01` berjalan gagal dengan `Failed to get "write" lock` (gunakan `virsh blockresize` untuk pengubahan ukuran langsung).
- **SAYA. Verifikasi & Pemecahan Masalah**: Gunakan `qemu-img info --backing-chain` untuk melacak setiap file dalam rantai snapshot; gunakan `qemu-img check` offline setelah listrik mati.
- **J. Penemuan & Transfer**: `man 1 qemu-img`, `qemu-img --help`.

---

## 8. Bahasa Konfigurasi (libvirt Domain XML)

### 8.1 Tingkat Karakter dan Mekanisme Semantik libvirt XML
- **Parser**: `libvirtd` / `virtqemud` mem-parsing XML menggunakan `libxml2` ketika `virsh define` atau `virsh create` dipanggil, memvalidasi terhadap skema RelaxNG (`/usr/share/libvirt/schemas/domain.rng`), dan menyimpan definisi persisten di `/etc/libvirt/qemu/<name>.xml`.

| Konstruksi XML | Mekanika Tingkat Karakter | Efek & Kesalahan Semantik |
| :--- | :--- | :--- |
| **`<tag attr='val'>...</tag>`** | Elemen braket sudut; atribut menggunakan tanda kutip tunggal `'...'` atau ganda `"..."`. Karakter khusus dalam teks harus di-escape (`&amp;`, `&lt;`). | Elemen mewakili subsistem perangkat keras (`<disk>`, `<interface>`); atribut mengkonfigurasi properti (`type='qcow2'`). |
| **`<acpi/>` (Menutup sendiri)** | Trailing `/>` menutup elemen kosong tanpa tag `</acpi>` terpisah. | Bertindak sebagai tanda fitur boolean yang mengaktifkan ACPI/APIC di chipset virtual. |
| **`<address .../>` (Ditetapkan otomatis)** | Koordinat PCI/drive (`domain='0x0000' bus='0x01' slot='0x00'`). | Secara otomatis dihasilkan oleh libvirt di `define` jika dihilangkan; dua perangkat dengan slot PCI yang sama gagal validasi. |
| **Aturan Cache Memori** | Jangan pernah mengedit `/etc/libvirt/qemu/<name>.xml` langsung di disk saat libvirt sedang berjalan. | Libvirt menyimpan XML domain di memori dan menimpa pengeditan file manual. Selalu gunakan `virsh edit <name>` (memanggil validasi `$EDITOR` + RelaxNG) atau `virsh define`. |

### 8.2 Elemen Skema Inti

```xml
<domain type='kvm'>
  <name>web01</name>
  <uuid>550e8400-e29b-41d4-a716-446655440000</uuid>
  <memory unit='MiB'>4096</memory>
  <currentMemory unit='MiB'>4096</currentMemory>
  <vcpu placement='static'>2</vcpu>
  <os>
    <type arch='x86_64' machine='pc-q35-8.2'>hvm</type>
    <boot dev='hd'/>
  </os>
  <features>
    <acpi/><apic/>
  </features>
  <cpu mode='host-passthrough' check='none'/>
  <devices>
    <emulator>/usr/bin/qemu-system-x86_64</emulator>
    <disk type='file' device='disk'>
      <driver name='qemu' type='qcow2' cache='none' io='native' discard='unmap'/>
      <source file='/var/lib/libvirt/images/web01.qcow2'/>
      <target dev='vda' bus='virtio'/>
    </disk>
    <interface type='network'>
      <source network='default'/>
      <model type='virtio'/>
    </interface>
    <console type='pty'/>
    <graphics type='vnc' port='-1' autoport='yes'/>
  </devices>
</domain>
```


### 8.3 Tipe Data, Prioritas, dan Validasi
- **Tipe data**: Unit (`KiB`, `MiB`, `GiB`), alamat PCI (`domain='0x0000' bus='0x01' slot='0x00' function='0x0'`), alamat MAC, boolean (`yes`/`no` atau `on`/`off`).
- **Validasi**: `virt-xml-validate /tmp/web01.xml` memeriksa kesesuaian skema secara offline sebelum `virsh define`.
- **Perilaku kesalahan**: Gagal ditutup. Jika XML gagal dalam validasi skema atau mereferensikan jembatan/disk yang hilang, `virsh define` atau `virsh start` dibatalkan dengan kesalahan deskriptif dan membiarkan konfigurasi sebelumnya tetap utuh.

---

## 9. Instalasi dan Implementasi

### 9.1 Verifikasi Perangkat Keras Sebelum Penerbangan

```bash
# 1. Verify CPU virtualization extensions (must be > 0)
grep -E -c '(vmx|svm)' /proc/cpuinfo

# 2. Verify KVM modules and /dev/kvm
lsmod | grep kvm
ls -l /dev/kvm
```


### 9.2 Perbandingan Distribusi: Debian/Ubuntu vs. RHEL-Family
| Aspek | Debian / Ubuntu | RHEL 9 / Rocky / AlmaLinux |
| :--- | :--- | :--- |
| **Paket Inti** | `qemu-kvm libvirt-daemon-system libvirt-clients bridge-utils virtinst` | `qemu-kvm libvirt libvirt-client virt-install` |
| **Biner QEMU** | `/usr/bin/qemu-system-x86_64` | `/usr/libexec/qemu-kvm` |
| **Pengguna/Grup QEMU** | `libvirt-qemu:kvm` | `qemu:qemu` |
| **Unit Layanan** | `libvirtd.service` (atau `virtqemud.socket` modular) | Modular secara default: `virtqemud.socket`, `virtnetworkd.socket`, `virtstoraged.socket` |
| **MAC/LSM** | AppArmor (`virt-aa-helper`) | SELinux (`svirt_t`, `virt_image_t`) |
| **Grup Pengguna** | `sudo usermod -aG libvirt,kvm $USER` | `sudo usermod -aG libvirt $USER` |

### 9.3 Langkah Penerapan Manual (Contoh Ubuntu/Debian)

```bash
sudo apt update
sudo apt install -y qemu-kvm libvirt-daemon-system libvirt-clients virtinst bridge-utils
sudo systemctl enable --now libvirtd
sudo usermod -aG libvirt,kvm "$USER"
# Re-login or run `newgrp libvirt` so group membership takes effect
```

Di RHEL 9:

```bash
sudo dnf install -y qemu-kvm libvirt virt-install
sudo systemctl enable --now virtqemud.socket virtnetworkd.socket virtstoraged.socket
sudo usermod -aG libvirt "$USER"
```


---

## 10. Verifikasi

1. **Kemampuan Hypervisor & Host**:
   ``` pesta
   virt-host-validasi qemu
   # Diharapkan: LULUS untuk virtualisasi Perangkat Keras, /dev/kvm, pengontrol cgroup, IOMMU (jika diaktifkan)
   ```
2. **Daemon & Jangkauan Soket**:
   ``` pesta
   virsh -c qemu:///versi sistem
   virsh net-list --all # Verifikasi jaringan 'default' aktif & autostart=yes
   virsh pool-list --all # Verifikasi kumpulan 'default' (/var/lib/libvirt/images) aktif
   ```
3. **Inspeksi Runtime pada VM yang Sedang Berjalan**:
   ``` pesta
   virsh dominfo web01
   virsh domifaddr web01
   ps -ef | grep qemu
   ```

---

## 11. Pemecahan masalah

### 11.1 Metode Diagnostik Rekayasa Terstruktur 10 Langkah
1. **Tentukan gejala sebenarnya**: VM gagal memulai, tidak ada konektivitas jaringan, I/O disk lambat, atau konsol tidak dapat dijangkau?
2. **Periksa perangkat keras host & lapisan kernel**: `dmesg | grep -i kvm`, `lsmod | grep kvm`, `ls -l /dev/kvm`.
3. **Verifikasi status daemon libvirt**: `systemctl status libvirtd` (atau `virtqemud.socket`).
4. **Periksa log libvirt & QEMU per-VM**: `/var/log/libvirt/qemu/<vm>.log` berisi baris perintah QEMU dan keluaran stderr yang tepat.
5. **Periksa jurnal systemd**: `journalctl -u libvirtd -u virtqemud --since "10 minutes ago"`.
6. **Verifikasi penyimpanan & izin**: Periksa keberadaan gambar, rantai file cadangan (`qemu-img info --backing-chain`), kepemilikan (`libvirt-qemu`/`qemu`), dan ruang disk (`df -h`).
7. **Verifikasi LSM (SELinux/AppArmor)**: `ausearch -m avc -ts recent` (RHEL) atau `dmesg | grep apparmor` (Debian/Ubuntu).
8. **Verifikasi jalur jaringan**: `ip link show master virbr0`, `bridge link`, `nft list ruleset` / `iptables -t nat -L -n -v`.
9. **Uji reproduksi minimal**: Boot ISO langsung atau image cloud minimal dengan `virt-install` untuk mengisolasi masalah OS tamu dari masalah hypervisor.
10. **Terapkan perbaikan & verifikasi yang ditargetkan**: Jalankan kembali `virt-host-validate` dan `virsh start`.

### 11.2 Mode Kegagalan Umum
- **Izin ditolak pada gambar disk**: Gambar disimpan di `/home/user/` di mana `libvirt-qemu`/`qemu` tidak memiliki izin melintasi `+x` di `/home/user`. *Perbaikan*: Simpan gambar di `/var/lib/libvirt/images/` atau berikan ACL (`setfacl -m u:libvirt-qemu:x /home/user`).
- **Rantai file pendukung rusak**: Gambar dasar dipindahkan atau diubah. *Perbaikan*: Periksa dengan `qemu-img info --backing-chain` dan perbaiki dengan `qemu-img rebase -u -b <new_path> -F qcow2 <overlay>`.
- **`virbr0` hilang atau tidak ada DHCP di tamu**: Jaringan `default` tidak dimulai atau `dnsmasq` diblokir oleh `nftables`/`firewalld`. *Perbaikan*: `virsh net-start default && virsh net-autostart default`.

---

## 12. Keamanan

- **sVirt (SELinux / AppArmor)**: Libvirt secara dinamis menetapkan kategori MCS unik (misalnya, `svirt_t:s0:c123,c456`) untuk setiap proses QEMU dan image disknya (`svirt_image_t:s0:c123,c456`). Bahkan jika penyerang lolos dari QEMU ke ruang pengguna, kernel memblokir proses QEMU tersebut agar tidak membaca image disk VM lain.
- **Isolasi Proses**: QEMU berjalan sebagai pengguna yang tidak memiliki hak istimewa (`libvirt-qemu` / `qemu`), bukan `root`, di dalam irisan `cgroups v2` khusus (`machine.slice`) dengan pemfilteran syscall seccomp (`seccomp_sandbox = 1` in `/etc/libvirt/qemu.conf`).
- **TPM Virtual & Boot Aman**: Gunakan firmware OVMF UEFI + `swtpm` (`<tpm model='tpm-crb'>`) untuk menyediakan penyegelan BitLocker/LUKS dan boot terukur di dalam tamu.
- **Isolasi Jaringan**: Jangan pernah mengekspos pendengar VNC/SPICE di `0.0.0.0` tanpa TLS dan SASL/autentikasi kata sandi; ikat ke `127.0.0.1` dan terowongan melalui SSH (`virsh console` atau `virt-viewer`).

---

## 13. Rekayasa Lanjutan

- **Penyematan CPU & Penyetelan NUMA**: Pada server multi-soket, akses memori lintas-NUMA menambah latensi. Sematkan vCPU ke inti fisik (`<vcpupin vcpu='0' cpuset='2'/>`) dan ikat memori tamu ke node host NUMA yang cocok (`<numatune><memory mode='strict' nodeset='0'/></numatune>`).
- **Hugepages**: Mendukung RAM tamu dengan 2 MiB atau 1 GiB hugepage menyusutkan kedalaman EPT/TLB meleset secara drastis. Konfigurasikan melalui sysctl `vm.nr_hugepages` dan `<memoryBacking><hugepages/></memoryBacking>`.
- **Migrasi Langsung**: `virsh migrate --live --p2p --copy-storage-all web01 qemu+ssh://host2/system`. QEMU menyalin halaman memori kotor secara berulang (pra-salinan) hingga tingkat kotor menyatu, menjeda VM sebentar (waktu henti <50 mdtk), mentransfer status akhir CPU/perangkat, dan melanjutkan di `host2`. Gunakan `--postcopy` untuk beban kerja tulis-berat yang gagal menyatu.
- **Foto (Internal vs. Eksternal)**:
  - *Internal*: `virsh snapshot-create-as` (menyimpan status di dalam satu file `qcow2`; menjeda VM sebentar).
  - *Eksternal*: `virsh snapshot-create-as --disk-only --atomic` membekukan gambar dasar hanya-baca dan membuat overlay `qcow2` baru—tanpa waktu henti dan aman untuk pencadangan langsung.

---

## 14. Laboratorium: Penyediaan KVM/libvirt, Rantai Pendukung, dan Injeksi Kesalahan

1. **Tujuan Pembelajaran**: Menerapkan VM rantai pendukung `qcow2` dengan `virsh`, memverifikasi jaringan `virtio` dan `virbr0`, dan mendiagnosis kesalahan penyimpanan/jaringan yang disuntikkan.
2. **Pengetahuan yang Diperlukan**: Linux CLI, `iproute2`, Bagian 7 & 8 modul ini.
3. **Lingkungan yang Diperlukan**: Host Linux (atau VM VT-x bersarang) dengan KVM diaktifkan, RAM 4 GB, disk kosong 20 GB, `qemu-kvm` + `libvirt` terpasang.
4. **Topologi**:
   ```
   [Host: virbr0 (192.168.122.1/24)] <---vnet0---> [VM: lab-vm01 (192.168.122.x/24)]
                                                        |
                                              [lab-vm01.qcow2] -> [base.qcow2 (RO)]
   ```
5. **Rencana Pengalamatan & Penamaan**: Host `virbr0` = `192.168.122.1/24`; Tamu `lab-vm01` = DHCP dari `dnsmasq` (`192.168.122.0/24`).
6. **Kondisi Awal**: `libvirtd`/`virtqemud` berjalan; Jaringan `default` aktif; gambar cloud diunduh ke `/var/lib/libvirt/images/base.qcow2`.
7. **Tugas**:
   - Buat hamparan: `sudo qemu-img create -f qcow2 -F qcow2 -b /var/lib/libvirt/images/base.qcow2 /var/lib/libvirt/images/lab-vm01.qcow2 10G`.
   - Penyediaan VM dengan `virt-install --name lab-vm01 --memory 1024 --vcpus 1 --disk path=/var/lib/libvirt/images/lab-vm01.qcow2,bus=virtio --network network=default,model=virtio --import --osinfo detect=on,require=off --noautoconsole`.
   - Verifikasi IP melalui `virsh domifaddr lab-vm01` dan pasang konsol serial `virsh console lab-vm01`.
8. **Perilaku yang Diharapkan**: `lab-vm01` melakukan booting dalam waktu <15 detik, menerima IP `192.168.122.x`, dan memiliki konektivitas NAT keluar.
9. **Perintah Verifikasi**:
   - `virsh domstate lab-vm01` → `running`
   - `qemu-img info --backing-chain /var/lib/libvirt/images/lab-vm01.qcow2` → menampilkan rantai 2 file.
   - `ip link show master virbr0` → menampilkan `vnet0` dalam status `UP`.
10. **Skenario Kegagalan (Injeksi Kesalahan)**:
    - *Kesalahan A*: `virsh destroy lab-vm01 && sudo mv /var/lib/libvirt/images/base.qcow2 /var/lib/libvirt/images/base.qcow2.bak && virsh start lab-vm01`. Amati kesalahan.
    - *Kesalahan B*: `virsh net-destroy default` saat VM sedang berjalan atau sebelum dimulai. Amati kegagalan DHCP/antarmuka.
11. **Panduan Mengatasi Masalah Sistematis**:
    - Untuk Fault A: Periksa `/var/log/libvirt/qemu/lab-vm01.log` (`Could not open backing file`), verifikasi dengan `qemu-img info --backing-chain`, pulihkan file atau rebase.
    - Untuk Kesalahan B: Jalankan `virsh net-list --all`, amati `default` adalah `inactive`, pulihkan dengan `virsh net-start default`.
12. **Pembersihan dan Pemulihan**:
    ``` pesta
    virsh menghancurkan lab-vm01 2>/dev/null; virsh tidak mendefinisikan lab-vm01 --hapus-semua-penyimpanan
    ```
13. **Eksperimen Lebih Lanjut**: Pasang disk langsung `virtio-blk` dengan `virsh attach-disk`, buat snapshot eksternal dengan `--disk-only`, dan ukur IOPS disk dengan `cache=none` vs `cache=writeback`.

---

## 15. Penilaian

- **Level 1 (Recall)**: Jelaskan perbedaan antara hypervisor Tipe 1 dan Tipe 2 dan identifikasi modul kernel dan perangkat karakter yang digunakan oleh KVM.
- **Level 2 (Pemahaman)**: Telusuri bagaimana EPT/NPT menerjemahkan GVA → IPK → HPA dan mengapa `vhost-net` mengungguli NIC `e1000` yang ditiru.
- **Level 3 (Aplikasi)**: Tulis perintah `qemu-img` untuk membuat overlay `qcow2` 20 GiB yang didukung oleh `golden.qcow2`, dan tentukan domain libvirt menggunakan `virt-xml-validate`.
- **Level 4 (Analisis)**: VM gagal memulai dengan `Permission denied` di `/home/admin/disk.qcow2` meskipun filenya adalah `0644`. Diagnosis penyebab pastinya pada traversal sistem file, `libvirt-qemu`/`qemu` UID, dan SELinux/AppArmor.
- **Level 5 (Arsitektur)**: Rancang host KVM untuk VM database yang sensitif terhadap latensi menggunakan penyematan NUMA, halaman besar 1 GiB, `virtio-scsi` dengan `io=native`, dan jaringan OVS-DPDK `vhost-user`.

---

## 16. Referensi

1. Dokumentasi Kernel Linux — KVM API (`/dev/kvm` ioctls): `https://docs.kernel.org/virt/kvm/api.html`
2. Dokumentasi Resmi libvirt — Format & Arsitektur XML Domain: `https://libvirt.org/formatdomain.html`
3. Dokumentasi Resmi QEMU — Gambar Disk & `qemu-img`: `https://www.qemu.org/docs/master/system/images.html`
4. Spesifikasi Perangkat I/O Virtual OASIS (VIRTIO) v1.2: `https://docs.oasis-open.org/virtio/virtio/v1.2/virtio-v1.2.html`
5. Popek, GJ, & Goldberg, RP (1974). *Persyaratan Formal untuk Arsitektur Generasi Ketiga yang Dapat Divirtualisasi*. Komunikasi ACM, 17(7), 412–421.
6. Halaman Manual Linux: `virsh(1)`, `qemu-img(1)`, `virt-install(1)`, `virt-host-validate(1)`.
