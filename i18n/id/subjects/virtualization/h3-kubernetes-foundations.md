---
i18n:
  source: subjects/virtualization/h3-kubernetes-foundations.md
  source_hash: baf83bb64488
  status: translated
---

# H3: Arsitektur Kubernetes, Objek API Inti, dan Orkestrasi Beban Kerja

**Domain:** H — Virtualisasi, Container Runtime & Kubernetes  
**Status:** Complete  
**Prasyarat:** Runtime kontainer (`h2`), jaringan & perutean (`d4`), Linux capabilities (`b3`).

---

## 1. Tantangan Rekayasa: Orkestrasi Kontainer Terdistribusi dalam Skala Besar

Menjalankan kontainer terisolasi pada satu host tunggal dengan Podman atau Docker sudah cukup untuk pengujian mandiri, tetapi akan runtuh dalam lingkungan produksi skala besar. Jika satu host fisik mengalami crash, setiap kontainer di dalamnya akan mati seketika. Jika lalu lintas melonjak dari 1.000 menjadi 50.000 permintaan per detik, administrator tidak mungkin menghitung kapasitas sisa CPU/RAM secara manual di 20 server, meluncurkan kontainer baru, dan memperbarui konfigurasi load balancer tanpa membuat kesalahan fatal.

**Kubernetes (K8s)** memecahkan masalah ini dengan bertindak sebagai **sistem operasi klaster terdistribusi (distributed cluster OS)**. Alih-alih mengelola host individual, Kubernetes menyatukan ratusan node komputasi menjadi satu pool sumber daya bersama. Control plane Kubernetes terus-menerus merekonsiliasi status klaster dunia nyata terhadap manifes deklaratif YAML:
- **Penjadwalan Otomatis (Automatic Scheduling):** Menempatkan beban kerja pada node dengan kapasitas CPU/RAM yang paling optimal.
- **Pemulihan Mandiri (Self-Healing):** Me-restart kontainer yang gagal secara otomatis dan menjadwalkan ulang pod jika sebuah worker node mengalami kegagalan perangkat keras fisik.
- **Service Discovery & Load Balancing:** Mendistribusikan lalu lintas ke seluruh pod melalui virtual ClusterIP dan nama DNS yang stabil tanpa perlu men-hardcode alamat IP.
- **Rollout Deklaratif:** Mengeksekusi rolling update tanpa downtime dengan fitur rollback otomatis jika terjadi kesalahan.

Misi operasional kita dalam modul ini:
- Menginstal dan mengonfigurasi klaster Kubernetes produksi ringan (K3s) pada server Debian 12 di `10.0.1.10`.
- Menguasai toolchain CLI `kubectl`, manajemen konteks, dan eksplorasi resource API.
- Menulis manifes YAML deklaratif untuk primitif inti Kubernetes: Pods, Deployments, Services, ConfigMaps, dan Secrets.
- Mengimplementasikan rolling updates, replika scaling horizontal, dan liveness/readiness probes.
- Menyuntikkan kegagalan pada beban kerja Kubernetes berupa CrashLoopBackOff, ImagePullBackOff, dan kegagalan readiness check, mendiagnosisnya, dan memperbaikinya.

---

## 2. Langkah 1: Menginstal Toolchain K3s dan Kubectl

Masuk ke server `10.0.1.10` dan instal K3s (distribusi Kubernetes bersertifikasi dan ringan yang menggunakan containerd):

```bash
curl -sfL https://get.k3s.io | INSTALL_K3S_EXEC="--write-kubeconfig-mode 644 --disable traefik" sh -
```

### Memahami perintah dan flag instalasi

- `curl -sfL https://get.k3s.io | sh -`: Skrip installer upstream resmi K3s yang membundel `containerd`, CNI `flannel`, `coredns`, dan control plane Kubernetes (`kube-apiserver`, `kube-controller-manager`, `kube-scheduler`, `etcd`/kine) ke dalam satu biner yang dikelola oleh systemd.
- `--write-kubeconfig-mode 644`: Menyetel izin pada `/etc/rancher/k3s/k3s.yaml` agar dapat dibaca oleh pengguna biasa sehingga perintah `kubectl` dapat dijalankan tanpa `sudo`.
- `--disable traefik`: Menonaktifkan ingress controller default agar kita dapat memeriksa primitif jaringan native Kubernetes secara bersih.

Konfigurasikan lingkungan kubeconfig pengguna lokal:

```bash
mkdir -p ~/.kube && cp /etc/rancher/k3s/k3s.yaml ~/.kube/config && chmod 600 ~/.kube/config
export KUBECONFIG=~/.kube/config
```

Verifikasi status klaster dan kesiapan node:

```bash
kubectl get nodes -o wide
```

Output yang diharapkan:
```
NAME     STATUS   ROLES                  AGE   VERSION        INTERNAL-IP   OS-IMAGE
server   Ready    control-plane,master   30s   v1.28.2+k3s1   10.0.1.10     Debian GNU/Linux 12
```

---

## 3. Langkah 2: Menulis Primitif ConfigMap dan Secret (/srv/k8s/01-config.yaml)

Dalam aplikasi cloud-native, kode program dan konfigurasi harus dipisahkan secara ketat. Kubernetes menyediakan **ConfigMaps** untuk konfigurasi teks biasa yang tidak sensitif dan **Secrets** untuk kredensial berenkode base64.

Buat direktori kerja proyek:

```bash
sudo mkdir -p /srv/k8s && cd /srv/k8s
```

Buat file `/srv/k8s/01-config.yaml`:

```bash
sudo nano /srv/k8s/01-config.yaml
```

Masukkan konfigurasi berikut ke dalam file:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: api-config
  namespace: default
data:
  APP_ENV: "production"
  LOG_LEVEL: "info"
  MAX_WORKERS: "4"
---
apiVersion: v1
kind: Secret
metadata:
  name: api-secret
  namespace: default
type: Opaque
stringData:
  DB_PASSWORD: "SuperSecureClusterSecret2026!"
  API_KEY: "nusantara-prod-token-998877"
```

### Memahami konfigurasi yang baru saja dibuat baris demi baris

- `apiVersion: v1`: Versi API inti Kubernetes.
- `kind: ConfigMap`: Penyimpanan pasangan kunci-nilai untuk variabel lingkungan aplikasi dan file konfigurasi.
- `kind: Secret`: Menyimpan data rahasia/konfidensial. Menggunakan `stringData` memungkinkan penulisan nilai teks biasa dalam manifes; Kubernetes secara otomatis mengonversinya menjadi format base64 di bidang `data` saat objek dibuat.
- `type: Opaque`: Tipe secret sembarang default.

Terapkan primitif konfigurasi tersebut:

```bash
kubectl apply -f /srv/k8s/01-config.yaml
```

Verifikasi bahwa rahasia disamarkan dengan aman:

```bash
kubectl get configmap api-config -o yaml
kubectl get secret api-secret -o yaml
```

---

## 4. Langkah 3: Menulis Manifes Deployment Produksi (/srv/k8s/02-deployment.yaml)

Sebuah **Deployment** mengelola kumpulan replika **Pods**, menangani proses rolling updates, pemeriksaan kesehatan, dan restart otomatis saat terjadi crash.

Buat file `/srv/k8s/02-deployment.yaml`:

```bash
sudo nano /srv/k8s/02-deployment.yaml
```

Masukkan konfigurasi ini ke dalam file:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: nusantara-web
  namespace: default
  labels:
    app.kubernetes.io/name: nusantara-web
    app.kubernetes.io/tier: frontend
spec:
  replicas: 3
  selector:
    matchLabels:
      app: nusantara-web
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: nusantara-web
    spec:
      containers:
        - name: web-server
          image: docker.io/library/nginx:1.25-alpine
          ports:
            - containerPort: 80
              name: http
          envFrom:
            - configMapRef:
                name: api-config
            - secretRef:
                name: api-secret
          resources:
            requests:
              memory: "64Mi"
              cpu: "100m"
            limits:
              memory: "128Mi"
              cpu: "250m"
          livenessProbe:
            httpGet:
              path: /
              port: 80
            initialDelaySeconds: 5
            periodSeconds: 10
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /
              port: 80
            initialDelaySeconds: 2
            periodSeconds: 5
            failureThreshold: 2
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: false
```

### Memahami konfigurasi yang baru saja dibuat baris demi baris

- `replicas: 3`: Kubernetes memastikan tepat 3 pod yang identik berjalan setiap saat.
- `selector.matchLabels`: Pengikat (binding glue) yang sangat krusial. Deployment mengelola pod yang memiliki `metadata.labels` yang cocok dengan `app: nusantara-web`.
- `strategy.rollingUpdate`:
  - `maxSurge: 1`: Selama pembaruan, Kubernetes dapat membuat paling banyak 1 pod ekstra di atas jumlah replika (sementara menjadi 4 pod).
  - `maxUnavailable: 0`: Menjamin nol downtime. Pod lama tidak akan pernah dihentikan sampai pod baru lulus pemeriksaan readiness.
- `envFrom`: Menyuntikkan semua kunci dari `api-config` dan `api-secret` langsung sebagai variabel lingkungan ke dalam kontainer.
- `resources`:
  - `requests`: Nilai minimum CPU (`100m` = 0,1 core CPU) dan RAM (`64Mi`) yang diperlukan oleh scheduler untuk menempatkan pod pada sebuah node.
  - `limits`: Batas tertinggi absolut yang diberlakukan oleh cgroups. Jika sebuah pod melebihi 128 MiB RAM, kernel akan mematikannya dengan error OOM.
- `livenessProbe`: Memverifikasi apakah proses aplikasi masih hidup. Jika probe gagal 3 kali berturut-turut, kubelet akan mematikan dan me-restart kontainer tersebut.
- `readinessProbe`: Memverifikasi apakah aplikasi siap menerima lalu lintas jaringan pengguna. Jika gagal, Kubernetes akan mencabut alamat IP pod dari endpoint load balancer Service.

Terapkan deployment:

```bash
kubectl apply -f /srv/k8s/02-deployment.yaml
```

Pantau status peluncuran (rollout):

```bash
kubectl rollout status deployment/nusantara-web
kubectl get pods -l app=nusantara-web -o wide
```

Output yang diharapkan:
```
deployment "nusantara-web" successfully rolled out
NAME                             READY   STATUS    RESTARTS   AGE   IP
nusantara-web-65698b64f9-2x8pl   1/1     Running   0          25s   10.42.0.15
nusantara-web-65698b64f9-8nmj2   1/1     Running   0          25s   10.42.0.16
nusantara-web-65698b64f9-k9v4w   1/1     Running   0          25s   10.42.0.17
```

---

## 5. Langkah 4: Menulis Load Balancer Service (/srv/k8s/03-service.yaml)

Pod bersifat fana (ephemeral); ketika sebuah pod me-restart, ia akan mendapatkan alamat IP baru yang dinamis. Sebuah **Service** menyediakan alamat IP virtual (ClusterIP) yang stabil dan rekaman DNS internal (`nusantara-service.default.svc.cluster.local`) yang mendistribusikan lalu lintas ke seluruh pod yang cocok.

Buat file `/srv/k8s/03-service.yaml`:

```bash
sudo nano /srv/k8s/03-service.yaml
```

Masukkan konfigurasi ini ke dalam file:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: nusantara-service
  namespace: default
spec:
  type: ClusterIP
  selector:
    app: nusantara-web
  ports:
    - protocol: TCP
      port: 80
      targetPort: 80
```

### Memahami konfigurasi yang baru saja dibuat baris demi baris

- `type: ClusterIP`: Tipe service default. Mengalokasikan alamat IP internal klaster yang hanya dapat dijangkau dari dalam jaringan klaster Kubernetes.
- `selector.app: nusantara-web`: Merutekan lalu lintas yang masuk ke pod mana pun yang memiliki label `app: nusantara-web`.
- `port: 80`: Port listening pada alamat virtual ClusterIP milik Service.
- `targetPort: 80`: Port kontainer target pada pod tujuan.

Terapkan manifes service:

```bash
kubectl apply -f /srv/k8s/03-service.yaml
```

Periksa endpoint service:

```bash
kubectl get service nusantara-service
kubectl get endpoints nusantara-service
```

Output yang diharapkan:
```
NAME                TYPE        CLUSTER-IP      EXTERNAL-IP   PORT(S)   AGE
nusantara-service   ClusterIP   10.43.120.45    <none>        80/TCP    10s

NAME                ENDPOINTS
nusantara-service   10.42.0.15:80,10.42.0.16:80,10.42.0.17:80
```

Perhatikan bahwa `ENDPOINTS` secara otomatis mendaftarkan alamat IP privat dari ketiga pod!

Uji load balancing service menggunakan curl terhadap virtual ClusterIP:

```bash
CLUSTER_IP=$(kubectl get svc nusantara-service -o jsonpath='{.spec.clusterIP}')
curl -I http://$CLUSTER_IP:80/
```

Output:
```
HTTP/1.1 200 OK
Server: nginx/1.25.4
```

---

## 6. Langkah 5: Break It, Diagnose It, Fix It (Rekayasa Kegagalan)

---

### Skenario Kegagalan 1: CrashLoopBackOff Akibat Perintah Startup yang Rusak

**Kesalahan yang Disuntikkan:**  
Seorang engineer memperbarui deployment dengan perintah startup yang tidak valid:

```bash
kubectl set image deployment/nusantara-web web-server=docker.io/library/nginx:1.25-alpine -- /bin/false
```

**Gejala yang Teramati:**  
Pod memasuki status `CrashLoopBackOff`:

```bash
kubectl get pods -l app=nusantara-web
```

Output:
```
NAME                             READY   STATUS             RESTARTS      AGE
nusantara-web-7467bc4767-4k2ls   0/1     CrashLoopBackOff   3 (40s ago)   80s
```

**Prosedur Diagnostik:**  
1. Periksa log kontainer untuk mengetahui mengapa proses berhenti:
   ```bash
   kubectl logs deployment/nusantara-web --tail=20
   ```
2. Lakukan describe pada pod untuk melihat kode keluar dan alasan penghentian proses:
   ```bash
   kubectl describe pod -l app=nusantara-web | grep -A 5 "Last State"
   ```
   Output: `Exit Code: 1` (Perintah langsung keluar).
3. Periksa status rollout:
   ```bash
   kubectl rollout status deployment/nusantara-web
   ```
   Perhatikan bahwa Kubernetes menghentikan proses rollout! Karena `maxUnavailable: 0` dikonfigurasi, pod lama yang sehat tetap dipertahankan hidup sementara pod baru yang rusak mengalami crash.

**Solusi:**  
Batalkan (undo) peluncuran deployment yang gagal tersebut:

```bash
kubectl rollout undo deployment/nusantara-web
kubectl rollout status deployment/nusantara-web
```
Output: `deployment "nusantara-web" successfully rolled out`.

---

### Skenario Kegagalan 2: ImagePullBackOff (Salah Ketik Tag Image Registry)

**Kesalahan yang Disuntikkan:**  
Seorang engineer menentukan tag kontainer yang tidak ada:

```bash
kubectl set image deployment/nusantara-web web-server=docker.io/library/nginx:non-existent-tag-999
```

**Gejala yang Teramati:**  
Pod tertahan dalam status `ImagePullBackOff` atau `ErrImagePull`:

```bash
kubectl get pods -l app=nusantara-web
```

**Prosedur Diagnostik:**  
1. Interogasi event pod menggunakan `kubectl describe`:
   ```bash
   kubectl describe pod -l app=nusantara-web | grep -A 3 "Events:"
   ```
   Output:
   ```
   Warning  Failed     Failed to pull image "...": rpc error: code = NotFound desc = failed to pull and unpack image ...: not found
   Warning  Failed     Error: ErrImagePull
   ```

**Solusi:**  
Kembalikan atau perbaiki image ke tag yang sudah terverifikasi ada:

```bash
kubectl rollout undo deployment/nusantara-web
```

---

## 7. Langkah 6: Tantangan Penguasaan Praktis & Kriteria Penerimaan

Tulis skrip verifikasi kesehatan klaster Kubernetes otomatis `/usr/local/bin/k8s-cluster-check.sh`:

1. **Persyaratan:**
   - Memverifikasi node control plane berada dalam status `Ready`.
   - Memverifikasi semua pod di seluruh namespace berada dalam status `Running` atau `Completed`. Jika ada pod dalam status `CrashLoopBackOff`, `ImagePullBackOff`, atau `Pending`, beri tanda peringatan.
   - Menguji resolusi CoreDNS internal dengan mengeksekusi `nslookup nusantara-service.default.svc.cluster.local` dari pod uji fana (ephemeral).
   - Mencatat hasil ke `/var/log/k8s-audit.log`.
   - Keluar dengan kode `0` jika kondisi bersih, atau `1` jika terjadi kegagalan.

### Implementasi Skrip

```bash
sudo nano /usr/local/bin/k8s-cluster-check.sh
```

Masukkan skrip berikut ke dalam file:

```bash
#!/usr/bin/env bash
set -euo pipefail

export KUBECONFIG=~/.kube/config
LOG_FILE="/var/log/k8s-audit.log"

echo "[$(date)] Starting Kubernetes Cluster Health Audit..." | tee -a "$LOG_FILE"

# 1. Check Node Readiness
NOT_READY_NODES=$(kubectl get nodes --no-headers | awk '$2 != "Ready" {print $1}')
if [ -n "$NOT_READY_NODES" ]; then
    echo "[ERROR] Found unready nodes: $NOT_READY_NODES" | tee -a "$LOG_FILE"
    exit 1
fi
echo "[OK] All cluster nodes are in Ready status." | tee -a "$LOG_FILE"

# 2. Check Unhealthy Pods
UNHEALTHY_PODS=$(kubectl get pods -A --no-headers | awk '$4 !~ /(Running|Completed)/ {print $1 "/" $2 " (" $4 ")"}')
if [ -n "$UNHEALTHY_PODS" ]; then
    echo "[ERROR] Unhealthy pods detected: $UNHEALTHY_PODS" | tee -a "$LOG_FILE"
    exit 1
fi
echo "[OK] All cluster workloads are healthy." | tee -a "$LOG_FILE"

# 3. Test CoreDNS Resolution
echo "[INFO] Testing CoreDNS resolution via ephemeral test container..." | tee -a "$LOG_FILE"
kubectl run dns-test --image=docker.io/library/busybox:1.36 --restart=Never --rm -i -- nslookup nusantara-service.default.svc.cluster.local >/dev/null 2>&1

echo "[OK] CoreDNS resolved service address successfully." | tee -a "$LOG_FILE"
echo "[$(date)] Kubernetes cluster audit passed cleanly." | tee -a "$LOG_FILE"
exit 0
```

Buat skrip dapat dieksekusi:

```bash
sudo chmod 750 /usr/local/bin/k8s-cluster-check.sh
```

Jalankan dan uji skrip:

```bash
/usr/local/bin/k8s-cluster-check.sh && echo "Audit exit code: $?"
```

Output yang diharapkan:
```
[OK] All cluster nodes are in Ready status.
[OK] All cluster workloads are healthy.
[OK] CoreDNS resolved service address successfully.
Audit exit code: 0
```
Arsitektur Kubernetes, primitif deklaratif, dan verifikasi klaster telah dibangun dan tervalidasi sepenuhnya.
