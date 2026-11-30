---
i18n:
  source: subjects/virtualization/h2-containers-oci-docker-podman.md
  source_hash: c322ea74002b
  status: translated
---

# H2: Kontainer, OCI, Docker, dan Podman

**Domain**: H — Virtualisasi dan Kontainer  
**ID Modul**: H2  
**Status**: Selesai  
**Prasyarat**: Model & Syscall Proses Linux, Sistem File Linux (`overlayfs`, VFS), Jaringan Linux (`veth`, bridge, NAT)

---

## 1. Pendahuluan dan Definisi Masalah

### 1.1 Kontainer Adalah Proses, Bukan VM Ringan
Kontainer Linux **bukan** mesin virtual. Ia tidak memiliki hypervisor, tidak ada emulasi BIOS, tidak ada perangkat keras virtual, dan tidak ada kernel tamu. Kontainer hanyalah satu atau lebih **proses Linux standar** yang berjalan langsung di kernel host, diisolasi dari seluruh sistem dengan batas visibilitas yang diterapkan kernel (**namespace**), kuota sumber daya (**cgroups v2**), dan pembatasan hak istimewa (**kemampuan**, **seccomp**, **LSMs**), yang dikemas dengan sistem file root portabel (**OCI image**).

Karena hanya ada satu kernel, startup container membutuhkan waktu milidetik (`fork` + `execve`) dan overhead memori mendekati nol. Namun, berbagi kernel host berarti:
- Anda tidak dapat menjalankan wadah kernel Windows pada kernel host Linux tanpa batas VM.
- Kerentanan kernel (misalnya, pipa kotor, bug eBPF/netfilter) mempengaruhi kernel bersama di semua container pada host tersebut.

### 1.2 Masalah Terpecahkan
Sebelum adanya container, penerapan aplikasi di seluruh lingkungan mengalami penyimpangan **"berfungsi di mesin saya"**: ketidakcocokan pustaka bersama (`glibc`, OpenSSL), konflik waktu proses Python/Node, dan konfigurasi host yang dapat berubah. Kontainer menyelesaikan masalah ini dengan menggabungkan biner aplikasi dan seluruh pohon ketergantungan ruang penggunanya ke dalam gambar OCI yang tidak dapat diubah dan dapat dialamatkan konten sambil mengisolasi status runtime.

### 1.3 Kompromi Rekayasa: Podman (Daemonless/Rootless) vs. Docker (`dockerd`)
| Dimensi | Podman (`libpod` + `crun`) | buruh pelabuhan (`dockerd` + `containerd`) |
| :--- | :--- | :--- |
| **Model Proses** | **Tanpa Daemon**: `fork`/`exec` per kontainer (monitor `conmon`) | **Daemonful**: `dockerd` + `containerd` milik root persisten |
| **Keamanan Tanpa Root** | Default kelas satu melalui namespace `user` & `pasta` | Opsional (`dockerd-rootless.sh`); instalasi standar memberikan akses setara root grup `docker` |
| **Integrasi Sistem** | Asli (unit `Quadlet` `.container` yang dikelola oleh `systemd`) | `dockerd` mengelola kebijakan mulai ulang secara independen dari `systemd` |
| **Ekosistem & Komposisi** | kompatibel dengan OCI; `podman compose` atau `podman kube play` | Standar CI/desktop de facto; `docker compose` & BuildKit matang |

---

## 2. Sejarah dan Terminologi

### 2.1 Evolusi
- **1979 — `chroot` (Unix V7)**: Mengubah direktori root proses (`/`), namun tidak mengisolasi PID, jaringan, atau IPC.
- **2000 — FreeBSD Jails / 2005 — Solaris Zones**: Virtualisasi tingkat OS awal dengan isolasi proses/jaringan.
- **2006–2008 — Linux `cgroups` & `namespaces`**: Google menyumbangkan kontainer proses (berganti nama menjadi *grup kontrol*), dan IBM/OpenVZ/Eric Biederman mengimplementasikan namespace kernel (`mnt`, `uts`, `ipc`, `pid`, `net`, `user`), mengaktifkan **LXC** (Linux Containers).
- **2013 — Docker**: Mempopulerkan container dengan menggabungkan LXC (kemudian `libcontainer`/`runc`) dengan **sistem file gabungan berlapis** (`AUFS`, kemudian `overlayfs`), `Dockerfile` deklaratif, dan model distribusi **registrasi** terpusat.
- **2015 — OCI (Open Container Initiative)**: Menstandardisasi **Spesifikasi Runtime** (`runc`), **Spesifikasi Gambar**, dan **Spesifikasi Distribusi** sehingga container bersifat netral terhadap vendor.
- **2018–sekarang — Podman & `cgroups v2`**: Red Hat memperkenalkan **Podman** sebagai alternatif tanpa daemon dan tanpa akar untuk daemon `dockerd` milik Docker, bersama dengan `cgroups v2` (hierarki terpadu) di Linux 4.5+.

### 2.2 Isolasi Kontainer dan Arsitektur OCI
Kontainer bukanlah mesin virtual ter-emulasi; kontainer adalah proses Linux biasa yang diatur oleh primitif isolasi kernel dan standar pengemasan terbuka:
- **Open Container Initiative (`OCI`) Image**: Arsip immutable yang dapat dialamatkan berdasarkan konten yang terdiri dari lapisan tar terurut (mewakili diff sistem file), dokumen konfigurasi JSON eksekusi, dan manifes kriptografi SHA-256.
- **Low-Level OCI Runtime (`runc` / `crun`)**: Biner ringan yang mengimplementasikan Spesifikasi Runtime OCI. Biner ini mengonsumsi bundel sistem file yang diekstrak (`config.json` + `rootfs/`), mengeksekusi syscall kernel dasar (`clone`, `unshare`, `pivot_root`), mengonfigurasi namespace dan cgroups, lalu memanggil `execve()` untuk meluncurkan proses target.
- **Container Runtime Interface (`CRI`)**: Antarmuka `gRPC` standar yang memungkinkan orkestrator kontainer (seperti Kubernetes `kubelet`) mengelola operasi siklus hidup di berbagai runtime tingkat tinggi (`containerd`, `CRI-O`) tanpa keterikatan vendor.
- **Eksekusi Kontainer Rootless**: Paradigma keamanan yang memungkinkan pengguna host tanpa hak istimewa untuk meluncurkan kontainer tanpa akses root atau daemon root. Dengan menggabungkan namespace user (`CLONE_NEWUSER`) dengan pemetaan UID/GID bawahan (`/etc/subuid`, `/etc/subgid`), root di dalam kontainer dipetakan ke UID tanpa hak istimewa di host, mencegah pengambilalihan host jika terjadi pelarian kontainer.

---

## 3. Dasar-dasar

### 3.1 Namespace Linux (Proses yang Dapat *Dilihat*)
Namespace mempartisi sumber daya kernel global sehingga proses di dalam namespace melihat instance terisolasinya sendiri:

| Ruang Nama | Bendera (`clone(2)`) | Isolat | Berkas Kernel (`/proc/<pid>/ns/`) |
| :--- | :--- | :--- | :--- |
| **Pasang** | `CLONE_NEWNS` | Titik pemasangan dan hierarki sistem file (`pivot_root`) | `mnt` |
| **PID** | `CLONE_NEWPID` | ID Proses (kontainer mendapat PID 1 sendiri) | `pid` |
| **Jaringan** | `CLONE_NEWNET` | NIC, alamat IP, tabel perutean, `nftables`, soket | `net` |
| **IPC** | `CLONE_NEWIPC` | Sistem V IPC, antrian pesan POSIX, memori bersama | `ipc` |
| **UTS** | `CLONE_NEWUTS` | Nama host dan nama domain NIS | `uts` |
| **Pengguna** | `CLONE_NEWUSER` | UID/GID dan kemampuan (root di dalam = tidak memiliki hak istimewa di luar) | `user` |
| **Grup** | `CLONE_NEWCGROUP` | Memvirtualisasikan tampilan `/proc/self/cgroup` | `cgroup` |
| **Waktu** | `CLONE_NEWTIME` | Offset `CLOCK_MONOTONIC` / `CLOCK_BOOTTIME` (Linux 5.6+) | `time` |

### 3.2 Grup Kontrol v2 (Proses yang *Digunakan*)
Meskipun namespace mengontrol visibilitas, **cgroups v2** (dipasang di `/sys/fs/cgroup` dalam mode terpadu) menerapkan batasan sumber daya dan penghitungan di seluruh rangkaian proses:
- **CPU**: `cpu.max` (misalnya `50000 100000` = 50% dari 1 inti), `cpu.weight` (bagian relatif, 1–10.000).
- **Memori**: `memory.high` (pembatas/pengambilan kembali), `memory.max` (batas keras; memicu pembunuh OOM dalam grup jika terlampaui), `memory.swap.max`.
- **PID**: `pids.max` (mencegah bom garpu).
- **I/O**: `io.max` (batas baca/tulis BPS dan IOPS per perangkat blok `major:minor`).

### 3.3 Lapisan Gambar `overlayfs`
- **Masalah**: Jika 20 kontainer semuanya dimulai dari `debian:12` (80 MB), menyalin `debian:12` 20 kali akan membuang 1,6 GB disk dan memperlambat startup.
- **Model Mental**: `overlayfs` adalah **sistem file gabungan** yang menumpuk lapisan gambar hanya-baca (`lowerdir`) di bawah satu lapisan tipis yang dapat ditulisi per wadah (`upperdir`), menampilkan pohon direktori terpadu (`merged`).
- **Mekanisme**:
  - **`lowerdir`**: Satu atau lebih lapisan gambar hanya-baca (mis., `base_os:runtime_deps:app_code`).
  - **`upperdir`**: Lapisan tunggal yang dapat ditulis untuk container yang sedang berjalan.
  - **`workdir`**: Direktori awal kosong pada sistem file yang sama dengan `upperdir` untuk operasi atom.
  - **`merged`**: Titik pemasangan terpadu yang terekspos sebagai `/` kontainer.
- **Contoh Minimal (Salinan & Whiteout)**:
  1. Kontainer terbaca `/etc/nginx/nginx.conf` → disajikan langsung dari `lowerdir` (tanpa disk ekstra).
  2. Kontainer menambahkan baris ke `/etc/nginx/nginx.conf` → `overlayfs` melakukan **penyalinan**, menyalin *seluruh* file ke `upperdir` sebelum memodifikasinya (`lowerdir` tetap tidak dapat diubah).
  3. Kontainer menjalankan `rm /usr/bin/curl` → `overlayfs` membuat file **whiteout** (perangkat karakter `0/0`) di `upperdir` yang menutupi `/usr/bin/curl` di `lowerdir`.
- **Mode Kegagalan (Penggembungan Gambar)**: Menjalankan `RUN apt-get install ...` di Lapisan 1 dan `RUN rm -rf /var/lib/apt/lists/*` di Lapisan 2 **tidak** mengecilkan gambar OCI—Layer 1 masih menyimpan byte yang dihapus, dan Lapisan 2 hanya menambahkan whiteout! Selalu bersihkan cache dalam instruksi *sama* `RUN`.

---

## 4. Arsitektur

### 4.1 Arsitektur Docker vs. Podman

```mermaid
flowchart LR
    subgraph Docker["Docker (Daemonful Model)"]
        DCLI["docker CLI"] -->|REST over Unix Socket| DOCKERD["dockerd (root)"]
        DOCKERD -->|gRPC| CONTAINERD["containerd"]
        CONTAINERD -->|Spawn| SHIM["containerd-shim-runc-v2"]
        SHIM -->|Exec| RUNC1["runc (exits after start)"]
        SHIM -->|Monitors| C1["Container Process"]
    end

    subgraph Podman["Podman (Daemonless Model)"]
        PCLI["podman CLI (user or root)"] -->|Fork/Exec| CONMON["conmon (tiny C monitor)"]
        PCLI -->|Exec| CRUN["crun / runc (exits after start)"]
        CRUN -->|Spawns| C2["Container Process"]
        CONMON -.->|Holds PTY & Exit Code| C2
    end
```


### 4.2 Perbedaan Utama Arsitektur
- **Docker**: Mengandalkan daemon `dockerd` milik root yang persisten (satu titik kegagalan jika dimulai ulang, meskipun `live-restore` memitigasinya). Semua perintah CLI `docker` adalah permintaan HTTP ke `/var/run/docker.sock`—artinya siapa pun yang memiliki akses ke `docker.sock` secara efektif memiliki **root** pada host.
- **Podman**: **Tanpa Daemon** (model `fork/exec`). Setiap container dipantau oleh proses `conmon` yang ringan (~2 MB RAM), terintegrasi secara native dengan `systemd` (unit `Quadlet` `.container`), dan mendukung container **rootless** tanpa daemon istimewa.

---

## 5. Mekanisme Internal

### 5.1 Urutan Syscall Pembuatan Kontainer
Saat `runc` atau `crun` memulai kontainer dari bundel OCI (`config.json` + `rootfs/`):
1. Membaca `config.json` (namespace, mount, jalur cgroup, kemampuan, profil BPF seccomp, `args`).
2. Menulis PID kontainer ke `/sys/fs/cgroup/<slice>/<container>/cgroup.procs` sehingga batasan berlaku *sebelum* kode pengguna dijalankan.
3. Memanggil `clone(CLONE_NEWPID | CLONE_NEWNS | CLONE_NEWNET | CLONE_NEWIPC | CLONE_NEWUTS | ...)` untuk membuat anak yang terisolasi.
4. Anak mengonfigurasi `uid_map`/`gid_map` (jika `CLONE_NEWUSER`), memasang `/proc`, `/sys`, `/dev`, dan mengeksekusi **`pivot_root(new_root, put_old)`** + `umount2(put_old, MNT_DETACH)` sehingga sistem file host sepenuhnya tidak dapat dijangkau.
5. Menghilangkan kemampuan pembatas (`prctl(PR_CAPBSET_DROP)`), memuat filter syscall **seccomp-BPF** (`seccomp(SECCOMP_SET_MODE_FILTER)`), menyetel `NO_NEW_PRIVS`, dan memanggil `execve()` pada kontainer `ENTRYPOINT`/`CMD`.
6. pintu keluar `runc`/`crun`; `conmon` (Podman) atau `containerd-shim` (Docker) tetap sebagai induk/subreaper yang memegang pipa stdio dan mencatat kode keluar.

### 5.2 Jaringan Tanpa Root (`slirp4netns` / `pasta`)
Pengguna yang tidak memiliki hak istimewa tidak dapat membuat pasangan `veth` di namespace jaringan akar host atau melampirkan ke `docker0`. Rootless Podman memecahkan masalah ini dengan membuat namespace `user` + `net` dan menjalankan **`pasta`** (Podman 5.0+) atau **`slirp4netns`** di ruang pengguna: ia melampirkan perangkat `tap` di dalam namespace `net` container dan menerjemahkannya Paket L2/L3 ke dalam syscall `socket()`/`connect()`/`bind()` standar yang tidak memiliki hak istimewa di namespace host.

---

## 6. Ketergantungan

| Ketergantungan | Komponen | Mengapa Diperlukan |
| :--- | :--- | :--- |
| **Kernel Linux >= 5.x** | `overlayfs`, `cgroups v2`, `namespaces`, `seccomp` | Menyediakan semua isolasi, kontrol sumber daya, dan sistem file gabungan primitif. |
| **Waktu Proses OCI** | `crun` (C, default di Podman) atau `runc` (Go, Docker) | Menerjemahkan OCI `config.json` ke dalam syscall kernel. |
| **`uidmap` (`newuidmap`/`newgidmap`)** | Paket `shadow-utils` / `uidmap` + `/etc/subuid`, `/etc/subgid` | Memberi pengguna yang tidak memiliki hak istimewa rentang UID/GID bawahan (misalnya, `100000:65536`) untuk namespace `user` yang tidak dapat di-root. |
| **Tumpukan Jaringan Tanpa Root** | `passt` (`pasta`) atau `slirp4netns` | Menyediakan konektivitas TCP/UDP/ICMP tanpa `CAP_NET_ADMIN` di namespace host. |
| **CNI / Netavark** | Jembatan `netavark` + `aardvark-dns` (Podman) atau `dockerd` | Mengelola pasangan jembatan root `veth`, IPAM, dan resolusi DNS kontainer. |

---

## 7. Antarmuka Baris Perintah (Referensi 13 Dimensi + Pedagogi 10 Bagian)

### 7.1 `podman`

#### Referensi Cepat 13 Dimensi
1. **Identitas biner**: `/usr/bin/podman`, disediakan oleh paket `podman` (Go biner menggunakan `libpod`).
2. **Tujuan & masalah terpecahkan**: CLI tanpa daemon dan berkemampuan root untuk membangun, menjalankan, dan mengelola container OCI dan Pod yang kompatibel dengan Kubernetes.
3. **Tata bahasa sintaksis**: `podman [global-options] <subcommand> [options] [target]` (misalnya, `podman run -d --name web -p 8080:80 nginx:alpine`).
4. **Opsi & pengubah**:
   - `-d` (lepaskan), `-it` (TTY interaktif), `--rm` (hapus otomatis saat keluar).
   - `--cpus`, `-m` / `--memory`, `--pids-limit`: kendala sumber daya cgroup v2.
   - `-v host:container[:Z]`: pengikatan mount (`:Z` menerapkan label SELinux pribadi).
   - `--userns=keep-id`: memetakan UID host langsung ke UID yang sama di dalam wadah tanpa akar.
5. **Input**: Bendera CLI, `Containerfile`/`Dockerfile`, gambar OCI dari registri, `stdin` ketika `-i` disetel.
6. **Output**: ID kontainer, tabel (`podman ps`), JSON (`--format json` atau `podman inspect`), log kontainer.
7. **Efek samping**: Menarik lapisan ke `~/.local/share/containers/storage` (tanpa root) atau `/var/lib/containers/storage` (rootful), membuat mount `overlayfs`, cakupan cgroup, dan proses `conmon`.
8. **Izin**: Berjalan sebagai pengguna yang tidak memiliki hak istimewa (tanpa root) secara default; `sudo podman` untuk rootful (jembatan `CAP_SYS_ADMIN` / host `veth`).
9. **Status keluar**: `0` sukses; Kesalahan perintah `125` Podman itu sendiri; Perintah kontainer `126` tidak dapat dipanggil; Perintah kontainer `127` tidak ditemukan; jika tidak, meneruskan kode keluar penampung itu sendiri.
10. **Verifikasi**: `podman ps -a`, `podman inspect <id>`, `podman stats`, `systemd-cgls`.
11. **Diagnosis kesalahan**:
    - `potentially insufficient UIDs or GIDs available in user namespace`: Centang `/etc/subuid` dan `/etc/subgid` lalu jalankan `podman system migrate`.
    - `Permission denied` pada pengikatan mount: Periksa label SELinux `:Z` atau `--userns=keep-id`.
12. **Penemuan**: `podman --help`, `podman <cmd> --help`, `man 1 podman`, `man 1 podman-run`.
13. **Catatan distribusi/versi**: RHEL 9 / Fedora mengirimkan Podman 4/5 dengan `netavark` + `crun` + `pasta`; Ubuntu 22.04/24.04 mengirimkan Podman 3/4 (`sudo apt install podman`).

#### Pedagogi Perintah 10 Bagian: `podman`
- **SEBUAH. Masalah & Motivasi**: Menjalankan layanan yang tidak tepercaya atau sangat bergantung langsung pada host akan mencemari `/usr/lib` dan berisiko dikompromikan oleh host; menjalankan daemon kontainer milik root (`dockerd`) masih menyisakan soket eskalasi hak root. `podman` menjalankan kontainer terisolasi di bawah UID Anda yang tidak memiliki hak istimewa dengan daemon nol.
- **B. Identitas Perintah**: `/usr/bin/podman` (paket `podman`, `libpod` + `crun`).
- **C. Tata Bahasa Sintaks**: `podman run [isolation_and_cgroup_flags] <image[:tag]> [command...]`
- **D. Penjelasan Token demi Token**:
  ``` pesta
  podman run -d --name api --read-only --cap-drop=ALL -m 256m -p 127.0.0.1:8080:8080 -v ./data:/data:Z ghcr.io/org/api:1.0
  ```
  - `run` — Menarik gambar jika hilang, membuat bundel OCI + namespace/cgroups, dan memulai proses.
  - `-d` — Melepaskan dari TTY; `conmon` menyimpan stdio dan mencatat ke jurnal/file.
  - `--name api` — Menetapkan nama kontainer deterministik (untuk `podman logs api`).
  - `--read-only` — Memasang rootf `overlayfs` read-only pada container (memblokir gangguan biner runtime).
  - `--cap-drop=ALL` — Menghapus semua kemampuan Linux (`CAP_NET_RAW`, `CAP_CHOWN`, dll.).
  - `-m 256m` — Menyetel `memory.max = 268435456` di cgroups v2.
  - `-p 127.0.0.1:8080:8080` — Memublikasikan port kontainer 8080 **hanya** pada loopback host (bukan `0.0.0.0`).
  - `-v ./data:/data:Z` — Mengikat `./data` dan memberi label ulang dengan konteks MCS SELinux pribadi (`:Z`).
  - `ghcr.io/org/api:1.0` — Referensi gambar OCI yang sepenuhnya memenuhi syarat.
- **E. Analisis Keputusan Rekayasa**: Mengikat `-p 127.0.0.1:8080:8080` dan bukan `-p 8080:8080` mencegah melewati ekspektasi firewall host (atau mengekspos layanan internal di `eth0`) saat berada di belakang proxy terbalik seperti `nginx`.
- **F. Semantik Input/Output**: Membaca lapisan gambar OCI dari penyimpanan/registrasi lokal; mencetak ID kontainer 64 karakter ke `stdout` dalam mode `-d`.
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi**:
  ``` pesta
  podman run --rm --read-only --cap-drop=ALL -m 64m alpine:3.20 cat /proc/self/status | grep CapEff
  # Keluaran: CapEff: 0000000000000000
  ```
- **H. Variasi & Contoh Kontra**:
  - *Variasi*: `--userns=keep-id` memetakan UID host Anda (misalnya `1000`) ke `1000` di dalam penampung sehingga file yang dipasang di bind sesuai dengan kepemilikan Anda.
  - *Contoh tandingan*: Menggunakan `:Z` pada direktori sistem bersama seperti `/home/user` akan memberi label ulang seluruh direktori home Anda menjadi `container_file_t`, sehingga merusak login SSH! Hanya gunakan `:Z` pada subdirektori data kontainer khusus.
- **SAYA. Verifikasi & Pemecahan Masalah**: Gunakan `podman inspect api` untuk memverifikasi `HostConfig.ReadonlyRootfs`, `Memory`, dan `State.OOMKilled`.
- **J. Penemuan & Transfer**: `man 1 podman-run`, `podman run --help`. Sintaks bendera 99% identik dengan `docker run`.

### 7.2 `docker`

#### Referensi Cepat 13 Dimensi
1. **Identitas biner**: `/usr/bin/docker`, disediakan oleh `docker-ce-cli` (upstream) atau `docker.io` (Debian/Ubuntu).
2. **Tujuan & masalah terpecahkan**: CLI Klien berkomunikasi dengan `dockerd` melalui `/var/run/docker.sock` (atau TCP/TLS) untuk mengelola container, image, jaringan, dan volume.
3. **Tata bahasa sintaksis**: `docker [global-options] <object> <verb> [options] [args]` (misalnya, `docker container ls`, `docker image build -t app:1.0 .`).
4. **Opsi & pengubah**: Sebagian besar kompatibel dengan CLI dengan `podman`; menambahkan `--restart=unless-stopped`, `--network`, `--mount type=bind,...`, `--security-opt`.
5. **Input**: CLI args, `Dockerfile`, tarball konteks build yang dialirkan ke `dockerd`/`buildkit`.
6. **Output**: Tabel berformat, `--format '{{json .}}'`, log build di `stdout`/`stderr`.
7. **Efek samping**: Mutasi status `dockerd` di `/var/lib/docker/`, membuat jembatan `docker0` dan rantai NAT `iptables`/`nftables`.
8. **Izin**: Membutuhkan `root` atau keanggotaan dalam grup `docker` (yang memberikan akses setara root tanpa kata sandi melalui `/var/run/docker.sock`).
9. **Status keluar**: Konvensi OCI yang sama (kesalahan daemon/CLI `125`, kesalahan eksekutif `126`, `127` tidak ditemukan, jika tidak, kode keluar kontainer).
10. **Verifikasi**: `docker ps -a`, `docker info`, `systemctl status docker containerd`.
11. **Diagnosis kesalahan**:
    - `Cannot connect to the Docker daemon at unix:///var/run/docker.sock`: `docker.service` dihentikan atau pengguna tidak berada dalam grup `docker`.
12. **Penemuan**: `docker --help`, `man 1 docker-run`, `https://docs.docker.com/reference/cli/docker/`.
13. **Catatan distribusi/versi**: RHEL 9 tidak mengirimkan Docker dalam repo dasar (menggunakan Podman); instal `docker-ce` dari repo resmi Docker jika diperlukan.

#### Pedagogi Perintah 10 Bagian: `docker`
- **SEBUAH. Masalah & Motivasi**: Membangun gambar OCI multi-arsitektur yang dapat direproduksi dan mengatur tumpukan lokal multi-kontainer (`docker compose`) melalui mesin BuildKit/kontainer terpusat.
- **B. Identitas Perintah**: `/usr/bin/docker` (`docker-ce-cli` / `docker.io`).
- **C. Tata Bahasa Sintaks**: `docker build [options] <context_path>` / `docker <object> <verb> [options]`
- **D. Penjelasan Token demi Token**:
  ``` pesta
  docker build --no-cache --pull -f Containerfile -t registry.example.com/app:1.2.0 .
  ```
  - `build` — Memanggil BuildKit untuk mengurai instruksi dan menghasilkan gambar OCI.
  - `--no-cache` — Mengabaikan lapisan perantara yang di-cache (memaksa pembaruan keamanan `apt`/`apk` baru).
  - `--pull` — Selalu memeriksa registri untuk intisari gambar dasar `FROM` yang lebih baru sebelum membuat.
  - `-f Containerfile` — Menentukan nama file alternatif, bukan `./Dockerfile` default.
  - `-t registry.example.com/app:1.2.0` — Menandai manifes gambar yang dihasilkan.
  - `.` — Membangun direktori konteks yang diberi tar dan dikirim ke BuildKit (difilter berdasarkan `.dockerignore`/`.containerignore`).
- **E. Analisis Keputusan Rekayasa**: Selalu teruskan `.` (atau subdirektori minimal) dengan `.dockerignore` tidak termasuk `.git/` dan `node_modules/`—jika tidak, `docker build .` akan memasukkan gigabyte file lokal ke dalam `dockerd` di setiap build.
- **F. Semantik Input/Output**: Mengalirkan konteks build ke `dockerd`/`buildkitd` melalui soket Unix; mencetak kemajuan BuildKit langkah demi langkah ke `stderr` dan intisari gambar akhir ke `stdout`.
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi**:
  ``` pesta
  gambar buruh pelabuhan memeriksa registry.example.com/app:1.2.0 --format '{{.Id}} {{.Architecture}}'
  ```
- **H. Variasi & Contoh Kontra**:
  - *Variasi*: `docker compose up -d --wait` memulai tumpukan multikontainer dan memblokir hingga pemeriksaan kesehatan berhasil.
  - *Contoh tandingan*: Menjalankan `docker build /` berupaya untuk tar seluruh sistem file root Anda sebagai konteks build!
- **SAYA. Verifikasi & Pemecahan Masalah**: Gunakan `docker system df` untuk memeriksa cache lapisan yang menggantung; periksa `journalctl -u docker` jika build hang pada penarikan jaringan.
- **J. Penemuan & Transfer**: `docker build --help`, `man 1 docker-build`. Transfer langsung ke `podman build`.

---

## 8. Bahasa Konfigurasi (`Containerfile` / `Dockerfile`)

### 8.1 Tingkat Karakter dan Mekanika Semantik
- **Parser**: `buildah` (digunakan oleh `podman build`) atau `BuildKit` (digunakan oleh `docker build`). Membaca baris demi baris dari atas ke bawah.

| Konstruksi Sintaks | Mekanika Tingkat Karakter | Efek & Kesalahan Semantik |
| :--- | :--- | :--- |
| **`\` (Kelanjutan Jalur)** | Garis miring terbalik tepat sebelum baris baru (`\n`) menggabungkan baris menjadi satu instruksi `RUN`. | Spasi tambahan *setelah* `\` menghentikan kelanjutan; komentar `#` di dalam pekerjaan `\` lanjutan `RUN` di BuildKit/Buildah, tetapi jaga skrip tetap bersih. |
| **`ENTRYPOINT ["/srv"]` vs `ENTRYPOINT /srv`** | **Bentuk eksekutif** menggunakan array tanda kutip ganda JSON `["/srv", "--port", "80"]`. **Bentuk cangkang** menghilangkan `[...]`. | **Aturan PID 1 yang penting**: Bentuk shell menggabungkan perintah dalam `/bin/sh -c "/srv"`, sehingga menjadikan `sh` PID 1. `sh` **tidak** meneruskan `SIGTERM` ke `/srv`, menyebabkan `podman stop` / Kubernetes hang selama 10–30 detik dan mengirim `SIGKILL`! Selalu gunakan **formulir eksekutif** `["..."]` (hanya tanda kutip ganda, jangan pernah tanda kutip tunggal `'...'` di JSON). |
| **`COPY src dest` vs `ADD`** | Sumber dan jalur tujuan yang dipisahkan spasi. | `COPY` menyalin file konteks build lokal secara deterministik. `ADD` mengekstrak tarbal secara otomatis dan mengambil URL—lebih memilih `COPY` agar dapat diprediksi. |
| **Caching Lapisan** | Setiap `RUN`, `COPY`, `ADD` melakukan hash pada teks instruksinya + checksum file masukan. | Tempatkan `COPY go.mod go.sum ./` + `RUN go mod download` *sebelum* `COPY . .` agar pengeditan sumber tidak membuat cache ketergantungan tidak valid. |

### 8.2 Petunjuk Utama dan Pembuatan Multi-Tahap

```dockerfile
# Stage 1: Build environment (discarded in final image)
FROM golang:1.22-alpine AS builder
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -o /out/server ./cmd/server

# Stage 2: Minimal runtime image
FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=builder /out/server /server
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/server"]
```

- **Pengecualian konteks**: Selalu buat `.containerignore` / `.dockerignore` (misalnya, `.git`, `node_modules`, `.env`) untuk mencegah bocornya rahasia dan membengkaknya tarball konteks build.
- **Validasi**: `hadolint Containerfile` (linter statis untuk praktik terbaik dan pemeriksaan keamanan).

---

## 9. Instalasi dan Implementasi

### 9.1 Instalasi Podman (Direkomendasikan Tanpa Daemon/Tanpa Root)
- **Debian / Ubuntu**:
  ``` pesta
  sudo apt update && sudo apt install -y podman uidmap lalu
  ```
- **RHEL 9 / Rocky / AlmaLinux**:
  ``` pesta
  sudo dnf install -y podman
  ```
- **Verifikasi ID Bawahan Tanpa Root**:
  ``` pesta
  grep "$USER" /etc/subuid /etc/subgid
  # Diharapkan: lux:100000:65536
  # Jika tidak ada: sudo usermod --add-subuids 100000-165535 --add-subgids 100000-165535 "$USER"
  ```

### 9.2 Instalasi Mesin Docker (Ubuntu/Debian)

```bash
# Using distro package (docker.io) or official Docker CE repository:
sudo apt update && sudo apt install -y docker.io
sudo systemctl enable --now docker
# Security note: adding a user to 'docker' grants root-equivalent privileges
sudo usermod -aG docker "$USER"
```


---

## 10. Verifikasi

1. **Verifikasi Runtime & Cgroup**:
   ``` pesta
   info podman --format '{{.Host.CgroupsVersion}} {{.Host.OCIRuntime.Name}} {{.Host.Security.Rootless}}'
   # Diharapkan: v2 gagal
   ```
2. **Namespace & Inspeksi Proses**:
   ``` pesta
   podman jalankan -d --nama verifikasi-nginx -p 8080:80 nginx:alpine
   keriting -Saya http://127.0.0.1:8080
   # Amati proses container langsung di host:
   ps -ef | terima nginx
   ls -l /proc/$(podman memeriksa -f '{{.State.Pid}}' verifikasi-nginx)/ns/
   ```

---

## 11. Pemecahan masalah

### 11.1 Metode Diagnostik Terstruktur 10 Langkah
1. **Identifikasi fase**: Kegagalan penarikan/pembangunan gambar, kegagalan permulaan kontainer, crash waktu proses, atau kegagalan jaringan/volume?
2. **Periksa status kontainer & kode keluar**: `podman ps -a` / `docker ps -a` (Keluar 137 = `SIGKILL`/OOM; Keluar 139 = `SIGSEGV`; Keluar 1 = kesalahan aplikasi).
3. **Periksa log kontainer**: `podman logs --tail 50 <name>`.
4. **Periksa status OCI lengkap**: `podman inspect <name>` (periksa `State.OOMKilled`, `State.Error`, `Mounts`, `NetworkSettings`).
5. **Periksa host cgroup/acara OOM**: `dmesg -T | grep -i -E 'oom|killed process'`.
6. **Verifikasi penyimpanan & ruang disk**: `podman system df` / `df -h /var/lib/containers`.
7. **Verifikasi namespace pengguna (tanpa root)**: `cat /etc/subuid /etc/subgid`, `podman unshare cat /proc/self/uid_map`.
8. **Verifikasi SELinux/AppArmor**: `ausearch -m avc -ts recent` (periksa `:Z` yang hilang pada pengikatan pengikat).
9. **Uji secara interaktif**: `podman run --rm -it --entrypoint /bin/sh <image>` untuk melewati `ENTRYPOINT` yang gagal.
10. **Verifikasi jaringan**: `podman network inspect <net>`, `ss -tulnp` di host, `podman exec <name> ip addr`.

### 11.2 Mode Kegagalan Umum
- **Kode Keluar 137 (`OOMKilled: true`)**: Kontainer melebihi `memory.max`. *Perbaikan*: Tingkatkan batas `-m` atau perbaiki kebocoran memori aplikasi.
- **Ikat mount `Permission denied` di Podman tanpa root**: Direktori host dimiliki oleh host UID 1000, tetapi container berjalan sebagai UID 101 (`nginx`), yang dipetakan ke host UID `100100` (tidak dapat membaca file UID 1000). *Perbaikan*: Gunakan `--userns=keep-id` atau `podman unshare chown 101:101 ./data`.

---

## 12. Keamanan

- **Jangan pernah dijalankan sebagai hak istimewa (`--privileged`)**: Memberikan semua kemampuan Linux, menonaktifkan seccomp/AppArmor/SELinux, dan mengekspos host `/dev/*`—setara dengan root pada host.
- **Tanda runtime dengan hak istimewa paling rendah**:
  ``` pesta
  podman jalankan -d --read-only --tmpfs /tmp:rw,noexec,nosuid \
    --cap-drop=SEMUA --keamanan-opt=tidak ada hak istimewa baru:benar \
    --pids-limit=100 -m 256m --cpus=0,5 \
    --pengguna 65532:65532 gambar saya:1.0
  ```
- **Keamanan Rantai Pasokan**: Menyematkan gambar dasar dengan intisari SHA-256 yang tidak dapat diubah (`FROM alpine@sha256:...`), memindai gambar untuk CVE (`trivy image`), menghasilkan SBOM (`syft`), dan memverifikasi tanda tangan (`cosign verify`).
- **Rahasia**: Jangan pernah memasukkan rahasia ke dalam `ENV`, `ARG`, atau `COPY` di `Containerfile` (rahasia tetap ada di lapisan gambar). Meneruskan rahasia saat runtime melalui file `tmpfs` yang terpasang atau volume Rahasia orkestrator.

---

## 13. Rekayasa Lanjutan

- **Podman Pods & Pembuatan YAML Kubernetes**: Podman secara asli mengelompokkan container ke dalam namespace jaringan/IPC bersama (`podman pod create`), dan dapat mengekspor/mengimpor Kubernetes Pod YAML (`podman kube generate`, `podman kube play`).
- **Systemd Quadlets (Podman 4.4+)**: File unit deklaratif `.container`, `.network`, dan `.volume` di `/etc/containers/systemd/` atau `~/.config/containers/systemd/` yang dikompilasi oleh `systemd` menjadi unit layanan asli saat boot—menghilangkan kerapuhan Skrip `podman generate systemd`.
- **Ukuran Gambar & Pengoptimalan Kinerja**: Pembuatan multi-tahap + gambar distroless/scratch mengurangi permukaan serangan (tidak ada `sh`, `curl`, atau manajer paket di dalam wadah) dan memotong waktu penarikan registri di seluruh kluster.

---

## 14. Laboratorium: Wadah Tanpa Root, Ruang Nama, Grup C, dan Injeksi Kesalahan

1. **Tujuan Pembelajaran**: Memeriksa primitif kernel container (`ns`, `cgroups v2`, `overlayfs`) pada host dan mendiagnosis kesalahan pemetaan UID tanpa root dan OOM.
2. **Pengetahuan yang Diperlukan**: Izin Linux, Bagian 3 & 7 modul ini.
3. **Lingkungan yang Diperlukan**: Host Linux dengan `cgroups v2` dan `podman` terinstal.
4. **Topologi**:
   ```
   Pengguna Host (UID 1000) --[pengguna]--> Root Kontainer (UID 0 = Host 1000)
                                  -> Aplikasi Kontainer (UID 100 = Host 100099)
   ```
5. **Rencana Pengalamatan & Penamaan**: Kontainer `lab-app` terikat pada `127.0.0.1:8088:80`.
6. **Kondisi Awal**: Podman Tanpa Root dikonfigurasi (`/etc/subuid` diisi untuk pengguna saat ini).
7. **Tugas**:
   - Mulai wadah dengan sumber daya terbatas: `podman run -d --name lab-app --memory=64m --pids-limit=50 -p 127.0.0.1:8088:80 nginx:alpine`.
   - Temukan PID host: `HPID=$(podman inspect -f '{{.State.Pid}}' lab-app)`.
   - Periksa namespace dan batas cgroupnya: `ls -l /proc/$HPID/ns/` dan `cat /proc/$HPID/cgroup`.
8. **Perilaku yang Diharapkan**: Kontainer menyajikan HTTP 200 di `127.0.0.1:8088`; host `ps` menunjukkan `nginx` berjalan di bawah pengguna Anda yang tidak memiliki hak istimewa.
9. **Perintah Verifikasi**:
   - `curl -sI http://127.0.0.1:8088 | head -n 1` → `HTTP/1.1 200 OK`
   - `podman unshare cat /proc/self/uid_map` → menampilkan UID 0 yang dipetakan ke UID host, ditambah rentang bawahan.
10. **Skenario Kegagalan (Injeksi Kesalahan)**:
    - *Kesalahan A (OOM)*: `podman run --rm -m 32m --memory-swap=32m alpine sh -c 'dd if=/dev/zero of=/dev/shm/fill bs=1M count=50'`.
    - *Kesalahan B (Pemetaan UID)*: `mkdir -p ~/lab-vol && chmod 700 ~/lab-vol && podman run --rm -v ~/lab-vol:/data:Z alpine sh -c 'su -s /bin/sh nobody -c "touch /data/test"'`.
11. **Panduan Mengatasi Masalah Sistematis**:
    - Untuk Kesalahan A: Periksa kode keluar (`echo $?` → `137`) dan `dmesg` / `journalctl --user` untuk `Memory cgroup out of memory`.
    - Untuk Kesalahan B: `nobody` (UID 65534) dipetakan ke host bawahan UID `165533`, yang tidak memiliki akses tulis ke `~/lab-vol` (`chmod 700`, dimiliki oleh host UID 1000). Perbaiki melalui `podman unshare chown` atau `--userns=keep-id`.
12. **Pembersihan dan Pemulihan**:
    ``` pesta
    podman rm -f aplikasi lab; rm -rf ~/lab-vol
    ```
13. **Eksperimen Lebih Lanjut**: Buat Podman Quadlet `~/.config/containers/systemd/lab.container`, jalankan `systemctl --user daemon-reload && systemctl --user start lab`, dan verifikasi restart otomatis saat kill.

---

## 15. Penilaian

- **Level 1 (Recall)**: Cantumkan 7 namespace Linux utama dan jelaskan kontrol `cgroups v2` yang tidak dimiliki namespace.
- **Level 2 (Pemahaman)**: Menjelaskan perilaku penyalinan dan whiteout `overlayfs` saat container memodifikasi dan menghapus file dari lapisan gambar bawah.
- **Level 3 (Aplikasi)**: Tulis `Containerfile` multi-tahap yang mengkompilasi biner statis dan menyalinnya ke gambar `distroless` non-root, memperlihatkan port `8080`.
- **Level 4 (Analisis)**: Kontainer segera keluar dengan status `137` meskipun host memiliki RAM kosong sebesar 16 GB. Jelaskan mekanisme pasti yang mematikannya dan cara memastikannya.
- **Level 5 (Arsitektur)**: Bandingkan Docker (`dockerd` + `containerd`) vs. Podman (`conmon` + `crun` + `pasta`) dalam hal permukaan serangan, integrasi `systemd`, dan operasi tanpa akar untuk benteng/bangunan multi-pengguna server.

---

## 16. Referensi

1. Waktu Proses & Spesifikasi Gambar Open Container Initiative (OCI): `https://github.com/opencontainers/runtime-spec` dan `https://github.com/opencontainers/image-spec`
2. Dokumentasi Kernel Linux — Grup Kontrol v2: `https://docs.kernel.org/admin-guide/cgroup-v2.html`
3. Dokumentasi Kernel Linux — Sistem File Overlay: `https://docs.kernel.org/filesystems/overlayfs.html`
4. Dokumentasi Resmi Podman: `https://docs.podman.io/en/latest/`
5. Dokumentasi Resmi Mesin Docker: `https://docs.docker.com/engine/`
6. Halaman Manual Linux: `namespaces(7)`, `user_namespaces(7)`, `cgroups(7)`, `seccomp(2)`, `capabilities(7)`, `podman(1)`.
