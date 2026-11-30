#!/usr/bin/env python3
"""SEA bilingual (en/id) tooling.

Source of truth: English files under the repository (exposed through docs/).
Indonesian translations live in i18n/id/<same relative path>.

Commands:
  stage  Build build/docs-id (translations + status stubs) and build/mkdocs.id.yml
  audit  Write curriculum/translation-audit.md and print a summary
         (--check exits non-zero on divergence in *translated* pages)
"""
import hashlib
import re
import shutil
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
TRANS = ROOT / "i18n" / "id"
BUILD = ROOT / "build"
STAGE = BUILD / "docs-id"
SITE = "https://zesakain.github.io/ENGINEERING/"

FM = re.compile(r"\A---\n(.*?)\n---\n", re.S)
FENCE = re.compile(r"^(```+|~~~+)[^\n]*\n(.*?)^\1\s*$", re.S | re.M)
INLINE = re.compile(r"(?<!`)`([^`\n]+)`(?!`)")

NAV_TRANSLATIONS = {
    # Top-level tabs
    "Home": "Beranda",
    "Start Here": "Mulai Di Sini",
    "Start Here (Beginner Path)": "Mulai Di Sini",
    "Curriculum": "Kurikulum",
    "Curriculum Architecture": "Kurikulum",
    "Subjects": "Mata Pelajaran",
    "Laboratories": "Laboratorium",
    "Projects": "Proyek",
    "Assessments": "Asesmen",
    "References": "Referensi",
    "Contributing": "Kontribusi",
    "LKS 2026": "LKS 2026",
    "LKS 2026 Learning Path": "LKS 2026",

    # Start Here / Foundation
    "Orientation: Zero to Engineer": "Orientasi: Zero to Engineer",
    "Diagnostic Entry Assessment": "Penilaian Diagnostik Awal",
    "Stage 0: Digital & Computer Literacy": "Tahap 0: Literasi Digital & Komputer",
    "Stage 1: Computing Foundations": "Tahap 1: Fondasi Komputasi",
    "Stage 2: OS & Linux Entry": "Tahap 2: Sistem Operasi & Linux",
    "Stage 3: Computational Thinking & Programming": "Tahap 3: Pemikiran Komputasi & Kode",
    "Stage 4: Networking Foundations": "Tahap 4: Landasan Jaringan",
    "Stages 5–9: Engineering Bridge & Mastery": "Tahap 5–9: Jembatan Rekayasa & Penguasaan",
    "Progressive Labs (Levels 1–10)": "Lab Progresif (Level 1–10)",
    "Progressive Technical Glossary": "Glosarium Teknis Progresif",
    "Bilingual Technical Glossary (EN/ID)": "Glosarium Teknis Bilingual (EN/ID)",

    # Curriculum Architecture
    "Vision & Scope": "Visi & Cakupan",
    "Master Curriculum Map": "Peta Kurikulum Utama",
    "Learning Methodology": "Metodologi Pembelajaran",
    "Dependency Graph": "Grafik Ketergantungan",
    "Learning Roadmap": "Peta Jalan Pembelajaran",
    "Competency Matrix": "Matriks Kompetensi",
    "Assessment Framework": "Kerangka Penilaian",
    "Subject Status & QA Tracker": "Status Pelajaran & Pelacak QA",
    "Translation Workflow": "Alur Kerja Penerjemahan",
    "Translation Audit": "Audit Terjemahan",
    "Soulful Transformation Ledger": "Buku Besar Transformasi Pembelajaran",

    # Subjects Subdomains & Lessons
    "A. Computer Science & Systems": "A. Ilmu Komputer & Sistem",
    "A1. Computer Architecture & Hardware": "A1. Arsitektur Komputer & Perangkat Keras",
    "A2. Operating Systems": "A2. Sistem Operasi",
    "A3. C, Compilation & ELF": "A3. C, Kompilasi & Format ELF",

    "B. Linux Fundamentals & Internals": "B. Fundamental & Internal Linux",
    "B1. Linux Architecture & Shell": "B1. Arsitektur Linux & Shell",
    "B2. Kernel Interfaces & Processes": "B2. Antarmuka Kernel & Proses",
    "B3. Permissions, Capabilities & Identity": "B3. Izin, Kapabilitas & Identitas",
    "B4. Boot, systemd & Isolation": "B4. Boot, systemd & Isolasi",

    "C. Linux Systems Administration": "C. Administrasi Sistem Linux",
    "C1. Provisioning, Users & Networking": "C1. Provisi, Pengguna & Jaringan",
    "C2. Storage, Backup & Performance": "C2. Storage, Backup & Performa",

    "D. Network Engineering": "D. Rekayasa Jaringan",
    "D1. Physical, Link & Ethernet": "D1. Lapisan Fisik, Link & Ethernet",
    "D2. IP Addressing & Subnetting": "D2. Pengalamatan IP & Subnetting",
    "D3. Transport, Sockets & Analysis": "D3. Transport, Socket & Analisis",
    "D4. Routing & Network Namespaces": "D4. Routing & Network Namespace",
    "D5. VLANs, VPNs & Dynamic Routing": "D5. VLAN, VPN & Routing Dinamis",

    "E. Linux Firewall & Packet Processing": "E. Firewall Linux & Pemrosesan Paket",
    "E1. Netfilter & Conntrack": "E1. Netfilter & Conntrack",
    "E2. nftables & iptables": "E2. nftables & iptables",
    "E3. NAT, Segmentation & Architecture": "E3. NAT, Segmentasi & Arsitektur",

    "F. Network & Infrastructure Services": "F. Layanan Jaringan & Infrastruktur",
    "F1. DNS & BIND9": "F1. DNS & BIND9",
    "F2. DHCP & Time Synchronization": "F2. DHCP & Sinkronisasi Waktu",
    "F3. Cryptography Foundations": "F3. Fondasi Kriptografi",
    "F4. PKI, X.509 & TLS": "F4. PKI, X.509 & TLS",
    "F5. LDAP, OpenLDAP & Identity": "F5. LDAP, OpenLDAP & Identitas",
    "F6. Mail Infrastructure": "F6. Infrastruktur Email",
    "F7. Web, Nginx & HAProxy": "F7. Web, Nginx & HAProxy",

    "G. Automation & IaC": "G. Otomasi & IaC",
    "G1. Bash & Text Processing": "G1. Bash & Pemrosesan Teks",
    "G2. Ansible & Config Management": "G2. Ansible & Manajemen Konfigurasi",
    "G3. IaC, Terraform & Secrets": "G3. IaC, Terraform & Secrets",

    "H. Virtualization & Containers": "H. Virtualisasi & Kontainer",
    "H1. KVM, QEMU & libvirt": "H1. KVM, QEMU & libvirt",
    "H2. OCI Containers, Podman & Docker": "H2. Kontainer OCI, Podman & Docker",
    "H3. Kubernetes Foundations": "H3. Fondasi Kubernetes",

    "I. Storage & Databases": "I. Storage & Basis Data",
    "I1. Enterprise Storage": "I1. Storage Enterprise",
    "I2. Database Systems": "I2. Sistem Basis Data",

    "J. Security Engineering": "J. Rekayasa Keamanan",
    "J1. Security Architecture & Hardening": "J1. Arsitektur Keamanan & Pengerasan",
    "J2. Auditing, IDS & Incident Response": "J2. Audit, IDS & Respons Insiden",

    "K. Observability & Reliability": "K. Observabilitas & Keandalan",
    "K1. Observability, Prometheus & Grafana": "K1. Observabilitas, Prometheus & Grafana",
    "K2. Performance, SRE & Disaster Recovery": "K2. Performa, SRE & Pemulihan Bencana",

    "L. Distributed Systems & Cloud": "L. Sistem Terdistribusi & Cloud",
    "L1. Distributed Systems & Consensus": "L1. Sistem Terdistribusi & Konsensus",
    "L2. Cloud & Hybrid Infrastructure": "L2. Cloud & Infrastruktur Hibrida",

    "M. Version Control & Engineering Ops": "M. Version Control & Operasi Rekayasa",
    "M1. Git, CI/CD & Engineering Ops": "M1. Git, CI/CD & Operasi Rekayasa",

    # Laboratories
    "Environment Setup": "Setup Lingkungan Lab",
    "Lab 01: Linux Internals & systemd": "Lab 01: Internal Linux & systemd",
    "Lab 02: LVM, RAID & Storage Recovery": "Lab 02: LVM, RAID & Pemulihan Storage",
    "Lab 03: Network Namespaces, Routing & VLANs": "Lab 03: Network Namespace, Routing & VLAN",
    "Lab 04: nftables NAT & Segmentation": "Lab 04: nftables NAT & Segmentasi",
    "Lab 05: BIND9 Authoritative & Recursive DNS": "Lab 05: BIND9 Otoritatif & Rekursif DNS",
    "Lab 06: PKI, OpenSSL CA & TLS": "Lab 06: PKI, OpenSSL CA & TLS",
    "Lab 07: OpenLDAP, SSSD & Directory Auth": "Lab 07: OpenLDAP, SSSD & Autentikasi Direktori",
    "Lab 08: Postfix, Dovecot & Mail Stack": "Lab 08: Postfix, Dovecot & Mail Stack",
    "Lab 09: Nginx & HAProxy Load Balancing": "Lab 09: Nginx & HAProxy Load Balancing",
    "Lab 10: Ansible Idempotent Automation": "Lab 10: Otomasi Idempoten Ansible",
    "Lab 11: Prometheus & Grafana Observability": "Lab 11: Observabilitas Prometheus & Grafana",
    "Fault-Injection Catalog": "Katalog Fault-Injection",

    # Projects
    "Project 01: Linux Foundation": "Proyek 01: Fondasi Linux",
    "Project 02: Enterprise Network": "Proyek 02: Jaringan Enterprise",
    "Project 03: DNS & Identity": "Proyek 03: DNS & Identitas",
    "Project 04: Secure Mail": "Proyek 04: Sistem Mail Aman",
    "Project 05: Web & Load Balancing": "Proyek 05: Web & Load Balancing",
    "Project 06: Infrastructure Automation": "Proyek 06: Otomasi Infrastruktur",
    "Project 07: Secure & Observable Infra": "Proyek 07: Infrastruktur Aman & Teramati",
    "Project 08: HA & Distributed Infra": "Proyek 08: Infrastruktur HA & Terdistribusi",
    "Capstone: Independent Engineering (LKS 2026)": "Capstone: Independent Engineering (LKS 2026)",

    # Assessments
    "Levels 1–2: Foundational & Operational": "Level 1–2: Fondasi & Operasional",
    "Level 3: Professional Administration": "Level 3: Administrasi Profesional",
    "Level 4: Advanced Engineering": "Level 4: Rekayasa Tingkat Lanjut",
    "Level 5: Independent Engineering": "Level 5: Rekayasa Mandiri",

    # References
    "Official Documentation": "Dokumentasi Resmi",
    "RFC Index": "Indeks RFC",
    "Standards Index": "Indeks Standar",

    # LKS 2026
    "Overview": "Ikhtisar",
    "Proxmox Lab": "Arsitektur Lab Proxmox VE",
    "Milestones 00–17": "Milestones 00–17",
    "M00: Proxmox & Virtual Infrastructure": "M00: Proxmox & Infrastruktur Virtual",
    "M01: Linux Systems Foundation": "M01: Fondasi Sistem Linux",
    "M02: Network Fundamentals": "M02: Fundamental Jaringan",
    "M03: Topology & Routing": "M03: Topologi & Routing",
    "M04: DNS & BIND9": "M04: DNS & BIND9",
    "M05: LDAP & Identity": "M05: LDAP & Identitas",
    "M06: PKI & OpenSSL": "M06: PKI & OpenSSL",
    "M07: Nginx Backend": "M07: Nginx Backend",
    "M08: HAProxy Load Balancing": "M08: HAProxy Load Balancing",
    "M09: Firewall & nftables": "M09: Firewall & nftables",
    "M10: OpenVPN": "M10: OpenVPN",
    "M11: Mail & Postfix": "M11: Mail & Postfix",
    "M12: IMAP, Dovecot & LDAP": "M12: IMAP, Dovecot & LDAP",
    "M13: Roundcube Webmail": "M13: Roundcube Webmail",
    "M14: Ansible Automation": "M14: Otomasi Ansible",
    "M15: Client Integration": "M15: Integrasi Client",
    "M16: Full Integration": "M16: Integrasi Sistem Penuh",
    "M17: Failure Engineering": "M17: Failure Engineering",
    "Module A Independent Guide": "Modul A: Panduan Mandiri",
    "Requirement Traceability": "Ketertelusuran Persyaratan",
    "Final Assessment": "Penilaian Akhir & Ujian",
    "Troubleshooting Index": "Indeks Pemecahan Masalah",
}


def en_files():
    out = []
    for p in sorted(DOCS.rglob("*")):
        pass
    import os
    for dp, _, fns in os.walk(DOCS, followlinks=True):
        for f in fns:
            if f.endswith(".md"):
                out.append(Path(dp, f).relative_to(DOCS).as_posix())
    return sorted(set(out))


def split_fm(text):
    m = FM.match(text)
    if not m:
        return {}, text
    return (yaml.safe_load(m.group(1)) or {}), text[m.end():]


def src_hash(rel):
    return hashlib.sha256((DOCS / rel).read_bytes()).hexdigest()[:12]


def h1(body, default):
    for line in body.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return default


def code_blocks(body):
    return [m.group(2).strip() for m in FENCE.finditer(body)]


def inline_spans(body):
    body = FENCE.sub("", body)
    return set(INLINE.findall(body))


def classify(rel):
    """-> (status, details list)"""
    en_text = (DOCS / rel).read_text(encoding="utf-8")
    en_meta, en_body = split_fm(en_text)
    if en_meta.get("i18n_shared"):
        return "shared", []
    t = TRANS / rel
    if not t.exists():
        return "missing", []
    meta, body = split_fm(t.read_text(encoding="utf-8"))
    i18n = (meta.get("i18n") or {})
    issues = []
    status = "translated"
    if i18n.get("source_hash") != src_hash(rel):
        status = "outdated"
        issues.append("source changed since translation (hash mismatch)")
    if code_blocks(en_body) != code_blocks(body):
        issues.append("fenced code/config/diagram blocks differ from English")
    missing = inline_spans(en_body) - inline_spans(body)
    if missing:
        issues.append("inline technical spans missing: " + ", ".join(sorted(missing)[:6]))
    h2e = len(re.findall(r"^## ", en_body, re.M))
    h2i = len(re.findall(r"^## ", body, re.M))
    if h2e != h2i:
        issues.append(f"H2 sections differ (en={h2e}, id={h2i})")
    for pat, name in ((r"^### Question", "assessment questions"), (r"^\s*- \[ \]", "answer options"),
                      (r"^\|", "table rows")):
        a = len(re.findall(pat, en_body, re.M))
        b = len(re.findall(pat, body, re.M))
        if a != b:
            issues.append(f"{name} differ (en={a}, id={b})")
    return status, issues


def stub(rel, title):
    en_url = SITE + (rel[:-3] + "/" if not rel.endswith("README.md") else "")
    if rel.endswith("/index.md") or rel == "index.md":
        en_url = SITE + rel[: -len("index.md")]
    return f"""---
i18n:
  source: {rel}
  source_hash: {src_hash(rel)}
  status: missing
---

# {title}

!!! warning "Status terjemahan: BELUM TERSEDIA / Translation status: NOT YET AVAILABLE"
    **Bahasa Indonesia:** Pelajaran ini belum diterjemahkan ke Bahasa Indonesia.
    Halaman ini sengaja tidak menampilkan konten lain. Materi lengkap (setara secara teknis)
    tersedia dalam bahasa Inggris: [{title}]({en_url}).

    **English:** This lesson has not been translated into Bahasa Indonesia yet. The authoritative
    English lesson is available here: [{title}]({en_url}).
"""


def outdated_banner(rel):
    return ('!!! warning "Terjemahan mungkin usang / Translation may be outdated"\n'
            "    Versi bahasa Inggris telah berubah setelah halaman ini diterjemahkan. "
            "Rujuk versi Inggris sebagai sumber utama.\n\n")


def nav_convert(nav, titles):
    def conv(item):
        if isinstance(item, str):
            return item
        if isinstance(item, dict):
            (k, v), = item.items()
            trans_k = NAV_TRANSLATIONS.get(k, k)
            if isinstance(v, str):
                return {trans_k: v}
            return {trans_k: [conv(x) for x in v]}
        return item
    return [conv(x) for x in nav]


class L(yaml.SafeLoader):
    pass


L.add_multi_constructor("tag:yaml.org,2002:python/", lambda l, s, n: None)
L.add_multi_constructor("!", lambda l, s, n: None)


def stage():
    if STAGE.exists():
        shutil.rmtree(STAGE)
    STAGE.mkdir(parents=True)
    import os
    # assets + everything non-markdown
    for dp, _, fns in os.walk(DOCS, followlinks=True):
        for f in fns:
            if not f.endswith(".md"):
                s = Path(dp, f)
                d = STAGE / s.relative_to(DOCS)
                d.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(s, d)
    titles = {}
    for rel in en_files():
        dst = STAGE / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        status, _ = classify(rel)
        en_text = (DOCS / rel).read_text(encoding="utf-8")
        _, en_body = split_fm(en_text)
        if status == "shared":
            shutil.copyfile(DOCS / rel, dst)
            continue
        if status == "missing":
            dst.write_text(stub(rel, h1(en_body, rel)), encoding="utf-8")
            continue
        text = (TRANS / rel).read_text(encoding="utf-8")
        meta, body = split_fm(text)
        titles[rel] = h1(body, rel)
        if status == "outdated":
            m = re.search(r"^# .*\n", body, re.M)
            body = body[: m.end()] + "\n" + outdated_banner(rel) + body[m.end():]
            text = "---\n" + yaml.safe_dump(meta) + "---\n" + body
        dst.write_text(text, encoding="utf-8")
    cfg = yaml.load((ROOT / "mkdocs.yml").read_text(encoding="utf-8"), Loader=L)
    nav = nav_convert(cfg["nav"], titles)
    out = {
        "INHERIT": "../mkdocs.yml",
        "site_name": "Systems Engineering Academy (Bahasa Indonesia)",
        "site_description": "Kurikulum Systems Engineering yang komprehensif dan berbasis prinsip.",
        "site_url": SITE + "id/",
        "docs_dir": "docs-id",
        "site_dir": "../site/id",
        "theme": {"language": "id"},
        "nav": nav,
    }
    (BUILD / "mkdocs.id.yml").write_text(
        yaml.safe_dump(out, allow_unicode=True, sort_keys=False, width=200), encoding="utf-8")
    print(f"staged {len(en_files())} pages -> {STAGE}")


def audit(check=False):
    rows, counts, problems = [], {}, []
    for rel in en_files():
        status, issues = classify(rel)
        counts[status] = counts.get(status, 0) + 1
        rows.append((rel, status, issues))
        if status in ("translated", "outdated") and issues:
            problems.append((rel, status, issues))
    total = len(rows)
    done = counts.get("translated", 0) + counts.get("shared", 0)
    lines = [
        "---", "i18n_shared: true", "---", "",
        "# Translation Completeness Audit / Audit Kelengkapan Terjemahan", "",
        "_Generated by `tools/i18n.py audit`. Do not edit by hand. / Dibuat otomatis, jangan diedit manual._", "",
        "| Status | Pages |", "| :--- | ---: |",
    ]
    for k in ("translated", "shared", "outdated", "missing"):
        lines.append(f"| {k} | {counts.get(k, 0)} |")
    lines += ["", f"**Coverage:** {done}/{total} pages ({100*done//max(total,1)}%). "
              "Pages marked `missing` display an explicit bilingual status notice in the Indonesian site "
              "with a link to the English lesson; they never show unrelated content.", "",
              "## Divergences in translated pages", ""]
    if problems:
        for rel, st, iss in problems:
            lines.append(f"- `{rel}` ({st})")
            lines += [f"    - {i}" for i in iss]
    else:
        lines.append("None.")
    lines += ["", "## Page inventory", "", "| Page | Status |", "| :--- | :--- |"]
    lines += [f"| `{r}` | {s} |" for r, s, _ in rows]
    (ROOT / "curriculum" / "translation-audit.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(counts, f"coverage {done}/{total}")
    for rel, st, iss in problems:
        print("DIVERGENT", rel, iss)
    if check and problems:
        sys.exit(1)


def stamp():
    for t in TRANS.rglob("*.md"):
        rel = t.relative_to(TRANS).as_posix()
        if not (DOCS / rel).exists():
            print("orphan translation:", rel)
            continue
        text = t.read_text(encoding="utf-8")
        text = re.sub(r"source_hash: \S+", "source_hash: " + src_hash(rel), text, count=1)
        t.write_text(text, encoding="utf-8")
        print("stamped", rel)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "stage":
        stage()
    elif cmd == "stamp":
        stamp()
    elif cmd == "audit":
        audit("--check" in sys.argv)
    else:
        print(__doc__)
        sys.exit(2)
