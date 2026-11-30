# H3: Kubernetes Architecture, Core API Objects, and Workload Orchestration

**Domain:** H — Virtualization, Container Runtimes & Kubernetes  
**Status:** Complete  
**Prerequisites:** Container runtimes (`h2`), networking & routing (`d4`), Linux capabilities (`b3`).

---

## 1. The Engineering Challenge: Distributed Container Orchestration at Scale

Running isolated containers on a single host with Podman or Docker is sufficient for standalone testing, but falls apart in large-scale production. If a physical host crashes, every container on it dies. If traffic spikes from 1,000 to 50,000 requests per second, an administrator cannot manually calculate CPU headroom across 20 servers, launch new containers, and update load balancer configuration files without errors.

**Kubernetes (K8s)** solves this by acting as a distributed **cluster operating system**. Instead of managing individual hosts, Kubernetes unifies hundreds of compute nodes into a single shared pool. The Kubernetes control plane continuously reconciles real-world cluster state against declarative YAML manifests:
- **Automatic Scheduling:** Placing workloads on nodes with optimal CPU/RAM capacity.
- **Self-Healing:** Automatically restarting failed containers and rescheduling pods if a worker node suffers hardware failure.
- **Service Discovery & Load Balancing:** Distributing traffic across pods via stable virtual ClusterIPs and DNS names without hardcoding IP addresses.
- **Declarative Rollouts:** Executing zero-downtime rolling updates with automatic rollbacks on error.

Our operational mission in this lesson:
- Install and configure a lightweight production-grade Kubernetes cluster (K3s) on Debian 12 server `10.0.1.10`.
- Master the `kubectl` CLI toolchain, context management, and API resource exploration.
- Author declarative YAML manifests for core Kubernetes primitives: Pods, Deployments, Services, ConfigMaps, and Secrets.
- Implement rolling updates, horizontal replica scaling, and liveness/readiness probes.
- Break Kubernetes workloads with CrashLoopBackOff, ImagePullBackOff, and failed readiness checks, diagnose them, and remediate them.

---

## 2. Step 1: Install K3s and Kubectl Toolchain

Log in to the server `10.0.1.10` and install K3s (a certified, lightweight Kubernetes distribution using containerd):

```bash
curl -sfL https://get.k3s.io | INSTALL_K3S_EXEC="--write-kubeconfig-mode 644 --disable traefik" sh -
```

### Understand the installation command and flags

- `curl -sfL https://get.k3s.io | sh -`: Official upstream K3s installer script that packages `containerd`, `flannel` CNI, `coredns`, and the Kubernetes control plane (`kube-apiserver`, `kube-controller-manager`, `kube-scheduler`, `etcd`/kine) into a single systemd-managed binary.
- `--write-kubeconfig-mode 644`: Sets permissions on `/etc/rancher/k3s/k3s.yaml` to readable by unprivileged users so `kubectl` commands run without `sudo`.
- `--disable traefik`: Disables the default ingress controller so we can inspect native Kubernetes networking primitives cleanly.

Configure the local user's kubeconfig environment:

```bash
mkdir -p ~/.kube && cp /etc/rancher/k3s/k3s.yaml ~/.kube/config && chmod 600 ~/.kube/config
export KUBECONFIG=~/.kube/config
```

Verify cluster status and node readiness:

```bash
kubectl get nodes -o wide
```

Expected output:
```
NAME     STATUS   ROLES                  AGE   VERSION        INTERNAL-IP   OS-IMAGE
server   Ready    control-plane,master   30s   v1.28.2+k3s1   10.0.1.10     Debian GNU/Linux 12
```

---

## 3. Step 2: Author ConfigMap and Secret Primitives (/srv/k8s/01-config.yaml)

In cloud-native applications, code and configuration must be strictly decoupled. Kubernetes provides **ConfigMaps** for non-sensitive plaintext configurations and **Secrets** for base64-encoded credentials.

Create a project workspace:

```bash
sudo mkdir -p /srv/k8s && cd /srv/k8s
```

Create `/srv/k8s/01-config.yaml`:

```bash
sudo nano /srv/k8s/01-config.yaml
```

Put this exact configuration into the file:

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

### Understand what you just configured line by line

- `apiVersion: v1`: The core Kubernetes API version.
- `kind: ConfigMap`: Key-value storage for application environment variables and configuration files.
- `kind: Secret`: Stores confidential data. Using `stringData` allows defining plaintext values in manifests; Kubernetes automatically base64-encodes them into the `data` field upon creation.
- `type: Opaque`: Default arbitrary secret type.

Apply the configuration primitives:

```bash
kubectl apply -f /srv/k8s/01-config.yaml
```

Verify secrets are safely masked:

```bash
kubectl get configmap api-config -o yaml
kubectl get secret api-secret -o yaml
```

---

## 4. Step 3: Author the Production Deployment Manifest (/srv/k8s/02-deployment.yaml)

A **Deployment** manages a set of replicated **Pods**, handling rolling updates, health checking, and automatic restart on crash.

Create `/srv/k8s/02-deployment.yaml`:

```bash
sudo nano /srv/k8s/02-deployment.yaml
```

Put this exact configuration into the file:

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

### Understand what you just configured line by line

- `replicas: 3`: Kubernetes ensures exactly 3 identical pods are running at all times.
- `selector.matchLabels`: Crucial binding glue. The Deployment manages pods whose `metadata.labels` match `app: nusantara-web`.
- `strategy.rollingUpdate`:
  - `maxSurge: 1`: During an update, Kubernetes can spawn at most 1 extra pod above the replica count (temporarily 4 pods).
  - `maxUnavailable: 0`: Guarantees zero downtime. An old pod is never terminated until a new pod passes readiness checks.
- `envFrom`: Injects all keys from `api-config` and `api-secret` directly as environment variables into the container.
- `resources`:
  - `requests`: The minimum CPU (`100m` = 0.1 CPU core) and RAM (`64Mi`) required for the scheduler to place the pod on a node.
  - `limits`: The absolute ceiling enforced by cgroups. If a pod exceeds 128 MiB RAM, the kernel kills it with an OOM error.
- `livenessProbe`: Verifies if the application process is alive. If the probe fails 3 consecutive times, kubelet kills and restarts the container.
- `readinessProbe`: Verifies if the application is ready to accept user network traffic. If it fails, Kubernetes pulls the pod's IP out of the Service load balancer endpoints.

Apply the deployment:

```bash
kubectl apply -f /srv/k8s/02-deployment.yaml
```

Monitor rollout status:

```bash
kubectl rollout status deployment/nusantara-web
kubectl get pods -l app=nusantara-web -o wide
```

Expected output:
```
deployment "nusantara-web" successfully rolled out
NAME                             READY   STATUS    RESTARTS   AGE   IP
nusantara-web-65698b64f9-2x8pl   1/1     Running   0          25s   10.42.0.15
nusantara-web-65698b64f9-8nmj2   1/1     Running   0          25s   10.42.0.16
nusantara-web-65698b64f9-k9v4w   1/1     Running   0          25s   10.42.0.17
```

---

## 5. Step 4: Author the Service Load Balancer (/srv/k8s/03-service.yaml)

Pods are ephemeral; when a pod restarts, it receives a new dynamic IP. A **Service** provides a stable virtual IP (ClusterIP) and internal DNS record (`nusantara-service.default.svc.cluster.local`) load-balancing traffic across all matching pods.

Create `/srv/k8s/03-service.yaml`:

```bash
sudo nano /srv/k8s/03-service.yaml
```

Put this configuration into the file:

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

### Understand what you just configured line by line

- `type: ClusterIP`: Default service type. Allocates an internal cluster IP reachable only from within the Kubernetes cluster network.
- `selector.app: nusantara-web`: Routes incoming traffic to any pod carrying label `app: nusantara-web`.
- `port: 80`: The listening port on the Service's virtual ClusterIP.
- `targetPort: 80`: The target container port on the destination pod.

Apply the service manifest:

```bash
kubectl apply -f /srv/k8s/03-service.yaml
```

Inspect service endpoints:

```bash
kubectl get service nusantara-service
kubectl get endpoints nusantara-service
```

Expected output:
```
NAME                TYPE        CLUSTER-IP      EXTERNAL-IP   PORT(S)   AGE
nusantara-service   ClusterIP   10.43.120.45    <none>        80/TCP    10s

NAME                ENDPOINTS
nusantara-service   10.42.0.15:80,10.42.0.16:80,10.42.0.17:80
```

Notice the `ENDPOINTS` automatically list the private IPs of all 3 pods!

Test service load balancing using curl against the virtual ClusterIP:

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

## 6. Step 5: Break It, Diagnose It, Fix It (Failure Engineering)

---

### Failure Scenario 1: CrashLoopBackOff Caused by Flawed Startup Command

**The Injected Fault:**  
An engineer updates the deployment with an invalid startup command:

```bash
kubectl set image deployment/nusantara-web web-server=docker.io/library/nginx:1.25-alpine -- /bin/false
```

**The Observable Symptom:**  
Pods enter `CrashLoopBackOff`:

```bash
kubectl get pods -l app=nusantara-web
```

Output:
```
NAME                             READY   STATUS             RESTARTS      AGE
nusantara-web-7467bc4767-4k2ls   0/1     CrashLoopBackOff   3 (40s ago)   80s
```

**The Diagnostic Procedure:**  
1. Inspect container logs to find why the process exited:
   ```bash
   kubectl logs deployment/nusantara-web --tail=20
   ```
2. Describe the pod to see exit codes and termination reason:
   ```bash
   kubectl describe pod -l app=nusantara-web | grep -A 5 "Last State"
   ```
   Output: `Exit Code: 1` (Command exited immediately).
3. Check rollout status:
   ```bash
   kubectl rollout status deployment/nusantara-web
   ```
   Notice Kubernetes halted the rollout! Because `maxUnavailable: 0` was configured, old healthy pods were kept alive while the broken pods crashed.

**The Fix:**  
Undo the failed deployment rollout immediately:

```bash
kubectl rollout undo deployment/nusantara-web
kubectl rollout status deployment/nusantara-web
```
Output: `deployment "nusantara-web" successfully rolled out`.

---

### Failure Scenario 2: ImagePullBackOff (Typo in Container Registry Image)

**The Injected Fault:**  
An engineer specifies a non-existent container tag:

```bash
kubectl set image deployment/nusantara-web web-server=docker.io/library/nginx:non-existent-tag-999
```

**The Observable Symptom:**  
Pods remain in `ImagePullBackOff` or `ErrImagePull`:

```bash
kubectl get pods -l app=nusantara-web
```

**The Diagnostic Procedure:**  
1. Interrogate pod events using `kubectl describe`:
   ```bash
   kubectl describe pod -l app=nusantara-web | grep -A 3 "Events:"
   ```
   Output:
   ```
   Warning  Failed     Failed to pull image "...": rpc error: code = NotFound desc = failed to pull and unpack image ...: not found
   Warning  Failed     Error: ErrImagePull
   ```

**The Fix:**  
Roll back or patch the image to a verified existing tag:

```bash
kubectl rollout undo deployment/nusantara-web
```

---

## 7. Practical Mastery Challenge & Acceptance Criteria

Write an automated Kubernetes cluster health verification script `/usr/local/bin/k8s-cluster-check.sh`:

1. **Requirements:**
   - Verify control plane nodes are in `Ready` state.
   - Verify all pods across all namespaces are in `Running` or `Completed` state. If any pod is in `CrashLoopBackOff`, `ImagePullBackOff`, or `Pending`, flag it.
   - Test internal CoreDNS resolution by executing `nslookup nusantara-service.default.svc.cluster.local` from a temporary ephemeral pod.
   - Log results to `/var/log/k8s-audit.log`.
   - Exit with code `0` on clean health, or `1` on failure.

### Script Implementation

```bash
sudo nano /usr/local/bin/k8s-cluster-check.sh
```

Put this script into the file:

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

Make the script executable:

```bash
sudo chmod 750 /usr/local/bin/k8s-cluster-check.sh
```

Execute and test:

```bash
/usr/local/bin/k8s-cluster-check.sh && echo "Audit exit code: $?"
```

Expected output:
```
[OK] All cluster nodes are in Ready status.
[OK] All cluster workloads are healthy.
[OK] CoreDNS resolved service address successfully.
Audit exit code: 0
```
Kubernetes architecture, declarative primitives, and cluster verification are fully established.
