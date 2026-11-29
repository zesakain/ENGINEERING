---
i18n_shared: true
---

# Translation Workflow / Alur Kerja Terjemahan

**EN — Principle.** The English file is the *single source of truth*. Each Indonesian lesson is a *derived view* of exactly one English file. There are not two curricula.
**ID — Prinsip.** File bahasa Inggris adalah *sumber kebenaran tunggal*. Setiap pelajaran Indonesia adalah *turunan* dari tepat satu file Inggris. Tidak ada dua kurikulum terpisah.

## Layout / Struktur

| Item | Location |
| :--- | :--- |
| English source | `<path>.md` (exposed through `docs/`) |
| Indonesian translation | `i18n/id/<path>.md` (same relative path) |
| Shared pages (identical in both sites) | English file with `i18n_shared: true` front matter |
| English site | `/ENGINEERING/<path>/` |
| Indonesian site | `/ENGINEERING/id/<path>/` |

## Required front matter of a translation

```yaml
---
i18n:
  source: foundation/index.md
  source_hash: <first 12 hex of sha256 of the English file>
  status: translated
---
```

`source_hash` ties a translation to the exact English revision. After editing English, run `python3 tools/i18n.py audit`; stale translations become `outdated` and the Indonesian page shows a visible warning.

## Rules

1. Translate explanations only. Fenced code, commands, configuration, IPs, hostnames, ports, paths, protocol and product names stay byte-identical (the audit compares them).
2. Keep identical headings count, tables, assessment questions, answer options and acceptance criteria.
3. Use `foundation/bilingual-glossary.md` for terminology; keep English terms where translation is ambiguous and introduce them with an Indonesian explanation on first use.
4. Untranslated lessons are generated as explicit bilingual status pages, never silently replaced by other content.

## Commands

```bash
python3 tools/i18n.py audit            # write curriculum/translation-audit.md
python3 tools/i18n.py audit --check    # fail on divergent translated pages
python3 tools/i18n.py stage            # build build/docs-id and build/mkdocs.id.yml
mkdocs build --strict                  # English site -> site/
mkdocs build --strict -f build/mkdocs.id.yml   # Indonesian site -> site/id/
```
