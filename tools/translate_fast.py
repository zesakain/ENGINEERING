#!/usr/bin/env python3
import sys
import re
import urllib.request
import urllib.parse
import json
import time
from pathlib import Path

FENCE_RE = re.compile(r"^(```+|~~~+)[^\n]*\n.*?^\1\s*$", re.S | re.M)

def translate_large_text(text):
    if not text.strip():
        return text
    # Split into chunks of around 2000 chars at paragraph boundaries
    paragraphs = text.split("\n\n")
    translated_paras = []
    
    current_chunk = []
    current_len = 0
    
    for p in paragraphs:
        if current_len + len(p) > 2000:
            # translate current chunk
            chunk_str = "\n\n".join(current_chunk)
            translated_paras.append(send_request(chunk_str))
            current_chunk = [p]
            current_len = len(p)
        else:
            current_chunk.append(p)
            current_len += len(p)
            
    if current_chunk:
        chunk_str = "\n\n".join(current_chunk)
        translated_paras.append(send_request(chunk_str))
        
    return "\n\n".join(translated_paras)

def send_request(chunk_str):
    if not chunk_str.strip():
        return chunk_str
    url = "https://translate.googleapis.com/translate_a/single?client=gtx&sl=en&tl=id&dt=t&q=" + urllib.parse.quote(chunk_str)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return "".join(x[0] for x in data[0] if x and x[0])
        except Exception as e:
            time.sleep(1 + attempt)
    return chunk_str

def translate_file(rel_path):
    root = Path(__file__).resolve().parent.parent
    src = root / "docs" / rel_path
    dst = root / "i18n" / "id" / rel_path
    
    content = src.read_text(encoding="utf-8")
    
    # Extract fenced blocks
    fenced = []
    def save_fence(m):
        fenced.append(m.group(0))
        return f"\n\nXYZFENCE{len(fenced)-1}ZYX\n\n"
        
    protected = FENCE_RE.sub(save_fence, content)
    
    # Translate
    translated = translate_large_text(protected)
    
    # Restore fences
    for idx, f in enumerate(fenced):
        translated = re.sub(rf"\n*XYZFENCE{idx}ZYX\n*", f"\n\n{f}\n\n", translated)
        
    # Calculate source hash
    import hashlib
    src_h = hashlib.sha256(src.read_bytes()).hexdigest()[:12]
    
    # Prepend frontmatter
    fm = f"---\ni18n:\n  source: {rel_path}\n  source_hash: {src_h}\n  status: translated\n---\n\n"
    
    # Strip any leading frontmatter in translated text if present
    translated = re.sub(r"\A---\n.*?\n---\n*", "", translated, flags=re.S)
    
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(fm + translated.strip() + "\n", encoding="utf-8")
    print(f"Done: {rel_path}")

if __name__ == "__main__":
    for rel in sys.argv[1:]:
        translate_file(rel)
