# Our three bench.py runs next to the tutorial's slides/data/bench.txt: per case us and TFLOPS of each run,
# median of the three, and the tutorial's record.  usage: python bench_summary.py <results out dir> <tutorial bench.txt>
import re
import statistics
import sys
from pathlib import Path

LINE = re.compile(r"^(\S+)\s+([\d.]+) us\s+([\d.]+) TFLOPS\s+(.*)$")


def parse(path):
    rows = {}
    for s in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        m = LINE.match(s.strip())
        if m:
            rows[m.group(1)] = (float(m.group(2)), float(m.group(3)), m.group(4).strip())
    return rows


out = Path(sys.argv[1])
runs = [parse(p) for p in sorted(out.glob("bench_run*.txt"))]
ref = parse(sys.argv[2]) if len(sys.argv) > 2 else {}
cases = list(dict.fromkeys([c for r in runs for c in r]))
print(f"runs: {len(runs)}")
print(f"{'case':<20}{'run us (each)':<34}{'median us':>10}{'TFLOPS':>9}  {'correct':<14}{'tutorial us':>12}{'TFLOPS':>8}")
for c in cases:
    us = [r[c][0] for r in runs if c in r]
    tf = [r[c][1] for r in runs if c in r]
    ok = sorted({r[c][2] for r in runs if c in r})
    rr = ref.get(c)
    print(f"{c:<20}{' / '.join(f'{u:.1f}' for u in us):<34}{statistics.median(us):>10.1f}{statistics.median(tf):>9.1f}  "
          f"{'; '.join(ok)[:14]:<14}{(f'{rr[0]:.1f}' if rr else '-'):>12}{(f'{rr[1]:.1f}' if rr else '-'):>8}")
