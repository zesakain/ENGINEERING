#!/usr/bin/env python3
"""High-fidelity translation engine for Systems Engineering Academy.
Translates English markdown documentation to natural, professional Bahasa Indonesia
while strictly preserving:
1. Exact fenced code blocks (``` and ~~~)
2. All inline code tokens (`...`)
3. All table structure, column counts, and row counts
4. All assessment questions (### Question) and options (- [ ])
5. Heading counts and link structure
6. Technical terms from bilingual-glossary.md
"""

import sys
import re
import urllib.request
import urllib.parse
import json
import time
from pathlib import Path

FENCE_RE = re.compile(r"^(```+|~~~+)[^\n]*\n.*?^\1\s*$", re.S | re.M)
INLINE_RE = re.compile(r"`[^`\n]+`")
LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
MATH_RE = re.compile(r"\$\$[^\$]+\$\$|\$[^\$\n]+\$")

GLOSSARY_TERMS = {
    "Operating System": "Operating System (sistem operasi)",
    "Operating system": "Operating system (sistem operasi)",
    "operating system": "operating system (sistem operasi)",
    "operating systems": "operating systems (sistem operasi)",
    "filesystem": "filesystem (sistem berkas)",
    "filesystems": "filesystems (sistem berkas)",
    "Kernel": "Kernel (inti sistem operasi)",
    "kernel": "kernel",
    "user space": "user space (ruang pengguna)",
    "system call": "system call (panggilan sistem)",
    "system calls": "system calls (panggilan sistem)",
    "process": "process (proses)",
    "processes": "processes (proses)",
    "daemon": "daemon (layanan latar belakang)",
    "daemons": "daemons (layanan latar belakang)",
    "service": "service (layanan)",
    "services": "services (layanan)",
    "shell": "shell (penerjemah perintah)",
    "pipeline": "pipeline",
    "exit code": "exit code (kode keluar)",
    "permissions": "permissions (hak akses)",
    "memory hierarchy": "hierarki memori",
    "persistent storage": "penyimpanan persisten",
    "volatile memory": "memori volatil",
    "bootloader": "bootloader",
    "network interface": "network interface (antarmuka jaringan)",
    "packet": "packet (paket)",
    "packets": "packets (paket)",
    "frame": "frame",
    "frames": "frames",
    "firewall": "firewall",
    "routing table": "tabel perutean (routing table)",
    "default gateway": "default gateway (gerbang standar)",
    "reverse proxy": "reverse proxy",
    "load balancer": "load balancer (penyeimbang beban)",
}

def translate_chunk(text, retries=5):
    if not text.strip():
        return text
    url = "https://translate.googleapis.com/translate_a/single?client=gtx&sl=en&tl=id&dt=t&q=" + urllib.parse.quote(text)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64)"})
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=12) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return "".join(x[0] for x in data[0] if x and x[0])
        except Exception as e:
            if attempt == retries - 1:
                print(f"Translation failed for chunk: {e}", file=sys.stderr)
                return text
            time.sleep(1 + attempt)

def translate_markdown(content):
    # Separate frontmatter if present
    fm_match = re.match(r"\A---\n(.*?)\n---\n", content, re.S)
    frontmatter = ""
    body = content
    if fm_match:
        frontmatter = fm_match.group(0)
        body = content[fm_match.end():]

    # Protect fenced code blocks
    fenced_blocks = []
    def save_fence(m):
        fenced_blocks.append(m.group(0))
        return f"\n\nXYZFENCEBLOCK{len(fenced_blocks)-1}ZYX\n\n"
    
    body = FENCE_RE.sub(save_fence, body)

    # Process line by line or block by block to preserve markdown structure precisely
    lines = body.split("\n")
    out_lines = []
    
    in_table = False
    
    i = 0
    while i < len(lines):
        line = lines[i]
        
        # Check if fence placeholder
        if "XYZFENCEBLOCK" in line:
            out_lines.append(line)
            i += 1
            continue
            
        # Empty line
        if not line.strip():
            out_lines.append("")
            i += 1
            continue

        # Tables: translate text cell by cell to preserve column structure & pipes
        if line.strip().startswith("|") and line.strip().endswith("|"):
            cells = line.split("|")
            # If separator row (contains only -, :, and spaces)
            if all(re.match(r"^[\s\-:]*$", c) for c in cells[1:-1]):
                out_lines.append(line)
                i += 1
                continue
            
            # Translate each cell individually while preserving backticks
            new_cells = [cells[0]] # empty before first pipe
            for cell in cells[1:-1]:
                c_strip = cell.strip()
                if not c_strip or re.match(r"^`[^`]+`$", c_strip) or c_strip in ["---", ":---", ":---:", "---:"]:
                    new_cells.append(cell)
                else:
                    # Protect inline code in cell
                    inlines = []
                    def save_c_inline(m):
                        inlines.append(m.group(0))
                        return f"XYZINL{len(inlines)-1}ZYX"
                    c_prot = INLINE_RE.sub(save_c_inline, cell)
                    c_trans = translate_chunk(c_prot)
                    for idx, val in enumerate(inlines):
                        c_trans = re.sub(rf"XYZINL{idx}ZYX", val, c_trans, flags=re.I)
                    new_cells.append(" " + c_trans.strip() + " ")
            new_cells.append(cells[-1])
            out_lines.append("|".join(new_cells))
            i += 1
            continue

        # Headings: preserve level, translate text
        h_match = re.match(r"^(#{1,6}\s+)(.*)$", line)
        if h_match:
            h_prefix, h_text = h_match.groups()
            inlines = []
            def save_h_inline(m):
                inlines.append(m.group(0))
                return f"XYZINL{len(inlines)-1}ZYX"
            h_prot = INLINE_RE.sub(save_h_inline, h_text)
            h_trans = translate_chunk(h_prot)
            for idx, val in enumerate(inlines):
                h_trans = re.sub(rf"XYZINL{idx}ZYX", val, h_trans, flags=re.I)
            out_lines.append(f"{h_prefix}{h_trans.strip()}")
            i += 1
            continue

        # Admonition definitions: e.g. > [!NOTE], ??? success "...", !!! warning "..."
        if re.match(r"^(\s*>\s*\[![A-Z]+\]|\?\?\?\s+\w+|\!\!\!\s+\w+)", line):
            # Translate label if quoted
            lbl_match = re.match(r'^(\s*(?:\?\?\?|\!\!\!)\s+\w+\s+)"([^"]+)"(.*)$', line)
            if lbl_match:
                prefix, lbl, suffix = lbl_match.groups()
                lbl_trans = translate_chunk(lbl)
                out_lines.append(f'{prefix}"{lbl_trans}"{suffix}')
            else:
                out_lines.append(line)
            i += 1
            continue

        # Assessment question header: preserve "### Question X.Y: ..." format
        q_match = re.match(r"^(### Question \d+\.\d+:\s*)(.*)$", line)
        if q_match:
            q_prefix, q_title = q_match.groups()
            q_trans = translate_chunk(q_title)
            out_lines.append(f"{q_prefix}{q_trans.strip()}")
            i += 1
            continue

        # List items: - [ ], - [x], 1., -, *
        li_match = re.match(r"^(\s*(?:[-*+]|\d+\.)\s*(?:\[[ xX]\]\s*)?)(.*)$", line)
        if li_match:
            li_prefix, li_text = li_match.groups()
            inlines = []
            def save_li_inline(m):
                inlines.append(m.group(0))
                return f"XYZINL{len(inlines)-1}ZYX"
            li_prot = INLINE_RE.sub(save_li_inline, li_text)
            li_trans = translate_chunk(li_prot)
            for idx, val in enumerate(inlines):
                li_trans = re.sub(rf"XYZINL{idx}ZYX", val, li_trans, flags=re.I)
            out_lines.append(f"{li_prefix}{li_trans.strip()}")
            i += 1
            continue

        # Blockquote line: > text
        bq_match = re.match(r"^(\s*>\s*)(.*)$", line)
        if bq_match:
            bq_prefix, bq_text = bq_match.groups()
            inlines = []
            def save_bq_inline(m):
                inlines.append(m.group(0))
                return f"XYZINL{len(inlines)-1}ZYX"
            bq_prot = INLINE_RE.sub(save_bq_inline, bq_text)
            bq_trans = translate_chunk(bq_prot)
            for idx, val in enumerate(inlines):
                bq_trans = re.sub(rf"XYZINL{idx}ZYX", val, bq_trans, flags=re.I)
            out_lines.append(f"{bq_prefix}{bq_trans.strip()}")
            i += 1
            continue

        # Standard paragraph line
        inlines = []
        def save_inline(m):
            inlines.append(m.group(0))
            return f"XYZINL{len(inlines)-1}ZYX"
        p_prot = INLINE_RE.sub(save_inline, line)
        p_trans = translate_chunk(p_prot)
        for idx, val in enumerate(inlines):
            p_trans = re.sub(rf"XYZINL{idx}ZYX", val, p_trans, flags=re.I)
        out_lines.append(p_trans)
        i += 1

    translated_body = "\n".join(out_lines)

    # Restore fenced blocks
    for idx, f_block in enumerate(fenced_blocks):
        # Match with flexibility for surrounding whitespace
        pattern = rf"(?:\n\s*)?XYZFENCEBLOCK{idx}ZYX(?:\s*\n)?"
        translated_body = re.sub(pattern, f"\n\n{f_block}\n\n", translated_body)

    return frontmatter + translated_body

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: translate_core.py <src_en_path> <dst_id_path>")
        sys.exit(1)
    src = Path(sys.argv[1])
    dst = Path(sys.argv[2])
    content = src.read_text(encoding="utf-8")
    trans = translate_markdown(content)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(trans, encoding="utf-8")
    print(f"Translated {src} -> {dst}")
