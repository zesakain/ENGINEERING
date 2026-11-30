---
i18n:
  source: subjects/virtualization/h1-virtualization-kvm-libvirt.md
  source_hash: 3c7fc1c14c2e
  status: translated
---

# H1: Virtualisasi Hardware, Internal Hypervisor KVM, dan Manajemen Libvirt

**Domain:** H — Virtualisasi, Container Runtime & Kubernetes  
**Status:** Complete  
**Prasyarat:** Arsitektur Linux (`b1`), siklus hidup proses (`b2`), manajemen penyimpanan (`c2`).

---

## 1. Tantangan Rekayasa: Multiplexing Bare-Metal dan Virtualisasi Hypervisor

Beban kerja pusat data modern tidak mampu lagi mendedikasikan perangkat keras server fisik secara eksklusif hanya untuk satu aplikasi. Menjalankan DNS resolver ringan atau portal web internal langsung pada server fisik 64-core dengan RAM 256 GiB akan membuang lebih dari 90% kapasitas komputasi dan daya listrik. Untuk mengatasi inefisiensi ini, hypervisor mempartisi sumber daya komputasi fisik menjadi **Mesin Virtual (Virtual Machines / VM)** yang terisolasi, di mana masing-masing VM menjalankan kernel sistem operasi guest yang sepenuhnya independen.

Dalam ekosistem Linux, teknologi virtualisasi enterprise terdepan adalah **KVM (Kernel-based Virtual Machine)**. Berbeda dengan hypervisor tipe-2 desktop yang berjalan murni di userspace, KVM mengubah kernel Linux menjadi **Hypervisor Bare-Metal Tipe-1** menggunakan ekstensi perangkat keras CPU (Intel VT-x / AMD-V). KVM mengeksekusi instruksi CPU guest secara langsung pada prosesor fisik pada kecepatan native, sementara **QEMU (Quick Emulator)** menyediakan emulasi perangkat userspace (PCI bus, konsol serial, virtio virtual NIC, dan pengontrol blok penyimpanan). Mengelola baris perintah QEMU yang kompleks secara manual sangat rentan terhadap kesalahan; oleh karena itu administrator menggunakan **libvirt** untuk mendefinisikan VM secara deklaratif sebagai spesifikasi domain XML.

Misi operasional kita dalam modul ini:
- Melakukan audit dan menginisialisasi ekstensi virtualisasi hardware KVM pada server Debian 12 di `10.0.1.10`.
- Menginstal dan mengonfigurasi daemon `libvirt` serta CLI administratif `virsh`.
- Membangun storage pool khusus dan jaringan virtual NAT/bridged (`virbr0`).
- Menulis definisi spesifikasi domain XML tingkat produksi untuk VM guest perusahaan.
- Melakukan provisi, booting, dan memeriksa siklus hidup VM melalui `virsh`.
- Menyuntikkan kegagalan virtualisasi (CPU VT-x tidak ditemukan, ketidakcocokan format disk, kehilangan carrier bridge), mendiagnosisnya, dan memperbaikinya.

---

## 2. Langkah 1: Audit Ekstensi Virtualisasi CPU dan Instalasi KVM/Libvirt

Masuk ke server `10.0.1.10` dan verifikasi dukungan virtualisasi hardware CPU:

```bash
egrep -c '(vmx|svm)' /proc/cpuinfo
```

### Memahami perintah audit perangkat keras

- `/proc/cpuinfo`: File pseudo-kernel virtual yang mencantumkan flag dan kemampuan prosesor.
- `vmx`: Intel Virtual Machine Extensions (VT-x).
- `svm`: AMD Secure Virtual Machine (AMD-V).
- Jika jumlah hitungan output lebih besar dari `0`, virtualisasi berbantuan hardware didukung oleh CPU fisik. Jika `0`, virtualisasi tidak didukung atau dinonaktifkan di BIOS/UEFI motherboard.

Sekarang instal paket KVM, QEMU, dan libvirt:

```bash
sudo apt-get update && sudo apt-get install -y qemu-kvm libvirt-daemon-system libvirt-clients bridge-utils virtinst libguestfs-tools
```

### Memahami paket-paket yang diinstal

- `qemu-kvm`: Emulator QEMU yang dibangun dengan dukungan akselerasi kernel KVM langsung.
- `libvirt-daemon-system`: File layanan systemd dan daemon (`libvirtd`) yang mengelola siklus hidup VM, pool penyimpanan, dan switch virtual.
- `libvirt-clients`: Klien manajemen command-line, terutama `virsh`.
- `bridge-utils`: Alat untuk memeriksa software bridge Linux (`brctl`).
- `virtinst`: Helper provisi CLI (`virt-install`, `virt-clone`).
- `libguestfs-tools`: Utilitas inspeksi dan modifikasi disk mesin virtual secara offline (`guestfish`).

Pastikan layanan `libvirtd` berjalan dan diaktifkan saat boot:

```bash
sudo systemctl enable --now libvirtd
sudo systemctl is-active libvirtd
```

Verifikasi bahwa modul kernel KVM telah dimuat:

```bash
lsmod | grep kvm
```

Output yang diharapkan:
```
kvm_intel             368640  0
kvm                  1052672  1 kvm_intel
irqbypass              16384  1 kvm
```

---

## 3. Langkah 2: Mengonfigurasi Storage Pool dan Jaringan Virtual (/etc/libvirt/qemu/networks/default.xml)

Libvirt mengabstraksikan penyimpanan fisik dan jaringan ke dalam definisi XML modular.

Periksa jaringan virtual default:

```bash
sudo virsh net-dumpxml default
```

Jika tidak aktif, jalankan dan aktifkan jaringan NAT virtual default:

```bash
sudo virsh net-start default || true
sudo virsh net-autostart default
sudo virsh net-list --all
```

Output yang diharapkan:
```
 Name      State    Autostart   Persistent
--------------------------------------------
 default   active   yes         yes
```

Periksa antarmuka bridge kernel yang dibuat oleh libvirt:

```bash
ip addr show dev virbr0
```

`virbr0` adalah Linux software bridge internal yang dikonfigurasi dengan IP `192.168.122.1/24`. Libvirt secara otomatis mengonfigurasi `dnsmasq` untuk melayani DHCP dan DNS bagi guest yang terhubung ke bridge ini, serta menyisipkan aturan `iptables`/`nftables` untuk me-NAT lalu lintas keluar guest ke jaringan fisik.

Sekarang buat pool penyimpanan berbasis direktori khusus di `/var/lib/libvirt/images/production-pool`:

```bash
sudo mkdir -p /var/lib/libvirt/images/production-pool
sudo virsh pool-define-as production-pool dir --target /var/lib/libvirt/images/production-pool
sudo virsh pool-build production-pool
sudo virsh pool-start production-pool
sudo virsh pool-autostart production-pool
sudo virsh pool-list
```

---

## 4. Langkah 3: Membuat Volume Disk QCOW2 Copy-On-Write Cepat

Format disk raw mengalokasikan setiap byte secara langsung di disk fisik. Dalam lingkungan produksi, KVM menggunakan format **QCOW2 (QEMU Copy-On-Write versi 2)**:
- Thin-provisioned (hanya memakan ruang disk fisik saat data ditulis).
- Mendukung snapshot internal.
- Mendukung kompresi transparan zlib/zstd.

Buat disk QCOW2 berukuran 10 GiB untuk VM guest kita `guest-web01`:

```bash
sudo qemu-img create -f qcow2 /var/lib/libvirt/images/production-pool/guest-web01.qcow2 10G
```

Periksa metadata disk:

```bash
qemu-img info /var/lib/libvirt/images/production-pool/guest-web01.qcow2
```

Output yang diharapkan:
```
image: /var/lib/libvirt/images/production-pool/guest-web01.qcow2
file format: qcow2
virtual size: 10 GiB (10737418240 bytes)
disk size: 196 KiB
cluster_size: 65536
Format specific information:
    compat: 1.1
    compression type: zlib
```
Perhatikan bahwa meskipun ukuran virtualnya adalah 10 GiB, penggunaan disk fisik yang sebenarnya hanya 196 KiB!

---

## 5. Langkah 4: Menulis Spesifikasi XML Domain Libvirt (/etc/libvirt/qemu/guest-web01.xml)

Domain libvirt dideklarasikan dalam format XML terstruktur. Buat definisi produksi berperforma tinggi menggunakan driver paravirtualized `virtio`:

```bash
sudo tee /etc/libvirt/qemu/guest-web01.xml << 'EOF' > /dev/null
<domain type='kvm'>
  <name>guest-web01</name>
  <uuid>d7a6e111-2222-3333-4444-555566667777</uuid>
  <memory unit='KiB'>2097152</memory>
  <currentMemory unit='KiB'>2097152</currentMemory>
  <vcpu placement='static'>2</vcpu>
  <os>
    <type arch='x86_64' machine='q35'>hvm</type>
    <boot dev='hd'/>
  </os>
  <features>
    <acpi/>
    <apic/>
  </features>
  <cpu mode='host-passthrough' check='none'/>
  <clock offset='utc'/>
  <on_poweroff>destroy</on_poweroff>
  <on_reboot>restart</on_reboot>
  <on_crash>destroy</on_crash>
  <devices>
    <emulator>/usr/bin/qemu-system-x86_64</emulator>
    <!-- Paravirtualized VirtIO Storage Controller -->
    <disk type='file' device='disk'>
      <driver name='qemu' type='qcow2' cache='none' io='native'/>
      <source file='/var/lib/libvirt/images/production-pool/guest-web01.qcow2'/>
      <target dev='vda' bus='virtio'/>
      <address type='pci' domain='0x0000' bus='0x04' slot='0x00' function='0x0'/>
    </disk>
    <!-- Paravirtualized VirtIO Network Adapter -->
    <interface type='network'>
      <mac address='52:54:00:11:22:33'/>
      <source network='default'/>
      <model type='virtio'/>
      <address type='pci' domain='0x0000' bus='0x01' slot='0x00' function='0x0'/>
    </interface>
    <!-- Serial and Console for Headless Management -->
    <serial type='pty'>
      <target type='isa-serial' port='0'>
        <model name='isa-serial'/>
      </target>
    </serial>
    <console type='pty'>
      <target type='serial' port='0'/>
    </console>
    <graphics type='vnc' port='-1' autoport='yes' listen='127.0.0.1'/>
  </devices>
</domain>
EOF
```

### Memahami konfigurasi yang baru saja dibuat baris demi baris

- `<domain type='kvm'>`: Mengaktifkan virtualisasi KVM terakselerasi hardware langsung daripada emulasi software murni (`type='qemu'`).
- `<memory unit='KiB'>2097152</memory>`: Mengalokasikan tepat 2 GiB (2.097.152 KiB) RAM untuk guest.
- `<vcpu placement='static'>2</vcpu>`: Menetapkan 2 core CPU virtual yang dipetakan ke thread host fisik.
- `<cpu mode='host-passthrough'/>`: Mengekspos model CPU host yang persis, ekstensi set instruksi (AVX2, AES-NI), dan topologi cache langsung ke dalam VM guest tanpa masking fitur CPU.
- `<disk type='file' device='disk'>`:
  - `driver name='qemu' type='qcow2'`: Menyatakan bahwa QEMU menangani format image QCOW2.
  - `cache='none' io='native'`: **Tuning Performa Krusial:** Melewati page cache host dan menggunakan Asynchronous I/O kernel Linux (`io_submit()`), memberikan kecepatan penyimpanan blok langsung tanpa latensi double-buffering.
  - `target dev='vda' bus='virtio'`: Menggunakan driver paravirtualized `virtio-blk`. Alih-alih mengemulasikan controller IDE/SATA yang lambat, kernel guest berkomunikasi langsung dengan QEMU melalui shared-memory ring buffers.
- `<interface type='network'>`:
  - `model type='virtio'`: Kartu jaringan paravirtualized `virtio-net` yang mampu mencapai throughput multi-gigabit.
  - `source network='default'`: Menjembatani (bridge) guest ke switch virtual `virbr0`.
- `<serial type='pty'>` dan `<console type='pty'>`: Membuat pemetaan pseudo-terminal. Mengizinkan administrator terhubung langsung ke prompt login guest melalui baris perintah via `virsh console guest-web01` tanpa memerlukan klien desktop grafis.
- `<graphics type='vnc' listen='127.0.0.1'/>`: Menjalankan server VNC lokal yang hanya mendengarkan pada antarmuka loopback untuk akses grafis darurat melalui SSH port forwarding.

---

## 6. Langkah 5: Mendefinisikan, Booting, dan Mengelola Siklus Hidup Domain via virsh

Daftarkan definisi XML domain ke dalam libvirt:

```bash
sudo virsh define /etc/libvirt/qemu/guest-web01.xml
```

Nyalakan mesin virtual:

```bash
sudo virsh start guest-web01
```

Verifikasi status domain yang aktif:

```bash
sudo virsh list --all
```

Output yang diharapkan:
```
 Id   Name           State
------------------------------
 1    guest-web01    running
```

Periksa metrik alokasi CPU dan memori real-time:

```bash
sudo virsh dominfo guest-web01
```

Output yang diharapkan:
```
Id:             1
Name:           guest-web01
UUID:           d7a6e111-2222-3333-4444-555566667777
OS Type:        hvm
State:          running
CPU(s):         2
Max memory:     2097152 KiB
Used memory:    2097152 KiB
Persistent:     yes
Autostart:      no
```

Kueri proses QEMU yang aktif di host:

```bash
ps aux | grep "[q]emu-system-x86_64"
```

Perhatikan bahwa dari perspektif kernel Linux host, sebuah mesin virtual hanyalah proses Linux standar (`qemu-system-x86_64`) yang menjalankan thread untuk setiap vCPU!

---

## 7. Langkah 6: Break It, Diagnose It, Fix It (Rekayasa Kegagalan)

---

### Skenario Kegagalan 1: Ketidakcocokan Format Disk Memblokir Startup Domain

**Kesalahan yang Disuntikkan:**  
Seorang engineer mengonversi disk ke format `raw`, tetapi XML domain masih menentukan `type='qcow2'`:

```bash
sudo qemu-img convert -O raw /var/lib/libvirt/images/production-pool/guest-web01.qcow2 /var/lib/libvirt/images/production-pool/guest-web01.raw
sudo sed -i 's|guest-web01.qcow2|guest-web01.raw|' /etc/libvirt/qemu/guest-web01.xml
sudo virsh define /etc/libvirt/qemu/guest-web01.xml
sudo virsh destroy guest-web01 || true
sudo virsh start guest-web01
```

**Gejala yang Teramati:**  
Domain gagal boot atau melaporkan kerusakan format disk:

```
error: Failed to start domain 'guest-web01'
error: internal error: process exited while connecting to monitor: qemu-system-x86_64: -blockdev ...: Image is not in qcow2 format
```

**Prosedur Diagnostik:**  
1. Periksa format sebenarnya dari image disk menggunakan `qemu-img info`:
   ```bash
   qemu-img info /var/lib/libvirt/images/production-pool/guest-web01.raw
   ```
   Output: `file format: raw`.
2. Perhatikan konfigurasi XML mendeklarasikan `driver type='qcow2'`. QEMU memeriksa magic bytes pada offset 0 (`QFI\xfb`). Karena disk raw tidak memiliki header ini, QEMU dengan aman menolak untuk melakukan booting.

**Solusi:**  
Edit XML domain agar cocok dengan tipe driver disk yang sebenarnya (`type='raw'`):

```bash
sudo virsh edit guest-web01
```
Ubah `<driver name='qemu' type='qcow2'.../>` menjadi `<driver name='qemu' type='raw'.../>`. Mulai domain:

```bash
sudo virsh start guest-web01
```
Output: `Domain 'guest-web01' started`.

---

### Skenario Kegagalan 2: Antarmuka Bridge Mati Menyebabkan Kegagalan Inisialisasi Jaringan

**Kesalahan yang Disuntikkan:**  
Seorang administrator mematikan jaringan virtual `default`:

```bash
sudo virsh net-destroy default
sudo virsh start guest-web01
```

**Gejala yang Teramati:**  
Startup domain terhenti dengan kesalahan antarmuka jaringan:

```
error: Failed to start domain 'guest-web01'
error: Cannot get interface MTU on 'virbr0': No such device
```

**Prosedur Diagnostik:**  
1. Periksa status jaringan virtual:
   ```bash
   sudo virsh net-list --all
   ```
   Output: `default inactive`.
2. Periksa tabel antarmuka host:
   ```bash
   ip link show dev virbr0
   ```
   Output mengonfirmasi bahwa `virbr0` hilang dari stack jaringan kernel.

**Solusi:**  
Restart jaringan virtual dan aktifkan kembali autostart:

```bash
sudo virsh net-start default
sudo virsh net-autostart default
sudo virsh start guest-web01
```

---

## 8. Langkah 7: Tantangan Penguasaan Praktis & Kriteria Penerimaan

Tulis skrip snapshot VM otomatis dan verifikasi status `/usr/local/bin/vm-snapshot-manager.sh`:

1. **Persyaratan:**
   - Menerima nama VM sebagai `$1` dan nama snapshot sebagai `$2`.
   - Memeriksa apakah domain telah terdefinisi di `libvirt`.
   - Membuat snapshot live QCOW2 eksternal yang konsisten (crash-consistent) menggunakan `virsh snapshot-create-as`.
   - Menampilkan daftar semua snapshot aktif untuk VM tersebut.
   - Mencatat operasi ke `/var/log/vm-snapshots.log`.
   - Keluar dengan status `0` jika berhasil.

### Implementasi Skrip

```bash
sudo nano /usr/local/bin/vm-snapshot-manager.sh
```

Masukkan skrip berikut ke dalam file:

```bash
#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 2 ]; then
    echo "Usage: $0 <vm-name> <snapshot-name>" >&2
    exit 1
fi

VM_NAME="$1"
SNAP_NAME="$2"
LOG_FILE="/var/log/vm-snapshots.log"

echo "[$(date)] Requesting snapshot '${SNAP_NAME}' for domain '${VM_NAME}'..." >> "$LOG_FILE"

# Verify domain exists
if ! virsh dominfo "$VM_NAME" >/dev/null 2>&1; then
    echo "[ERROR] Domain '$VM_NAME' does not exist in libvirt!" >&2
    exit 1
fi

# Create snapshot
virsh snapshot-create-as \
    --domain "$VM_NAME" \
    --name "$SNAP_NAME" \
    --description "Automated operational snapshot taken on $(date)" \
    --disk-only \
    --atomic

echo "[$(date)] Successfully created snapshot '${SNAP_NAME}' for '${VM_NAME}'" >> "$LOG_FILE"

echo "Current snapshots for $VM_NAME:"
virsh snapshot-list "$VM_NAME"
exit 0
```

Buat skrip dapat dieksekusi:

```bash
sudo chmod 750 /usr/local/bin/vm-snapshot-manager.sh
```

Jalankan dan uji pengelola snapshot:

```bash
sudo /usr/local/bin/vm-snapshot-manager.sh guest-web01 snap-initial && echo "Exit code: $?"
cat /var/log/vm-snapshots.log
```

Output yang diharapkan:
```
Current snapshots for guest-web01:
 Name           Creation Time               State
------------------------------------------------------------
 snap-initial   2026-11-30 ...              disk-snapshot

Exit code: 0
```
Penyimpanan mesin virtual dan manajemen siklus hidup domain telah terverifikasi sepenuhnya.
