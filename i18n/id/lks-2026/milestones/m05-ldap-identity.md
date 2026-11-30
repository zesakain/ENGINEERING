---
i18n:
  source: lks-2026/milestones/m05-ldap-identity.md
  source_hash: 6d40f4424560
  status: translated
---

# Milestone 05: Direktori Pusat & Identitas dengan OpenLDAP (`slapd`)

**Host Sasaran**: `int-mail.nusantara.id` (`10.0.1.10/24`, INT VLAN; alias `ldap.nusantara.id`)  
**OS Utama**: Debian 12 (Bookworm) — dengan catatan RHEL 9 / Rocky 9  
**Layanan**: `slapd` (`TCP 389` LDAP + StartTLS, `TCP 636` LDAPS, soket UNIX lokal `ldapi://`)

---

## A. Tujuan Pembelajaran

Pada akhir pencapaian ini, Anda akan dapat menerapkan, mengisi, membuat kueri, dan memecahkan masalah server direktori **OpenLDAP (`slapd`)** di `int-mail.nusantara.id` (`dc=nusantara,dc=id`). Anda akan menguasai Pohon Informasi Direktori (DIT) X.500/LDAP, sintaksis **LDIF** karakter demi karakter (DN, RDN, pelolosan, base64 `::`, batas entri baris kosong, struktural vs. tambahan `objectClass`), `cn=config` (OLC) vs. arsitektur `slapd.conf`, dan operasi direktori baris perintah menggunakan `ldapadd`, `ldapsearch`, `ldapwhoami`, dan `slapcat`.

---

## B. Prasyarat & Konteks Topologi

### Prasyarat
- Selesai **Tonggak Pencapaian 04 (`bind9`)**: `int-mail.nusantara.id` dan `ldap.nusantara.id` (`CNAME` → `int-mail.nusantara.id`) diselesaikan dengan bersih melalui DNS (`10.0.1.10`).
- Keakraban dengan layanan systemd Linux dan izin soket UNIX.

### Konteks Identitas LKS 2026
Dalam arsitektur LKS 2026, `int-mail.nusantara.id` menghosting direktori pusat OpenLDAP yang kemudian digunakan oleh Postfix/Dovecot (otentikasi email & pencarian kotak surat virtual) dan layanan internal:

```
dc=nusantara,dc=id
├── ou=users
│   ├── uid=boaz,ou=users,dc=nusantara,dc=id    (mail: boaz.salossa@nusantara.id)
│   └── uid=budi,ou=users,dc=nusantara,dc=id    (mail: budi.sudarsono@nusantara.id)
├── ou=groups
│   └── cn=mail,ou=groups,dc=nusantara,dc=id    (member / memberUid: boaz, budi)
└── ou=services
    └── uid=svc-mail,ou=services,dc=nusantara,dc=id  (read-only bind account)
```


> [!PERINGATAN]
> **Pemberitahuan Kredensial Khusus Lab**: Sepanjang pencapaian ini, kata sandi `Skill39!` digunakan secara ketat sebagai kredensial **khusus lab** standar untuk penilaian dan pengujian LKS 2026 yang dapat direproduksi. Jangan pernah menggunakan kembali kata sandi lab di lingkungan produksi.

---

## C. Sejarah, Terminologi & Standar

### Sejarah Singkat
LDAP (Lightweight Directory Access Protocol) dikembangkan di Universitas Michigan pada tahun 1993 (RFC 1487) sebagai antarmuka TCP/IP ringan untuk OSI **X.500** kelas berat Directory Access Protocol (DAP). LDAPv3 (distandarisasi pada tahun 1997, diperbarui di RFC 4510–4519) memperkenalkan UTF-8, autentikasi SASL, StartTLS, dan skema yang dapat diperluas. **OpenLDAP** (`slapd`, Standalone LDAP Daemon) adalah implementasi referensi sumber terbuka standar di Linux.

### Arsitektur Informasi Direktori dan Primitif Skema
Memusatkan autentikasi di seluruh daemon Linux menuntut pemahaman mendalam tentang model data identitas hierarkis OpenLDAP:
- **Directory Information Tree (`DIT`)**: Struktur data pohon terbalik yang menyimpan objek LDAP, berakar pada Base DN (`dc=nusantara,dc=id`).
- **Distinguished Name (`DN`)**: Jalur unik global yang mengidentifikasi satu entri direktori, dievaluasi secara ketat dari daun ke akar (`uid=boaz,ou=users,dc=nusantara,dc=id`).
- **Relative Distinguished Name (`RDN`)**: Komponen `attribute=value` paling kiri dari sebuah DN (`uid=boaz`), bertindak sebagai kunci relatif lokal node di dalam kontainer organisasinya (`ou=users`).
- **Skema Direktori & Definisi Kelas**: Kumpulan aturan yang mendefinisikan entri direktori yang valid. File skema mengatur sintaks `attributeType` yang diizinkan dan memberlakukan keanggotaan `objectClass`.
- **Rantai `objectClass` Struktural**: Klasifikasi fundamental yang menentukan apa yang diwakili oleh suatu entri (`inetOrgPerson`, `organizationalUnit`, `groupOfNames`). Setiap entri direktori harus memiliki tepat satu hierarki pewarisan struktural.
- **Ekstensi `objectClass` Tambahan (Auxiliary)**: Mixin kelas fleksibel yang menambah entri struktural yang ada dengan atribut tambahan (misalnya, menambahkan `posixAccount` dan `shadowAccount` untuk memberikan akses shell POSIX dan nomor UID/GID ke identitas perusahaan).
- **On-Line Configuration (`OLC` / `cn=config`)**: Mesin konfigurasi dinamis OpenLDAP. Slapd menyimpan konfigurasi runtime-nya sebagai pohon direktori LDAP internal di `/etc/ldap/slapd.d/`, memungkinkan pembaruan langsung dan atomik via transaksi LDIF tanpa restart layanan.
- **Protokol Autentikasi Bind**: Operasi awal LDAP yang memvalidasi identitas klien dan menetapkan hak akses (seperti baca Anonim, verifikasi DN-dan-kata-sandi Sederhana, atau autentikasi soket Unix SASL `EXTERNAL`).

### Standar yang Mengatur
- **RFC 4510–4519**: Spesifikasi Teknis LDAPv3, Protokol, Skema, Representasi String DN (RFC 4514), Filter Pencarian (RFC 4515).
- **RFC 2849**: Format Pertukaran Data LDAP (LDIF) — Spesifikasi Teknis.
- **RFC 2798**: Definisi Kelas Objek `inetOrgPerson`.
- **RFC 4513 / RFC 4532**: Metode Otentikasi LDAP (StartTLS, SASL) dan "Siapa Saya?" Operasi yang Diperpanjang.

---

## D. Konsep Inti & Fundamental

### Model Mental Progresif
1. **Level 1 — Analogi Intuitif (Buku Telepon & Sistem File Perusahaan)**: Bayangkan direktori LDAP sebagai buku telepon perusahaan yang diketik secara ketat dan dioptimalkan untuk dibaca, disusun seperti pohon sistem file (`dc=id` → `dc=nusantara` → `ou=users` → `uid=boaz`), kecuali jalurnya ditulis **leaf-to-root** (`uid=boaz,ou=users,dc=nusantara,dc=id`).
2. **Level 2 — Pohon X.500 yang Diketik (Penerapan Skema & Kelas Objek)**: Tidak seperti sistem file yang mana file apa pun dapat menampung teks arbitrer, setiap node LDAP adalah **entri** yang diatur oleh aturan `objectClass`. **struktural** `objectClass` entri bertindak seperti definisi tabel database, menerapkan atribut `MUST` (wajib) dan `MAY` (opsional).
3. **Level 3 — Protokol & Mesin Penyimpanan (BER + LMDB)**: Melalui kabel, klien bertukar pesan biner **ASN.1 BER** (Aturan Pengkodean Dasar) melalui TCP 389/636 atau `ldapi://`. Di dalam `slapd`, atribut diindeks dan disimpan di **LMDB** (`data.mdb`), mesin B+tree copy-on-write yang dipetakan memori dan dioptimalkan untuk pembacaan bersamaan tanpa kunci.

### 1. Direktori vs. Database Relasional
LDAP dioptimalkan untuk **pembacaan frekuensi tinggi, pencarian hierarki, dan penulisan langka** (autentikasi, buku alamat, keanggotaan grup), tidak seperti RDBMS yang dioptimalkan untuk transaksi ACID dan penggabungan sewenang-wenang.

### 2. Warisan & Struktural Kelas Objek vs. Tambahan
Setiap entri di OpenLDAP diatur oleh atribut `objectClass`-nya:
- **Abstrak**: `top` — kelas akar yang diwarisi semua kelas lainnya.
- **Struktural**: Mendefinisikan *entrinya*. Sebuah entri hanya dapat dimiliki oleh **satu** rantai pewarisan struktural (misalnya, `top` → `person` → `organizationalPerson` → `inetOrgPerson`). Anda **tidak dapat** menggabungkan dua kelas struktural yang tidak terkait (seperti `inetOrgPerson` dan `groupOfNames`) pada entri yang sama, atau mengubah kelas struktural entri setelah pembuatan.
- **Auxiliary**: Menambahkan kemampuan opsional tanpa mengubah identitas struktural (misalnya, `posixAccount` menambahkan `uidNumber`, `gidNumber`, `homeDirectory` ke `inetOrgPerson`).

### 3. Filter Pencarian LDAP (RFC 4515)
Notasi awalan diapit tanda kurung:
- Kesetaraan: `(uid=boaz)`
- Substring: `(mail=*@nusantara.id)`
- Logis DAN: `(&(objectClass=inetOrgPerson)(uid=boaz))`
- Logis ATAU: `(|(uid=boaz)(uid=budi))`
- Logis BUKAN: `(!(uid=svc-mail))`

### 4. Cakupan Pencarian
- `base`: Hanya memeriksa entri `baseDN` target yang tepat itu sendiri.
- `one`: Hanya memeriksa anak terdekat dari `baseDN` (kedalaman = 1).
- `sub`: Memeriksa `baseDN` dan seluruh subpohon di bawahnya (default).

### 5. Pengorbanan Rekayasa
| Sumbu Keputusan | Opsi A | Opsi B | Pilihan Teknik LKS 2026 |
| :--- | :--- | :--- | :--- |
| **Enkripsi Transportasi** | **StartTLS (`TCP 389`)**: Memulai teks biasa, meningkatkan versi melalui RFC 4511 `StartTLS` yang diperluas sebelum Bind. Port tunggal, lebih disukai RFC. | **LDAPS (`TCP 636`)**: TLS implisit dari byte 0 (port lama/non-standar, tetapi lebih sederhana untuk ACL firewall stateless/berbasis port). | Gunakan `TCP 389` di `INT` internal (`vmbr3`) selama penyediaan awal; tingkatkan ke **StartTLS (`-Z`/`-ZZ`)** atau **LDAPS (`636`)** setelah sertifikat M06 PKI diterbitkan. |
| **Mekanisme Otentikasi** | **Simple Bind (`-x`)**: Mengirim DN + kata sandi (cleartext kecuali dibungkus dengan TLS). Diperlukan oleh sebagian besar klien layanan (Postfix/Dovecot). | **SASL `EXTERNAL` (`-Y EXTERNAL` melalui `ldapi://`)**: Kernel `SO_PEERCRED` membuktikan `uid=0` tanpa kata sandi. | **SASL `EXTERNAL`** untuk administrasi `cn=config` lokal; **Simple Bind** dengan `uid=svc-mail` khusus untuk layanan email. |
| **Backend Konfigurasi** | **OLC (`cn=config`)**: Pembaruan langsung melalui `ldapmodify`, tidak ada daemon yang dimulai ulang, skema diperiksa. | **`slapd.conf` Statis**: File datar yang dapat dibaca manusia, memerlukan restart daemon, tidak digunakan lagi di Debian. | **OLC (`cn=config`)** — bawaan Debian 12; jangan pernah mengedit `/etc/ldap/slapd.d/*.ldif` secara langsung. |

---

## E. Arsitektur Sistem & Aliran Data

```mermaid
flowchart LR
    Client["Client (ldapsearch / Postfix / Dovecot)"] -->|"1. TCP 389 (LDAP) or ldapi://"| Listener["slapd Network/IPC Listener"]
    Listener -->|"2. Bind (Simple / SASL EXTERNAL)"| Auth{"ACL & Auth Check"}
    Auth -->|"cn=config (OLC)"| ConfigDB["/etc/ldap/slapd.d/"]
    Auth -->|"dc=nusantara,dc=id"| MDB["LMDB Backend (/var/lib/ldap/data.mdb)"]
    MDB -->|"3. Index Lookup (uid, mail, cn)"| Result["BER-Encoded LDAPResult + Entries"]
    Result --> Client
```


### Debian 12 vs. RHEL-Kemasan Keluarga
- **Debian 12**: Paket `slapd` + `ldap-utils`; berjalan sebagai pengguna `openldap`; konfigurasi di `/etc/ldap/slapd.d/`; basis data di `/var/lib/ldap/`; soket lokal di `/var/run/slapd/ldapi`. Selama `apt install slapd`, `debconf` secara otomatis menginisialisasi `cn=config` dan akhiran utama berdasarkan domain host.
- **RHEL 9 / Rocky 9**: Server OpenLDAP (`slapd`) telah dihapus dari repositori dasar RHEL 9 (tersedia melalui EPEL/Symas/389-ds); alat klien ada di `openldap-clients`.

---

## F. Mekanisme Internal & Interaksi Kernel/Daemon

1. **LMDB (backend `mdb`)**: `slapd` modern menyimpan data direktori di **LMDB** (Lightning Memory-Mapped Database) di `/var/lib/ldap/data.mdb`. LMDB menggunakan `mmap()` untuk memetakan file database langsung ke ruang alamat virtual `slapd` dengan pohon B+copy-on-write, yang memungkinkan pembacaan bersamaan tanpa kunci.
2. **SASL `EXTERNAL` melalui `ldapi://`**: Ketika `root` menjalankan `ldapsearch -Y EXTERNAL -H ldapi:///`, `slapd` menggunakan `SO_PEERCRED` pada soket domain UNIX untuk membaca `uid=0,gid=0` klien yang diverifikasi kernel dan memetakannya ke `gidNumber=0+uidNumber=0,cn=peercred,cn=external,cn=auth`, memberikan akses administratif penuh `cn=config` tanpa kata sandi.
3. **Peringatan Penguncian Basis Data**: Karena LMDB mengelola halaman yang dipetakan memori di dalam `slapd`, `slapadd` (pemuat massal offline) **tidak boleh** dijalankan saat `slapd` sedang berjalan; gunakan `ldapadd` (online) selama `slapd` aktif. `slapcat` (ekspor hanya baca) aman saat online dengan LMDB.

---

## G. Anatomi Komando

Setiap perintah utama OpenLDAP di bawah ini dianalisis melalui **10 bagian Pedagogi Perintah (A–J)** sehingga Anda tidak hanya memahami tanda *apa* yang harus diketik, namun juga *mengapa* tanda tersebut ada, cara kernel/protokol menanganinya, dan cara melakukan debug pada tanda tersebut di bawah tekanan.

### 1.`ldapadd`

#### A. Masalah & Motivasi
Setelah `slapd` berjalan, database LMDB-nya dikunci di memori oleh daemon (`mmap()`). Anda tidak dapat dengan aman menulis halaman database mentah dari disk saat `slapd` aktif. Anda memerlukan klien **online** yang mengurai data LDIF yang dapat dibaca manusia, mengkodekannya ke dalam pesan protokol LDAPv3 `AddRequest`, mengautentikasi melalui TCP atau `ldapi://`, dan memungkinkan `slapd` memvalidasi skema, menerapkan ACL, dan memperbarui indeks LMDB secara atomik.

#### B. Identitas Perintah
- **Biner**: `/usr/bin/ldapadd` (paket: `ldap-utils` di Debian 12; `openldap-clients` di RHEL 9).
- **Identitas Internal**: Hardlink/wrapper setara dengan `ldapmodify -a` (mode tambahan).
- **Hak Istimewa**: Biner tanpa hak istimewa; otorisasi diterapkan dari jarak jauh oleh ACL `slapd` berdasarkan Bind DN (`-D`) atau identitas SASL (`-Y`) Anda.

#### C. Tata Bahasa Sintaks

```text
ldapadd [-x | -Y mech] [-H ldap_uri] [-D bind_dn] [-W | -w passwd | -y passfile]
        [-Z | -ZZ] [-c] [-n] [-v] [-f ldif_file]
```


#### D. Penjelasan Token demi Token

```bash
ldapadd -x -D "cn=admin,dc=nusantara,dc=id" -W -H ldap://127.0.0.1 -f base.ldif
```

| Tanda | Peran | Mekanik & Detail |
| :--- | :--- | :--- |
| `ldapadd` | Biner | Memanggil klien OpenLDAP dalam mode add-only (`changetype: add` diasumsikan jika dihilangkan). |
| `-x` | Ikatan Sederhana | Menonaktifkan negosiasi SASL dan mengirimkan Simple Bind (`DN` + kata sandi). |
| `-D "cn=admin,dc=nusantara,dc=id"` | Ikat DN | Identitas diberikan kepada `slapd`. Harus cocok dengan `olcRootDN` atau memiliki `write` ACL pada DN induk target. |
| `-W` | Permintaan kata sandi interaktif | Membaca kata sandi dari `/dev/tty` (`stderr` prompt) sehingga rahasia tidak pernah bocor ke `ps aux` atau `~/.bash_history`. |
| `-H ldap://127.0.0.1` | URI Target | Protokol + host + port (`ldap://`, `ldaps://`, atau `ldapi:///%2Fvar%2Frun%2Fslapd%2Fldapi`). |
| `-f base.ldif` | Masukan berkas | Membaca entri LDIF dari `base.ldif`, bukan `stdin`. |

#### E. Analisis Keputusan Rekayasa
- **`-W` vs `-w 'Skill39!'` vs `-y passfile`**: Gunakan `-W` dalam sesi admin interaktif, `-y /root/.ldap.pw` (`chmod 600`) dalam otomatisasi, dan `-w 'Skill39!'` hanya dalam skrip lab sementara (selalu diberi tanda kutip tunggal sehingga Bash tidak diperluas `!` sebagai sejarah).
- **`ldapadd` (online) vs `slapadd` (offline)**: `ldapadd` menerapkan skema + ACL + sinkronisasi replikasi saat `slapd` berjalan. `slapadd` melewati `slapd` dan **merusak LMDB** jika `slapd` sedang berjalan.
- **`-H ldap://127.0.0.1` vs `-H ldapi:///`**: Loopback TCP menghindari paparan jaringan selama pengaturan awal; `ldapi:///` menggunakan soket domain UNIX untuk IPC lokal.

#### F. Semantik I/O
- **Input (`stdin` atau `-f`)**: aliran LDIF RFC 2849. Baris kosong (`\n\n`) menghapus satu entri ke `AddRequest`.
- **Keluaran (`stdout`)**: `adding new entry "ou=users,dc=nusantara,dc=id"` per entri.
- **Kesalahan (`stderr`)**: Kode hasil LDAP + pesan diagnostik (mis., `ldap_add: Already exists (68)`).
- **Efek Samping**: Mutasi `/var/lib/ldap/data.mdb` dan memperbarui indeks atribut B+tree di dalam `slapd`.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
ldapadd -x -D "cn=admin,dc=nusantara,dc=id" -w 'Skill39!' -H ldap://127.0.0.1 -f 01-ous.ldif
# Expected stdout:
# adding new entry "ou=users,dc=nusantara,dc=id"
# adding new entry "ou=groups,dc=nusantara,dc=id"
# adding new entry "ou=services,dc=nusantara,dc=id"
```


#### H. Variasi & Contoh Kontra
- **Validasi uji coba (`-n -v`)**: `ldapadd -n -v -x -D ... -f file.ldif` mem-parsing sintaksis LDIF tanpa menulis ke `slapd`.
- **Lanjutkan pada kesalahan (`-c`)**: Berguna untuk menjalankan kembali idempoten ketika beberapa entri sudah ada (`68`).
- **Contoh tandingan (`-x` atau `-Y` tidak ada)**: Menghilangkan kedua pemicu negosiasi SASL default, yang gagal pada penyiapan Simple-Bind saja dengan `ldap_sasl_interactive_bind_s: Unknown authentication method (-6)`.

#### I. Verifikasi & Pemecahan Masalah
- **Kode Keluar**: `0` = sukses; `32` = `No such object` (OU induk hilang); `49` = `Invalid credentials`; `65` = `Object class violation` (atribut `MUST` tidak ada atau konflik struktural); `68` = `Already exists`.
- Verifikasi segera dengan `ldapsearch -x -H ldap://127.0.0.1 -b "dc=nusantara,dc=id" dn`.

#### J. Penemuan & Transfer
- `man 1 ldapadd`, `man 1 ldapmodify`, `ldapadd -h`. Bendera yang sama (`-x`, `-D`, `-W`/`-w`, `-H`, `-Z`/`-ZZ`) ditransfer secara identik di `ldapmodify`, `ldapdelete`, `ldapsearch`, dan `ldapwhoami`.

---

### 2.`ldapsearch`

#### A. Masalah & Motivasi
Anda memerlukan cara deterministik untuk mengkueri entri, memverifikasi nilai atribut, memeriksa status runtime `cn=config`, dan menyimulasikan cara layanan hilir (Postfix, Dovecot, NSS/PAM) menyelesaikan pengguna dan grup menggunakan filter pencarian RFC 4515.

#### B. Identitas Perintah
- **Biner**: `/usr/bin/ldapsearch` (`ldap-utils` / `openldap-clients`).
- **Operasi Protokol**: Masalah LDAPv3 `SearchRequest` (`baseObject`, `scope`, `derefAliases`, `sizeLimit`, `timeLimit`, `typesOnly`, `filter`, `attributes`).

#### C. Tata Bahasa Sintaks

```text
ldapsearch [-x | -Y mech] [-H ldap_uri] [-D bind_dn] [-W | -w passwd]
           [-b searchbase] [-s base|one|sub|children] [-LLL] [filter] [attrs...]
```


#### D. Penjelasan Token demi Token

```bash
ldapsearch -x -H ldap://10.0.1.10 -D "uid=svc-mail,ou=services,dc=nusantara,dc=id" -w 'Skill39!' -b "dc=nusantara,dc=id" -s sub "(uid=boaz)" mail cn
```

| Tanda | Peran | Mekanik & Detail |
| :--- | :--- | :--- |
| `ldapsearch` | Biner | Mengirim LDAP `SearchRequest` dan merender respons `SearchResultEntry` sebagai LDIF. |
| `-x` | Ikatan Sederhana | Mengautentikasi dengan DN + kata sandi (hilangkan `-D`/`-w` untuk pengikatan anonim). |
| `-H ldap://10.0.1.10` | URI Target | Terhubung ke `int-mail.nusantara.id` di `TCP 389`. |
| `-D "uid=svc-mail,..."` | Ikat DN | Mengautentikasi sebagai akun layanan hanya-baca. |
| `-w 'Skill39!'` | Kata sandi sebaris | Kutipan tunggal untuk mencegah perluasan riwayat shell `!`. |
| `-b "dc=nusantara,dc=id"` | Basis Pencarian DN | Node root tempat pencarian dimulai. |
| `-s sub` | Cakupan Pencarian | `base` (hanya target), `one` (turunan langsung), `sub` (seluruh subpohon, default). |
| `"(uid=boaz)"` | Penyaring RFC 4515 | Filter notasi awalan; dikutip untuk melindungi tanda kurung dari penguraian subkulit Bash. |
| `mail cn` | Proyeksi Atribut | Hanya mengembalikan `mail` dan `cn` (plus `dn:`). Gunakan `*` untuk semua attr pengguna, `+` untuk attr operasional (`entryUUID`, `creatorsName`). |

#### E. Analisis Keputusan Rekayasa
- **Anonymous vs Service Bind (`svc-mail`)**: ACL Produksi membatasi `mail` atau `userPassword` atau membatasi `sizelimit` anonim. Selalu uji dengan layanan Bind DN (`svc-mail`) yang tepat yang akan digunakan Postfix/Dovecot.
- **`-LLL` flag**: Menghapus komentar LDIF (`# numResponses`) dan header versi untuk skrip/perpipaan yang bersih.
- **`-s base` vs `-s sub`**: Menggunakan `-s base` pada DN yang dikenal adalah pencarian pohon $O(1)$; `-s sub` memerlukan traversal indeks.

#### F. Semantik I/O
- **Output (`stdout`)**: Entri LDIF yang valid dipisahkan dengan baris kosong, diikuti oleh `# search result` (`result: 0 Success`) dan `# numResponses` / `# numEntries`.
- **Kesalahan (`stderr`)**: Kesalahan pengikatan (`49`), sintaksis filter tidak valid (`Bad search filter`), atau DN dasar hilang (`32`).

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
ldapsearch -x -LLL -H ldap://10.0.1.10 -D "uid=svc-mail,ou=services,dc=nusantara,dc=id" -w 'Skill39!' \
  -b "dc=nusantara,dc=id" -s sub "(uid=boaz)" mail cn
# Expected stdout:
# dn: uid=boaz,ou=users,dc=nusantara,dc=id
# cn: Boaz Salossa
# mail: boaz.salossa@nusantara.id
```


#### H. Variasi & Contoh Kontra
- **Memeriksa `cn=config` secara lokal**: `sudo ldapsearch -Y EXTERNAL -H ldapi:/// -b "cn=config" -s one dn`
- **Atribut operasional**: `ldapsearch -x -H ldap://127.0.0.1 -b "uid=boaz,ou=users,dc=nusantara,dc=id" -s base "(objectClass=*)" +`
- **Contoh tandingan (filter tanpa tanda kutip)**: `ldapsearch ... (uid=boaz)` gagal di Bash dengan `syntax error near unexpected token '('`.

#### I. Verifikasi & Pemecahan Masalah
- Keluar dari `0` dengan `# numEntries: 0` berarti **kueri berhasil** (DN dasar ada dan ACL mengizinkan pencarian), namun **tidak ada entri yang cocok dengan filter** atau atribut tersembunyi ACL.
- Keluar dari `32` (`No such object`) berarti Base DN `-b` itu sendiri tidak ada.

#### J. Penemuan & Transfer
- `man 1 ldapsearch`, `man 5 ldap.conf` (pengaturan default `BASE` dan `URI` di `/etc/ldap/ldap.conf`).

---

### 3.`ldapwhoami`

#### A. Masalah & Motivasi
Saat men-debug kegagalan autentikasi, Anda harus mengisolasi **autentikasi** (apakah `slapd` menerima Bind DN dan kata sandi?) dari **otorisasi/penelusuran** (apakah ACL mengizinkan pembacaan entri?). `ldapwhoami` hanya menguji Bind + RFC 4532 "Who Am I?" operasi yang diperpanjang.

#### B. Identitas Perintah
- **Biner**: `/usr/bin/ldapwhoami` (`ldap-utils` / `openldap-clients`).
- **Operasi Protokol**: Mengirim `BindRequest` diikuti dengan Operasi Perluasan OID `1.3.6.1.4.1.4203.1.11.3` ("Siapa Saya?").

#### C. Tata Bahasa Sintaks

```text
ldapwhoami [-x | -Y mech] [-H ldap_uri] [-D bind_dn] [-W | -w passwd] [-Z | -ZZ]
```


#### D. Penjelasan Token demi Token

```bash
ldapwhoami -x -H ldap://10.0.1.10 -D "uid=boaz,ou=users,dc=nusantara,dc=id" -w 'Skill39!'
```

| Tanda | Peran | Mekanik & Detail |
| :--- | :--- | :--- |
| `ldapwhoami` | Biner | Meminta `slapd` untuk mengulangi `authzID` yang diautentikasi. |
| `-x` | Ikatan Sederhana | Menggunakan otentikasi DN + kata sandi. |
| `-H ldap://10.0.1.10` | URI Target | Terhubung ke `int-mail.nusantara.id`. |
| `-D "uid=boaz,..."` | Ikat DN | Identitas pengguna sedang diverifikasi. |
| `-w 'Skill39!'` | Kata Sandi | Diverifikasi terhadap hash `userPassword` (`{SSHA}`) yang disimpan di LMDB. |

#### E. Analisis Keputusan Rekayasa
- **`ldapwhoami` vs `ldapsearch`**: `ldapwhoami` tidak memerlukan ACL baca pada DIT, menjadikannya canary terbersih untuk verifikasi kredensial dan pemetaan identitas SASL `EXTERNAL`.

#### F. Semantik I/O
- **Output (`stdout`)**: `dn:uid=boaz,ou=users,dc=nusantara,dc=id` (atau `anonymous` jika `-x` tanpa `-D`).
- **Kesalahan (`stderr`)**: `ldap_bind: Invalid credentials (49)` jika DN tidak ada atau hash kata sandi tidak cocok.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
sudo ldapwhoami -Y EXTERNAL -H ldapi:///
# Expected stdout:
# dn:gidNumber=0+uidNumber=0,cn=peercred,cn=external,cn=auth
```


#### H. Variasi & Contoh Kontra
- **Menerapkan StartTLS**: `ldapwhoami -x -ZZ -H ldap://ldap.nusantara.id -D "..." -W` (`-ZZ` dibatalkan jika pemutakhiran TLS gagal, tidak seperti `-Z` yang berlanjut dalam teks biasa).
- **Contoh tandingan**: Menjalankan `ldapwhoami -Y EXTERNAL -H ldapi:///` sebagai pengguna non-root akan mengembalikan `dn:gidNumber=1000+uidNumber=1000,cn=peercred,cn=external,cn=auth`, yang tidak memiliki ACL tulis `cn=config`.

#### I. Verifikasi & Pemecahan Masalah
- Keluar dari `0` membuktikan keterjangkauan jaringan ke `slapd` dan kredensial/penerimaan SASL yang tepat. Keluar dari `49` mengisolasi masalah ke ejaan Bind DN atau hash `userPassword`.

#### J. Penemuan & Transfer
- `man 1 ldapwhoami`, RFC 4532.

---

### 4.`slapcat`

#### A. Masalah & Motivasi
Ketika `slapd` tidak aktif, ACL memblokir pandangan Anda, atau Anda memerlukan cadangan pemulihan bencana lengkap dari `cn=config` atau `dc=nusantara,dc=id` (termasuk atribut operasional seperti hash `entryUUID`, `createTimestamp`, dan `{SSHA}` `userPassword`), Anda memerlukan hash lokal alat sisi server yang membaca LMDB langsung dari disk.

#### B. Identitas Perintah
- **Biner**: `/usr/sbin/slapcat` (paket `slapd`; catatan `/usr/sbin`, biner administratif).
- **Hak Istimewa**: Harus dijalankan sebagai `root` (melalui `sudo`) atau `openldap` untuk membaca `/var/lib/ldap/data.mdb` dan `/etc/ldap/slapd.d/`.

#### C. Tata Bahasa Sintaks

```text
slapcat [-b suffix | -n dbnum] [-F slapd_conf_dir] [-l out.ldif] [-a filter]
```


#### D. Penjelasan Token demi Token

```bash
sudo slapcat -b "dc=nusantara,dc=id"
```

| Tanda | Peran | Mekanik & Detail |
| :--- | :--- | :--- |
| `sudo slapcat` | Biner admin | Membuka LMDB read-only langsung di disk, melewati pendengar jaringan `slapd` dan ACL. |
| `-b "dc=nusantara,dc=id"` | Akhiran basis data | Memilih database backend yang melayani `dc=nusantara,dc=id` (setara dengan `-n 1` pada instalasi Debian standar). |

#### E. Analisis Keputusan Rekayasa
- **`slapcat` vs `ldapsearch` untuk pencadangan**: `slapcat` bersifat atomik di LMDB, mencakup atribut operasional (`entryCSN`, `entryUUID`) yang diperlukan untuk pemulihan tepat dengan `slapadd`, dan mengabaikan `olcSizeLimit` dan ACL. `ldapsearch` lebih aman untuk ekspor data non-operasional jarak jauh/tanpa hak istimewa.
- **Keamanan online**: Dengan `mdb` (LMDB), `slapcat` aman dijalankan saat `slapd` aktif karena LMDB mendukung pembaca MVCC tanpa kunci. (`bdb`/`hdb` yang lama harus menghentikan `slapd` terlebih dahulu.)

#### F. Semantik I/O
- **Input**: Membaca `/etc/ldap/slapd.d/` untuk menemukan jalur database, lalu membaca `/var/lib/ldap/data.mdb`.
- **Output (`stdout` atau `-l file.ldif`)**: Dump LDIF penuh dari setiap entri dalam database yang dipilih.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
sudo slapcat -b "dc=nusantara,dc=id" | grep "^dn:"
# Expected stdout:
# dn: dc=nusantara,dc=id
# dn: cn=admin,dc=nusantara,dc=id
# dn: ou=users,dc=nusantara,dc=id
# ...
```


#### H. Variasi & Contoh Kontra
- **Buang `cn=config` (`-n 0`)**: `sudo slapcat -n 0 -l /root/cn-config-backup.ldif`
- **Contoh tandingan**: Menjalankan `slapcat` tanpa `sudo` gagal dengan `permission denied` di `/etc/ldap/slapd.d` atau `/var/lib/ldap/data.mdb`.

#### I. Verifikasi & Pemecahan Masalah
- Jika `slapcat` gagal dengan `bdb/mdb_db_open: database ... cannot be opened`, periksa kepemilikan (`chown -R openldap:openldap /var/lib/ldap`) dan ruang disk.

#### J. Penemuan & Transfer
- `man 8 slapcat`, `man 8 slapadd`, `man 8 slaptest`.

---

## H. Anatomi Konfigurasi: LDIF & `cn=config`

OpenLDAP menggunakan **LDIF (RFC 2849)** untuk impor/ekspor data direktori dan database konfigurasi dinamis **`cn=config`** (`slapd.d`). Memahami LDIF pada **tingkat karakter** mencegah 90% kesalahan sintaksis.

### 1. Tata Bahasa LDIF Tingkat Karakter

```ldif
# Comment: '#' MUST be in column 1; inline '#' after values is literal text!
dn: uid=boaz,ou=users,dc=nusantara,dc=id
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: boaz
cn: Boaz Salossa
sn: Salossa
givenName: Boaz
mail: boaz.salossa@nusantara.id
description: Senior Systems Engineer working on
  LKS 2026 OpenLDAP infrastructure
userPassword: {SSHA}k8X2v...

dn: uid=budi,ou=users,dc=nusantara,dc=id
```


| Karakter / Token | Peran Sintaksis yang Tepat | Perangkap Umum |
| :--- | :--- | :--- |
| `:` + ` ` (`: `) | **Pemisah nilai atribut ASCII**. Titik dua tunggal diikuti **tepat satu spasi** (opsional, tetapi kanonis). | Menghilangkan `:` atau menggunakan `=` di dalam baris atribut LDIF (`uid=boaz` tidak valid sebagai baris atribut; gunakan `uid: boaz`). |
| `::` + ` ` (`:: `) | **Penanda nilai Base64**. Wajib jika nilai berisi UTF-8 non-ASCII, data biner (`jpegPhoto`), atau **spasi awal/akhir**. | Menempelkan aksen UTF-8 langsung setelah `: ` menyebabkan `invalid per syntax` atau kerusakan pengkodean. |
| `:<` + ` ` (`:< `) | **Penanda URL file eksternal** (`attr:< file:///path/to/blob`). Membaca byte mentah dari disk. | Jalur relatif gagal; harus berupa URI `file://` yang valid. |
| `=` | **Penugasan nilai kunci RDN** di dalam DN (`uid=boaz`) dan di dalam DN `cn=config` (`olcDatabase={1}mdb`). | Sintaks DN yang membingungkan (`=`) dengan sintaksis atribut LDIF (`: `). |
| `,` | **Pemisah RDN** dalam DN (`uid=boaz,ou=users,dc=nusantara,dc=id`). | Koma literal yang tidak dihilangkan di dalam nilai RDN (mis., `cn=PT Nusantara, Tbk`) merusak penguraian DN; melarikan diri dengan `\,`. |
| `\` | **Karakter escape RFC 4514 DN** untuk `, + " \ < > ;` dan `#` atau spasi di depannya. | Lupa untuk keluar dari `+` atau `,` dalam nama organisasi. |
| `{` dan `}` | **1. Awalan skema kata sandi** (`{SSHA}`, `{ARGON2}`). **2. Indeks pemesanan `cn=config`** (`{0}config`, `{1}mdb`, `{0}to * by ...`). | Menghapus awalan `{0}`/`{1}` di `cn=config` melanggar pengurutan aturan deterministik. |
| `#` (kolom 1) | **Baris komentar** diabaikan oleh parser LDIF. | Menempatkan `# comment` di akhir garis nilai (`uid: boaz # admin`) menjadikan `# admin` bagian dari `uid`! |
| ` ` terkemuka (1 spasi) | **Pelipatan garis (lanjutan)**: menggabungkan baris saat ini dengan baris sebelumnya (spasi terdepannya sendiri dihilangkan). | Menggunakan 2 spasi hanya menghapus 1 spasi dan memasukkan spasi literal; menggunakan Tab gagal. |
| Baris kosong (`\n\n`) | **Terminator batas entri**: mengakhiri entri saat ini dan memulai `dn:` berikutnya. | **Spasi tambahan** pada baris yang kosong (`   \n`) **jangan** menghentikan entri dan menyebabkan error `ldapadd`! |
| `changetype:` | **Mode modifikasi** (`add`, `modify`, `delete`, `modrdn`) yang digunakan oleh `ldapmodify` (dipisahkan oleh `-` antar sub-operasi). | Menggunakan `changetype: modify` tanpa pembatas `-` antara blok `add:`/`replace:`/`delete:`. |

### 2. Tingkat Semantik: `cn=config` (`/etc/ldap/slapd.d/`)
1. **Siklus Hidup Parser**:
   - **Data LDIF**: `ldapadd`/`ldapmodify` mengurai LDIF sisi klien → mengkodekan ASN.1 BER → `slapd` memvalidasi skema (`MUST`/`MAY`), keunikan struktural `objectClass`, dan `olcAccess` ACL → berkomitmen pada LMDB.
   - **Config (`cn=config`)**: Saat startup, `slapd` membaca `/etc/ldap/slapd.d/cn=config.ldif` dan `cn=config/*.ldif` ke dalam memori.
2. **Hierarki, Cakupan & Prioritas**:
   - `cn=config`: Pengaturan daemon global (`olcLogLevel`, `olcTLSCertificateFile`, `olcTLSCertificateKeyFile`).
   - `cn=schema,cn=config`: Skema yang dimuat (`{0}core`, `{1}cosine`, `{2}nis`, `{3}inetorgperson`).
   - `olcDatabase={-1}frontend,cn=config`: ACL/batas default global yang diwarisi oleh semua database kecuali diganti.
   - `olcDatabase={0}config,cn=config`: Mengatur siapa yang dapat memodifikasi `cn=config` itu sendiri (default: `gidNumber=0+uidNumber=0,cn=peercred,cn=external,cn=auth`).
   - `olcDatabase={1}mdb,cn=config`: Basis data `dc=nusantara,dc=id` (`olcSuffix`, `olcRootDN`, `olcRootPW`, `olcDbIndex`, `olcAccess`).
   - **Presedensi ACL**: `olcAccess: {0}...`, `{1}...` dievaluasi **dari atas ke bawah, kemenangan pertandingan pertama** (baik pada klausa target `to <what>` maupun klausa `by <who> <access>`).
3. **Validasi & Muat Ulang/Mulai Ulang**:
   - Validasi pohon konfigurasi offline: `sudo slaptest -u` (memeriksa sintaksis tanpa memulai daemon).
   - **Live Reload**: Perubahan yang diterapkan pada `cn=config` melalui `ldapmodify -Y EXTERNAL -H ldapi:///` akan berlaku **segera tanpa memulai ulang `slapd`**.
   - **Aturan Emas**: **Jangan pernah** mengedit file di dalam `/etc/ldap/slapd.d/` dengan `nano`/`vi` secara langsung; `slapd` mempertahankan checksum CRC32 dan status dalam memori.
4. **Keamanan**:
   - Pastikan `olcAccess: {0}to attrs=userPassword by self write by anonymous auth by * none` ada sehingga hash `userPassword` tidak pernah dapat dibaca melalui `ldapsearch`, bahkan oleh pengguna yang diautentikasi.

##### Bedah Rekayasa Direktif Demi Direktif (`cn=config` & Skema LDIF)

1. **`olcSuffix: dc=nusantara,dc=id`**
   - **Apa yang dikontrol:** Menetapkan Base DN root dari pohon direktori yang dilayani oleh instance database ini (`olcDatabase={1}mdb`).
   - **Makna operasional:** Semua kueri klien yang menargetkan `dc=nusantara,dc=id` atau objek subordinat apa pun (seperti `ou=users,dc=nusantara,dc=id`) diarahkan langsung ke mesin database LMDB ini.
   - **Efek kegagalan:** Jika klien melakukan kueri dengan `-b "dc=example,dc=com"`, `slapd` langsung mengembalikan kode `No such object (32)`.

2. **`olcRootDN: cn=admin,dc=nusantara,dc=id`**
   - **Apa yang dikontrol:** Distinguished Name "Superuser" (root) untuk database ini.
   - **Signifikansi operasional:** Melewati semua pembatasan `olcAccess`. `RootDN` dapat membaca, memodifikasi, atau menghapus entri apa pun tanpa terpengaruh oleh ACL.
   - **Persyaratan keamanan:** Kata sandi terkait dikonfigurasi melalui `olcRootPW`. Dalam lingkungan kompetisi dan produksi, ini harus selalu berupa salted hash (`{SSHA}`), jangan pernah menggunakan cleartext.

3. **`olcAccess: {0}to attrs=userPassword by self write by anonymous auth by * none`**
   - **Apa yang dikontrol:** Kontrol akses tingkat atribut untuk kata sandi pengguna.
   - **Analisis klausa:**
     - `to attrs=userPassword`: Menargetkan field kata sandi.
     - `by self write`: Mengizinkan pengguna (misalnya `boaz`) mengubah kata sandinya sendiri.
     - `by anonymous auth`: Mengizinkan klien yang belum terautentikasi mengirimkan kata sandi saat simple bind (`ldapwhoami -x -D ... -w ...`) untuk memverifikasi identitas, tanpa mengizinkan mereka membaca hash tersimpan.
     - `by * none`: Memblokir semua entitas lain untuk melihat atau membaca hash kata sandi.
   - **KEBOCORAN FATAL ACL:** Jika Anda menghilangkan `by * none` atau salah mengonfigurasi aturan ini, pengguna terautentikasi mana pun dapat menjalankan `ldapsearch -b "dc=nusantara,dc=id" userPassword` dan mengekspor seluruh hash kata sandi pengguna di seluruh organisasi!

4. **`olcAccess: {1}to * by self write by dn="uid=svc-mail,ou=services,dc=nusantara,dc=id" read by * read`**
   - **Apa yang dikontrol:** Izin pembacaan direktori umum dan akun layanan.
   - **Peran di LKS 2026:** Mengizinkan akun layanan mail (`svc-mail`) dan layanan internal membaca alamat email (`mail`) dan keanggotaan grup (`member`) pengguna untuk mengautentikasi koneksi IMAP/SMTP.

5. **`objectClass: inetOrgPerson` (RFC 2798)**
   - **Apa yang dikontrol:** Skema structural object class yang mendefinisikan entri pengguna.
   - **Rantai pewarisan:** `top` $\to$ `person` (`sn`, `cn`) $\to$ `organizationalPerson` $\to$ `inetOrgPerson` (`mail`, `userPassword`, `givenName`, `uid`).
   - **Batasan operasional:** Satu entri hanya boleh memiliki **satu structural object class** (ditambah `top`). Anda tidak dapat menggabungkan `inetOrgPerson` dan `groupOfNames` pada entri yang sama!

6. **`objectClass: groupOfNames` (RFC 4519)**
   - **Apa yang dikontrol:** Structural class untuk grup direktori (seperti `cn=mail,ou=groups,dc=nusantara,dc=id`).
   - **Atribut wajib:** Membutuhkan setidaknya satu atribut `member:` yang menunjuk ke DN valid. Jika Anda mencoba membuat entri `groupOfNames` tanpa baris `member:`, `slapd` menolaknya dengan error `schema violation: missing required attribute member`.

---

#### Variasi Bermakna & Pemecahan Masalah

- **Menguji perubahan ACL dengan aman:** Selalu jalankan `slaptest -u` sebelum menguji kueri klien.
- **Mengaudit izin secara live:** Jalankan `ldapwhoami -Y EXTERNAL -H ldapi:///` untuk memverifikasi administrasi root lokal.

| Potongan LDIF yang Salah | Jenis Kegagalan yang Tepat | Gejala Diagnostik / Error yang Teramati | Akar Masalah & Perbaikan Tepat |
| :--- | :--- | :--- | :--- |
| Kehilangan baris kosong antar entri | Error Sintaksis LDIF | `ldapadd: invalid format (line N) entry: "ou=users..."` | LDIF membutuhkan baris kosong `\n\n` untuk memutus entri. Perbaikan: Tambahkan baris kosong di antara blok `dn:`. |
| `objectClass: inetOrgPerson` + `objectClass: groupOfNames` | Pelanggaran Skema (65) | `ldap_add: Object class violation (65) - structural object class conflict` | Tidak dapat menggabungkan dua structural object class. Perbaikan: Pisahkan pengguna dan grup dalam entri berbeda. |
| Spasi di akhir baris kosong (`   \n`) | Pembatalan Parsing | `ldapadd` memperlakukan baris berspasi sebagai kelanjutan dari atribut sebelumnya. | Aturan pelipatan baris terpicu. Perbaikan: Pastikan baris kosong berisi tepat 0 spasi. |
| Kata sandi teks polos pada `olcRootPW` | Kerentanan Keamanan | Hash kata sandi terbaca dalam dump konfigurasi. | Menyimpan teks polos mentah. Perbaikan: Buat hash `{SSHA}` menggunakan `slappasswd` sebelum memasukkannya. |

---

## I. Implementasi Terpandu

### Pelajaran 1: Instal OpenLDAP dan Utilitas
Pada `int-mail.nusantara.id` (`10.0.1.10`, `vmbr3` INT VLAN):

```bash
sudo apt-get update
sudo apt-get install -y slapd ldap-utils
```

Selama instalasi, ketika diminta oleh `debconf` (atau melalui `sudo dpkg-reconfigure slapd`):
- Hilangkan konfigurasi server OpenLDAP? **Tidak**
- Nama domain DNS: **`nusantara.id`** (membuat Base DN `dc=nusantara,dc=id`)
- Nama organisasi: **`Nusantara`**
- Kata sandi administrator: **`Skill39!`** (khusus lab)
- Bersihkan basis data saat dihapus? **Tidak**
- Pindahkan database lama? **Iya**

### Pelajaran 2: Verifikasi Basis DIT dan `cn=config`

```bash
sudo slapcat -b "dc=nusantara,dc=id"
sudo ldapwhoami -Y EXTERNAL -H ldapi:///
```

Konfirmasikan bahwa `dc=nusantara,dc=id` dan `cn=admin,dc=nusantara,dc=id` ada, dan SASL `EXTERNAL` lokal berfungsi untuk `root`.

### Pelajaran 3: Membuat Unit Organisasi (`01-ous.ldif`)
> [!CATATAN]
> **Pilihan Desain**: Memisahkan `ou=users`, `ou=groups`, dan `ou=services` mencegah akun layanan (`svc-mail`) muncul dalam pencarian kotak surat pengguna (`-b "ou=users,dc=nusantara,dc=id"`) dan memungkinkan ACL `olcAccess` yang berbeda per cabang.

```ldif
dn: ou=users,dc=nusantara,dc=id
objectClass: top
objectClass: organizationalUnit
ou: users

dn: ou=groups,dc=nusantara,dc=id
objectClass: top
objectClass: organizationalUnit
ou: groups

dn: ou=services,dc=nusantara,dc=id
objectClass: top
objectClass: organizationalUnit
ou: services
```

Terapkan:

```bash
ldapadd -x -D "cn=admin,dc=nusantara,dc=id" -w 'Skill39!' -H ldap://127.0.0.1 -f 01-ous.ldif
```


### Pelajaran 4: Membuat Akun Pengguna & Layanan (`02-users.ldif`)
> [!TIPS]
> **Pertukaran Keamanan**: Memasok teks jelas `userPassword: Skill39!` dalam LDIF mengandalkan `slapd` default `olcPasswordHash` (`{SSHA}`) atau menyimpan teks jelas jika tidak dikonfigurasi. Praktik terbaik adalah membuat hash `{SSHA}` yang diberi garam terlebih dahulu dengan `slappasswd -s 'Skill39!'` sehingga kata sandi teks biasa tidak pernah menyentuh disk dalam file LDIF.

```bash
slappasswd -s 'Skill39!'
# Example output: {SSHA}xxxxxxxxxxxxxxxxxxxxxxxxxxxx
```


Buat `02-users.ldif`:

```ldif
dn: uid=boaz,ou=users,dc=nusantara,dc=id
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: boaz
cn: Boaz Salossa
sn: Salossa
givenName: Boaz
mail: boaz.salossa@nusantara.id
userPassword: Skill39!

dn: uid=budi,ou=users,dc=nusantara,dc=id
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: budi
cn: Budi Sudarsono
sn: Sudarsono
givenName: Budi
mail: budi.sudarsono@nusantara.id
userPassword: Skill39!

dn: uid=svc-mail,ou=services,dc=nusantara,dc=id
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: svc-mail
cn: Mail Service Bind
sn: Service
userPassword: Skill39!
```

Terapkan:

```bash
ldapadd -x -D "cn=admin,dc=nusantara,dc=id" -w 'Skill39!' -H ldap://127.0.0.1 -f 02-users.ldif
```


### Pelajaran 5: Membuat Grup `mail` (`03-groups.ldif`)

```ldif
dn: cn=mail,ou=groups,dc=nusantara,dc=id
objectClass: top
objectClass: groupOfNames
cn: mail
member: uid=boaz,ou=users,dc=nusantara,dc=id
member: uid=budi,ou=users,dc=nusantara,dc=id
```

Terapkan:

```bash
ldapadd -x -D "cn=admin,dc=nusantara,dc=id" -w 'Skill39!' -H ldap://127.0.0.1 -f 03-groups.ldif
```


---

## J. Verifikasi & Validasi

1. **Pemeriksaan Daemon & Port**:
   ```bash
   systemctl status slapd --no-pager
   ss -tulnp | grep 389
   ```
2. **Pengikatan Layanan Uji (`svc-mail`)**:
   ```bash
   ldapwhoami -x -H ldap://10.0.1.10 -D "uid=svc-mail,ou=services,dc=nusantara,dc=id" -w 'Skill39!'
   # Diharapkan: dn:uid=svc-mail,ou=services,dc=nusantara,dc=id
   ```
3. **Uji Ikatan Pengguna (`boaz` dan `budi`)**:
   ```bash
   ldapwhoami -x -H ldap://10.0.1.10 -D "uid=boaz,ou=users,dc=nusantara,dc=id" -w 'Skill39!'
   ldapwhoami -x -H ldap://10.0.1.10 -D "uid=budi,ou=users,dc=nusantara,dc=id" -w 'Skill39!'
   ```
4. **Cari Pengguna & Keanggotaan Grup**:
   ```bash
   ldapsearch -x -H ldap://10.0.1.10 -D "uid=svc-mail,ou=services,dc=nusantara,dc=id" -w 'Skill39!' \
     -b "dc=nusantara,dc=id" "(mail=*@nusantara.id)" dn mail cn
   ldapsearch -x -H ldap://10.0.1.10 -b "cn=mail,ou=groups,dc=nusantara,dc=id" -s base member
   ```
5. **Audit Offline/Disk Penuh**:
   ```bash
   sudo slapcat -b "dc=nusantara,dc=id" | grep "^dn:"
   ```

---

## K. Injeksi Kegagalan

1. **Kesalahan 1 — Baris Kosong yang Hilang di Antara Entri LDIF**: Hapus baris kosong antara `ou=users` dan `ou=groups` di file pengujian LDIF dan jalankan `ldapadd`. Amati `ldapadd: invalid format (line N) entry: "ou=users,dc=nusantara,dc=id"`.
2. **Kesalahan 2 — Konflik Kelas Objek Struktural**: Mencoba menambahkan entri dengan `objectClass: inetOrgPerson` dan `objectClass: groupOfNames`. Perhatikan `ldap_add: Object class violation (65) - structural object class modification/conflict`.
3. **Kesalahan 3 — DN Induk Hilang (`No such object`)**: Coba tambahkan `uid=test,ou=contractors,dc=nusantara,dc=id` sebelum `ou=contractors` ada. Perhatikan `ldap_add: No such object (32)`.

---

## L. Pemecahan Masalah

### Metode Diagnostik Rekayasa Terstruktur 10 Langkah
1. **Identifikasi Kode Hasil LDAP**: `49` = kata sandi/DN buruk, `32` = induk/basis tidak ada, `50` = akses ACL tidak mencukupi, `65` = kesalahan skema/objectClass, `68` = duplikat DN.
2. **Periksa Layanan `slapd`**: `systemctl status slapd` dan `journalctl -u slapd -n 50 --no-pager`.
3. **Periksa Soket Mendengarkan**: `ss -tulnp | grep -E '389|636'` (verifikasi `slapd` mendengarkan di `0.0.0.0:389` atau `10.0.1.10:389`).
4. **Verifikasi Akses SASL Lokal `EXTERNAL`**: `sudo ldapwhoami -Y EXTERNAL -H ldapi:///`.
5. **Periksa `cn=config` & ACL**: `sudo ldapsearch -Y EXTERNAL -H ldapi:/// -b "olcDatabase={1}mdb,cn=config"`.
6. **Verifikasi Struktur DIT**: `sudo slapcat -b "dc=nusantara,dc=id" | grep "^dn:"`.
7. **Uji Pengikatan Sederhana Secara Lokal**: `ldapwhoami -x -H ldap://127.0.0.1 -D "..." -w 'Skill39!'`.
8. **Uji Jangkauan Jarak Jauh**: `ldapsearch -x -H ldap://ldap.nusantara.id -b "dc=nusantara,dc=id" -s base` dari host lain.
9. **Periksa Firewall (`nftables`)**: Pastikan `TCP/389` (dan `TCP/636`) terbuka dari subnet INT/DMZ.
10. **Meningkatkan Level Log `slapd` Sementara**: Tetapkan `olcLogLevel: stats` di `cn=config` untuk melacak setiap pengikatan, filter pencarian, dan kode hasil di `journalctl -u slapd`.

---

## M. Periksa Pengetahuan

1. *(Level 1 — Ingat)* Apa arti titik dua ganda (`::`) dalam file LDIF?
2. *(Level 2 — Pemahaman)* Jelaskan perbedaan antara **struktural** `objectClass` (`inetOrgPerson`) dan **tambahan** `objectClass` (`posixAccount`).
3. *(Level 3 — Aplikasi)* Tulis perintah `ldapsearch` yang mengikat sebagai `uid=svc-mail,ou=services,dc=nusantara,dc=id` (kata sandi `Skill39!`) untuk menemukan semua entri di `ou=users,dc=nusantara,dc=id` yang `sn`-nya adalah `Salossa`.
4. *(Level 4 — Analisis)* Anda menjalankan `ldapadd` untuk membuat `uid=andi,ou=temp,dc=nusantara,dc=id` dan menerima `ldap_add: No such object (32)`. Apa penyebab pastinya dan cara mengatasinya?
5. *(Level 5 — Sintesis)* Mengapa `sudo slapcat` dapat membaca semua entri termasuk hash `userPassword` ketika `slapd` berjalan, sedangkan `ldapsearch` anonim tidak bisa?

---

## N. Tantangan Praktis

**Skenario**: Insinyur baru `Andi Wijaya` (`uid=andi`, `mail: andi.wijaya@nusantara.id`, kata sandi lab `Skill39!`) bergabung dengan tim email.
1. Tambahkan `uid=andi,ou=users,dc=nusantara,dc=id` menggunakan `ldapadd`.
2. Gunakan `ldapmodify` (dengan `changetype: modify` dan `add: member`) untuk menambahkan `uid=andi,ou=users,dc=nusantara,dc=id` ke `cn=mail,ou=groups,dc=nusantara,dc=id`.
3. Pastikan `andi` dapat diikat melalui `ldapwhoami` dan muncul di `cn=mail` melalui `ldapsearch`.

---

## O. Kriteria Penerimaan

- [ ] `slapd.service` adalah `active (running)` di `int-mail.nusantara.id` (`10.0.1.10:389`).
- [ ] `dc=nusantara,dc=id` berisi `ou=users`, `ou=groups`, dan `ou=services`.
- [ ] `uid=boaz,ou=users,dc=nusantara,dc=id` (`boaz.salossa@nusantara.id`) dan `uid=budi,ou=users,dc=nusantara,dc=id` (`budi.sudarsono@nusantara.id`) ada dan menjadi anggota `cn=mail,ou=groups,dc=nusantara,dc=id`.
- [ ] `uid=svc-mail,ou=services,dc=nusantara,dc=id` berikatan rapi dengan `ldapwhoami`.

---

## P. Bacaan Lebih Lanjut

- **RFC 2849** — *Format Pertukaran Data LDAP (LDIF) - Spesifikasi Teknis* (Bagus, 2000)
- **RFC 4510/4511/4514/4515** — *Protokol Inti LDAPv3, Representasi String DN, dan Filter Pencarian*
- **RFC 2798** — *Definisi Kelas Objek LDAP inetOrgPerson*
- **Panduan Administrator OpenLDAP 2.5** — `https://www.openldap.org/doc/admin25/`
- **Halaman Manual Linux**: `slapd(8)`, `slapd-config(5)`, `slapcat(8)`, `ldapadd(1)`, `ldapsearch(1)`, `ldapwhoami(1)`, `ldif(5)`
