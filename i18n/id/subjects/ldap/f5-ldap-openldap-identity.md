---
i18n:
  source: subjects/ldap/f5-ldap-openldap-identity.md
  source_hash: 464916d0a0b2
  status: translated
---

# F5: Layanan Direktori, LDAP, OpenLDAP, dan Identitas Perusahaan

**Domain:** F — Identitas, Email, dan Infrastruktur Web  
**Status:** Selesai  
**Prasyarat:** Arsitektur Linux, resolusi DNS, manajemen layanan systemd, fondasi TLS/PKI.

---

## 1. Tantangan Rekayasa: Identitas Terpusat dan Sumber Kebenaran Tunggal (Single Source of Truth)

Dalam jaringan enterprise yang terdiri dari banyak server aplikasi, mail gateway, konsentrator VPN, dan workstation teknisi, mengelola akun pengguna secara lokal dalam file datar (`/etc/passwd` dan `/etc/shadow`) menciptakan kegagalan skalabilitas operasional yang tidak terkelola.

Ketika sebuah organisasi mengoperasikan 50 server:
1. **Beban Operasional $O(N \times M)$:** Membuat, memperbarui, atau mencabut akun karyawan memerlukan modifikasi pada 50 file `/etc/passwd` dan `/etc/shadow` yang terpisah. Jika administrator melewatkan satu host saja saat seorang karyawan keluar, akun tidak sah yang aktif tetap terbuka.
2. **Inkonsistensi UID/GID:** Jika pengguna `boaz` diberi UID `1001` di server A tetapi UID `1003` di server B, ekspor Network File System (NFS) bersama dan arsip cadangan menjadi rusak, karena izin file Linux diberlakukan secara ketat berdasarkan ID numerik, bukan string nama pengguna.
3. **Fragmentasi Kata Sandi dan Kebijakan:** Kata sandi tidak dapat disinkronkan secara andal, kebijakan kompleksitas dan rotasi kata sandi tidak dapat ditegakkan secara seragam, dan pencatatan audit tidak dapat dipusatkan.

Database relasional serbaguna (seperti PostgreSQL atau MySQL) kurang cocok untuk otentikasi sistem operasi. Database relasional dioptimalkan untuk penulisan transaksional yang kompleks dan join multi-tabel arbitrer. Beban kerja otentikasi identitas memerlukan hal yang sebaliknya: **rasio baca-terhadap-tulis 1000:1**, pencarian sub-milidetik, struktur direktori yang hierarkis secara alami, dan protokol integrasi sistem operasi standar (NSS dan PAM).

**Lightweight Directory Access Protocol (LDAP)** dan **OpenLDAP** memecahkan tantangan ini:
- Identitas disimpan dalam **Directory Information Tree (DIT)** yang terpusat dan hierarkis.
- Setiap entitas (pengguna, grup, sistem) diatur oleh skema formal yang terstandarisasi.
- OpenLDAP (`slapd`) memanfaatkan mesin database **LMDB** (`back-mdb`) dengan pemetaan memori berkinerja tinggi.
- Semua server mengotentikasi langsung terhadap direktori LDAP pusat melalui koneksi terenkripsi.

Misi operasional kita dalam pembelajaran ini:
- Menginstal dan mengonfigurasi **OpenLDAP** (`slapd`) pada Debian 12 di `10.0.1.10`.
- Mengonfigurasi konteks penamaan root `dc=nusantara,dc=id` dan identitas administratif `cn=admin,dc=nusantara,dc=id` menggunakan mesin konfigurasi runtime dinamis OpenLDAP (`cn=config`).
- Menyusun dan menegakkan Access Control Lists (ACL) yang tangguh untuk melindungi hash kata sandi dengan aman sambil mengizinkan modifikasi swalayan yang terotentikasi.
- Mengimpor skema standar (`cosine`, `nis`, `inetorgperson`).
- Menyusun hierarki DIT dasar (`ou=people`, `ou=groups`) dan menyediakan pengguna POSIX enterprise (`boaz`).
- Menguji otentikasi direktori menggunakan `ldapwhoami` dan menanyakan atribut menggunakan `ldapsearch`.
- Merusak, mendiagnosis, dan memperbaiki kegagalan layanan direktori dunia nyata.

---

## 2. Langkah 1: Instalasi OpenLDAP dan Utilitas Manajemen

Masuk ke server identitas `10.0.1.10` sebagai administrator:

```bash
sudo apt-get update && sudo apt-get install -y slapd ldap-utils
```

### Pahami perintah dan paket yang diinstal

- `sudo`: Meningkatkan hak eksekusi ke root, diperlukan untuk menginstal daemon sistem dan memodifikasi `/etc/ldap`.
- `apt-get update`: Menyinkronkan cache indeks paket lokal dengan repositori Debian.
- `apt-get install -y`: Menginstal paket yang ditentukan secara otomatis tanpa meminta konfirmasi pada stdin (`-y`).
- `slapd`: Standalone LDAP Daemon. Proses server OpenLDAP inti yang menangani permintaan jaringan, mengevaluasi ACL, dan mengelola database LMDB.
- `ldap-utils`: Utilitas baris perintah penting untuk mengelola dan mengueri direktori LDAP:
  - `ldapsearch`: Mengueri direktori menggunakan sintaks filter LDAP.
  - `ldapmodify`: Memodifikasi, menambahkan, atau menghapus atribut pada entri yang ada.
  - `ldapadd`: Membuat entri baru di direktori.
  - `ldapwhoami`: Memverifikasi kredensial bind otentikasi.
  - `ldappasswd`: Menetapkan atau mengubah kata sandi pengguna.

Verifikasi bahwa layanan `slapd` aktif:

```bash
systemctl is-active slapd
```

`is-active` menanyakan systemd dan mencetak `active` ketika daemon berjalan, keluar dengan kode balik 0.

---

## 3. Langkah 2: Konfigurasi Pengaturan Database dan ACL melalui cn=config (db-config.ldif)

OpenLDAP modern tidak menggunakan file konfigurasi teks statis seperti `slapd.conf` lama. Sebagai gantinya, ia menyimpan seluruh konfigurasi runtime-nya langsung di dalam database LDAP khusus yang dikenal sebagai **`cn=config`** (On-Line Configuration).

Untuk mengubah konfigurasi, Anda menulis file LDAP Data Interchange Format (**LDIF**) dan menyuntikkannya ke dalam `cn=config`.

Pertama, buat hash kata sandi SSHA yang aman untuk administrator direktori LDAP (`cn=admin,dc=nusantara,dc=id`):

```bash
slappasswd -s "AdminSecret2026!"
```

- `slappasswd`: Utilitas OpenLDAP untuk menghitung hash kata sandi bergaram (salted).
- `-s "AdminSecret2026!"`: Memasok kata sandi teks biasa untuk di-hash.
- Salin string output, yang akan terlihat seperti `{SSHA}5Fh8n2v9...`.

Buat file LDIF bernama `db-config.ldif`:

```bash
nano db-config.ldif
```

Masukkan konfigurasi persis ini ke dalam file:

```ldif
dn: olcDatabase={1}mdb,cn=config
changetype: modify
replace: olcSuffix
olcSuffix: dc=nusantara,dc=id
-
replace: olcRootDN
olcRootDN: cn=admin,dc=nusantara,dc=id
-
replace: olcRootPW
olcRootPW: {SSHA}5Fh8n2v9...
-
replace: olcAccess
olcAccess: {0}to attrs=userPassword
  by self write
  by anonymous auth
  by dn="cn=admin,dc=nusantara,dc=id" write
  by * none
olcAccess: {1}to attrs=shadowLastChange
  by self write
  by * read
olcAccess: {2}to *
  by dn="cn=admin,dc=nusantara,dc=id" write
  by * read
```

### Pahami apa yang baru saja Anda konfigurasikan baris demi baris

**Pertama: Entri Target dan Operasi**

```ldif
dn: olcDatabase={1}mdb,cn=config
changetype: modify
```

- `dn: olcDatabase={1}mdb,cn=config`: Distinguished Name dari database pengguna utama OpenLDAP di pohon `cn=config`. `{1}mdb` menunjukkan database pengguna pertama yang menggunakan backend LMDB.
- `changetype: modify`: Menentukan bahwa LDIF ini memutasi atribut konfigurasi yang ada.

**Kedua: Suffix dan Identitas Superuser**

```ldif
replace: olcSuffix
olcSuffix: dc=nusantara,dc=id
-
replace: olcRootDN
olcRootDN: cn=admin,dc=nusantara,dc=id
-
replace: olcRootPW
olcRootPW: {SSHA}5Fh8n2v9...
-
```

- `replace: olcSuffix`: Menginstruksikan slapd untuk memperbarui konteks penamaan root database.
- `olcSuffix: dc=nusantara,dc=id`: Menetapkan dasar Directory Information Tree (DIT) kita. Semua entri pengguna dan grup akan berada di bawah akhiran domain ini.
- `replace: olcRootDN`: Menetapkan Distinguished Name dari superuser direktori.
- `olcRootDN: cn=admin,dc=nusantara,dc=id`: Identitas yang melewati semua kontrol akses untuk operasi administratif darurat.
- `replace: olcRootPW`: Menetapkan hash kata sandi administratif.
- `-`: Karakter pemisah LDIF wajib yang menunjukkan akhir dari satu modifikasi atribut dan awal dari modifikasi berikutnya.

**Ketiga: Access Control Lists (ACL)**

```ldif
replace: olcAccess
olcAccess: {0}to attrs=userPassword
  by self write
  by anonymous auth
  by dn="cn=admin,dc=nusantara,dc=id" write
  by * none
```

- `olcAccess`: Mendefinisikan aturan otorisasi. OpenLDAP mengevaluasi aturan ACL menggunakan semantik **first-match-wins**.
- `{0}to attrs=userPassword`: Aturan 0 menargetkan atribut sensitif `userPassword` yang berisi hash kredensial:
  - `by self write`: Pengguna yang terotentikasi diizinkan untuk memperbarui kata sandi mereka sendiri.
  - `by anonymous auth`: Klien yang tidak terotentikasi dapat menyajikan kata sandi untuk verifikasi selama bind awal, tetapi tidak dapat membaca atau membuang (dump) hash yang disimpan.
  - `by dn="cn=admin,dc=nusantara,dc=id" write`: Administrator memiliki wewenang penulisan penuh untuk mereset kata sandi pengguna mana pun.
  - `by * none`: **Batas keamanan krusial.** Semua kueri lainnya (termasuk pencarian oleh pengguna terotentikasi standar) tidak menerima apa pun. Hash kata sandi yang disimpan tidak pernah diekspos.

```ldif
olcAccess: {1}to attrs=shadowLastChange
  by self write
  by * read
olcAccess: {2}to *
  by dn="cn=admin,dc=nusantara,dc=id" write
  by * read
```

- `{1}to attrs=shadowLastChange`: Mengizinkan pengguna memperbarui stempel waktu kata sandi mereka saat mengubah kredensial, sambil mengizinkan layanan membaca tanggal kedaluwarsa.
- `{2}to *`: Aturan umum default (catch-all). Mengotorisasi `cn=admin` untuk menulis semua entri direktori, sambil memberikan akses baca kepada semua pengguna dan layanan untuk atribut standar (`cn`, `mail`, `uidNumber`, `loginShell`).

---

## 4. Langkah 3: Menerapkan Konfigurasi Database dan Memuat Skema

Terapkan konfigurasi database menggunakan mekanisme administratif SASL EXTERNAL melalui socket domain Unix lokal:

```bash
sudo ldapmodify -Y EXTERNAL -H ldapi:/// -f db-config.ldif
```

### Pahami flag eksekusi

- `ldapmodify`: Utilitas untuk memodifikasi entri LDAP.
- `-Y EXTERNAL`: Memilih mekanisme otentikasi SASL EXTERNAL. OpenLDAP memeriksa UID dan GID Linux pemanggil melalui socket lokal. Karena kita menjalankan dengan `sudo` (root, UID 0), OpenLDAP memberikan akses root penuh ke `cn=config` tanpa meminta kata sandi.
- `-H ldapi:///`: Menghubungkan ke OpenLDAP melalui socket domain Unix IPC (`/run/slapd/ldapi`), bukan melalui TCP.
- `-f db-config.ldif`: File input yang berisi modifikasi kita.

### Impor Skema Inti

Secara default, OpenLDAP hanya menyertakan skema inti dasar. Untuk menyimpan pengguna Linux, grup, dan alamat email, kita harus memuat tiga skema standar:

```bash
sudo ldapadd -Y EXTERNAL -H ldapi:/// -f /etc/ldap/schema/cosine.ldif
sudo ldapadd -Y EXTERNAL -H ldapi:/// -f /etc/ldap/schema/nis.ldif
sudo ldapadd -Y EXTERNAL -H ldapi:/// -f /etc/ldap/schema/inetorgperson.ldif
```

- `cosine.ldif`: Mendefinisikan atribut untuk entitas jaringan dan organisasi.
- `nis.ldif`: Mendefinisikan atribut POSIX RFC 2307 (`uidNumber`, `gidNumber`, `homeDirectory`, `loginShell`, `gecos`).
- `inetorgperson.ldif`: Mendefinisikan atribut pengguna enterprise (`mail`, `displayName`, `telephoneNumber`).

---

## 5. Langkah 4: Menulis dan Mengisi Tree Informasi Direktori Dasar (base.ldif)

Sekarang kita membangun fondasi DIT kita: entri domain root dan Unit Organisasi utama (`ou=people` dan `ou=groups`).

Buat `base.ldif`:

```bash
nano base.ldif
```

Masukkan struktur persis ini ke dalam file:

```ldif
dn: dc=nusantara,dc=id
objectClass: top
objectClass: dcObject
objectClass: organization
o: Nusantara Enterprise
dc: nusantara

dn: ou=people,dc=nusantara,dc=id
objectClass: top
objectClass: organizationalUnit
ou: people

dn: ou=groups,dc=nusantara,dc=id
objectClass: top
objectClass: organizationalUnit
ou: groups
```

### Pahami entri DIT dasar baris demi baris

- `dn: dc=nusantara,dc=id`: Node root tingkat atas yang cocok dengan `olcSuffix` kita.
- `objectClass: organization`: Kelas objek struktural yang memerlukan atribut nama organisasi `o: Nusantara Enterprise`.
- `objectClass: dcObject`: Memungkinkan penggunaan komponen domain `dc: nusantara` sebagai RDN.
- `dn: ou=people,dc=nusantara,dc=id`: Entri kontainer untuk semua akun pengguna individu.
- `dn: ou=groups,dc=nusantara,dc=id`: Entri kontainer untuk semua keanggotaan grup POSIX dan keamanan.
- `objectClass: organizationalUnit`: Kelas standar X.521 untuk subdivisi organisasi, yang memerlukan atribut penamaan `ou`.

Impor struktur dasar menggunakan otentikasi kata sandi sederhana sebagai `cn=admin`:

```bash
ldapadd -x -D "cn=admin,dc=nusantara,dc=id" -W -H ldap://127.0.0.1 -f base.ldif
```

- `-x`: Menggunakan otentikasi bind sederhana (cleartext/kata sandi), bukan SASL.
- `-D "cn=admin,dc=nusantara,dc=id"`: Menentukan Bind DN administratif.
- `-W`: Meminta kata sandi administrator secara interaktif (`AdminSecret2026!`).
- `-H ldap://127.0.0.1`: Menghubungkan ke slapd melalui socket loopback IPv4 lokal (port 389).
- Output yang diharapkan:
  ```
  adding new entry "dc=nusantara,dc=id"
  adding new entry "ou=people,dc=nusantara,dc=id"
  adding new entry "ou=groups,dc=nusantara,dc=id"
  ```

---

## 6. Langkah 5: Menyediakan Pengguna dan Grup Enterprise (users.ldif)

Sekarang sediakan grup POSIX enterprise (`sysadmins`) dan akun pengguna (`boaz`).

Pertama, buat hash kata sandi untuk pengguna:

```bash
slappasswd -s "UserPass2026!"
```

Buat `users.ldif`:

```bash
nano users.ldif
```

Masukkan konfigurasi ini ke dalam file (ganti `userPassword` dengan hash yang Anda hasilkan):

```ldif
dn: cn=sysadmins,ou=groups,dc=nusantara,dc=id
objectClass: top
objectClass: posixGroup
cn: sysadmins
gidNumber: 2001

dn: uid=boaz,ou=people,dc=nusantara,dc=id
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
objectClass: posixAccount
objectClass: shadowAccount
uid: boaz
cn: Boaz Nusantara
sn: Nusantara
mail: boaz@nusantara.id
uidNumber: 1001
gidNumber: 2001
homeDirectory: /home/boaz
loginShell: /bin/bash
userPassword: {SSHA}UserPassHash...
```

### Pahami entri pengguna baris demi baris

- `dn: uid=boaz,ou=people,dc=nusantara,dc=id`: DN unik global untuk entri pengguna ini.
- `objectClass: inetOrgPerson`: Kelas struktural yang mendefinisikan bidang identitas enterprise (`cn: Boaz Nusantara`, `sn: Nusantara`, `mail: boaz@nusantara.id`).
- `objectClass: posixAccount`: Kelas pembantu (auxiliary) yang menambahkan atribut POSIX Linux:
  - `uidNumber: 1001`: ID pengguna numerik unik yang digunakan oleh kernel Linux.
  - `gidNumber: 2001`: ID grup primer yang memetakan langsung ke `cn=sysadmins`.
  - `homeDirectory: /home/boaz`: Jalur direktori home pengguna.
  - `loginShell: /bin/bash`: Shell login interaktif default.
- `objectClass: shadowAccount`: Kelas pembantu yang mendukung penuaan kata sandi Linux dan pelacakan penguncian akun.

Impor entri pengguna dan grup:

```bash
ldapadd -x -D "cn=admin,dc=nusantara,dc=id" -W -H ldap://127.0.0.1 -f users.ldif
```

---

## 7. Langkah 6: Kueri dan Uji Otentikasi Direktori

### Uji Otentikasi Bind dengan ldapwhoami

Verifikasi bahwa pengguna yang disediakan dapat mengotentikasi dengan sukses:

```bash
ldapwhoami -x -D "uid=boaz,ou=people,dc=nusantara,dc=id" -W -H ldap://127.0.0.1
```

- Masukkan kata sandi `UserPass2026!`.
- Output yang diharapkan:
  ```
  dn:uid=boaz,ou=people,dc=nusantara,dc=id
  ```
- Jika otentikasi berhasil, `ldapwhoami` mencetak DN yang terikat dan keluar dengan kode balik 0.

### Kueri Atribut Pengguna dengan ldapsearch

Lakukan kueri pencarian dengan memfilter pengguna `boaz`:

```bash
ldapsearch -x -H ldap://127.0.0.1 -b "dc=nusantara,dc=id" "(uid=boaz)" mail uidNumber gidNumber loginShell
```

### Pahami parameter pencarian

- `ldapsearch`: Alat kueri direktori baris perintah.
- `-b "dc=nusantara,dc=id"`: Menentukan basis pencarian (search base). Pencarian mengevaluasi entri mulai dari node ini ke bawah.
- `"(uid=boaz)"`: Filter pencarian LDAP.
- `mail uidNumber gidNumber loginShell`: Daftar atribut eksplisit yang akan dikembalikan. Jika dihilangkan, semua atribut non-operasional akan dikembalikan.
- Output yang diharapkan:
  ```
  # boaz, people, nusantara.id
  dn: uid=boaz,ou=people,dc=nusantara,dc=id
  mail: boaz@nusantara.id
  uidNumber: 1001
  gidNumber: 2001
  loginShell: /bin/bash
  ```

Perhatikan bahwa `userPassword` **tidak** dikembalikan, membuktikan bahwa aturan ACL kita `by * none` secara aktif melindungi kredensial!

---

## 8. Langkah 7: Rusak, Diagnosis, Perbaiki (Break It, Diagnose It, Fix It)

### Skenario Kegagalan 1: Pelanggaran Kelas Objek (Kode Kesalahan 65) Karena Atribut Wajib Hilang

**Kesalahan yang Disuntikkan:**  
Seorang administrator mencoba menambahkan pengguna baru dengan `objectClass: posixAccount`, tetapi lupa menyertakan atribut wajib `homeDirectory`:

```ldif
dn: uid=alice,ou=people,dc=nusantara,dc=id
objectClass: top
objectClass: person
objectClass: inetOrgPerson
objectClass: posixAccount
uid: alice
cn: Alice Smith
sn: Smith
uidNumber: 1002
gidNumber: 2001
loginShell: /bin/bash
```

**Gejala yang Terlihat:**  
Perintah `ldapadd` langsung gagal:
```
ldap_add: Object class violation (65)
  additional info: attribute 'homeDirectory' must be provided for objectclass 'posixAccount'
```

**Prosedur Diagnostik:**  
Periksa definisi skema untuk mengidentifikasi atribut wajib (aturan `MUST`):
- `posixAccount` secara ketat mewajibkan: `cn`, `uid`, `uidNumber`, `gidNumber`, dan `homeDirectory`.

**Solusi:**  
Tambahkan `homeDirectory: /home/alice` ke entri LDIF dan jalankan kembali `ldapadd`.

---

### Skenario Kegagalan 2: Objek Tidak Ditemukan (Kode Kesalahan 32) Karena Kontainer Induk Hilang

**Kesalahan yang Disuntikkan:**  
Seorang administrator mencoba menambahkan entri di bawah unit organisasi yang tidak ada:

```ldif
dn: uid=temp,ou=contractors,dc=nusantara,dc=id
objectClass: top
objectClass: person
uid: temp
cn: Temp User
sn: User
```

**Gejala yang Terlihat:**  
```
ldap_add: No such object (32)
  matched DN: dc=nusantara,dc=id
```

**Prosedur Diagnostik:**  
Dalam struktur pohon hierarkis LDAP, **suatu entri tidak dapat ada tanpa entri induk langsung**. Output `matched DN: dc=nusantara,dc=id` menunjukkan bahwa `slapd` menelusuri pohon ke atas dan menemukan `dc=nusantara,dc=id`, tetapi `ou=contractors` tidak ada.

**Solusi:**  
Buat kontainer induk `ou=contractors,dc=nusantara,dc=id` terlebih dahulu, atau tempatkan pengguna di dalam kontainer yang ada `ou=people,dc=nusantara,dc=id`.

---

### Skenario Kegagalan 3: Kebocoran Kredensial Anonim Karena Urutan ACL Terbalik

**Kesalahan yang Disuntikkan:**  
Seorang administrator menambahkan `olcAccess: {0}to * by * read` di bagian atas daftar ACL sebelum aturan `to attrs=userPassword`.

**Gejala yang Terlihat:**  
Menjalankan pencarian anonim akan membuang string kata sandi yang di-hash ke klien yang tidak terotentikasi:

```bash
ldapsearch -x -H ldap://127.0.0.1 -b "dc=nusantara,dc=id" "(uid=boaz)" userPassword
```

Output:
```
userPassword:: e1NTSEF9NUZoOG4ydjkuLi4=
```

**Prosedur Diagnostik:**  
OpenLDAP mengevaluasi aturan ACL secara berurutan dari indeks `{0}` ke bawah. Karena aturan `to * by * read` cocok lebih dulu, slapd tidak pernah mencapai aturan perlindungan kata sandi.

**Solusi:**  
Pulihkan urutan ACL yang ketat: `to attrs=userPassword` harus selalu menjadi aturan `{0}`, diikuti oleh aturan atribut spesifik, dengan `to *` sebagai aturan terakhir di bagian bawah.

---

## 9. Langkah 8: Tantangan Praktis Rekayasa (Practical Engineering Challenge)

Untuk membuktikan penguasaan rekayasa direktori OpenLDAP:

1. **Sediakan Grup dan Pengguna Enterprise Kedua:**
   - DN Grup: `cn=developers,ou=groups,dc=nusantara,dc=id` dengan `gidNumber: 2002`.
   - DN Pengguna: `uid=citra,ou=people,dc=nusantara,dc=id`.
   - Atribut Pengguna: `cn: Citra Nusantara`, `sn: Nusantara`, `mail: citra@nusantara.id`, `uidNumber: 1002`, `gidNumber: 2002`, `homeDirectory: /home/citra`, `loginShell: /bin/bash`.
2. **Kriteria Verifikasi:**
   - Pengguna berhasil mengotentikasi melalui `ldapwhoami -x -D "uid=citra,ou=people,dc=nusantara,dc=id" -W`.
   - `ldapsearch -x -b "ou=people,dc=nusantara,dc=id" "(mail=citra@nusantara.id)"` mengembalikan entri lengkap dengan kode keluar 0.
   - Kueri anonim tidak dapat membaca atribut `userPassword` milik `citra`.
