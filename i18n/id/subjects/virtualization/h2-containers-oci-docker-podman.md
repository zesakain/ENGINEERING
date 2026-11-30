---
i18n:
  source: subjects/virtualization/h2-containers-oci-docker-podman.md
  source_hash: 9ec669afb083
  status: translated
---

# H2: Kontainer OCI, Arsitektur Podman/Docker, dan Isolasi Namespace

**Domain:** H — Virtualisasi, Container Runtime & Kubernetes  
**Status:** Complete  
**Prasyarat:** Arsitektur Linux (`b1`), siklus hidup proses (`b2`), cgroups dan namespaces (`b4`).

---

## 1. Tantangan Rekayasa: Isolasi Aplikasi Tanpa Beban Overhead Hypervisor

Meskipun mesin virtual KVM menyediakan isolasi perangkat keras yang sangat kuat dengan memvirtualisasikan CPU, RAM, dan bus PCIe, setiap VM membutuhkan kernel guest yang lengkap, bootloader, jejak konsumsi memori tersendiri, dan siklus hidup pemeliharaan yang terpisah. Menjalankan 50 microservices di dalam 50 VM yang berbeda akan membuang sumber daya sistem dalam jumlah besar hanya untuk menduplikasi struktur data kernel dan tumpukan init systemd.

**Linux Containers** memecahkan inefisiensi ini dengan mengaktifkan **virtualisasi tingkat OS (OS-level virtualization)**. Sebuah kontainer bukanlah mesin virtual: **sebuah kontainer hanyalah proses Linux standar yang dibatasi oleh kernel cgroups dan diisolasi oleh Linux namespaces**.

Kontainer mencapai performa yang mendekati bare-metal tanpa emulasi CPU hypervisor sama sekali. Namun, runtime kontainer generasi awal (seperti Docker versi awal) berjalan sebagai daemon root monolitik (`dockerd`) yang mendengarkan pada UNIX domain socket lokal. Jika pengguna biasa tanpa hak istimewa mendapatkan akses baca/tulis ke `/var/run/docker.sock`, mereka dapat seketika mengambil alih hak akses root pada mesin host. Linux enterprise modern memecahkan masalah ini dengan **Podman (Pod Manager)**:
1. **Arsitektur Tanpa Daemon (Daemonless):** Beroperasi menggunakan model proses fork/exec langsung di bawah pohon proses standar tanpa memerlukan daemon latar belakang terpusat.
2. **Kontainer Rootless (Rootless Containers):** Menjalankan kontainer sepenuhnya di bawah akun pengguna non-root menggunakan user namespaces (`subuid`/`subgid`), meniadakan potensi bahaya eksploitasi container-escape.
3. **Standar OCI:** Mematuhi spesifikasi image dan runtime Open Container Initiative (OCI) secara penuh (`runc`, `crun`).

Misi operasional kita dalam modul ini:
- Menginstal dan mengonfigurasi Podman serta tooling kontainer rootless pada server Debian 12 di `10.0.1.10`.
- Mengonfigurasi pemetaan subordinate user/group (`/etc/subuid` dan `/etc/subgid`).
- Menulis Containerfile multi-stage tingkat produksi untuk membangun image microservice yang minimal dan aman.
- Membangun, memeriksa, menjalankan, dan mengisolasi kontainer rootless dengan batasan cgroups CPU dan memori yang presisi.
- Menghasilkan unit file systemd dari kontainer yang berjalan (`podman generate systemd` / quadlets).
- Menyuntikkan kegagalan runtime kontainer (kehabisan memori OOM cgroup, konflik port host, kegagalan storage driver), mendiagnosisnya, dan memperbaikinya.

---

## 2. Langkah 1: Menginstal Podman dan Utilitas Kontainer

Masuk ke server `10.0.1.10` dan instal toolchain kontainer:

```bash
sudo apt-get update && sudo apt-get install -y podman buildah skopeo uidmap slirp4netns
```

### Memahami paket-paket yang diinstal

- `podman`: Engine kontainer tanpa daemon untuk mengembangkan, mengelola, dan menjalankan kontainer OCI.
- `buildah`: Utilitas khusus untuk membangun image kontainer yang mematuhi standar OCI tanpa memerlukan daemon kontainer penuh.
- `skopeo`: Utilitas inspeksi dan transport untuk memeriksa image registry jarak jauh tanpa mengunduh atau menjalankannya.
- `uidmap`: Menyediakan helper suid `newuidmap` dan `newgidmap` yang diperlukan untuk mengalokasikan rentang UID/GID subordinat dalam user namespace rootless.
- `slirp4netns`: Jaringan mode pengguna untuk network namespace tanpa hak istimewa (menghubungkan kontainer rootless ke jaringan tanpa memerlukan konfigurasi jaringan tingkat root).

Verifikasi kemampuan kontainer rootless:

```bash
podman info --format '{{.Host.Security.Rootless}}'
```

Output: `true`.

---

## 3. Langkah 2: Mengonfigurasi Subordinate User dan Group ID (/etc/subuid, /etc/subgid)

Kontainer rootless bergantung pada **User Namespaces** Linux (`CLONE_NEWUSER`). Di dalam kontainer, suatu proses mengira ia berjalan sebagai `root` (UID 0), tetapi kernel Linux host memetakan UID 0 tersebut ke rentang UID subordinat tanpa hak istimewa (misalnya UID `100000`-`165535`). Jika penyerang berhasil melarikan diri (escape) dari kontainer, mereka akan mendarat di host sebagai pengguna biasa yang terisolasi dengan nol kekuatan administratif.

Periksa rentang ID subordinat untuk pengguna `lux`:

```bash
grep "^lux:" /etc/subuid /etc/subgid
```

Jika belum dikonfigurasi, tambahkan 65.536 ID subordinat untuk pengguna `lux`:

```bash
sudo usermod --add-subuids 100000-165535 lux
sudo usermod --add-subgids 100000-165535 lux
```

### Memahami sintaks pemetaan

- `lux:100000:65536`:
  - `lux`: Akun pengguna host.
  - `100000`: Titik awal UID host yang ditetapkan untuk namespace pengguna ini.
  - `65536`: Jumlah UID host berurutan yang dipetakan. Ketika kontainer menjalankan proses dengan UID 0–65535, kernel memetakannya ke UID host 100000–165535.

---

## 4. Langkah 3: Menulis Containerfile Multi-Stage (Containerfile)

Buat direktori kerja khusus untuk pengembangan kontainer:

```bash
mkdir -p ~/containers/micro-service && cd ~/containers/micro-service
```

Buat `Containerfile` multi-stage produksi untuk membangun layanan API Python minimal:

```bash
nano Containerfile
```

Masukkan konfigurasi berikut ke dalam file:

```dockerfile
# Stage 1: Build and dependency resolution stage
FROM docker.io/library/python:3.11-slim AS builder

WORKDIR /build
COPY requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

# Stage 2: Minimal runtime production image
FROM docker.io/library/python:3.11-slim

# Enforce least privilege: never run as root inside containers
RUN groupadd -g 10001 appgroup && \
    useradd -u 10001 -g appgroup -s /sbin/nologin -d /app appuser

WORKDIR /app

# Copy installed Python packages from builder stage
COPY --from=builder /root/.local /home/appuser/.local
COPY app.py .

# Fix ownership
RUN chown -R appuser:appgroup /app /home/appuser/.local

ENV PATH="/home/appuser/.local/bin:${PATH}"
USER 10001:10001

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
  CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=2)" || exit 1

ENTRYPOINT ["python3", "app.py"]
```

### Memahami konfigurasi yang baru saja dibuat baris demi baris

- `FROM ... AS builder`: Mendefinisikan tahap build pertama. Alat kompilasi, compiler, dan cache pip tetap terisolasi dalam tahap ini dan sepenuhnya dibuang dari image produksi akhir.
- `FROM ...`: Memulai tahap produksi yang bersih. Menghilangkan cache package manager dan alat compiler, memperkecil attack surface image hingga 80%.
- `RUN groupadd -g 10001 ... && useradd -u 10001 ...`: Membuat user dan grup non-root eksplisit dengan ID numerik `10001`.
- `COPY --from=builder ...`: Hanya menyalin artefak yang telah selesai dibangun dari kontainer builder.
- `USER 10001:10001`: Mengalihkan eksekusi menjauh dari root. Bahkan di dalam user namespace kontainer, aplikasi berjalan sebagai UID tanpa hak istimewa.
- `HEALTHCHECK ...`: Menentukan perintah inspeksi kesehatan otomatis yang dievaluasi secara berkala oleh engine kontainer.
- `ENTRYPOINT ["python3", "app.py"]`: Perintah yang dipanggil saat kontainer dijalankan. Menggunakan sintaks array mengeksekusi biner secara langsung tanpa memunculkan proses shell perantara yang tidak perlu (`/bin/sh -c`).

Buat dependensi tiruan dan kode aplikasi:

```bash
echo "" > requirements.txt
cat << 'EOF' > app.py
import http.server, socketserver, os, json

PORT = 8080

class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "healthy"}).encode())
        else:
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "message": "Nusantara Microservice Live",
                "uid": os.getuid(),
                "pid": os.getpid()
            }).encode())

print(f"[STARTUP] Serving HTTP on port {PORT}...")
with socketserver.TCPServer(("", PORT), Handler) as httpd:
    httpd.serve_forever()
EOF
```

---

## 5. Langkah 4: Membangun, Memeriksa, dan Menjalankan Kontainer Terisolasi

Bangun image kontainer menggunakan Podman:

```bash
podman build -t nusantara/micro-service:1.0 -f Containerfile .
```

Periksa image kontainer lokal:

```bash
podman images
```

Sekarang jalankan kontainer dengan batasan sumber daya kernel cgroups dan isolasi namespace yang ketat:

```bash
podman run -d \
  --name web-app \
  --restart=on-failure:3 \
  -p 8080:8080 \
  --memory=128m \
  --cpus=0.5 \
  --pids-limit=50 \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  --cap-drop=ALL \
  nusantara/micro-service:1.0
```

### Memahami flag runtime baris demi baris

- `-d` (`--detach`): Menjalankan kontainer di latar belakang dan mencetak ID kontainer.
- `--name web-app`: Menetapkan nama referensi yang eksplisit.
- `-p 8080:8080`: Memetakan port host 8080 ke port kontainer 8080 melalui `slirp4netns` atau pasta networking.
- `--memory=128m`: Memberlakukan batas memori keras sebesar 128 MiB melalui kernel cgroups.
- `--cpus=0.5`: Membatasi eksekusi CPU paling banyak 50% dari satu core CPU tunggal.
- `--pids-limit=50`: Mencegah fork-bomb di dalam kontainer dengan membatasi jumlah thread bersamaan maksimal 50.
- `--read-only`: Me-mount filesystem root kontainer sebagai read-only murni, mencegah penyerang menimpa kode aplikasi atau meletakkan file biner berbahaya.
- `--tmpfs /tmp:...`: Menyediakan direktori sementara yang dapat ditulis di dalam memori RAM (ephemeral) dengan flag keamanan `noexec` dan `nosuid`.
- `--cap-drop=ALL`: Mencabut semua 41 Linux capabilities dari proses kontainer.

Verifikasi status kontainer yang sedang berjalan dan pemanfaatan sumber dayanya:

```bash
podman ps && podman stats --no-stream web-app
```

Uji respons aplikasi:

```bash
curl -i http://127.0.0.1:8080/
```

Output yang diharapkan:
```
HTTP/1.0 200 OK
Content-Type: application/json

{"message": "Nusantara Microservice Live", "uid": 10001, "pid": 1}
```

Perhatikan `uid: 10001` dan `pid: 1`. Di dalam PID namespace kontainer, proses Python adalah PID 1; sedangkan pada sistem host, ia adalah proses anak unprivileged biasa!

---

## 6. Langkah 5: Mengintegrasikan Kontainer dengan Systemd (Quadlets)

Dalam operasi perusahaan, kontainer harus dikelola oleh init sistem agar otomatis berjalan kembali saat host reboot. Podman modern menggunakan **Quadlets** (file generator systemd di `~/.config/containers/systemd/`).

Buat file `~/.config/containers/systemd/web-app.container`:

```bash
mkdir -p ~/.config/containers/systemd
nano ~/.config/containers/systemd/web-app.container
```

Masukkan konfigurasi ini ke dalam file:

```ini
[Unit]
Description=Nusantara Microservice Container
After=network-online.target

[Container]
Image=nusantara/micro-service:1.0
ContainerName=web-app-systemd
PublishPort=8080:8080
Memory=128M
NoNewPrivileges=true
ReadOnly=true

[Service]
Restart=always

[Install]
WantedBy=default.target
```

Muat ulang daemon user systemd:

```bash
systemctl --user daemon-reload
```

Systemd secara otomatis menghasilkan unit `web-app.service` secara dinamis! Mulai dan aktifkan layanan tersebut:

```bash
systemctl --user start web-app.service
systemctl --user status web-app.service
```

---

## 7. Langkah 6: Break It, Diagnose It, Fix It (Rekayasa Kegagalan)

---

### Skenario Kegagalan 1: cgroup Memory OOM Killer Menghentikan Kontainer secara Tiba-tiba

**Kesalahan yang Disuntikkan:**  
Seorang engineer memperbarui kontainer dengan kode yang mengalami kebocoran memori (memory leak), mengalokasikan 200 MiB di dalam kontainer yang dibatasi `--memory=128m`:

```bash
podman exec -it web-app python3 -c 'a = "A" * (150 * 1024 * 1024)'
```

**Gejala yang Teramati:**  
Kontainer crash seketika. Memeriksa `podman ps -a` menunjukkan kode keluar `137`:

```bash
podman inspect web-app --format 'ExitCode: {{.State.ExitCode}}, OOMKilled: {{.State.OOMKilled}}'
```

Output:
```
ExitCode: 137, OOMKilled: true
```

**Prosedur Diagnostik:**  
1. Pahami kode keluar `137`: $128 + 9 = 137$. Proses dihentikan paksa oleh sinyal 9 (`SIGKILL`).
2. Perhatikan nilai `OOMKilled: true`. Pengontrol memori cgroups kernel Linux memicu OOM killer ketika alokasi memori kontainer melanggar batas 128 MiB.

**Solusi:**  
1. Optimalkan jejak memori aplikasi.
2. Jika beban operasional yang sah memang membutuhkan lebih banyak kapasitas, sesuaikan `--memory=256m` dan lakukan deployment ulang.

---

### Skenario Kegagalan 2: Konflik Port Host (Address Already in Use)

**Kesalahan yang Disuntikkan:**  
Seorang pengembang mencoba menjalankan kontainer kedua yang mengikat ke port host 8080 saat `web-app` masih mendengarkan:

```bash
podman run -d --name conflicting-app -p 8080:8080 docker.io/library/alpine sleep 3600
```

**Gejala yang Teramati:**  
Podman langsung gagal dijalankan:

```
Error: rootlessport cannot expose port 8080: bind: address already in use
```

**Prosedur Diagnostik:**  
1. Identifikasi proses atau kontainer mana yang memegang socket listening:
   ```bash
   ss -lntp | grep :8080
   ```
2. Periksa pemetaan port Podman yang aktif:
   ```bash
   podman ps --format '{{.Names}}: {{.Ports}}'
   ```

**Solusi:**  
Petakan kontainer baru ke port host yang belum digunakan (misalnya `-p 8081:8080`).

---

## 8. Langkah 7: Tantangan Penguasaan Praktis & Kriteria Penerimaan

Tulis skrip audit keamanan kontainer produksi `/usr/local/bin/container-audit.sh`:

1. **Persyaratan:**
   - Memindai semua kontainer Podman yang sedang berjalan.
   - Untuk setiap kontainer, verifikasi bahwa:
     - Root filesystem bersifat read-only (`ReadOnly=true`).
     - Batas memori diberlakukan secara aktif (`Memory > 0`).
     - Proses tidak berjalan sebagai root host.
   - Jika ditemukan pelanggaran, keluarkan: `SECURITY VIOLATION: <container_name> violates <rule>`.
   - Cetak ringkasan kontainer yang patuh dan yang melanggar.
   - Keluar dengan status `0` jika semua patuh, atau `1` jika ada pelanggaran.

### Implementasi Skrip

```bash
sudo nano /usr/local/bin/container-audit.sh
```

Masukkan skrip berikut ke dalam file:

```bash
#!/usr/bin/env bash
set -euo pipefail

VIOLATIONS=0
echo "[$(date)] Starting Podman Container Security Audit..."

CONTAINERS=$(podman ps -q)

if [ -z "$CONTAINERS" ]; then
    echo "No running containers found."
    exit 0
fi

for c_id in $CONTAINERS; do
    NAME=$(podman inspect "$c_id" --format '{{.Name}}')
    READ_ONLY=$(podman inspect "$c_id" --format '{{.HostConfig.ReadonlyRootfs}}')
    MEM_LIMIT=$(podman inspect "$c_id" --format '{{.HostConfig.Memory}}')
    
    if [ "$READ_ONLY" != "true" ]; then
        echo "SECURITY VIOLATION: Container $NAME has writable rootfs!"
        VIOLATIONS=$((VIOLATIONS + 1))
    fi
    
    if [ "$MEM_LIMIT" -eq 0 ]; then
        echo "SECURITY VIOLATION: Container $NAME has unconstrained memory limit!"
        VIOLATIONS=$((VIOLATIONS + 1))
    fi
done

echo "Audit completed. Total security violations: $VIOLATIONS"
if [ "$VIOLATIONS" -gt 0 ]; then
    exit 1
fi

echo "All containers meet enterprise security standards."
exit 0
```

Buat skrip dapat dieksekusi:

```bash
sudo chmod 750 /usr/local/bin/container-audit.sh
```

Jalankan pengujian verifikasi:

```bash
sudo /usr/local/bin/container-audit.sh && echo "Audit exit code: $?"
```

Output yang diharapkan:
```
All containers meet enterprise security standards.
Audit exit code: 0
```
Sandboxing keamanan kontainer dan isolasi daemonless telah tervalidasi secara lengkap.
