---
i18n:
  source: laboratories/experiments/lab-05-bind9-authoritative-recursive-dns.md
  source_hash: 0336fa9335ed
  status: translated
---

# Lab 05: DNS Otoritatif dan Rekursif BIND9

## 1. Tujuan

Menerapkan BIND9 (`named`) sebagai server DNS otoritatif (melayani zona maju dan mundur untuk `sea.lab.` dan `10.50.0.0/24`, ditambah delegasi subzona untuk `sub.sea.lab.`) dan pemecah masalah rekursif cakrawala terpisah menggunakan blok `view`; memverifikasi resolusi, delegasi, dan transfer zona dengan `dig`; dan mendiagnosis kesalahan rekaman lem dan ACL/rekursi yang disengaja.

---

## 2. Pengetahuan yang Dibutuhkan

- Hierarki DNS (Root `.`, TLD, zona otoritatif, delegasi melalui `NS` + lem catatan `A`)
- Jenis Catatan Sumber Daya (`SOA`, `NS`, `A`, `AAAA`, `PTR`, `CNAME`, `MX`, `TXT`)
- Resolusi rekursif vs. otoritatif, DNS split-horizon (`view`s), dan AXFR/IXFR
- Tata bahasa konfigurasi BIND9 (`options`, `acl`, `view`, `zone`) dan validasi (`named-checkconf`, `named-checkzone`)

---

## 3. Prasyarat

- Menyelesaikan [Pengaturan Lingkungan Lab](../environment/lab-environment-setup.md)
- VM KVM/libvirt (`lab-05-dns`) atau dua namespace/kontainer
- Paket terinstal: `bind9`, `bind9-utils` / `dnsutils` (Debian/Ubuntu) atau `bind`, `bind-utils` (RHEL/Rocky)

```bash
# Debian/Ubuntu
sudo apt-get update && sudo apt-get install -y bind9 bind9-utils dnsutils

# RHEL/Rocky
sudo dnf install -y bind bind-utils
```


---

## 4. Lingkungan

- **Platform**: VM KVM/libvirt tunggal (`lab-05-dns`, `10.50.0.10/24`)
- **Layanan**: `named` (`bind9` di Debian/Ubuntu, `named` di RHEL/Rocky)
- **Jalur**:
  - Debian/Ubuntu: `/etc/bind/named.conf`, `/etc/bind/named.conf.local`, `/var/cache/bind/`
  - RHEL/Berbatu: `/etc/named.conf`, `/var/named/`

---

## 5. Topologi Jaringan dan Sistem

```mermaid
flowchart TB
    Internal["Internal Client\n10.50.0.0/24 (10.50.0.50)"] -->|Query: app.sea.lab| BIND["BIND9 (named) @ 10.50.0.10:53\nSplit-Horizon Views"]
    External["External Client\n(Simulated via 127.0.0.1 or secondary IP)"] -->|Query: app.sea.lab| BIND
    BIND -->|view: internal\nrecursion yes| IntZone["db.sea.lab.internal\napp.sea.lab -> 10.50.0.20"]
    BIND -->|view: external\nrecursion no| ExtZone["db.sea.lab.external\napp.sea.lab -> 203.0.113.20"]
    IntZone -->|Delegation: NS ns1.sub.sea.lab\n+ Glue A 10.50.0.11| SubZone["Subzone: sub.sea.lab."]
```


---

## 6. Rencana Pengalamatan dan Penamaan IP

| Tuan Rumah / Rekam | Lihat | Ketik | Nilai |
| :--- | :--- | :--- | :--- |
| `ns1.sea.lab.` | Keduanya | `A` | `10.50.0.10` |
| `app.sea.lab.` | `internal` | `A` | `10.50.0.20` |
| `app.sea.lab.` | `external` | `A` | `203.0.113.20` |
| `20.0.50.10.in-addr.arpa.` | `internal` | `PTR` | `app.sea.lab.` |
| `sub.sea.lab.` | `internal` | `NS` | `ns1.sub.sea.lab.` (lem `10.50.0.10` untuk tes lokal) |
| `api.sub.sea.lab.` | `internal` (zona delegasi) | `A` | `10.50.1.50` |

---

## 7. Status Sistem Awal

1. Bersihkan VM dengan `10.50.0.10/24` yang dikonfigurasi pada antarmuka sekunder atau alias loopback (`sudo ip addr add 10.50.0.10/24 dev lo`).
2. Ambil snapshot `libvirt` (`clean-baseline`).

---

## 8. Tugas Implementasi

*(Perintah di bawah ini menggunakan jalur Debian/Ubuntu `/etc/bind`; di RHEL/Rocky menggunakan `/etc/named.conf` dan `/var/named` dengan kepemilikan `named:named`.)*

### Tugas 1: Konfigurasikan `named.conf.options` dan Split-Horizon `view`s

Cadangkan `/etc/bind/named.conf.local` dan buat `/etc/bind/named.conf.options`:

```conf
acl "internal_nets" {
    10.50.0.0/24;
    ::1;
};

options {
    directory "/var/cache/bind";
    listen-on { 127.0.0.1; 10.50.0.10; };
    listen-on-v6 { ::1; };

    recursion no;              // Disabled globally; enabled per-view
    allow-transfer { none; };
    dnssec-validation auto;
};
```


Konfigurasikan `/etc/bind/named.conf.local` dengan tampilan `internal` dan `external`:

```conf
view "internal" {
    match-clients { internal_nets; };
    recursion yes;
    allow-recursion { internal_nets; };

    zone "sea.lab" {
        type primary;
        file "/etc/bind/db.sea.lab.internal";
    };

    zone "0.50.10.in-addr.arpa" {
        type primary;
        file "/etc/bind/db.10.50.0";
    };

    zone "sub.sea.lab" {
        type primary;
        file "/etc/bind/db.sub.sea.lab";
    };
};

view "external" {
    match-clients { any; };
    recursion no;

    zone "sea.lab" {
        type primary;
        file "/etc/bind/db.sea.lab.external";
    };
};
```


> [!PENTING]
> Ketika pernyataan `view` digunakan di BIND9, **setiap** zona (termasuk petunjuk root atau zona default di `/etc/bind/named.conf.default-zones`) harus ditempatkan di dalam `view`. Pindahkan atau sertakan `named.conf.default-zones` di dalam tampilan `internal`, atau komentari `include` globalnya di luar `/etc/bind/named.conf`.

### Tugas 2: Membuat File Zona Maju, Mundur, dan Terdelegasi

Buat `/etc/bind/db.sea.lab.internal`:

```dns
$TTL 300
@       IN SOA  ns1.sea.lab. hostmaster.sea.lab. (
                2026112901 ; Serial
                3600       ; Refresh
                900        ; Retry
                604800     ; Expire
                300 )      ; Negative Cache TTL

@       IN NS   ns1.sea.lab.
ns1     IN A    10.50.0.10
app     IN A    10.50.0.20
web     IN CNAME app.sea.lab.

; Subzone delegation with in-bailiwick glue record
sub     IN NS   ns1.sub.sea.lab.
ns1.sub IN A    10.50.0.10
```


Buat `/etc/bind/db.sea.lab.external`:

```dns
$TTL 300
@       IN SOA  ns1.sea.lab. hostmaster.sea.lab. (
                2026112901 3600 900 604800 300 )
@       IN NS   ns1.sea.lab.
ns1     IN A    203.0.113.10
app     IN A    203.0.113.20
```


Buat `/etc/bind/db.10.50.0`:

```dns
$TTL 300
@       IN SOA  ns1.sea.lab. hostmaster.sea.lab. (
                2026112901 3600 900 604800 300 )
@       IN NS   ns1.sea.lab.
10      IN PTR  ns1.sea.lab.
20      IN PTR  app.sea.lab.
```


Buat `/etc/bind/db.sub.sea.lab`:

```dns
$TTL 300
@       IN SOA  ns1.sub.sea.lab. hostmaster.sea.lab. (
                2026112901 3600 900 604800 300 )
@       IN NS   ns1.sub.sea.lab.
ns1     IN A    10.50.0.10
api     IN A    10.50.1.50
```


### Tugas 3: Validasi dan Mulai BIND9

```bash
sudo named-checkconf
sudo named-checkzone sea.lab /etc/bind/db.sea.lab.internal
sudo named-checkzone sea.lab /etc/bind/db.sea.lab.external
sudo named-checkzone 0.50.10.in-addr.arpa /etc/bind/db.10.50.0
sudo named-checkzone sub.sea.lab /etc/bind/db.sub.sea.lab
sudo systemctl restart bind9   # or 'named' on RHEL
```


---

## 9. Perilaku yang Diharapkan

1. Mengkueri `app.sea.lab` dari `10.50.0.10` (`-b 10.50.0.10`) cocok dengan tampilan `internal` dan mengembalikan `10.50.0.20` dengan tanda `aa` (jawaban resmi) dan `ra` (tersedia rekursi).
2. Mengkueri `app.sea.lab` dari `127.0.0.1` (`-b 127.0.0.1`) cocok dengan tampilan `external` dan mengembalikan `203.0.113.20` dengan `aa` disetel dan `ra` **tidak disetel**.
3. Pencarian terbalik `-x 10.50.0.20` dari `10.50.0.10` mengembalikan `app.sea.lab.`.

---

## 10. Prosedur Verifikasi

```bash
# 1. Internal view forward lookup
dig @10.50.0.10 -b 10.50.0.10 app.sea.lab A +noall +answer +comments

# 2. External view forward lookup
dig @10.50.0.10 -b 127.0.0.1 app.sea.lab A +noall +answer +comments

# 3. Reverse PTR lookup
dig @10.50.0.10 -b 10.50.0.10 -x 10.50.0.20 +short

# 4. Subzone record
dig @10.50.0.10 -b 10.50.0.10 api.sub.sea.lab A +short

# 5. Negative test: recursion refused for external client
dig @10.50.0.10 -b 127.0.0.1 example.com A
# Expected: status: REFUSED (or non-authoritative referral without recursion)
```


---

## 11. Skenario Kegagalan yang Disengaja

### Skenario Kegagalan A: Catatan Lem di Bailiwick Hilang

1. Hapus `ns1.sub IN A 10.50.0.10` dari `/etc/bind/db.sea.lab.internal`, tambahkan serial SOA, dan muat ulang (`sudo rndc reload`).
2. Jalankan `named-checkzone -i full sea.lab /etc/bind/db.sea.lab.internal`.
3. **Gejala**: `named-checkzone` memperingatkan `sub.sea.lab/NS 'ns1.sub.sea.lab' has no address records (A or AAAA)` — pemecah masalah eksternal yang mengikuti delegasi tidak dapat menyelesaikan `ns1.sub.sea.lab` karena ia berada di dalam zona yang didelegasikan itu sendiri (ketergantungan melingkar).

### Skenario Kegagalan B: Kesalahan Konfigurasi ACL Rekursi (`REFUSED`)

1. Ubah `allow-recursion { internal_nets; };` pada tampilan `internal` menjadi `allow-recursion { 192.0.2.0/24; };` dan muat ulang (`sudo rndc reload`).
2. Kueri domain eksternal (`dig @10.50.0.10 -b 10.50.0.10 example.com A`).
3. **Gejala**: `status: REFUSED`, `WARNING: recursion requested but not available`.

---

## 12. Pemecahan masalah

1. **Konfigurasi & Sintaks Zona**: `sudo named-checkconf -z` (memeriksa `named.conf` dan setiap file zona yang direferensikan).
2. **Log Layanan & Kueri**: `sudo journalctl -u bind9 -n 50 --no-pager` (cari `loading from master file ... failed` atau `permission denied`).
3. **Tampilan Waktu Proses/Status Zona**: `sudo rndc status`, `sudo rndc dumpdb -zones`.
4. **Inspeksi DNS Tingkat Paket**: `sudo tcpdump -i any -n port 53` untuk memverifikasi IP sumber mana yang mencapai `named` dan tampilan mana yang cocok.

---

## 13. Bersihkan dan Reset

```bash
sudo systemctl stop bind9
sudo rm -f /etc/bind/db.sea.lab.{internal,external} /etc/bind/db.10.50.0 /etc/bind/db.sub.sea.lab
# Restore original /etc/bind/named.conf* or revert VM snapshot:
virsh -c qemu:///system snapshot-revert lab-05-dns clean-baseline
```


---

## 14. Tantangan Penyuluhan

1. **TSIG-Authenticated Zone Transfer (`AXFR`)**: Buat kunci `tsig-keygen` HMAC-SHA256, konfigurasikan `allow-transfer { key "sea-axfr"; };`, dan uji `dig @10.50.0.10 sea.lab AXFR -y hmac-sha256:sea-axfr:<secret>`.
2. **Penandatanganan DNSSEC**: Tanda tangani `sea.lab` menggunakan `dnssec-policy default;` di `named.conf.local`, periksa data `RRSIG` dan `DNSKEY` dengan `dig +dnssec`, dan verifikasi data DS.
3. **Zona Kebijakan Respons (RPZ)**: Tambahkan blok `response-policy { zone "rpz.sea.lab"; };` untuk memasukkan domain malware uji ke `NXDOMAIN`.
