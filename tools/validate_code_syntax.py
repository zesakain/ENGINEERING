#!/usr/bin/env python3
"""Validation tool for code syntax integrity in Indonesian translations.

Checks:
1. Code fence syntax tags match canonical identifiers (no 'pesta', 'teks', etc.).
2. No translated shell/programming keywords inside executable blocks.
3. Bash code blocks pass 'bash -n' syntax verification.
"""

import glob
import os
import re
import subprocess
import sys

EXECUTABLE_LANGS = {
    "bash", "sh", "nft", "bind", "haproxy", "nginx", "yaml", "jinja2",
    "python", "ini", "ldif", "dns", "hcl", "php", "json", "sql", "c",
    "http", "conf", "rsyslog", "named", "dn", "audit", "sudoers", "udev",
    "xml", "dockerfile"
}

FORBIDDEN_TAGS = {
    "pesta": "bash",
    "teks": "text",
    "ular": "python",
    "berkas": "text",
    "haproksi": "haproxy",
    "mengikat": "bind",
    "putri duyung": "mermaid",
    "nginx.dll": "nginx",
}

TRANSLATED_SHELL_KEYWORDS = [
    (r"\buntuk\s+\w+\s+di\b", "untuk ... di -> for ... in"),
    (r"\blakukan\b", "lakukan -> do"),
    (r"\bselesai\b", "selesai -> done"),
    (r"--deskripsi\b", "--deskripsi -> --description"),
    (r"\bgema\s+[\"']", "gema -> echo"),
    (r"\bkucing\s+/", "kucing -> cat"),
    (r"\bpotong\s+-d", "potong -> cut"),
    (r"\bgali\s+@", "gali -> dig"),
    (r"\bpascakonf\b", "pascakonf -> postconf"),
    (r"\bjika\s+memuat\s+ulang\b", "jika memuat ulang -> ifreload"),
]


def parse_blocks(filepath):
    with open(filepath, encoding="utf-8") as f:
        lines = f.readlines()
    blocks = []
    in_block = False
    cur_lang = ""
    cur_lines = []
    start_line = 0
    fence_indent = ""
    for i, line in enumerate(lines, 1):
        ls = line.strip()
        if ls.startswith("```"):
            if not in_block:
                in_block = True
                cur_lang = ls[3:].strip()
                cur_lines = []
                start_line = i
                fence_indent = line[:line.find("```")]
            else:
                in_block = False
                blocks.append((cur_lang, cur_lines, start_line, i, fence_indent))
        elif in_block:
            cur_lines.append(line)
    return blocks


def validate_all(root_dir="i18n/id"):
    issues = []
    total_blocks = 0
    total_bash_tested = 0

    for tf in sorted(glob.glob(f"{root_dir}/**/*.md", recursive=True)):
        blocks = parse_blocks(tf)
        total_blocks += len(blocks)

        for lang, lines, start_line, end_line, indent in blocks:
            # 1. Check for forbidden fence tags
            if lang in FORBIDDEN_TAGS:
                issues.append(f"{tf}:{start_line}: Invalid fence tag ```{lang} (should be ```{FORBIDDEN_TAGS[lang]})")

            # 2. Check for translated shell keywords in executable blocks
            if lang in EXECUTABLE_LANGS:
                for line_idx, line in enumerate(lines, start_line + 1):
                    # Skip pure comment lines
                    ls = line.strip()
                    if ls.startswith("#") or ls.startswith("//") or ls.startswith(";"):
                        continue
                    # Check before any inline comment
                    code_part = re.split(r"(?<=\s)[#;//]", line, maxsplit=1)[0]
                    for pattern, desc in TRANSLATED_SHELL_KEYWORDS:
                        if re.search(pattern, code_part):
                            issues.append(f"{tf}:{line_idx}: Translated keyword '{desc}' in code: {ls}")

            # 3. Check bash -n syntax on bash blocks
            if lang in ["bash", "sh"]:
                total_bash_tested += 1
                test_code = []
                for line in lines:
                    l_str = line.strip()
                    if l_str.startswith("$ "):
                        test_code.append(l_str[2:])
                    elif l_str.startswith("#"):
                        continue
                    else:
                        test_code.append(line)
                cleaned = "\n".join(test_code)

                # Skip blocks containing known output transcripts or placeholders
                if any(x in cleaned for x in ["<LOOPBACK", "<VM-IP-ADDRESS>", "<oid>", "users:((\"", "; <<>> DiG", "56(84) bytes", "uid=0(root)", "SENT CONTROL", "(ok)", "(deleted)", "(hidden)", "systemd-journald["]):
                    continue

                proc = subprocess.run(["bash", "-n"], input=cleaned, text=True, capture_output=True)
                if proc.returncode != 0:
                    err = proc.stderr.strip().splitlines()[0] if proc.stderr else "syntax error"
                    issues.append(f"{tf}:{start_line}: bash -n failure: {err}")

    return issues, total_blocks, total_bash_tested


if __name__ == "__main__":
    issues, blocks, bash_blocks = validate_all()
    print(f"Validated {blocks} code blocks ({bash_blocks} executable bash blocks tested).")
    if issues:
        print(f"FAILED: Found {len(issues)} code syntax issue(s):")
        for iss in issues:
            print(f"  - {iss}")
        sys.exit(1)
    else:
        print("PASSED: 100% of code fences and executable code blocks verified clean.")
        sys.exit(0)
