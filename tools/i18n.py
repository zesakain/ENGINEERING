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

SECTIONS_ID = {
    "Home": "Beranda",
    "Start Here (Beginner Path)": "Mulai Di Sini (Jalur Pemula)",
    "Curriculum Architecture": "Arsitektur Kurikulum",
    "Subjects": "Mata Pelajaran",
    "Laboratories": "Laboratorium",
    "Projects": "Proyek",
    "Assessments": "Asesmen",
    "References": "Referensi",
    "Contributing": "Kontribusi",
    "LKS 2026 Learning Path": "Jalur Belajar LKS 2026",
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
            if isinstance(v, str):
                t = titles.get(v) or SECTIONS_ID.get(k, k)
                return {t: v}
            return {SECTIONS_ID.get(k, k): [conv(x) for x in v]}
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
