---
i18n:
  source: subjects/virtualization/h3-kubernetes-foundations.md
  source_hash: b34291128641
  status: translated
---

# H3: Yayasan Kubernetes dan Orkestrasi Kontainer

**Domain**: H — Virtualisasi dan Kontainer  
**ID Modul**: H3  
**Status**: Selesai  
**Prasyarat**: H2 (Container, OCI, Docker, Podman), Jaringan Linux (`iptables`/`nftables`, DNS, BGP/VXLAN), TLS/PKI

---

## 1. Pendahuluan dan Definisi Masalah

### 1.1 Mengapa Orkestrasi Kontainer Ada
Menjalankan beberapa container pada satu host dengan `podman` atau `docker` sangatlah mudah. Menjalankan ratusan layanan mikro di lusinan node fisik atau virtual menimbulkan masalah sistem terdistribusi yang sulit:
- **Penempatan & Pengepakan Bin**: Node manakah yang memiliki cukup CPU, memori, dan GPU untuk menjalankan container baru tanpa membuat tetangganya kelaparan?
- **Penyembuhan Mandiri**: Jika sebuah node kehilangan daya atau proses terhenti, apa yang akan menjadwal ulang beban kerja di tempat lain?
- **Penemuan Layanan & Penyeimbangan Beban**: IP Kontainer bersifat sementara; bagaimana klien menemukan replika yang sehat secara dinamis?
- **Peluncuran Tanpa Waktu Henti**: Bagaimana cara Anda meningkatkan aplikasi di 50 instans, memverifikasi kondisi, dan melakukan roll back secara otomatis jika terjadi kegagalan?

**Kubernetes (K8s)** memecahkan masalah ini menggunakan **arsitektur loop kontrol deklaratif**: operator mendeklarasikan *keadaan yang diinginkan* (manifes YAML/JSON), dan pengontrol terdistribusi terus-menerus merekonsiliasi *keadaan aktual* menuju *keadaan yang diinginkan*.

### 1.2 Kompromi Rekayasa: Kubernetes vs. Podman / Systemd Host Tunggal
| Dimensi | Podman Host Tunggal (`Quadlet` + `systemd`) | Kubernet (`kube-apiserver` + `etcd` + CNI) |
| :--- | :--- | :--- |
| **Kompleksitas Operasional** | **Minimal**: 1 host, unit `systemd` asli, `journalctl`, tanpa bidang kontrol | **Tinggi**: Kuorum rakit `etcd`, overlay CNI, CoreDNS, RBAC, rotasi TLS, masuknya |
| **Domain Gagal** | Host tunggal (host reboot = downtime kecuali pasangan HA) | Penjadwalan ulang otomatis multi-node & pembaruan berkelanjutan |
| **Overhead Sumber Daya** | Mendekati nol (~10 MB untuk `conmon`) | Bidang kontrol + `kubelet` + CNI + CoreDNS mengkonsumsi beberapa GiB RAM |
| **Kasus Penggunaan Terbaik** | 1–20 layanan pada 1–2 server, peralatan edge, tim kecil | Cluster multi-node, penskalaan otomatis dinamis, rekayasa platform multi-tim |

**Aturan Praktis**: Jangan pernah mengadopsi Kubernetes hanya untuk menjalankan 5 container pada satu VM—`podman` + `systemd` Quadlets (atau `docker compose`) memberikan 95% keandalan dengan 5% biaya operasional. Gunakan Kubernetes saat Anda benar-benar membutuhkan penjadwalan multi-node, failover otomatis, atau API multi-tim terstandarisasi.

---

## 2. Sejarah dan Terminologi

### 2.1 Evolusi
- **2003–2014 — Google Borg & Omega**: Manajer cluster internal yang menjalankan miliaran container per minggu di Google, memperkenalkan pod, label, dan spesifikasi tugas deklaratif.
- **2014 — Kubernetes Open-Sourced**: Google merilis Kubernetes (bahasa Yunani untuk *juru mudi*) di Go, yang kemudian didonasikan ke **Cloud Native Computing Foundation (CNCF)** pada tahun 2015.
- **2016–sekarang — Standardisasi (CRI, CNI, CSI)**: Kubernetes memisahkan diri dari Docker (`dockershim` dihapus di v1.24) demi mendukung antarmuka gRPC/plugin terbuka: **CRI** (Container Runtime Interface), **CNI** (Container Network Interface), dan **CSI** (Container Storage Interface).

### 2.2 Topologi Kluster dan Mekanisme Kontrol
Kubernetes mengabstraksikan armada infrastruktur menjadi bidang kontrol berbasis API dan node pekerja terdistribusi:
- **Pod**: Unit penerapan atomik di Kubernetes. Pod merangkum satu atau beberapa kontainer aplikasi yang digabungkan secara erat yang berbagi satu namespace jaringan (berbagi alamat IP dan ruang port yang sama), namespace IPC bersama, dan pemasangan volume.
- **Arsitektur Control Plane**: Tingkat koordinasi otoritatif yang terdiri dari `kube-apiserver` (gerbang REST API pusat), `etcd` (penyimpanan data Raft terdistribusi yang konsisten kuat), `kube-scheduler` (mencocokkan pod yang belum terikat ke node pekerja yang memenuhi syarat), dan `kube-controller-manager` (menjalankan loop rekonsiliasi inti).
- **Infrastruktur Node Pekerja (Worker Node)**: Host eksekusi fisik atau virtual yang menjalankan agen node `kubelet` (berkomunikasi dengan control plane dan memerintahkan runtime CRI seperti `containerd` atau `CRI-O`), dan `kube-proxy` (memprogram aturan perutean iptables atau IPVS lokal untuk Layanan).
- **Loop Pengontrol Rekonsiliasi**: Mekanisme kontrol asinkron yang beroperasi berdasarkan prinsip yang dipicu tingkat (level-triggered). Pengontrol terus mengamati status kluster melalui server API dan mengeksekusi tindakan korektif hingga `status` yang diamati cocok dengan `spec` yang dideklarasikan.
- **Label dan Selector**: Pasangan metadata kunci-nilai arbitrer yang dilampirkan ke objek (`app=web, tier=frontend`) yang menyediakan pengelompokan dinamis tanpa keterikatan erat untuk Layanan, Deployment, dan NetworkPolicy tanpa referensi jaringan hardcoded.

---

## 3. Dasar-dasar

### 3.1 Keadaan Deklaratif & Rekonsiliasi yang Dipicu Tingkat
- **Masalah**: Skrip yang dipicu oleh edge ("ketika peristiwa X terjadi, jalankan perintah Y") kehilangan perubahan status jika paket jaringan terputus atau pengontrol dimulai ulang di tengah pengoperasian.
- **Model Mental**: **Termostat** (dipicu level). Ia tidak peduli *mengapa* ruangannya dingin; ia terus membandingkan `actual_temp` dengan `desired_temp` dan bertindak hingga cocok.
- **Mekanisme**:
  1. Pengguna mengirimkan `Deployment` (`replicas: 3`) ke `kube-apiserver`, yang menyimpannya di `etcd`.
  2. Pengontrol `Deployment` mengetahui tidak ada `ReplicaSet` → membuat `ReplicaSet` (`replicas: 3`).
  3. Pengontrol `ReplicaSet` mengetahui 0 Pod cocok dengan pemilih labelnya → membuat 3 objek `Pod` dengan `spec.nodeName` tidak disetel.
  4. `kube-scheduler` mengawasi Pod yang tidak terjadwal → mengikat setiap Pod ke Node yang sesuai (`spec.nodeName = worker-1`).
  5. `kubelet` pada `worker-1` mengawasi Pod yang ditugaskan ke `worker-1` → menarik image melalui CRI dan memulai container.
- **Mode Kegagalan (Pod Yatim Piatu / Ketidakcocokan Pemilih)**: Jika `spec.selector.matchLabels` milik `Deployment` tidak cocok dengan `spec.template.metadata.labels`, server API akan menolaknya (`422`); jika `selector` pada `selector` tidak cocok dengan label Pod, maka `Service` akan membuat `EndpointSlice` kosong dan menghapus semua traffic.

### 3.2 Model Jaringan Pod
- **Masalah**: Pada satu host, kontainer menggunakan `localhost` atau pemetaan port (`-p 8080:80`). Di 50 node, tabrakan port membuat pemetaan port host statis tidak dapat dikelola.
- **Model Mental**: Setiap Pod diperlakukan seperti **host virtual kecil** dengan alamat IP uniknya yang dapat dirutekan, dan semua container di dalam Pod tersebut berbagi NIC (`eth0`) dan loopback `127.0.0.1` yang sama.
- **Mekanisme**:
  - Semua kontainer di dalam Pod berbagi `localhost` (`127.0.0.1`) melalui **kontainer `pause` (infra) tersembunyi** yang menyimpan namespace `net` dan `ipc` Pod tetap terbuka.
  - Setiap Pod di node mana pun dapat menjangkau Pod lain berdasarkan IP secara langsung tanpa NAT (diberlakukan oleh plugin CNI).
- **Mode Kegagalan**: Dua container di Pod yang *sama* tidak dapat mengikat port yang sama (misalnya, `8080`) karena keduanya berbagi satu namespace jaringan—satu akan mengalami error dengan `Address already in use`.

---

## 4. Arsitektur

### 4.1 Kontrol Klaster & Aliran Data

```mermaid
flowchart TB
    USER["kubectl / GitOps"] -->|HTTPS + RBAC/Admission| API["kube-apiserver"]

    subgraph ControlPlane["Control Plane"]
        API <-->|gRPC + mTLS| ETCD[("etcd (Raft KV Store)")]
        SCHED["kube-scheduler"] <-->|Watch/Bind| API
        CTRL["kube-controller-manager"] <-->|Watch/Reconcile| API
    end

    subgraph WorkerNode["Worker Node"]
        KUBELET["kubelet (Node Agent)"] <-->|Watch/Status| API
        KPROXY["kube-proxy (iptables/IPVS/nftables)"] <-->|Watch Services/EndpointSlices| API
        KUBELET -->|CRI (gRPC)| CRI["containerd / CRI-O"]
        CRI -->|CNI| CNI["CNI Plugin (Calico/Cilium/Flannel)"]
        CRI -->|OCI| POD["Pod (pause + app containers)"]
        KUBELET -->|CSI (gRPC)| CSI["CSI Node Driver"]
    end
```


### 4.2 Tanggung Jawab Komponen
- **`kube-apiserver`**: **Satu-satunya** komponen yang berkomunikasi langsung dengan `etcd`. Melakukan autentikasi, otorisasi RBAC, mutasi/validasi webhook penerimaan, dan menyajikan REST/Watch API.
- **`etcd`**: Penyimpanan nilai kunci yang terdistribusi dan sangat konsisten menggunakan algoritme konsensus **Raft** (memerlukan kuorum ganjil: 3 atau 5 node).
- **`kube-scheduler`**: Menetapkan Pod yang tertunda ke Node dalam dua fase: **Pemfilteran** (predikat: CPU/RAM yang cukup, toleransi terhadap noda, kecocokan nodeSelector) dan **Penilaian** (prioritas: tersebar di seluruh zona, keseimbangan sumber daya).
- **`kube-controller-manager`**: Menjalankan pengontrol inti (`Node`, `ReplicaSet`, `Deployment`, `EndpointSlice`, `Job`, `ServiceAccount`).
- **`kubelet`**: Agen node mendaftarkan node, menggerakkan CRI untuk menjalankan Pod, mengeksekusi probe `liveness`/`readiness`/`startup`, dan memasang volume CSI.
- **`kube-proxy`**: Memprogram penerusan paket tingkat node (`iptables`, `IPVS`, atau `nftables` di K8s 1.31+; atau digantikan oleh Cilium eBPF) untuk mengimplementasikan IP virtual `Service`.

---

## 5. Mekanisme Internal

### 5.1 Layanan, `EndpointSlices`, dan `CoreDNS`
Karena Pod bersifat sementara, **Layanan** menyediakan IP virtual yang stabil (`ClusterIP`) dan nama DNS (`<svc>.<ns>.svc.cluster.local`):
- **`ClusterIP`** (default): IP virtual internal hanya dapat dijangkau di dalam cluster. `kube-proxy` memotong lalu lintas ke `ClusterIP:port` dan melakukan DNAT secara acak/round-robin ke IP Pod sehat yang tercantum dalam **`EndpointSlice`** yang sesuai.
- **`NodePort`**: Mengalokasikan port statis (`30000–32767`) pada *setiap* IP node, meneruskan ke `ClusterIP`.
- **`LoadBalancer`**: Menyediakan penyeimbang beban cloud/MetalLB eksternal yang mengarah ke `NodePort`.
- **`Headless` (`clusterIP: None`)**: Tidak ada IP virtual; `CoreDNS` mengembalikan catatan A/AAAA dari semua IP Pod pendukung secara langsung (digunakan oleh `StatefulSet` seperti Kafka/etcd).

### 5.2 Jaringan CNI & Penyimpanan CSI
- **CNI**: Saat `kubelet` membuat sandbox Pod, ia akan memanggil biner CNI (`/opt/cni/bin/...`) yang dikonfigurasi di `/etc/cni/net.d/`. CNI membuat pasangan `veth` (satu ujung pada namespace `net` Pod sebagai `eth0`, ujung lainnya pada host), memberikan IP dari CIDR Pod node, dan memprogram perutean lintas node melalui **VXLAN/Geneve overlay** (Flannel, Calico VXLAN) atau **BGP / routing asli / eBPF** (Calico BGP, Cilium).
- **CSI**: Memisahkan penyimpanan dari inti Kubernetes. **`StorageClass`** mendefinisikan penyedia (misalnya, `ebs.csi.aws.com`, `ceph.rbd.csi.ceph.com`). Saat pengguna membuat **`PersistentVolumeClaim` (PVC)**, pengontrol CSI secara dinamis menyediakan **`PersistentVolume` (PV)** dan `kubelet` memanggil plugin node CSI (`NodeStageVolume`, `NodePublishVolume`) untuk memformat dan mengikatnya ke dalam Pod.

---

## 6. Ketergantungan

| Ketergantungan | Komponen | Mengapa Diperlukan |
| :--- | :--- | :--- |
| **Tukar Dinonaktifkan** | `swapoff -a` (atau fitur `NodeSwap`) | `kubelet` memerlukan penghitungan memori dan perilaku OOM yang dapat diprediksi. |
| **Modul & Sistem Kernel** | `br_netfilter`, `overlay`, `net.ipv4.ip_forward=1` | Diperlukan untuk trafik Pod yang dijembatani untuk melintasi `iptables`/`nftables` dan untuk snapshot `overlayfs`. |
| **Waktu Proses CRI** | `containerd` atau `CRI-O` (dengan `SystemdCgroup = true`) | Menjalankan kontainer OCI; driver cgroup harus cocok dengan `kubelet` (`systemd`) untuk menghindari konflik sumber daya manajer ganda. |
| **Sinkronisasi Waktu (NTP/Chrony)** | `chronyd` / `systemd-timesyncd` | Diperlukan untuk validitas sertifikat TLS, penyewaan Rakit `etcd`, dan log yang didistribusikan. |
| **Sertifikat PKI / X.509** | Cluster CA, sertifikat server API, sertifikat klien kubelet | Semua komunikasi bidang kontrol dan node-ke-API menggunakan TLS timbal balik (mTLS). |

---

## 7. Antarmuka Baris Perintah (Referensi 13 Dimensi + Pedagogi 10 Bagian)

### 7.1 `kubectl`

#### Referensi Cepat 13 Dimensi
1. **Identitas biner**: `/usr/bin/kubectl` (atau `/usr/local/bin/kubectl`), disediakan oleh paket `kubectl` dari `pkgs.k8s.io`.
2. **Tujuan & masalah terpecahkan**: Klien CLI utama untuk memeriksa, menerapkan, men-debug, dan mengelola objek API Kubernetes melalui panggilan REST `kube-apiserver`.
3. **Tata bahasa sintaksis**: `kubectl [flags] <verb> <resource-type> [resource-name] [flags]` (misalnya, `kubectl -n prod get pods -o wide`).
4. **Opsi & pengubah**:
   - `-n, --namespace <ns>` / `-A, --all-namespaces`: Kueri cakupan.
   -`-o <format>`: `wide`, `yaml`, `json`, `jsonpath='{...}'`.
   - `--dry-run=client|server`: Validasi manifes secara lokal atau melalui penerimaan server API tanpa bertahan.
   - `-l key=val`: Filter pemilih label.
5. **Input**: Flag CLI, file YAML/JSON (`-f manifest.yaml` atau `-f -` dari `stdin`), `KUBECONFIG` env var atau `~/.kube/config`.
6. **Output**: Tabel yang dapat dibaca manusia, YAML/JSON terstruktur, log streaming (`logs -f`), atau PTY interaktif (`exec -it`).
7. **Efek samping**: Memutasi objek `etcd` melalui `kube-apiserver` (memicu pengontrol untuk membuat/menghapus Pod, Layanan, Volume).
8. **Izin**: Diautentikasi melalui sertifikat klien, token OIDC, atau token pembawa di `kubeconfig`; disahkan oleh cluster **RBAC** (`Role`/`ClusterRole` + `RoleBinding`).
9. **Status keluar**: `0` sukses; Kesalahan API `1`, kegagalan validasi, atau keluar bukan nol dari perintah jarak jauh `kubectl exec`.
10. **Verifikasi**: `kubectl get <kind> -n <ns>`, `kubectl describe <kind> <name>`, `kubectl get events --sort-by='.lastTimestamp'`.
11. **Diagnosis kesalahan**:
    - `The connection to the server <ip>:6443 was refused`: `kube-apiserver` turun atau konteks `kubeconfig` salah.
    - `Error from server (Forbidden)`: RBAC tidak memiliki izin kata kerja/sumber daya.
12. **Penemuan**: `kubectl --help`, `kubectl explain <resource>.spec`, `kubectl api-resources`.
13. **Catatan distribusi/versi**: `kubectl` didukung secara miring dalam ±1 versi minor `kube-apiserver`.

#### Pedagogi Perintah 10 Bagian: `kubectl`
- **SEBUAH. Masalah & Motivasi**: Menerapkan YAML yang tidak divalidasi secara langsung ke kluster produksi berisiko menimpa bidang yang dimiliki oleh HPA/pengendali atau gagal di tengah penerapan karena penolakan webhook RBAC/penerimaan. `kubectl apply --server-side --dry-run=server` memvalidasi pipeline API lengkap dengan aman sebelum melanjutkan ke `etcd`.
- **B. Identitas Perintah**: `/usr/bin/kubectl` (Go biner, paket `kubectl`).
- **C. Tata Bahasa Sintaks**: `kubectl [-n <ns>] <verb> <-f file | resource [name]> [flags]`
- **D. Penjelasan Token demi Token**:
  ```bash
  kubectl -n prod apply --server-side --dry-run=server -f deployment.yaml
  ```
  - `-n prod` — Menargetkan namespace `prod` (menggantikan namespace default konteks saat ini).
  - `apply` — Secara deklaratif membuat atau menambal sumber daya (tidak seperti `create`, yang gagal jika objek sudah ada).
  - `--server-side` — Mendelegasikan pelacakan kepemilikan lapangan (`managedFields`) ke `kube-apiserver` alih-alih menyimpan anotasi `last-applied-configuration` raksasa di klien.
  - `--dry-run=server` — Mengirim permintaan melalui authn `kube-apiserver`, RBAC, validasi OpenAPI, dan webhook penerimaan, **tanpa** menulis ke `etcd`.
  - `-f deployment.yaml` — Membaca manifes YAML/JSON dari file (atau `-f -` untuk `stdin`).
- **E. Analisis Keputusan Teknik**: Lebih memilih `--dry-run=server` daripada `--dry-run=client` di CI/CD karena uji coba `client` melewatkan pemeriksaan RBAC dan mutasi/validasi webhook penerimaan (misalnya, Standar Keamanan Pod).
- **F. Semantik Input/Output**: Membaca `~/.kube/config` (atau `$KUBECONFIG`) dan `deployment.yaml`; mengeluarkan HTTPS `PATCH` ke `/apis/apps/v1/namespaces/prod/deployments/...`; mencetak `deployment.apps/web-api serverside-applied (server dry run)` ke `stdout`.
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi**:
  ```bash
  kubectl -n prod get pods -l app=web-api -o wide
  kubectl -n prod rollout status deployment/web-api --timeout=60s
  ```
- **H. Variasi & Contoh Kontra**:
  - *Variasi*: `kubectl diff -f deployment.yaml` menunjukkan perbedaan terpadu antara status cluster aktif dan YAML lokal Anda sebelum menerapkan.
  - *Contoh tandingan*: Menjalankan `kubectl apply` pada `Deployment` tanpa `-n prod` ketika YAML menghilangkan `metadata.namespace` akan menyebarkannya ke `default` (atau namespace apa pun yang ditunjuk `kubectx` Anda saat ini!).
- **SAYA. Verifikasi & Pemecahan Masalah**: Gunakan `kubectl get events -n prod --sort-by='.lastTimestamp'` dan `kubectl describe pod <name>` ketika Pod tetap `Pending` atau `CrashLoopBackOff`.
- **J. Penemuan & Transfer**: `kubectl explain deployment.spec.strategy`, `kubectl api-resources --namespaced=true`.

---

## 8. Bahasa Konfigurasi (Manifes YAML Kubernetes)

### 8.1 Tingkat Karakter dan Mekanika Semantik
- **Parser**: `kube-apiserver` membatalkan serialisasi YAML/JSON menjadi struktur Go yang diketik dengan kuat (`Group/Version/Kind`), memvalidasi terhadap skema OpenAPI v3, dan menjalankan pelacakan kepemilikan bidang **Server-Side Apply** (`kubectl apply --server-side`).

| Membangun | Mekanika Tingkat Karakter | Efek & Kesalahan Semantik |
| :--- | :--- | :--- |
| **`---` (Pemisah Dokumen)** | Tiga tanda hubung pada barisnya sendiri (`---`) di antara manifes dalam satu file. | Mengizinkan bundling `Deployment`, `Service`, dan `ConfigMap` dalam satu file `app.yaml` yang diproses secara berurutan oleh `kubectl apply -f app.yaml`. |
| **`- name: api` (Item daftar)** | Tanda hubung + spasi tepat pada lekukan daftar di bawah `containers:`. | Setiap bidang milik penampung tersebut (`image:`, `ports:`, `resources:`) harus sejajar dengan `name:`, **bukan** `-`. |
| **`"100m"` / `"128Mi"` (Jumlah)** | String yang dikutip untuk milicore CPU (`100m` = 0,1 vCPU) dan memori biner (`128Mi` = $128 \times 2^{20}$ bytes). | `128M` (megabita desimal) != `128Mi` (mebibita). Selain itu, nilai `env:` seperti `value: "8080"` **harus** berupa string yang dikutip (`"8080"`), sedangkan `containerPort: 8080` **harus** berupa bilangan bulat tanpa tanda kutip! |
| **`selector.matchLabels` vs `template.metadata.labels`** | Pasangan nilai kunci di bawah dua blok berbeda di `Deployment`. | `selector.matchLabels` harus merupakan **subset** dari `template.metadata.labels`, jika tidak `kube-apiserver` akan menolak `Deployment` dengan `422 Unprocessable Entity`. |

- **Kolom tingkat atas**: Setiap sumber daya memerlukan `apiVersion`, `kind`, `metadata` (`name`, `namespace`, `labels`, `annotations`), dan `spec` (keadaan yang diinginkan). `status` diisi secara eksklusif oleh pengontrol.
- **Validasi**: `kubectl apply --dry-run=server -f app.yaml` memvalidasi skema, RBAC, dan webhook penerimaan tanpa mengubah status cluster.
- **Perilaku kesalahan**: Gagal ditutup per sumber daya; bidang yang tidak valid menolak permintaan HTTP (`422 Unprocessable Entity`).

### 8.2 Contoh Canonical `Deployment` + `Service` + `ConfigMap`

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-api
  namespace: prod
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: web-api
  template:
    metadata:
      labels:
        app: web-api
    spec:
      containers:
        - name: api
          image: ghcr.io/example/api:1.4.2
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              memory: "256Mi"
          readinessProbe:
            httpGet:
              path: /healthz
              port: 8080
            initialDelaySeconds: 5
            periodSeconds: 10
          livenessProbe:
            httpGet:
              path: /livez
              port: 8080
            periodSeconds: 15
```


---

## 9. Instalasi dan Implementasi

### 9.1 Prasyarat Node (Debian/Ubuntu vs. RHEL-Family)
Kedua keluarga memerlukan penonaktifan swap, memuat `overlay` + `br_netfilter`, mengaktifkan penerusan IP, dan menginstal `containerd` dengan `SystemdCgroup = true`:

```bash
cat <<EOF | sudo tee /etc/modules-load.d/k8s.conf
overlay
br_netfilter
EOF
sudo modprobe overlay br_netfilter

cat <<EOF | sudo tee /etc/sysctl.d/k8s.conf
net.bridge.bridge-nf-call-iptables  = 1
net.bridge.bridge-nf-call-ip6tables = 1
net.ipv4.ip_forward                 = 1
EOF
sudo sysctl --system
```

- **Repositori Paket (`pkgs.k8s.io`)**:
  - *Debian/Ubuntu*: Tambahkan repo APT `pkgs.k8s.io/core:/stable:/v1.31/deb/` → `sudo apt install -y kubelet kubeadm kubectl && sudo apt-mark hold kubelet kubeadm kubectl`.
  - *RHEL 9 / Rocky*: Tambahkan repo `pkgs.k8s.io/core:/stable:/v1.31/rpm/` YUM/DNF → `sudo dnf install -y kubelet kubeadm kubectl --disableexcludes=kubernetes && sudo systemctl enable --now kubelet`.
- **Bootstrap Klaster (`kubeadm`)**:
  1. Bidang kendali: `sudo kubeadm init --pod-network-cidr=10.244.0.0/16`
  2. Konfigurasikan `kubectl`: salin `/etc/kubernetes/admin.conf` ke `~/.kube/config`.
  3. Instal plugin CNI (misalnya Cilium atau Calico) sehingga node bertransisi dari `NotReady` ke `Ready`.
  4. Node pekerja: `sudo kubeadm join <api-ip>:6443 --token <tok> --discovery-token-ca-cert-hash sha256:<hash>`.
- **Lab Mesin Tunggal Lokal**: `kind` (Kubernetes di Docker/Podman), `minikube`, atau `k3s` menyediakan cluster lengkap di satu host.

---

## 10. Verifikasi

1. **Kesehatan Cluster & Control Plane**:
   ```bash
   kubectl get nodes -o wide            # Semua node Status=Siap
   kubectl get pods -n kube-system      # apiserver, etcd, scheduler, controller-manager, coredns, cni Running
   ```
2. **Penyelidikan Penemuan DNS & Layanan**:
   ```bash
   kubectl run dns-test --rm -it --restart=Never --image=busybox:1.36 -- nslookup kubernetes.default
   # Diharapkan: Menyelesaikan ke ClusterIP 10.96.0.1
   ```

---

## 11. Pemecahan masalah

### 11.1 Metode Diagnostik Terstruktur 10 Langkah
1. **Periksa keterjangkauan bidang kendali**: `kubectl cluster-info`, `kubectl get nodes`.
2. **Periksa status Pod**: `kubectl get pods -A` (`Pending`, `ImagePullBackOff`, `CrashLoopBackOff`, `CreateContainerConfigError`).
3. **Jelaskan objek yang gagal**: `kubectl describe pod <name>` (baca tabel `Events:` di bagian bawah—menunjukkan kegagalan penjadwalan, kegagalan pemeriksaan, kesalahan pemasangan volume).
4. **Baca log kontainer**: `kubectl logs <pod> [-c <container>] [--previous]` (`--previous` menampilkan log dari kontainer yang mogok sebelum memulai ulang).
5. **Periksa Acara di seluruh klaster**: `kubectl get events -A --sort-by='.lastTimestamp'`.
6. **Periksa Layanan & Titik Akhir**: `kubectl get svc,endpointslices <svc>` (jika `EndpointSlice` kosong, label Pod tidak cocok dengan Layanan `selector` atau `readinessProbe` gagal).
7. **Debug DNS / Jaringan**: Jalankan pod debug sementara (`kubectl debug -it <pod> --image=nicolaka/netshoot`).
8. **Periksa Node Pekerja (`kubelet` + CRI)**: `journalctl -u kubelet -n 100`, `crictl ps -a`.
9. **Periksa `etcd` & Server API**: Log pod statis di `/var/log/pods/kube-system_*`.
10. **Verifikasi Kuota & Noda Sumber Daya**: `kubectl describe node <node>` (centang `Allocatable` vs `Allocated` dan `Taints`).

### 11.2 Mode Kegagalan Umum
- **`Pending` Pod**: CPU/memori tidak mencukupi, `nodeSelector`/`affinity`, node `Taint` tidak ditoleransi, atau `PVC` tidak terikat.
- **`CrashLoopBackOff`**: Aplikasi keluar bukan nol berulang kali atau `livenessProbe` gagal (kubelet mundur secara eksponensial: 10 detik, 20 detik, 40 detik... hingga 5 menit).
- **`ImagePullBackOff`**: Salah ketik pada tag gambar, registri pribadi tidak memiliki `imagePullSecrets`, atau kegagalan DNS/keluar node.
- **Layanan tidak dapat dijangkau**: `selector` tidak cocok (`kubectl get endpointslices` kosong) atau `targetPort` tidak cocok dengan `containerPort`.

---

## 12. Keamanan

- **RBAC (Hak Istimewa Terkecil)**: Ikat ServiceAccounts ke `Role` minimal di namespace tertentu; hindari memberikan akses wildcard `cluster-admin` atau `secrets`.
- **Standar Keamanan Pod (PSS)**: Menerapkan profil `restricted` melalui label namespace (`pod-security.kubernetes.io/enforce: restricted`)—memblokir container root, `privileged: true`, hostPath/hostNetwork, dan memerlukan `seccompProfile: RuntimeDefault` dan `allowPrivilegeEscalation: false`.
- **Kebijakan Jaringan**: Secara default, semua Pod dapat berkomunikasi dengan semua Pod. Terapkan `NetworkPolicy` ingress/egress yang ditolak secara default per namespace dan secara eksplisit mengizinkan lalu lintas yang diperlukan (diberlakukan oleh CNI seperti Calico/Cilium; catatan Flannel *tidak* menerapkan NetworkPolicies).
- **Manajemen Rahasia**: Objek Kubernetes `Secret` hanya **berenkode base64**, tidak dienkripsi, di `etcd` kecuali `EncryptionConfiguration` (AES-CBC/KMS) diaktifkan di `kube-apiserver`. Untuk produksi, gunakan Operator Rahasia Eksternal atau CSI HashiCorp Vault.

---

## 13. Rekayasa Lanjutan

- **Kontrol Penjadwalan**:
  - **Noda & Toleransi**: Node menolak Pod (`NoSchedule`, `PreferNoSchedule`, `NoExecute`) kecuali jika Pod tersebut membawa `toleration` yang cocok (misalnya, mendedikasikan node GPU).
  - **Afinitas / Anti-Afinitas**: `podAntiAffinity` menyebarkan replika ke seluruh domain kegagalan (`topologyKey: topology.kubernetes.io/zone`) untuk HA.
- **Kelas & Pengusiran QoS**:
  - `Guaranteed`: `requests == limits` untuk semua kontainer (terakhir dikeluarkan di bawah tekanan memori node).
  - `Burstable`: `requests < limits` atau hanya permintaan yang ditetapkan.
  - `BestEffort`: Baik permintaan maupun batasan tidak ditetapkan (pertama yang dikeluarkan dari OOM).
- **Penskalaan Otomatis**: **HPA** (Horizontal Pod Autoscaler) menskalakan replika `Deployment` pada metrik CPU/memori/kustom; **Cluster Autoscaler / Karpenter** menyediakan node pekerja baru ketika Pod tetap `Pending`.

---

## 14. Laboratorium: Penerapan Kubernetes, Penemuan Layanan, dan Injeksi Kesalahan

1. **Tujuan Pembelajaran**: Menerapkan multi-replika `Deployment` + `ClusterIP` `Service`, memverifikasi perutean `CoreDNS` dan `EndpointSlice`, serta mendiagnosis kesalahan selektor, probe, dan sumber daya yang disuntikkan.
2. **Pengetahuan yang Diperlukan**: Bagian 5, 7, 8, dan 11 modul ini.
3. **Lingkungan yang Diperlukan**: Cluster Kubernetes lokal (`kind`, `minikube`, atau `k3s`) dengan konfigurasi `kubectl`.
4. **Topologi**:
   ```
   [curl Pod] --DNS--> [CoreDNS]
       |
       +--ClusterIP (10.96.x.x:80)--> [kube-proxy] --> [Pod 1: nginx] / [Pod 2: nginx]
   ```
5. **Rencana Pengalamatan & Penamaan**: Namespace `lab-k8s`; Penerapan `web` (2 replika); Layanan `web-svc` (`port: 80`, `targetPort: 80`).
6. **Kondisi Awal**: Cluster `Ready`, `CoreDNS` berjalan di `kube-system`.
7. **Tugas**:
   - Buat namespace: `kubectl create ns lab-k8s`.
   - Terapkan `nginx:alpine`: `kubectl -n lab-k8s create deployment web --image=nginx:alpine --replicas=2`.
   - Layanan Paparan: `kubectl -n lab-k8s expose deployment web --name=web-svc --port=80 --target-port=80`.
   - Tes dari dalam cluster: `kubectl -n lab-k8s run test --rm -it --restart=Never --image=curlimages/curl -- http://web-svc`.
8. **Perilaku yang Diharapkan**: `curl` mengembalikan HTML selamat datang `nginx`; `EndpointSlice` mencantumkan 2 IP Pod yang siap pakai.
9. **Perintah Verifikasi**:
   -`kubectl -n lab-k8s get pods,svc,endpointslices`
   -`kubectl -n lab-k8s rollout status deployment/web`
10. **Skenario Kegagalan (Injeksi Kesalahan)**:
    - *Kesalahan A (Pemilih Rusak)*: `kubectl -n lab-k8s patch svc web-svc -p '{"spec":{"selector":{"app":"wrong"}}}'`. Uji `curl http://web-svc`.
    - *Kesalahan B (Probe Kesiapan Gagal)*: `kubectl -n lab-k8s set probe deployment/web --readiness --get-url=http://:80/nonexistent`. Amati kesiapan Pod dan `EndpointSlice`.
11. **Panduan Mengatasi Masalah Sistematis**:
    - Untuk Kesalahan A: `kubectl -n lab-k8s get endpointslices` tidak menunjukkan titik akhir (`<none>`); `kubectl describe svc web-svc` mengungkapkan `Selector: app=wrong` vs label Pod `app=web`.
    - Untuk Kesalahan B: `kubectl -n lab-k8s get pods` menunjukkan `0/1 Ready`; `kubectl describe pod` menampilkan `Readiness probe failed: HTTP probe failed with statuscode: 404`, menghapus Pod dari `EndpointSlice` sambil tetap menjalankannya.
12. **Pembersihan dan Pemulihan**:
    ```bash
    kubectl delete ns lab-k8s
    ```
13. **Eksperimen Lebih Lanjut**: Tambahkan `NetworkPolicy` yang menolak semua masuknya `lab-k8s`, verifikasi waktu habis `curl`, lalu tambahkan aturan `allow` eksplisit dari Pod `role=client`.

---

## 15. Penilaian

- **Level 1 (Recall)**: Sebutkan empat komponen bidang kendali Kubernetes dan nyatakan komponen mana yang merupakan satu-satunya yang diizinkan untuk berkomunikasi dengan `etcd`.
- **Level 2 (Pemahaman)**: Melacak seluruh paket dan jalur bidang kontrol ketika sebuah Pod di namespace `A` memanggil `http://web-svc.b.svc.cluster.local:80`.
- **Level 3 (Aplikasi)**: Tulis YAML `Deployment` Kubernetes dengan 3 replika, QoS `Guaranteed` (`requests == limits`), `readinessProbe`, dan strategi `RollingUpdate` dengan `maxUnavailable: 0`.
- **Level 4 (Analisis)**: `Service` mengembalikan `Connection refused` ke klien, namun `kubectl get pods` menampilkan `2/2 Running`. Buat daftar 3 akar penyebab yang paling mungkin dan perintah `kubectl` yang tepat untuk mengisolasi masing-masing penyebab.
- **Level 5 (Arsitektur)**: Rancang kluster Kubernetes multi-zona produksi yang mencakup penempatan kuorum `etcd`, konfigurasi cgroup/swap `kubelet`, Cilium eBPF CNI dengan `NetworkPolicy`, Standar Keamanan Pod, dan penyimpanan dinamis CSI.

---

## 16. Referensi

1. Dokumentasi Resmi Kubernetes — Konsep & Arsitektur: `https://kubernetes.io/docs/concepts/overview/components/`
2. Referensi API Kubernetes & Dokumentasi `kubectl`: `https://kubernetes.io/docs/reference/kubectl/`
3. Jaringan & Layanan Kubernetes: `https://kubernetes.io/docs/concepts/services-networking/service/`
4. Spesifikasi Antarmuka Jaringan Kontainer (CNI): `https://github.com/containernetworking/cni/blob/main/SPEC.md`
5. Antarmuka Penyimpanan Kontainer (CSI) Spesifikasi: `https://github.com/container-storage-interface/spec/blob/master/spec.md`
6. Burns, B., Grant, B., Oppenheimer, D., Brewer, E., & Wilkes, J. (2016). *Borg, Omega, dan Kubernetes*. Antrian ACM, 14(1).
