---
i18n:
  source: laboratories/experiments/lab-06-pki-openssl-ca-and-tls.md
  source_hash: 30bec545dbbb
  status: translated
---

# Lab 06: Infrastruktur Kunci Publik (OpenSSL CA) dan TLS 1.3

## 1. Tujuan

Membangun Infrastruktur Kunci Publik dua tingkat (Root CA offline → CA Menengah) menggunakan `openssl`; menerbitkan sertifikat daun X.509v3 dengan Nama Alternatif Subjek (SAN) dan `ExtendedKeyUsage`; menghasilkan Daftar Pencabutan Sertifikat (CRL) dan menjalankan responder OCSP; instal Root CA ke dalam penyimpanan kepercayaan OS; verifikasi jabat tangan TLS 1.3 dengan `openssl s_client` dan `curl`; dan mendiagnosis ketidakcocokan SAN yang disengaja dan kesalahan rantai tidak lengkap.

---

## 2. Pengetahuan yang Dibutuhkan

- Kriptografi asimetris (pasangan kunci RSA/ECDSA, tanda tangan digital, SHA-256)
- Ekstensi X.509v3 (`basicConstraints`, `keyUsage`, `extendedKeyUsage`, `subjectAltName`, `crlDistributionPoints`, `authorityInfoAccess`)
- Jabat tangan TLS 1.3, validasi rantai sertifikat, dan pencabutan (CRL / OCSP)

---

## 3. Prasyarat

- Menyelesaikan [Pengaturan Lingkungan Lab](../environment/lab-environment-setup.md)
- VM atau host Linux dengan `openssl` (>= 1.1.1 / 3.x), `curl`, `ca-certificates`
- Hak istimewa Root / `sudo` (untuk instalasi toko kepercayaan)

---

## 4. Lingkungan

- **Platform**: VM Linux Tunggal (`lab-06-pki`)
- **Ruang Kerja**: `/var/tmp/sea-pki/`
- **Uji Server TLS**: `openssl s_server` mendengarkan di `127.0.0.1:8443`
- **Uji Responder OCSP**: `openssl ocsp` mendengarkan di `127.0.0.1:8888`

---

## 5. Topologi Jaringan dan Sistem

```mermaid
flowchart TB
    RootCA["Offline Root CA\nSEA Root CA\n(ECDSA P-256, Self-Signed, pathlen:1)"] -->|Signs| IntCA["Intermediate CA\nSEA Intermediate CA\n(ECDSA P-256, CA:TRUE, pathlen:0)"]
    IntCA -->|Signs| Leaf["Leaf Server Certificate\napp.sea.lab (SAN: DNS:app.sea.lab, IP:127.0.0.1)"]
    IntCA -->|Signs| CRL["CRL (intermediate.crl.pem)\n& OCSP Responder"]
    Client["TLS Client (curl / openssl s_client)"] -->|TLS 1.3 :8443| Server["openssl s_server\n(Leaf + Intermediate Chain)"]
    Client -->|Trusts| TrustStore["OS Trust Store\n(Root CA only)"]
```


---

## 6. Rencana Pengalamatan dan Penamaan IP

| Entitas | Nama Umum (`CN`) | SAN / Penggunaan Kunci | Titik akhir |
| :--- | :--- | :--- | :--- |
| Akar CA | `SEA Root CA` | `CA:TRUE`, `keyCertSign, cRLSign` | Luring |
| CA Menengah | `SEA Intermediate CA` | `CA:TRUE, pathlen:0`, `keyCertSign, cRLSign` | `/var/tmp/sea-pki/intermediate` |
| Server Daun | `app.sea.lab` | `DNS:app.sea.lab`, `IP:127.0.0.1`, `serverAuth` | `127.0.0.1:8443` |
| Responden OCSP | `ocsp.sea.lab` | `OCSPSigning` | `http://127.0.0.1:8888` |

---

## 7. Status Sistem Awal

1.`/var/tmp/sea-pki` tidak ada.
2. `app.sea.lab` belum dipetakan di `/etc/hosts` dan `SEA Root CA` belum ada di penyimpanan kepercayaan sistem.

---

## 8. Tugas Implementasi

### Tugas 1: Inisialisasi Struktur Direktori dan Konfigurasi OpenSSL CA

```bash
mkdir -p /var/tmp/sea-pki/{root,intermediate}/{certs,crl,newcerts,private}
chmod 700 /var/tmp/sea-pki/{root,intermediate}/private
touch /var/tmp/sea-pki/root/index.txt /var/tmp/sea-pki/intermediate/index.txt
echo 1000 > /var/tmp/sea-pki/root/serial
echo 2000 > /var/tmp/sea-pki/intermediate/serial
echo 1000 > /var/tmp/sea-pki/intermediate/crlnumber
```


Buat `/var/tmp/sea-pki/root/openssl.cnf`:

```ini
[ ca ]
default_ca = CA_default

[ CA_default ]
dir               = /var/tmp/sea-pki/root
certs             = $dir/certs
crl_dir           = $dir/crl
new_certs_dir     = $dir/newcerts
database          = $dir/index.txt
serial            = $dir/serial
private_key       = $dir/private/root.key.pem
certificate       = $dir/certs/root.cert.pem
default_md        = sha256
preserve          = no
policy            = policy_strict
default_days      = 3650

[ policy_strict ]
countryName             = optional
organizationName        = match
commonName              = supplied

[ req ]
default_md          = sha256
prompt              = no
distinguished_name  = req_dn
x509_extensions     = v3_ca

[ req_dn ]
O  = Systems Engineering Academy
CN = SEA Root CA

[ v3_ca ]
subjectKeyIdentifier   = hash
authorityKeyIdentifier = keyid:always,issuer
basicConstraints       = critical, CA:TRUE, pathlen:1
keyUsage               = critical, digitalSignature, cRLSign, keyCertSign

[ v3_intermediate_ca ]
subjectKeyIdentifier   = hash
authorityKeyIdentifier = keyid:always,issuer
basicConstraints       = critical, CA:TRUE, pathlen:0
keyUsage               = critical, digitalSignature, cRLSign, keyCertSign
```


Buat `/var/tmp/sea-pki/intermediate/openssl.cnf`:

```ini
[ ca ]
default_ca = CA_default

[ CA_default ]
dir               = /var/tmp/sea-pki/intermediate
certs             = $dir/certs
crl_dir           = $dir/crl
new_certs_dir     = $dir/newcerts
database          = $dir/index.txt
serial            = $dir/serial
crlnumber         = $dir/crlnumber
private_key       = $dir/private/intermediate.key.pem
certificate       = $dir/certs/intermediate.cert.pem
default_md        = sha256
default_crl_days  = 30
default_days      = 365
copy_extensions   = copy
policy            = policy_loose

[ policy_loose ]
countryName             = optional
organizationName        = optional
commonName              = supplied

[ req ]
default_md          = sha256
prompt              = no
distinguished_name  = req_dn

[ req_dn ]
O  = Systems Engineering Academy
CN = SEA Intermediate CA

[ server_cert ]
basicConstraints       = CA:FALSE
subjectKeyIdentifier   = hash
authorityKeyIdentifier = keyid,issuer:always
keyUsage               = critical, digitalSignature, keyEncipherment
extendedKeyUsage       = serverAuth
authorityInfoAccess    = OCSP;URI:http://127.0.0.1:8888

[ ocsp_cert ]
basicConstraints       = CA:FALSE
subjectKeyIdentifier   = hash
authorityKeyIdentifier = keyid,issuer
keyUsage               = critical, digitalSignature
extendedKeyUsage       = critical, OCSPSigning
```


### Tugas 2: Menghasilkan CA Root dan CA Menengah

```bash
# 1. Root CA (ECDSA P-256)
openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:prime256v1 \
  -out /var/tmp/sea-pki/root/private/root.key.pem
openssl req -config /var/tmp/sea-pki/root/openssl.cnf \
  -key /var/tmp/sea-pki/root/private/root.key.pem \
  -new -x509 -days 3650 -extensions v3_ca \
  -out /var/tmp/sea-pki/root/certs/root.cert.pem

# 2. Intermediate CA CSR & Root Signature
openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:prime256v1 \
  -out /var/tmp/sea-pki/intermediate/private/intermediate.key.pem
openssl req -config /var/tmp/sea-pki/intermediate/openssl.cnf \
  -new -key /var/tmp/sea-pki/intermediate/private/intermediate.key.pem \
  -out /var/tmp/sea-pki/intermediate/intermediate.csr.pem

openssl ca -batch -config /var/tmp/sea-pki/root/openssl.cnf \
  -extensions v3_intermediate_ca -days 1825 \
  -in /var/tmp/sea-pki/intermediate/intermediate.csr.pem \
  -out /var/tmp/sea-pki/intermediate/certs/intermediate.cert.pem
```


### Tugas 3: Menerbitkan Sertifikat Server Daun dengan Sertifikat Responden SAN dan OCSP

```bash
# 1. Leaf server key & CSR with SAN
openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:prime256v1 \
  -out /var/tmp/sea-pki/intermediate/private/app.sea.lab.key.pem

openssl req -new -sha256 \
  -key /var/tmp/sea-pki/intermediate/private/app.sea.lab.key.pem \
  -subj "/O=Systems Engineering Academy/CN=app.sea.lab" \
  -addext "subjectAltName=DNS:app.sea.lab,IP:127.0.0.1" \
  -out /var/tmp/sea-pki/intermediate/app.sea.lab.csr.pem

openssl ca -batch -config /var/tmp/sea-pki/intermediate/openssl.cnf \
  -extensions server_cert -days 365 \
  -in /var/tmp/sea-pki/intermediate/app.sea.lab.csr.pem \
  -out /var/tmp/sea-pki/intermediate/certs/app.sea.lab.cert.pem

# 2. Build fullchain (leaf + intermediate)
cat /var/tmp/sea-pki/intermediate/certs/app.sea.lab.cert.pem \
    /var/tmp/sea-pki/intermediate/certs/intermediate.cert.pem \
    > /var/tmp/sea-pki/intermediate/certs/app.sea.lab.fullchain.pem

# 3. OCSP Responder certificate
openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:prime256v1 \
  -out /var/tmp/sea-pki/intermediate/private/ocsp.key.pem
openssl req -new -sha256 \
  -key /var/tmp/sea-pki/intermediate/private/ocsp.key.pem \
  -subj "/O=Systems Engineering Academy/CN=ocsp.sea.lab" \
  -out /var/tmp/sea-pki/intermediate/ocsp.csr.pem
openssl ca -batch -config /var/tmp/sea-pki/intermediate/openssl.cnf \
  -extensions ocsp_cert -days 365 \
  -in /var/tmp/sea-pki/intermediate/ocsp.csr.pem \
  -out /var/tmp/sea-pki/intermediate/certs/ocsp.cert.pem
```


### Tugas 4: Instal Root CA ke OS Trust Store & Mulai TLS 1.3 Server

```bash
# Map app.sea.lab locally
echo "127.0.0.1 app.sea.lab" | sudo tee -a /etc/hosts

# Debian/Ubuntu trust store
if [ -d /usr/local/share/ca-certificates ]; then
  sudo cp /var/tmp/sea-pki/root/certs/root.cert.pem /usr/local/share/ca-certificates/sea-root-ca.crt
  sudo update-ca-certificates
# RHEL/Rocky trust store
elif [ -d /etc/pki/ca-trust/source/anchors ]; then
  sudo cp /var/tmp/sea-pki/root/certs/root.cert.pem /etc/pki/ca-trust/source/anchors/sea-root-ca.crt
  sudo update-ca-trust extract
fi

# Start TLS 1.3 test server (in background)
openssl s_server -accept 127.0.0.1:8443 \
  -cert /var/tmp/sea-pki/intermediate/certs/app.sea.lab.fullchain.pem \
  -key /var/tmp/sea-pki/intermediate/private/app.sea.lab.key.pem \
  -tls1_3 -WWW >/tmp/sea-tls.log 2>&1 &
```


---

## 9. Perilaku yang Diharapkan

1. `openssl verify -CAfile root.cert.pem -untrusted intermediate.cert.pem app.sea.lab.cert.pem` mengembalikan `OK`.
2. `curl -v https://app.sea.lab:8443/` menyelesaikan jabat tangan TLS 1.3 menggunakan penyimpanan kepercayaan sistem tanpa `-k`.
3. Mencabut sertifikat akan memperbarui `index.txt` (`R`), memperbarui CRL, dan menyebabkan responden OCSP melaporkan `Cert Status: revoked`.

---

## 10. Prosedur Verifikasi

```bash
# 1. Offline chain verification
openssl verify \
  -CAfile /var/tmp/sea-pki/root/certs/root.cert.pem \
  -untrusted /var/tmp/sea-pki/intermediate/certs/intermediate.cert.pem \
  /var/tmp/sea-pki/intermediate/certs/app.sea.lab.cert.pem

# 2. Inspect SANs and extensions
openssl x509 -in /var/tmp/sea-pki/intermediate/certs/app.sea.lab.cert.pem -noout -text | grep -A3 "Subject Alternative Name"

# 3. Live TLS 1.3 handshake verification
echo | openssl s_client -connect 127.0.0.1:8443 -servername app.sea.lab -tls1_3 2>/dev/null | grep -E 'Protocol|Cipher|Verify return code'
# Expected: Verify return code: 0 (ok)

curl -sI https://app.sea.lab:8443/ | head -n 3

# 4. CRL and OCSP verification
openssl ca -config /var/tmp/sea-pki/intermediate/openssl.cnf -gencrl \
  -out /var/tmp/sea-pki/intermediate/crl/intermediate.crl.pem
openssl crl -in /var/tmp/sea-pki/intermediate/crl/intermediate.crl.pem -noout -text | head -n 10

# Start OCSP responder and query status
openssl ocsp -port 127.0.0.1:8888 \
  -index /var/tmp/sea-pki/intermediate/index.txt \
  -CA /var/tmp/sea-pki/intermediate/certs/intermediate.cert.pem \
  -rkey /var/tmp/sea-pki/intermediate/private/ocsp.key.pem \
  -rsigner /var/tmp/sea-pki/intermediate/certs/ocsp.cert.pem \
  -nrequest 1 >/tmp/sea-ocsp.log 2>&1 &

openssl ocsp -CAfile /var/tmp/sea-pki/root/certs/root.cert.pem \
  -issuer /var/tmp/sea-pki/intermediate/certs/intermediate.cert.pem \
  -cert /var/tmp/sea-pki/intermediate/certs/app.sea.lab.cert.pem \
  -url http://127.0.0.1:8888 \
  -VAfile /var/tmp/sea-pki/intermediate/certs/ocsp.cert.pem
```


---

## 11. Skenario Kegagalan yang Disengaja

### Skenario Kegagalan A: Rantai Sertifikat Tidak Lengkap (Perantara Hilang)

1. Mulai ulang `openssl s_server` yang menyajikan **hanya** `app.sea.lab.cert.pem` (bukan `app.sea.lab.fullchain.pem`).
2. Jalankan `openssl s_client -connect 127.0.0.1:8443 -servername app.sea.lab` dan `curl https://app.sea.lab:8443/`.
3. **Gejala**: `Verify return code: 21 (unable to verify the first certificate)` dan `curl: (60) SSL certificate problem: unable to get local issuer certificate`. Klien memercayai CA Root, bukan CA Perantara secara langsung, sehingga server harus mengirimkan perantara dalam pesan TLS `Certificate`.

### Skenario Kegagalan B: Nama Host / SAN Tidak Cocok

1. Hubungkan menggunakan `https://localhost:8443/` (dimana `localhost` **tidak** di `subjectAltName=DNS:app.sea.lab,IP:127.0.0.1`).
2. **Gejala**: `curl: (60) SSL: no alternative certificate subject name matches target host name 'localhost'`. Klien TLS modern mengabaikan `CN` dan memvalidasi secara ketat terhadap `SAN`.

---

## 12. Pemecahan masalah

1. **Kedalaman rantai & keterkaitan penerbit**: `openssl s_client -showcerts -connect 127.0.0.1:8443 -servername app.sea.lab </dev/null` — verifikasi penerbit `depth=0` (daun) cocok dengan subjek `depth=1` (perantara), dan penerbit `depth=1` cocok dengan Root CA yang tepercaya.
2. **Percayai penyegaran toko**: Konfirmasikan file Root CA diakhiri dengan `.crt` (Debian/Ubuntu `update-ca-certificates` mengabaikan ekstensi `.pem`!) dan ada di `/etc/ssl/certs/ca-certificates.crt` (Debian) atau `/etc/pki/tls/certs/ca-bundle.crt` (RHEL).
3. **Tes pencabutan**: Cabut `app.sea.lab.cert.pem` dengan `openssl ca -config /var/tmp/sea-pki/intermediate/openssl.cnf -revoke ...`, buat ulang CRL, dan verifikasi `openssl verify -crl_check -CRLfile ...` gagal dengan `certificate revoked`.

---

## 13. Bersihkan dan Reset

```bash
pkill -f "openssl s_server" || true
pkill -f "openssl ocsp" || true
sudo sed -i '/127\.0\.0\.1 app\.sea\.lab/d' /etc/hosts

if [ -f /usr/local/share/ca-certificates/sea-root-ca.crt ]; then
  sudo rm -f /usr/local/share/ca-certificates/sea-root-ca.crt
  sudo update-ca-certificates --fresh
elif [ -f /etc/pki/ca-trust/source/anchors/sea-root-ca.crt ]; then
  sudo rm -f /etc/pki/ca-trust/source/anchors/sea-root-ca.crt
  sudo update-ca-trust extract
fi

rm -rf /var/tmp/sea-pki /tmp/sea-tls.log /tmp/sea-ocsp.log
```


---

## 14. Tantangan Penyuluhan

1. **Mutual TLS (mTLS)**: Terbitkan sertifikat klien dengan `extendedKeyUsage = clientAuth`, mulai `openssl s_server` dengan `-Verify 2 -CAfile root_and_int.pem`, dan autentikasi dengan `curl --cert client.pem --key client.key https://app.sea.lab:8443/`.
2. **RSA vs. ECDSA & Cipher Suites**: Terbitkan ulang kunci daun menggunakan `RSA 2048` dan periksa rangkaian cipher TLS 1.3 yang dinegosiasikan (`TLS_AES_256_GCM_SHA384` vs `TLS_CHACHA20_POLY1305_SHA256`).
3. **ACME / Certbot Otomatis**: Siapkan server ACME `step-ca` atau `pebble` lokal dan otomatiskan penerbitan dan pembaruan sertifikat melalui `certbot`.
