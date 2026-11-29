#!/usr/bin/env python3
import sys
import time
from pathlib import Path
from translate_robust import translate_file
import i18n

files = sys.argv[1:]
print(f"Translating batch of {len(files)} files...")

for idx, f in enumerate(files, 1):
    t0 = time.time()
    print(f"[{idx}/{len(files)}] Processing {f} ...", end=" ", flush=True)
    try:
        translate_file(f)
        status, issues = i18n.classify(f)
        elapsed = time.time() - t0
        print(f"Status: {status} ({elapsed:.1f}s)")
        if issues:
            print(f"  WARNING: {issues}")
    except Exception as e:
        print(f"ERROR: {e}")

print("Batch complete.")
