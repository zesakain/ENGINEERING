# H3: Kubernetes Foundations and Container Orchestration

**Domain**: H — Virtualization and Containers  
**Module ID**: H3  
**Status**: Complete  
**Prerequisites**: H2 (Containers, OCI, Docker, Podman), Linux Networking (`iptables`/`nftables`, DNS, BGP/VXLAN), TLS/PKI

---

## 1. Introduction and Problem Definition

### 1.1 Why Container Orchestration Exists
Running a few containers on a single host with `podman` or `docker` is straightforward. Running hundreds of microservices across dozens of physical or virtual nodes introduces hard distributed-systems problems:
- **Placement & Bin-Packing**: Which node has enough CPU, memory, and GPU to run a new container without starving neighbors?
- **Self-Healing**: If a node loses power or a process crashes, what reschedules the workload elsewhere?
- **Service Discovery & Load Balancing**: Container IPs are ephemeral; how do clients find healthy replicas dynamically?
- **Zero-Downtime Rollouts**: How do you upgrade an application across 50 instances, verify health, and roll back automatically on failure?

**Kubernetes (K8s)** solves these problems using a **declarative control-loop architecture**: operators declare *desired state* (YAML/JSON manifests), and distributed controllers continuously reconcile *actual state* toward *desired state*.

### 1.2 Engineering Trade-off: Kubernetes vs. Single-Host Podman / Systemd
| Dimension | Single-Host Podman (`Quadlet` + `systemd`) | Kubernetes (`kube-apiserver` + `etcd` + CNI) |
| :--- | :--- | :--- |
| **Operational Complexity** | **Minimal**: 1 host, native `systemd` units, `journalctl`, no control plane | **High**: `etcd` Raft quorum, CNI overlays, CoreDNS, RBAC, TLS rotation, ingress |
| **Failure Domain** | Single host (host reboot = downtime unless HA pair) | Multi-node automatic rescheduling & rolling updates |
| **Resource Overhead** | Near zero (~10 MB for `conmon`) | Control plane + `kubelet` + CNI + CoreDNS consume several GiB RAM |
| **Best Use Case** | 1–20 services on 1–2 servers, edge appliances, small teams | Multi-node clusters, dynamic autoscaling, multi-team platform engineering |

**Rule of Thumb**: Never adopt Kubernetes just to run 5 containers on a single VM—`podman` + `systemd` Quadlets (or `docker compose`) delivers 95% of the reliability at 5% of the operational cost. Adopt Kubernetes when you genuinely need multi-node scheduling, automated failover, or standardized multi-team APIs.

---

## 2. History and Terminology

### 2.1 Evolution
- **2003–2014 — Google Borg & Omega**: Internal cluster managers running billions of containers per week at Google, introducing pods, labels, and declarative job specs.
- **2014 — Kubernetes Open-Sourced**: Google released Kubernetes (Greek for *helmsman*) in Go, later donated to the **Cloud Native Computing Foundation (CNCF)** in 2015.
- **2016–present — Standardization (CRI, CNI, CSI)**: Kubernetes decoupled itself from Docker (`dockershim` removed in v1.24) in favor of open gRPC/plugin interfaces: **CRI** (Container Runtime Interface), **CNI** (Container Network Interface), and **CSI** (Container Storage Interface).

### 2.2 Cluster Topology and Control Mechanics
Kubernetes abstracts fleet infrastructure into an API-driven control plane and distributed worker nodes:
- **Pod**: The atomic unit of deployment in Kubernetes. A pod encapsulates one or more tightly coupled application containers sharing a single network namespace (sharing the same IP address and port space), shared IPC namespace, and volume mounts.
- **Control Plane Architecture**: The authoritative coordination tier consisting of `kube-apiserver` (the central REST API gateway), `etcd` (the strongly consistent distributed Raft datastore), `kube-scheduler` (matching unbound pods to eligible worker nodes), and `kube-controller-manager` (running core reconciliation loops).
- **Worker Node Infrastructure**: The physical or virtual execution hosts running the `kubelet` node agent (communicating with the control plane and commanding the CRI runtime such as `containerd` or `CRI-O`), and `kube-proxy` (programming local iptables or IPVS routing rules for Services).
- **Reconciliation Controller Loop**: An asynchronous control mechanism operating on the level-triggered principle. Controllers continuously observe cluster state via the API server and execute corrective actions until observed `status` matches declared `spec`.
- **Labels and Selectors**: Arbitrary key-value metadata pairs attached to objects (`app=web, tier=frontend`) providing decoupled, dynamic grouping for Services, Deployments, and NetworkPolicies without hardcoded network references.

---

## 3. Fundamentals

### 3.1 Declarative State & Level-Triggered Reconciliation
- **Problem**: Edge-triggered scripts ("when event X happens, run command Y") miss state changes if a network packet drops or a controller restarts mid-operation.
- **Mental Model**: A **thermostat** (level-triggered). It does not care *why* the room is cold; it continuously compares `actual_temp` against `desired_temp` and acts until they match.
- **Mechanism**:
  1. User submits a `Deployment` (`replicas: 3`) to `kube-apiserver`, which persists it in `etcd`.
  2. `Deployment` controller notices no `ReplicaSet` exists → creates a `ReplicaSet` (`replicas: 3`).
  3. `ReplicaSet` controller notices 0 Pods match its label selector → creates 3 `Pod` objects with `spec.nodeName` unset.
  4. `kube-scheduler` watches for unscheduled Pods → binds each Pod to a suitable Node (`spec.nodeName = worker-1`).
  5. `kubelet` on `worker-1` watches for Pods assigned to `worker-1` → pulls images via CRI and starts containers.
- **Failure Mode (Orphaned Pods / Selector Mismatch)**: If a `Deployment`'s `spec.selector.matchLabels` does not match `spec.template.metadata.labels`, the API server rejects it (`422`); if a `Service`'s `selector` mismatches Pod labels, the `Service` creates an empty `EndpointSlice` and drops all traffic.

### 3.2 The Pod Network Model
- **Problem**: On a single host, containers use `localhost` or port mapping (`-p 8080:80`). Across 50 nodes, port collisions make static host-port mapping unmanageable.
- **Mental Model**: Every Pod is treated like a **tiny virtual host** with its own unique routable IP address, and all containers inside that Pod share the same NIC (`eth0`) and `127.0.0.1` loopback.
- **Mechanism**:
  - All containers inside a Pod share `localhost` (`127.0.0.1`) via a hidden **`pause` (infra) container** that holds the Pod's `net` and `ipc` namespaces open.
  - Every Pod on any node can reach any other Pod by IP directly without NAT (enforced by the CNI plugin).
- **Failure Mode**: Two containers in the *same* Pod cannot bind the same port (e.g., `8080`) because they share one network namespace—one will crash with `Address already in use`.

---

## 4. Architecture

### 4.1 Cluster Control & Data Flow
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

### 4.2 Component Responsibilities
- **`kube-apiserver`**: The **only** component that talks directly to `etcd`. Performs authentication, RBAC authorization, mutating/validating admission webhooks, and serves the REST/Watch API.
- **`etcd`**: Distributed, strongly consistent key-value store using the **Raft** consensus algorithm (requires odd quorum: 3 or 5 nodes).
- **`kube-scheduler`**: Assigns pending Pods to Nodes in two phases: **Filtering** (predicates: sufficient CPU/RAM, taints tolerated, nodeSelector match) and **Scoring** (priorities: spread across zones, resource balance).
- **`kube-controller-manager`**: Runs core controllers (`Node`, `ReplicaSet`, `Deployment`, `EndpointSlice`, `Job`, `ServiceAccount`).
- **`kubelet`**: Node agent registering the node, driving CRI to run Pods, executing `liveness`/`readiness`/`startup` probes, and mounting CSI volumes.
- **`kube-proxy`**: Programs node-level packet forwarding (`iptables`, `IPVS`, or `nftables` in K8s 1.31+; or replaced by Cilium eBPF) to implement `Service` virtual IPs.

---

## 5. Internal Mechanisms

### 5.1 Services, `EndpointSlices`, and `CoreDNS`
Because Pods are ephemeral, a **Service** provides a stable virtual IP (`ClusterIP`) and DNS name (`<svc>.<ns>.svc.cluster.local`):
- **`ClusterIP`** (default): Internal virtual IP reachable only inside the cluster. `kube-proxy` intercepts traffic to `ClusterIP:port` and DNATs it randomly/round-robin to healthy Pod IPs listed in the corresponding **`EndpointSlice`**.
- **`NodePort`**: Allocates a static port (`30000–32767`) on *every* node's IP, forwarding to the `ClusterIP`.
- **`LoadBalancer`**: Provisions an external cloud/MetalLB load balancer pointing to `NodePort`s.
- **`Headless` (`clusterIP: None`)**: No virtual IP; `CoreDNS` returns the A/AAAA records of all backing Pod IPs directly (used by `StatefulSet`s like Kafka/etcd).

### 5.2 CNI Networking & CSI Storage
- **CNI**: When `kubelet` creates a Pod sandbox, it invokes the CNI binary (`/opt/cni/bin/...`) configured in `/etc/cni/net.d/`. The CNI creates a `veth` pair (one end in the Pod's `net` namespace as `eth0`, the other on the host), assigns an IP from the node's Pod CIDR, and programs cross-node routing via **VXLAN/Geneve overlays** (Flannel, Calico VXLAN) or **BGP / native routing / eBPF** (Calico BGP, Cilium).
- **CSI**: Decouples storage from core Kubernetes. A **`StorageClass`** defines a provisioner (e.g., `ebs.csi.aws.com`, `ceph.rbd.csi.ceph.com`). When a user creates a **`PersistentVolumeClaim` (PVC)**, the CSI controller dynamically provisions a **`PersistentVolume` (PV)** and `kubelet` calls the CSI node plugin (`NodeStageVolume`, `NodePublishVolume`) to format and bind-mount it into the Pod.

---

## 6. Dependencies

| Dependency | Component | Why Required |
| :--- | :--- | :--- |
| **Swap Disabled** | `swapoff -a` (or `NodeSwap` feature) | `kubelet` requires predictable memory accounting and OOM behavior. |
| **Kernel Modules & Sysctls** | `br_netfilter`, `overlay`, `net.ipv4.ip_forward=1` | Required for bridged Pod traffic to traverse `iptables`/`nftables` and for `overlayfs` snapshots. |
| **CRI Runtime** | `containerd` or `CRI-O` (with `SystemdCgroup = true`) | Executes OCI containers; cgroup driver must match `kubelet` (`systemd`) to avoid dual-manager resource conflicts. |
| **Time Sync (NTP/Chrony)** | `chronyd` / `systemd-timesyncd` | Required for TLS certificate validity, `etcd` Raft leases, and distributed logs. |
| **PKI / X.509 Certificates** | Cluster CA, API server cert, kubelet client certs | All control-plane and node-to-API communications use mutual TLS (mTLS). |

---

## 7. Command-Line Interface (13-Dimension Reference + 10-Part Pedagogy)

### 7.1 `kubectl`

#### 13-Dimension Quick Reference
1. **Binary identity**: `/usr/bin/kubectl` (or `/usr/local/bin/kubectl`), provided by the `kubectl` package from `pkgs.k8s.io`.
2. **Purpose & problem solved**: Primary CLI client for inspecting, applying, debugging, and managing Kubernetes API objects via `kube-apiserver` REST calls.
3. **Syntax grammar**: `kubectl [flags] <verb> <resource-type> [resource-name] [flags]` (e.g., `kubectl -n prod get pods -o wide`).
4. **Options & modifiers**:
   - `-n, --namespace <ns>` / `-A, --all-namespaces`: Scope query.
   - `-o <format>`: `wide`, `yaml`, `json`, `jsonpath='{...}'`.
   - `--dry-run=client|server`: Validate manifests locally or via API server admission without persisting.
   - `-l key=val`: Label selector filter.
5. **Input**: CLI flags, YAML/JSON files (`-f manifest.yaml` or `-f -` from `stdin`), `KUBECONFIG` env var or `~/.kube/config`.
6. **Output**: Human-readable tables, structured YAML/JSON, streaming logs (`logs -f`), or interactive PTY (`exec -it`).
7. **Side effects**: Mutates `etcd` objects via `kube-apiserver` (triggering controllers to create/delete Pods, Services, Volumes).
8. **Permissions**: Authenticated via client cert, OIDC token, or bearer token in `kubeconfig`; authorized by cluster **RBAC** (`Role`/`ClusterRole` + `RoleBinding`).
9. **Exit status**: `0` success; `1` API error, validation failure, or non-zero exit from `kubectl exec` remote command.
10. **Verification**: `kubectl get <kind> -n <ns>`, `kubectl describe <kind> <name>`, `kubectl get events --sort-by='.lastTimestamp'`.
11. **Error diagnosis**:
    - `The connection to the server <ip>:6443 was refused`: `kube-apiserver` down or wrong `kubeconfig` context.
    - `Error from server (Forbidden)`: RBAC lacks verb/resource permission.
12. **Discovery**: `kubectl --help`, `kubectl explain <resource>.spec`, `kubectl api-resources`.
13. **Distribution/version notes**: `kubectl` is skew-supported within ±1 minor version of `kube-apiserver`.

#### 10-Part Command Pedagogy: `kubectl`
- **A. Problem & Motivation**: Applying unvalidated YAML directly to a production cluster risks overwriting fields owned by HPA/controllers or failing mid-deploy due to RBAC/admission webhook rejections. `kubectl apply --server-side --dry-run=server` validates the full API pipeline safely before persisting to `etcd`.
- **B. Command Identity**: `/usr/bin/kubectl` (Go binary, package `kubectl`).
- **C. Syntax Grammar**: `kubectl [-n <ns>] <verb> <-f file | resource [name]> [flags]`
- **D. Token-by-Token Explanation**:
  ```bash
  kubectl -n prod apply --server-side --dry-run=server -f deployment.yaml
  ```
  - `-n prod` — Targets the `prod` namespace (overrides current context default namespace).
  - `apply` — Declaratively creates or patches resources (unlike `create`, which fails if the object already exists).
  - `--server-side` — Delegates field-ownership tracking (`managedFields`) to `kube-apiserver` instead of storing a giant `last-applied-configuration` annotation on the client.
  - `--dry-run=server` — Sends the request through `kube-apiserver` authn, RBAC, OpenAPI validation, and admission webhooks, **without** writing to `etcd`.
  - `-f deployment.yaml` — Reads YAML/JSON manifest(s) from file (or `-f -` for `stdin`).
- **E. Engineering Decision Analysis**: Prefer `--dry-run=server` over `--dry-run=client` in CI/CD because `client` dry-run skips RBAC checks and mutating/validating admission webhooks (e.g., Pod Security Standards).
- **F. Input/Output Semantics**: Reads `~/.kube/config` (or `$KUBECONFIG`) and `deployment.yaml`; issues HTTPS `PATCH` to `/apis/apps/v1/namespaces/prod/deployments/...`; prints `deployment.apps/web-api serverside-applied (server dry run)` to `stdout`.
- **G. Reproducible Execution & Observation**:
  ```bash
  kubectl -n prod get pods -l app=web-api -o wide
  kubectl -n prod rollout status deployment/web-api --timeout=60s
  ```
- **H. Variations & Counterexamples**:
  - *Variation*: `kubectl diff -f deployment.yaml` shows a unified diff between live cluster state and your local YAML before applying.
  - *Counterexample*: Running `kubectl apply` on a `Deployment` without `-n prod` when the YAML omits `metadata.namespace` deploys it into `default` (or whatever namespace your current `kubectx` points to!).
- **I. Verification & Troubleshooting**: Use `kubectl get events -n prod --sort-by='.lastTimestamp'` and `kubectl describe pod <name>` when a Pod stays `Pending` or `CrashLoopBackOff`.
- **J. Discovery & Transfer**: `kubectl explain deployment.spec.strategy`, `kubectl api-resources --namespaced=true`.

---

## 8. Configuration Language (Kubernetes YAML Manifests)

### 8.1 Character-Level and Semantic Mechanics
- **Parser**: `kube-apiserver` deserializes YAML/JSON into strongly typed Go structs (`Group/Version/Kind`), validates against OpenAPI v3 schemas, and runs **Server-Side Apply** (`kubectl apply --server-side`) field-ownership tracking.

| Construct | Character-Level Mechanics | Semantic Effect & Pitfalls |
| :--- | :--- | :--- |
| **`---` (Document Separator)** | Three hyphens on their own line (`---`) between manifests in one file. | Allows bundling `Deployment`, `Service`, and `ConfigMap` in one `app.yaml` file processed sequentially by `kubectl apply -f app.yaml`. |
| **`- name: api` (List item)** | Hyphen + space at the exact indentation of the list under `containers:`. | Every field belonging to that container (`image:`, `ports:`, `resources:`) must align with `name:`, **not** `-`. |
| **`"100m"` / `"128Mi"` (Quantities)** | Quoted strings for CPU millicores (`100m` = 0.1 vCPU) and binary memory (`128Mi` = $128 \times 2^{20}$ bytes). | `128M` (decimal megabytes) != `128Mi` (mebibytes). Also, `env:` values like `value: "8080"` **must** be quoted strings (`"8080"`), whereas `containerPort: 8080` **must** be an unquoted integer! |
| **`selector.matchLabels` vs `template.metadata.labels`** | Key-value pairs under two different blocks in a `Deployment`. | `selector.matchLabels` must be a **subset** of `template.metadata.labels`, otherwise `kube-apiserver` rejects the `Deployment` with `422 Unprocessable Entity`. |

- **Top-level fields**: Every resource requires `apiVersion`, `kind`, `metadata` (`name`, `namespace`, `labels`, `annotations`), and `spec` (desired state). `status` is populated exclusively by controllers.
- **Validation**: `kubectl apply --dry-run=server -f app.yaml` validates schema, RBAC, and admission webhooks without modifying cluster state.
- **Error behavior**: Fail-closed per resource; an invalid field rejects the HTTP request (`422 Unprocessable Entity`).

### 8.2 Canonical `Deployment` + `Service` + `ConfigMap` Example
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

## 9. Installation and Implementation

### 9.1 Node Prerequisites (Debian/Ubuntu vs. RHEL-Family)
Both families require disabling swap, loading `overlay` + `br_netfilter`, enabling IP forwarding, and installing `containerd` with `SystemdCgroup = true`:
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
- **Package Repositories (`pkgs.k8s.io`)**:
  - *Debian/Ubuntu*: Add `pkgs.k8s.io/core:/stable:/v1.31/deb/` APT repo → `sudo apt install -y kubelet kubeadm kubectl && sudo apt-mark hold kubelet kubeadm kubectl`.
  - *RHEL 9 / Rocky*: Add `pkgs.k8s.io/core:/stable:/v1.31/rpm/` YUM/DNF repo → `sudo dnf install -y kubelet kubeadm kubectl --disableexcludes=kubernetes && sudo systemctl enable --now kubelet`.
- **Cluster Bootstrap (`kubeadm`)**:
  1. Control plane: `sudo kubeadm init --pod-network-cidr=10.244.0.0/16`
  2. Configure `kubectl`: copy `/etc/kubernetes/admin.conf` to `~/.kube/config`.
  3. Install CNI plugin (e.g., Cilium or Calico) so nodes transition from `NotReady` to `Ready`.
  4. Worker nodes: `sudo kubeadm join <api-ip>:6443 --token <tok> --discovery-token-ca-cert-hash sha256:<hash>`.
- **Local Single-Machine Labs**: `kind` (Kubernetes in Docker/Podman), `minikube`, or `k3s` provide full clusters on one host.

---

## 10. Verification

1. **Cluster & Control Plane Health**:
   ```bash
   kubectl get nodes -o wide            # All nodes Status=Ready
   kubectl get pods -n kube-system      # apiserver, etcd, scheduler, controller-manager, coredns, cni Running
   ```
2. **DNS & Service Discovery Probe**:
   ```bash
   kubectl run dns-test --rm -it --restart=Never --image=busybox:1.36 -- nslookup kubernetes.default
   # Expected: Resolves to ClusterIP 10.96.0.1
   ```

---

## 11. Troubleshooting

### 11.1 10-Step Structured Diagnostic Method
1. **Check control plane reachability**: `kubectl cluster-info`, `kubectl get nodes`.
2. **Inspect Pod status**: `kubectl get pods -A` (`Pending`, `ImagePullBackOff`, `CrashLoopBackOff`, `CreateContainerConfigError`).
3. **Describe the failing object**: `kubectl describe pod <name>` (read the `Events:` table at the bottom—shows scheduling failures, probe failures, volume mount errors).
4. **Read container logs**: `kubectl logs <pod> [-c <container>] [--previous]` (`--previous` shows logs from the crashed container before restart).
5. **Inspect Events cluster-wide**: `kubectl get events -A --sort-by='.lastTimestamp'`.
6. **Check Service & Endpoints**: `kubectl get svc,endpointslices <svc>` (if `EndpointSlice` is empty, Pod labels don't match Service `selector` or `readinessProbe` is failing).
7. **Debug DNS / Network**: Run an ephemeral debug pod (`kubectl debug -it <pod> --image=nicolaka/netshoot`).
8. **Inspect Worker Node (`kubelet` + CRI)**: `journalctl -u kubelet -n 100`, `crictl ps -a`.
9. **Check `etcd` & API Server**: Static pod logs in `/var/log/pods/kube-system_*`.
10. **Verify Resource Quotas & Taints**: `kubectl describe node <node>` (check `Allocatable` vs `Allocated` and `Taints`).

### 11.2 Common Failure Modes
- **`Pending` Pod**: Insufficient CPU/memory, unsatisfied `nodeSelector`/`affinity`, untolerated node `Taint`, or unbound `PVC`.
- **`CrashLoopBackOff`**: Application exits non-zero repeatedly or `livenessProbe` fails (kubelet backs off exponentially: 10s, 20s, 40s... up to 5m).
- **`ImagePullBackOff`**: Typo in image tag, private registry missing `imagePullSecrets`, or node DNS/egress failure.
- **Service unreachable**: `selector` mismatch (`kubectl get endpointslices` is empty) or `targetPort` doesn't match `containerPort`.

---

## 12. Security

- **RBAC (Least Privilege)**: Bind ServiceAccounts to minimal `Role`s in specific namespaces; avoid granting `cluster-admin` or `secrets` wildcard access.
- **Pod Security Standards (PSS)**: Enforce `restricted` profile via namespace labels (`pod-security.kubernetes.io/enforce: restricted`)—blocks root containers, `privileged: true`, hostPath/hostNetwork, and requires `seccompProfile: RuntimeDefault` and `allowPrivilegeEscalation: false`.
- **NetworkPolicies**: By default, all Pods can talk to all Pods. Apply a default-deny ingress/egress `NetworkPolicy` per namespace and explicitly allow required traffic (enforced by CNI like Calico/Cilium; note Flannel does *not* enforce NetworkPolicies).
- **Secrets Management**: Kubernetes `Secret` objects are only **base64-encoded**, not encrypted, in `etcd` unless `EncryptionConfiguration` (AES-CBC/KMS) is enabled on `kube-apiserver`. For production, use External Secrets Operator or HashiCorp Vault CSI.

---

## 13. Advanced Engineering

- **Scheduling Controls**:
  - **Taints & Tolerations**: Nodes repel Pods (`NoSchedule`, `PreferNoSchedule`, `NoExecute`) unless the Pod carries a matching `toleration` (e.g., dedicating GPU nodes).
  - **Affinity / Anti-Affinity**: `podAntiAffinity` spreads replicas across failure domains (`topologyKey: topology.kubernetes.io/zone`) for HA.
- **QoS Classes & Eviction**:
  - `Guaranteed`: `requests == limits` for all containers (last to be evicted under node memory pressure).
  - `Burstable`: `requests < limits` or only requests set.
  - `BestEffort`: Neither requests nor limits set (first to be OOM-evicted).
- **Autoscaling**: **HPA** (Horizontal Pod Autoscaler) scales `Deployment` replicas on CPU/memory/custom metrics; **Cluster Autoscaler / Karpenter** provisions new worker nodes when Pods remain `Pending`.

---

## 14. Laboratory: Kubernetes Deployment, Service Discovery, and Fault Injection

1. **Learning Objective**: Deploy a multi-replica `Deployment` + `ClusterIP` `Service`, verify `CoreDNS` and `EndpointSlice` routing, and diagnose injected selector, probe, and resource faults.
2. **Required Knowledge**: Section 5, 7, 8, and 11 of this module.
3. **Required Environment**: Local Kubernetes cluster (`kind`, `minikube`, or `k3s`) with `kubectl` configured.
4. **Topology**:
   ```
   [curl Pod] --DNS--> [CoreDNS]
       |
       +--ClusterIP (10.96.x.x:80)--> [kube-proxy] --> [Pod 1: nginx] / [Pod 2: nginx]
   ```
5. **Addressing & Naming Plan**: Namespace `lab-k8s`; Deployment `web` (2 replicas); Service `web-svc` (`port: 80`, `targetPort: 80`).
6. **Initial Conditions**: Cluster `Ready`, `CoreDNS` running in `kube-system`.
7. **Tasks**:
   - Create namespace: `kubectl create ns lab-k8s`.
   - Deploy `nginx:alpine`: `kubectl -n lab-k8s create deployment web --image=nginx:alpine --replicas=2`.
   - Expose Service: `kubectl -n lab-k8s expose deployment web --name=web-svc --port=80 --target-port=80`.
   - Test from inside cluster: `kubectl -n lab-k8s run test --rm -it --restart=Never --image=curlimages/curl -- http://web-svc`.
8. **Expected Behavior**: `curl` returns the `nginx` welcome HTML; `EndpointSlice` lists 2 ready Pod IPs.
9. **Verification Commands**:
   - `kubectl -n lab-k8s get pods,svc,endpointslices`
   - `kubectl -n lab-k8s rollout status deployment/web`
10. **Failure Scenarios (Fault Injection)**:
    - *Fault A (Broken Selector)*: `kubectl -n lab-k8s patch svc web-svc -p '{"spec":{"selector":{"app":"wrong"}}}'`. Test `curl http://web-svc`.
    - *Fault B (Failing Readiness Probe)*: `kubectl -n lab-k8s set probe deployment/web --readiness --get-url=http://:80/nonexistent`. Observe Pod readiness and `EndpointSlice`.
11. **Systematic Troubleshooting Guide**:
    - For Fault A: `kubectl -n lab-k8s get endpointslices` shows no endpoints (`<none>`); `kubectl describe svc web-svc` reveals `Selector: app=wrong` vs Pod label `app=web`.
    - For Fault B: `kubectl -n lab-k8s get pods` shows `0/1 Ready`; `kubectl describe pod` shows `Readiness probe failed: HTTP probe failed with statuscode: 404`, removing the Pod from `EndpointSlice`s while keeping it running.
12. **Cleanup and Recovery**:
    ```bash
    kubectl delete ns lab-k8s
    ```
13. **Further Experiments**: Add a `NetworkPolicy` denying all ingress in `lab-k8s`, verify `curl` times out, then add an explicit `allow` rule from `role=client` Pods.

---

## 15. Assessment

- **Level 1 (Recall)**: Name the four control-plane components of Kubernetes and state which one is the sole component permitted to communicate with `etcd`.
- **Level 2 (Comprehension)**: Trace the full packet and control-plane path when a Pod in namespace `A` calls `http://web-svc.b.svc.cluster.local:80`.
- **Level 3 (Application)**: Write a Kubernetes `Deployment` YAML with 3 replicas, `Guaranteed` QoS (`requests == limits`), a `readinessProbe`, and a `RollingUpdate` strategy with `maxUnavailable: 0`.
- **Level 4 (Analysis)**: A `Service` returns `Connection refused` to clients, yet `kubectl get pods` shows `2/2 Running`. List the 3 most likely root causes and the exact `kubectl` commands to isolate each.
- **Level 5 (Architecture)**: Design a production multi-zone Kubernetes cluster covering `etcd` quorum placement, `kubelet` cgroup/swap configuration, Cilium eBPF CNI with `NetworkPolicy`, Pod Security Standards, and CSI dynamic storage.

---

## 16. References

1. Kubernetes Official Documentation — Concepts & Architecture: `https://kubernetes.io/docs/concepts/overview/components/`
2. Kubernetes API Reference & `kubectl` Documentation: `https://kubernetes.io/docs/reference/kubectl/`
3. Kubernetes Networking & Services: `https://kubernetes.io/docs/concepts/services-networking/service/`
4. Container Network Interface (CNI) Specification: `https://github.com/containernetworking/cni/blob/main/SPEC.md`
5. Container Storage Interface (CSI) Specification: `https://github.com/container-storage-interface/spec/blob/master/spec.md`
6. Burns, B., Grant, B., Oppenheimer, D., Brewer, E., & Wilkes, J. (2016). *Borg, Omega, and Kubernetes*. ACM Queue, 14(1).
