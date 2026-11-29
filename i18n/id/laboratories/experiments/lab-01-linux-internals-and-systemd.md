---
i18n:
  source: laboratories/experiments/lab-01-linux-internals-and-systemd.md
  source_hash: 22cc6af79637
  status: translated
---

# Lab 01: Linux Internal dan systemd

## 1. Tujuan

Periksa siklus hidup proses Linux, deskriptor file, dan kemampuan kernel melalui `/proc` dan `strace`; membangun unit layanan `systemd` khusus dengan aktivasi soket, unit pengatur waktu, dan sandbox sumber daya/kemampuan; menanyakan log terstruktur dengan `journalctl`; dan mendiagnosis kegagalan konfigurasi unit yang disengaja.

---

## 2. Pengetahuan yang Dibutuhkan

- Model proses Linux (`fork`, `execve`, PID, PPID, sinyal, kode keluar)
- Sistem file virtual (`/proc`, `/sys`, `/run`)
- Izin POSIX dan Kemampuan Linux (`CAP_NET_BIND_SERVICE`, `CAP_SYS_ADMIN`)
- Tipe unit `systemd` (`.service`, `.socket`, `.timer`) dan `journald`

---

## 3. Prasyarat

- Menyelesaikan [Pengaturan Lingkungan Lab](../environment/lab-environment-setup.md)
- VM Debian 12, Ubuntu 24.04, atau Rocky Linux 9 (atau host dengan `systemd` PID 1)
- Hak istimewa Root / `sudo`
- Paket terinstal: `strace`, `python3`, `iproute2`, `libcap2-bin` (Debian/Ubuntu) atau `libcap` (RHEL)

```bash
# Debian/Ubuntu
sudo apt-get update && sudo apt-get install -y strace python3 libcap2-bin iproute2

# RHEL/Rocky
sudo dnf install -y strace python3 libcap iproute
```


---

## 4. Lingkungan

- **Platform**: VM KVM/libvirt tunggal (`lab-01-linux`, 2 vCPU, RAM 2 GB)
- **OS**: Debian 12 (Kutu Buku) atau Rocky Linux 9
- **Sistem Init**: `systemd` (PID 1)

---

## 5. Topologi Jaringan dan Sistem

```mermaid
flowchart LR
    Client["Local Client (curl / nc)"] -->|TCP :8091| Socket["systemd: sea-echo.socket\n(PID 1 holds listening FD 3)"]
    Socket -->|Spawns on demand| Service["sea-echo.service\n(/usr/local/bin/sea-echo.py)"]
    Service -->|stdout/stderr| Journald["systemd-journald\n(/run/log/journal)"]
    Timer["sea-heartbeat.timer\n(OnCalendar=*:0/1)"] -->|Triggers| Heartbeat["sea-heartbeat.service"]
    Heartbeat -->|Logs| Journald
    Service --- Proc["/proc/<PID>/{fd,status,cgroup,maps}"]
```


---

## 6. Rencana Pengalamatan dan Penamaan IP

| Komponen | Pengidentifikasi / Titik Akhir | Tujuan |
| :--- | :--- | :--- |
| Antarmuka Loopback | `127.0.0.1:8091` | Titik akhir layanan TCP yang diaktifkan soket |
| Akun Layanan | `sea-svc` (pengguna sistem, tanpa shell login) | Identitas eksekusi dengan hak istimewa paling rendah |
| Unit Layanan Gema | `/etc/systemd/system/sea-echo.service` | Server Python TCP yang diaktifkan soket |
| Unit Soket Gema | `/etc/systemd/system/sea-echo.socket` | Dengarkan di `127.0.0.1:8091` sebelum layanan dimulai |
| Pengatur Waktu/Layanan Detak Jantung | `/etc/systemd/system/sea-heartbeat.{timer,service}` | Pemancar log kesehatan berkala |

---

## 7. Status Sistem Awal

1. Bersihkan VM yang di-boot dengan `systemd` sebagai PID 1.
2. Tidak ada unit `sea-*` khusus di `/etc/systemd/system/`.
3. Port `127.0.0.1:8091` tidak terikat (`ss -tlnp | grep 8091` kembali kosong).
4. Ambil cuplikan pra-lab:
   ``` pesta
   virsh -c qemu:///system snapshot-create-as lab-01-linux clean-baseline
   ```

---

## 8. Tugas Implementasi

### Tugas 1: Periksa Proses Internal melalui `/proc` dan `strace`

1. Lacak panggilan sistem dari perintah sederhana (`ls /etc/systemd/system`) dan rangkum jumlah panggilan sistem:
   ``` pesta
   strace -c ls /etc/systemd/system
   ```
2. Melacak pembukaan file dan syscall jaringan `ip addr`:
   ``` pesta
   strace -e trace=openat,socket,sendto,recvmsg ip addr tampilkan lo
   ```
3. Periksa kemampuan PID 1 (`systemd`) dan penempatan cgroup melalui `/proc/1/status`:
   ``` pesta
   grep -E '^(Nama|Pid|PPid|Uid|Gid|CapInh|CapPrm|CapEff|CapBnd):' /proc/1/status
   capsh --decode="$(awk '/^CapEff:/ {cetak $2}' /proc/1/status)"
   kucing /proc/1/cgroup
   ```

### Tugas 2: Membuat Akun Layanan dan Skrip Aplikasi dengan Hak Istimewa Terkecil

```bash
sudo useradd --system --no-create-home --shell /usr/sbin/nologin sea-svc
```


Buat `/usr/local/bin/sea-echo.py` yang menerima deskriptor file yang diteruskan soket 3 (`LISTEN_FDS=1`, protokol aktivasi soket `systemd` standar) dan merespons dengan HTTP/1.1 `200 OK`:

```bash
cat <<'EOF' | sudo tee /usr/local/bin/sea-echo.py >/dev/null
#!/usr/bin/env python3
import os
import socket
import sys

def main():
    listen_fds = int(os.environ.get("LISTEN_FDS", "0"))
    if listen_fds < 1:
        sys.stderr.write("ERROR: Expected LISTEN_FDS >= 1 from systemd socket activation\n")
        sys.exit(1)

    # systemd passes the first listening socket on file descriptor 3
    srv = socket.fromfd(3, socket.AF_INET, socket.SOCK_STREAM)
    srv.settimeout(30.0)
    print("sea-echo: listening on inherited FD 3", flush=True)

    while True:
        try:
            conn, addr = srv.accept()
        except TimeoutError:
            print("sea-echo: idle timeout reached, exiting cleanly", flush=True)
            break
        with conn:
            _ = conn.recv(1024)
            body = f"sea-echo pid={os.getpid()} uid={os.getuid()}\n"
            resp = (
                "HTTP/1.1 200 OK\r\n"
                f"Content-Length: {len(body)}\r\n"
                "Connection: close\r\n\r\n"
                f"{body}"
            )
            conn.sendall(resp.encode("utf-8"))

if __name__ == "__main__":
    main()
EOF
sudo chmod 0755 /usr/local/bin/sea-echo.py
```


### Tugas 3: Membuat Unit `systemd` yang Diaktifkan Soket dan Sandbox

Buat `/etc/systemd/system/sea-echo.socket`:

```ini
[Unit]
Description=SEA Echo Socket Activation Listener

[Socket]
ListenStream=127.0.0.1:8091
Accept=no
ReusePort=true

[Install]
WantedBy=sockets.target
```


Buat `/etc/systemd/system/sea-echo.service`:

```ini
[Unit]
Description=SEA Echo Socket-Activated Service
Requires=sea-echo.socket
After=sea-echo.socket

[Service]
Type=simple
ExecStart=/usr/local/bin/sea-echo.py
User=sea-svc
Group=sea-svc

# Resource & Security Hardening
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ProtectHome=yes
CapabilityBoundingSet=
AmbientCapabilities=
MemoryMax=64M
CPUQuota=20%

[Install]
WantedBy=multi-user.target
```


Aktifkan dan mulai **hanya soket** (bukan layanan):

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now sea-echo.socket
```


### Tugas 4: Membuat Timer `systemd` dan Layanan Oneshot

Buat `/etc/systemd/system/sea-heartbeat.service`:

```ini
[Unit]
Description=SEA Periodic Heartbeat Logger

[Service]
Type=oneshot
User=sea-svc
ExecStart=/bin/sh -c 'echo "sea-heartbeat ok at $(date -Is)"'
```


Buat `/etc/systemd/system/sea-heartbeat.timer`:

```ini
[Unit]
Description=Run SEA Heartbeat every minute

[Timer]
OnCalendar=*:0/1
Persistent=true
AccuracySec=5s

[Install]
WantedBy=timers.target
```


Aktifkan dan mulai pengatur waktu:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now sea-heartbeat.timer
```


---

## 9. Perilaku yang Diharapkan

1. Segera setelah mengaktifkan `sea-echo.socket`, `sea-echo.service` **tidak aktif (mati)**, sedangkan `127.0.0.1:8091` dibuka oleh PID 1 (`systemd`).
2. Mengirim permintaan HTTP ke `127.0.0.1:8091` menyebabkan `systemd` melakukan fork/exec `sea-echo.service` sesuai permintaan, meneruskan FD 3, dan klien menerima `HTTP/1.1 200 OK` dengan UID non-root `sea-svc`.
3. Setelah 30 detik waktu idle, `sea-echo.service` keluar dengan status `0`, sementara `sea-echo.socket` terus mendengarkan.
4. `sea-heartbeat.timer` memicu `sea-heartbeat.service` setiap menit, mencatat entri di `journald`.

---

## 10. Prosedur Verifikasi

```bash
# 1. Confirm socket is active and service is inactive before first request
systemctl status sea-echo.socket --no-pager
systemctl is-active sea-echo.service || true

# 2. Verify PID 1 holds port 8091
sudo ss -tlnp | grep 8091

# 3. Trigger socket activation
curl -i http://127.0.0.1:8091/

# 4. Inspect running service, cgroup, and zero capabilities
systemctl status sea-echo.service --no-pager
PID=$(systemctl show -p MainPID --value sea-echo.service)
grep -E '^(Uid|CapEff):' "/proc/${PID}/status"
ls -l "/proc/${PID}/fd"

# 5. Verify timer and journald logs
systemctl list-timers sea-heartbeat.timer --no-pager
sudo journalctl -u sea-echo.service -u sea-heartbeat.service -n 20 --no-pager
```


---

## 11. Skenario Kegagalan yang Disengaja

### Skenario Kegagalan A: Pelanggaran Kemampuan & Sandboxing

Suntikkan kesalahan saat `sea-echo.service` mencoba mengikat port istimewa atau menulis ke `/etc`:

1. Edit `/etc/systemd/system/sea-echo.service` dan ubah sementara `ExecStart` menjadi:
   ``` ini
   ExecStart=/bin/sh -c 'sentuh /etc/sea-forbidden-test && /usr/local/bin/sea-echo.py'
   ```
2. Muat ulang dan mulai ulang:
   ``` pesta
   sudo systemctl daemon-reload
   sudo systemctl restart sea-echo.service
   ```
3. Amati kegagalan (`Read-only file system` karena `ProtectSystem=strict` memasang `/etc` hanya-baca di namespace pemasangan unit).

### Skenario Kegagalan B: Ketergantungan Aktivasi Soket Rusak

1. Hentikan `sea-echo.socket` (`sudo systemctl stop sea-echo.socket`), lalu coba mulai langsung `sea-echo.service` (`sudo systemctl start sea-echo.service`) setelah melepas `Requires=sea-echo.socket`, atau periksa kegagalan `LISTEN_FDS` saat dimulai tanpa aktivasi soket.
2. Amati `status=1/FAILURE` dan `ERROR: Expected LISTEN_FDS >= 1` di `journalctl -u sea-echo.service`.

---

## 12. Pemecahan masalah

Ikuti urutan diagnostik sistematis:

1. **Keadaan unit & kode keluar**: `systemctl status <unit> --no-pager -l`
2. **Sintaks & drop-in file unit**: `systemd-analyze verify /etc/systemd/system/sea-echo.service`
3. **Properti gabungan yang efektif**: `systemctl show sea-echo.service | grep -E 'ExecStart|User|ProtectSystem|Capability'`
4. **Log terstruktur**: `sudo journalctl -u sea-echo.service -b --no-pager`
5. **Kegagalan tingkat panggilan sistem**: Jalankan perintah persis di bawah `sudo -u sea-svc strace -f ...` untuk mengisolasi `EACCES` vs `EROFS` vs `EADDRINUSE`.

Mengembalikan unit kerja setelah pengujian Skenario Kegagalan A dan B:

```bash
sudo sed -i 's|ExecStart=.*|ExecStart=/usr/local/bin/sea-echo.py|' /etc/systemd/system/sea-echo.service
sudo systemctl daemon-reload
sudo systemctl restart sea-echo.socket
```


---

## 13. Bersihkan dan Reset

```bash
sudo systemctl disable --now sea-echo.socket sea-echo.service sea-heartbeat.timer
sudo rm -f /etc/systemd/system/sea-echo.{socket,service} /etc/systemd/system/sea-heartbeat.{timer,service}
sudo systemctl daemon-reload
sudo rm -f /usr/local/bin/sea-echo.py
sudo userdel sea-svc
```


---

## 14. Tantangan Penyuluhan

1. **DynamicUser**: Ganti akun `sea-svc` statis dengan `DynamicUser=yes` dan `StateDirectory=sea-echo` di `sea-echo.service`, dan periksa UID sementara yang dialokasikan di `/proc/<PID>/status`.
2. **Biner Berkemampuan File**: Salin `/usr/bin/python3` atau tulis biner C/Go kecil, berikan `CAP_NET_BIND_SERVICE` melalui `AmbientCapabilities=CAP_NET_BIND_SERVICE` dan `CapabilityBoundingSet=CAP_NET_BIND_SERVICE`, dan ikat langsung ke port `80` sebagai `sea-svc` non-root tanpa aktivasi soket.
3. **Boot Critical Path**: Jalankan `systemd-analyze blame` dan `systemd-analyze critical-chain` untuk mengidentifikasi unit paling lambat di jalur boot VM Anda.
