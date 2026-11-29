#!/usr/bin/env python3
"""Robust translation engine strictly preserving exact backtick tokens, fenced blocks, and markdown structures."""
import sys
import re
import urllib.request
import urllib.parse
import json
import time
import hashlib
from pathlib import Path

FENCE_RE = re.compile(r"^(```+|~~~+)[^\n]*\n.*?^\1\s*$", re.S | re.M)
INLINE_RE = re.compile(r"(?<!`)`([^`\n]+)`(?!`)")

def send_api(text):
    if not text.strip():
        return text
    url = "https://translate.googleapis.com/translate_a/single?client=gtx&sl=en&tl=id&dt=t&q=" + urllib.parse.quote(text)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64)"})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=12) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return "".join(x[0] for x in data[0] if x and x[0])
        except Exception as e:
            time.sleep(1 + attempt)
    return text

def translate_chunk_with_placeholders(text):
    if not text.strip():
        return text

    inlines = []
    def save_inline(m):
        inlines.append(m.group(0))
        return f"QQQINL{len(inlines)-1}ZZZ"

    protected = INLINE_RE.sub(save_inline, text)

    paras = protected.split("\n\n")
    trans_paras = []
    
    buf = []
    buf_len = 0
    for p in paras:
        if buf_len + len(p) > 1800:
            trans_paras.append(send_api("\n\n".join(buf)))
            buf = [p]
            buf_len = len(p)
        else:
            buf.append(p)
            buf_len += len(p)
    if buf:
        trans_paras.append(send_api("\n\n".join(buf)))

    result = "\n\n".join(trans_paras)

    for idx, inl in enumerate(inlines):
        pattern = rf"Q+\s*INL\s*{idx}\s*Z+"
        result = re.sub(pattern, lambda m, val=inl: val, result, flags=re.I)

    return result

def translate_file(rel_path):
    root = Path(__file__).resolve().parent.parent
    src = root / "docs" / rel_path
    dst = root / "i18n" / "id" / rel_path

    content = src.read_text(encoding="utf-8")

    # Extract exact fenced code blocks
    fenced = []
    def save_fence(m):
        fenced.append(m.group(0))
        return f"\n\nQQQFENCE{len(fenced)-1}ZZZ\n\n"

    protected = FENCE_RE.sub(save_fence, content)

    # Translate body with inline token protection
    translated = translate_chunk_with_placeholders(protected)

    # Restore exact original fenced blocks using direct regex with re.escape
    for idx, f in enumerate(fenced):
        # find QQQFENCE<idx>ZZZ with possible surrounding spaces
        pattern = re.compile(rf"(?:\n\s*)?QQQ\s*FENCE\s*{idx}\s*ZZZ(?:\s*\n)?", re.I)
        # Use lambda callback to avoid escape sequence interpretation (\n, \d, etc.)
        translated = pattern.sub(lambda m, val=f: f"\n\n{val}\n\n", translated, count=1)

    # Strip any leading frontmatter in translated text if present
    translated = re.sub(r"\A---\n.*?\n---\n*", "", translated, flags=re.S)

    # Compute source hash
    src_h = hashlib.sha256(src.read_bytes()).hexdigest()[:12]
    fm = f"---\ni18n:\n  source: {rel_path}\n  source_hash: {src_h}\n  status: translated\n---\n\n"

    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(fm + translated.strip() + "\n", encoding="utf-8")
    print(f"Translated: {rel_path}")

if __name__ == "__main__":
    for p in sys.argv[1:]:
        translate_file(p)
