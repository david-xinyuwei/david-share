# One kernel's FlyDSL dump, stage by stage: line count, how many lines mention the MFMA, the first such line,
# and lines matching optional extra patterns.  usage: python ir_layers.py <dumps/<kernel> dir> [regex ...]
import re
import sys
from pathlib import Path

d = Path(sys.argv[1])
extra = [re.compile(p) for p in sys.argv[2:]]
mf = re.compile(r"mfma", re.I)
for f in sorted(d.iterdir()):
    if not f.is_file():
        continue
    lines = f.read_text(encoding="utf-8", errors="replace").splitlines()
    hits = [(i + 1, s.strip()) for i, s in enumerate(lines) if mf.search(s)]
    print(f"== {f.name}: {len(lines)} lines, {len(hits)} mention mfma")
    for n, s in hits[:2]:
        print(f"   {n}: {s[:260]}")
    for rx in extra:
        for i, s in enumerate(lines):
            if rx.search(s):
                print(f"   [{rx.pattern}] {i + 1}: {s.strip()[:260]}")
                break
