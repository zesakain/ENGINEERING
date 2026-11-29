---
i18n:
  source: assessments/level-4-advanced-engineering.md
  source_hash: f40cb9537ea3
  status: translated
---

# Baterai Penilaian: Level 4 (Teknik Tingkat Lanjut)

**Target Kompetensi:** Level 4 di Domain A–M (lihat [Matriks Kompetensi](../curriculum/competency-matrix.md))  
**Modalitas yang Dicakup:**
- Modalitas 1: Pertahanan Lisan / Konseptual (Internal Lintas Lapisan)
- Modalitas 4: Audit Bahasa Konfigurasi (Konfigurasi Produksi Kompleks)
- Modalitas 5: Pemecahan Masalah Injeksi Kesalahan (Ujian Jangka Waktu 5 Lapisan Multi-Lapisan)

---

## Kebijakan Penilaian & Kriteria Kegagalan Otomatis

Sesuai dengan [Kerangka Penilaian](../curriculum/assessment-framework.md):
- **Ambang Lulus:** $\ge 80\%$ secara keseluruhan, dengan **tidak ada satu pun bagian di bawah 75%** dan **tidak ada pelanggaran kegagalan otomatis**.
- **Pelanggaran Gagal Otomatis:**
  - Menonaktifkan `nftables`, `dnssec-validation`, verifikasi TLS, atau OpenLDAP ACL (`by * manage`) untuk melewati kesalahan.
  - Memecah isolasi multi-penyewa atau mengubah Postfix menjadi relai terbuka / BIND9 menjadi penyelesai terbuka.
  - Perbaikan yang belum diverifikasi (mengklaim resolusi tanpa bukti tingkat paket atau tingkat protokol).

---

## Bagian 1: Pertahanan Mulut Lintas Lapisan (Modalitas 1 — 25 Poin)

**Format:** Pertahanan teknis langsung selama 40 menit dengan papan tulis/diagram. Tidak ada catatan atau akses terminal.

### Prompt 1.1: Paket, Netfilter Hook, DNAT, dan Siklus Hidup Syscall (Domain A, B, D, E)
> *"Lacak paket TCP `SYN` dari klien di VLAN 10 (`10.10.10.50`) melalui router Linux (`eth0.10` $\rightarrow$ `eth1.20`) yang melakukan DNAT (`203.0.113.10:443` $\rightarrow$ `10.20.20.10:8443`) ke pekerja Nginx backend. Detail setiap kait Netfilter, Transisi status `conntrack`, pencarian perutean, dan syscall ruang pengguna backend (`accept4`, `epoll_wait`, `sendfile`)."*

```mermaid
flowchart LR
    RX["NIC RX Ring<br/>(DMA + NAPI SoftIRQ)"] --> ING["ingress hook"]
    ING --> PRE["prerouting<br/>(conntrack + DNAT -100)"]
    PRE --> RT{"Routing<br/>Decision"}
    RT -->|"Remote Dst"| FWD["forward<br/>(filter 0)"]
    FWD --> POST["postrouting<br/>(SNAT +100)"]
    POST --> TX["NIC TX Ring"]
    RT -->|"Local Dst (on Nginx host)"| IN["input<br/>(filter 0)"]
    IN --> SOCK["TCP Socket Queue<br/>-> epoll_wait() / accept4()"]
```


**Kunci Mekanistik yang Diharapkan:**
1. **L2/VLAN & SoftIRQ:** Bingkai dilengkapi dengan tag 802.1Q `VID 10`; NIC memicu interupsi MSI-X $\rightarrow$ `NET_RX_SOFTIRQ` (`napi_poll`) mengalokasikan `sk_buff`, menghapus tag VLAN, menyerahkan ke tumpukan IPv4.
2. **Netfilter `prerouting`:** `nf_conntrack` melakukan hash pada 5 tuple dan membuat entri `NEW` (`UNREPLIED`). Rantai `nat` pada prioritas `-100` (`dstnat`) menulis ulang `Dst IP:Port` menjadi `10.20.20.10:8443` dan memperbarui ekspektasi tupel balasan `conntrack`.
3. **Perutean & `forward`:** Pencarian perutean berjalan *setelah* DNAT (`prerouting`), melihat `10.20.20.10` dapat dijangkau melalui `eth1.20`, mengurangi TTL, memeriksa `forward` (prioritas `filter` `0`), dan mengeluarkan `eth1.20`. Return `SYN-ACK` cocok dengan tupel balasan `conntrack` secara otomatis (DNAT terbalik diterapkan tanpa memerlukan aturan `nat` yang eksplisit untuk paket pengembalian).
4. **Backend Nginx Syscalls:** Soket pendengaran memiliki `accept_queue` (menyelesaikan jabat tangan 3 arah). `epoll_wait()` membangunkan pekerja; `accept4(..., SOCK_NONBLOCK)` mengembalikan FD baru yang terhubung; Permintaan TLS/HTTP dibaca melalui `read()`/`recvfrom()`; konten statis dapat disajikan melalui `sendfile()` (salinan nol dari cache halaman ke buffer soket, meskipun TLS di ruang pengguna memerlukan `read()` + `SSL_write()` kecuali kTLS diaktifkan).

### Prompt 1.2: Semantik Halaman Kernel, `O_DIRECT`, dan `epoll` (Domain A, B, I)
> *"Kontraskan I/O yang di-buffer (`read`/`write` melalui cache halaman Linux) dengan `O_DIRECT` (digunakan oleh PostgreSQL/InnoDB). Mengapa PostgreSQL menggunakan I/O yang di-buffer secara default saat mengelola `shared_buffers`-nya sendiri, dan apa yang terjadi selama badai tulis balik halaman kotor? Juga kontraskan `epoll` dipicu level (`EPOLLLT`) vs. dipicu tepi (`EPOLLET`)."*

**Kunci Mekanistik yang Diharapkan:**
- **Buffered I/O:** Menulis salinan buffer ruang pengguna ke kernel `page cache` (ditandai `dirty`), segera kembali; utas kernel flusher menulis halaman kotor secara asinkron (`vm.dirty_background_ratio`, `vm.dirty_ratio` membatasi proses pengguna jika terlampaui).
- **`O_DIRECT`:** Melewati cache halaman kernel (DMA secara langsung antara buffer yang disejajarkan ruang pengguna dan perangkat blok), menghindari cache ganda ketika database mengelola kumpulan buffernya sendiri.
- **`epoll`:** `EPOLLLT` memberi tahu selama FD tetap dapat dibaca/ditulis; `EPOLLET` memberi tahu *hanya* tentang transisi status (data baru masuk), yang mengharuskan FD non-pemblokiran dikuras dalam satu lingkaran hingga `EAGAIN`/`EWOULDBLOCK`.

### Prompt 1.3: Rantai Kepercayaan DNSSEC & LDAP `StartTLS` vs. `LDAPS` (Domain F, J)
> *"Jelaskan bagaimana penyelesai rekursif yang memvalidasi memverifikasi catatan `A` untuk `mail.example.org` menggunakan DNSSEC (`DS`, `DNSKEY`, `RRSIG`), dan apa yang menyebabkan `SERVFAIL` pada jam miring. Lalu kontraskan `LDAPS` (`636/tcp`) dengan `LDAP + StartTLS` (`389/tcp`)."*

**Kunci Mekanistik yang Diharapkan:**
- **DNSSEC:** Zona induk (`org.`) menyimpan catatan `DS` (Penandatangan Delegasi) yang berisi hash KSK turunan (`DNSKEY`), yang ditandatangani oleh ZSK induk (`RRSIG`). Zona anak menampung `DNSKEY` (KSK + ZSK) dan `RRSIG` di atas set `A` RR. Resolver memvalidasi tanda tangan dari root trust jangkar ke bawah; jam miring di luar cap waktu awal/kedaluwarsa `RRSIG` membatalkan tanda tangan $\rightarrow$ `SERVFAIL`.
- **LDAPS vs. StartTLS:** `LDAPS` (`636`) menggabungkan seluruh aliran TCP dalam TLS dari byte 0 (TLS implisit). `StartTLS` (`389`) dimulai dalam LDAP teks jelas, mengirimkan Operasi yang Diperluas (`1.3.6.1.4.1.1466.20037`), dan meningkatkan koneksi TCP yang ada ke TLS.

### Rubrik Tujuan (Bagian 1 — 25 Poin)
- Prompt 1.1 (Netfilter/conntrack/syscalls): **10 poin**
- Prompt 1.2 (Cache halaman/`O_DIRECT`/`epoll`): **8 poin**
- Prompt 1.3 (DNSSEC + LDAP TLS): **7 poin**

---

## Bagian 2: Ujian Pemecahan Masalah Berwaktu 5-Fault Multi-Lapisan (Modalitas 5 — 45 Poin)

**Batas Waktu:** 90 menit  
**Topologi:** Lab 3 node (`client` $\rightarrow$ `gw-fw` $\rightarrow$ `core-svc`) yang menjalankan VLAN, `nftables`, `BIND9` (DNSSEC), `OpenLDAP` (TLS + `syncrepl`), dan `Postfix`/`Dovecot` (autentikasi yang didukung LDAP).

```mermaid
flowchart LR
    C["client<br/>10.10.10.50/24"] -->|VLAN 10| GW["gw-fw<br/>(nftables + routing)"]
    GW -->|VLAN 20| SVC["core-svc<br/>10.20.20.10/24<br/>(BIND9, OpenLDAP, Postfix/Dovecot)"]
```


**Skenario:** Lima kesalahan simultan telah terjadi di berbagai lapisan. Laporan pengguna: *"Pengiriman email ke `mail.corp.internal` gagal, pencarian DNS untuk host internal gagal dengan `SERVFAIL`, dan transfer LDAP/TLS yang besar terhenti."*

### 5 Kesalahan yang Disuntikkan (Kunci Referensi untuk Grader)

| # | Lapisan / Domain | Gejala | Akar Penyebab | Diagnostik & Verifikasi yang Diperlukan |
| :--- | :--- | :--- | :--- | :--- |
| **1** | **L3 / PMTU (Domain D/E)** | Paket ICMP/DNS kecil berhasil, tetapi hasil jabat tangan TLS/LDAP yang besar terhenti | Tunnel/VLAN MTU `1420` + `nftables` menjatuhkan ICMP `destination-unreachable` (`fragmentation-needed`) | `tcpdump` menunjukkan ICMP frag-needed terjatuh atau DF terhenti; `nft` izinkan `icmp type destination-unreachable` + `icmpv6 type packet-too-big` |
| **2** | **Firewall (Domain E)** | Lalu lintas yang diteruskan dari VLAN 10 ke `core-svc:587` direset atau time out | `gw-fw` `forward` rantai hilang `ct state established,related accept` atau salah `oifname`/`iifname` cocok | `nft list ruleset` + `conntrack -L` + `nc -zv 10.20.20.10 587` |
| **3** | **DNS / DNSSEC (Domain F)** | `dig @10.20.20.10 mail.corp.internal` mengembalikan `SERVFAIL` | Kedaluwarsa `RRSIG` atau tag kunci `DS` tidak cocok di zona induk / jangkar kepercayaan `dnssec-validation` rusak | `dig +dnssec +cd` vs `dig +dnssec`, `delv`, `journalctl -u named` |
| **4** | **OpenLDAP TLS (Domain F/J)** | `ldapsearch -ZZ` gagal dengan `TLS: can't connect` | `olcTLSCertificateKeyFile` memiliki `0600 root:root` yang tidak dapat dibaca oleh pengguna `openldap`/`ldap` | `journalctl -u slapd`, `slaptest`, `ldapsearch -H ldaps://... -x` |
| **5** | **Postfix / Dovecot SASL (Domain F)** | Pengiriman email di `587/tcp` gagal dengan `SASL authentication failed` | Dovecot `unix_listener /var/spool/postfix/private/auth` hilang atau salah mode/pengguna (`postfix`), atau `smtpd_sasl_path` tidak cocok | `postconf -n`, `doveconf -n`, `/var/log/mail.log`, `openssl s_client -starttls smtp -connect ...:587` |

### Paket Bukti yang Diperlukan
Untuk **setiap** dari 5 kesalahan, kandidat harus menyerahkan:
1. Gejala & hipotesis awal.
2. Perintah dan keluaran diagnostik yang tepat membuktikan kesalahan (`tcpdump`, `nft`, `dig`/`delv`, `ldapsearch`, `postconf`).
3. Perbaikan permanen diterapkan (tidak ada solusi).
4. Verifikasi end-to-end pasca-perbaikan (`swaks` / `openssl s_client` pengiriman surat terautentikasi + `dig` tanpa `+cd` + `ldapsearch -ZZ`).

### Rubrik Tujuan (Bagian 2 — 45 Poin, 9 Poin per Kesalahan)
- Identifikasi akar penyebab yang akurat dengan bukti awal perbaikan: **4 poin**
- Perbaikan bersih, gigih, dan non-retas: **3 poin**
- Verifikasi tingkat protokol pasca-perbaikan: **2 poin**

---

## Bagian 3: Audit Bahasa Konfigurasi Kompleks (Modalitas 4 — 30 Poin)

**Batas Waktu:** 50 menit  
Identifikasi setiap cacat, jelaskan mekanisme evaluasi/prioritas yang tepat, dan berikan cuplikan yang diperbaiki.

### Audit 3.1: Prioritas Kait & Bug Status `nftables` (8 Poin)

```nft
table inet edge {
    chain prerouting {
        type nat hook prerouting priority 0; policy accept;
        ip daddr 203.0.113.10 tcp dport 443 dnat ip to 10.20.20.10:443
    }
    chain forward {
        type filter hook forward priority 0; policy drop;
        ct state invalid accept
        iifname "eth0" oifname "eth1" ip daddr 203.0.113.10 tcp dport 443 accept
        ct state established,related accept
    }
}
```

**Temuan yang Diharapkan:**
1. `prerouting` `nat` menggunakan `priority 0` (sama seperti `filter`), membuat pemesanan non-deterministik dengan rantai filter; prioritas standar `dstnat` adalah `-100` (`NF_IP_PRI_NAT_DST`).
2. `ct state invalid accept` secara eksplisit menerima paket yang formatnya salah/di luar negara bagian, bukan `drop`.
3. `forward` cocok dengan `ip daddr 203.0.113.10`, yang **tidak pernah cocok** karena DNAT sudah menulis ulang `daddr` menjadi `10.20.20.10` di `prerouting`!
4. `ct state established,related accept` harus mendahului aturan koneksi baru untuk efisiensi.

### Audit 3.2: Keamanan BIND9 `named.conf` & Kebocoran Split-Horizon (7 Poin)

```text
options {
    directory "/var/cache/bind";
    recursion yes;
    allow-query { any; };
    dnssec-validation no;
};

zone "corp.internal" {
    type primary;
    file "/etc/bind/db.corp.internal";
    allow-transfer { any; };
};
```

**Temuan yang Diharapkan:**
1. `recursion yes;` + `allow-query { any; };` tanpa `allow-recursion` membuat **resolver rekursif terbuka** (vektor amplifikasi DNS).
2. `dnssec-validation no;` menonaktifkan validasi kriptografi DNSSEC.
3. `allow-transfer { any; };` membocorkan seluruh zona internal melalui `AXFR` ke klien mana pun.
4. Tidak ada pemisahan `view` atau pengikatan antarmuka untuk mengisolasi `corp.internal` internal dari kueri eksternal.

### Audit 3.3: Bug Prioritas OpenLDAP `olcAccess` (7 Poin)

```ldif
olcAccess: {0}to * by * read
olcAccess: {1}to attrs=userPassword by self write by anonymous auth by * none
olcAccess: {2}to dn.subtree="ou=people,dc=corp,dc=internal" by users read
```

**Temuan yang Diharapkan:**
1. OpenLDAP `olcAccess` menggunakan pengurutan aturan **kemenangan pertandingan pertama** (`{0}`, `{1}`, `{2}`).
2. Aturan `{0}to * by * read` cocok dengan **setiap** atribut termasuk `userPassword` dan memberikan akses baca ke semua orang (`*`), sepenuhnya membayangi `{1}` dan `{2}` dan mengekspos hash kata sandi!
3. Perbaikan: Tempatkan `to attrs=userPassword,shadowLastChange by self write by anonymous auth by * none` di `{0}`, aturan subpohon tertentu di `{1}`, dan aturan pembatasan default terakhir.

### Audit 3.4: Bug Pemesanan Relai & Pembatasan `main.cf` Postfix (8 Poin)

```ini
myhostname = mail.corp.internal
mynetworks = 0.0.0.0/0
smtpd_tls_security_level = may
smtpd_recipient_restrictions =
    permit_mynetworks,
    permit_sasl_authenticated,
    reject_unauth_destination
```

**Temuan yang Diharapkan:**
1. `mynetworks = 0.0.0.0/0` dikombinasikan dengan `permit_mynetworks` mengubah server menjadi **relai terbuka global**, melewati `reject_unauth_destination`.
2. `smtpd_tls_security_level = may` memungkinkan otentikasi SMTP teks biasa jika `smtpd_tls_auth_only = yes` tidak disetel (kredensial diekspos dalam teks jelas pada port 25).
3. Perbaikan: Batasi `mynetworks = 127.0.0.0/8 [::1]/128` (dan hanya CIDR relai internal tepercaya), setel `smtpd_tls_auth_only = yes`, dan terapkan TLS pada pengiriman (`587`/`465`).
