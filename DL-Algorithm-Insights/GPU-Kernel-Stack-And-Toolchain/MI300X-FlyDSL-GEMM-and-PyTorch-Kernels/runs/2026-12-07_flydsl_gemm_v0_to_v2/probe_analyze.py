# Analyze cta_probe CSVs: XCD of each CTA vs i % 8, CTAs per CU, CTAs running at once on a CU, rounds.
# HW_ID fields (gfx9): wave [3:0], simd [5:4], cu [11:8], sh [12], se [15:13]; XCC_ID register: xcc [3:0].
# usage: python probe_analyze.py <probe dir> [--json out.json]
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path


def load(path):
    head, rows = "", []
    with open(path, newline="") as f:
        lines = f.read().splitlines()
    head = lines[0] if lines and lines[0].startswith("#") else ""
    for r in csv.DictReader([x for x in lines if not x.startswith("#")]):
        hw, xr = int(r["hw_id"]), int(r["xcc_reg"])
        rows.append(dict(i=int(r["i"]), bx=int(r["bx"]), by=int(r["by"]), xcc=xr & 0xF, xcc_reg=xr,
                         se=(hw >> 13) & 0x7, sh=(hw >> 12) & 1, cu=(hw >> 8) & 0xF, simd=(hw >> 4) & 3,
                         t0=int(r["t0"]), t1=int(r["t1"])))
    return head, rows


def analyze(path):
    head, rows = load(path)
    n = len(rows)
    tmin = min(r["t0"] for r in rows)
    spin = sorted(r["t1"] - r["t0"] for r in rows)[n // 2]
    xcd_match = sum(r["xcc"] == r["i"] % 8 for r in rows)
    offsets = Counter((r["xcc"] - r["i"]) % 8 for r in rows)
    per_cu = defaultdict(list)
    for r in rows:
        per_cu[(r["xcc"], r["se"], r["sh"], r["cu"])].append(r)
    conc = 0
    for lst in per_cu.values():
        ev = sorted([(r["t0"], 1) for r in lst] + [(r["t1"], -1) for r in lst], key=lambda e: (e[0], e[1]))
        c = 0
        for _, d in ev:
            c += d
            conc = max(conc, c)
    # rounds: start times grouped by multiples of the spin time
    rnd = Counter(round((r["t0"] - tmin) / spin) for r in rows)
    first = sorted(rows, key=lambda r: r["i"])[:16]
    return {
        "file": Path(path).name, "header": head, "ctas": n,
        "xcd_eq_i_mod_8": f"{xcd_match}/{n}",
        "xcd_minus_i_mod_8": dict(sorted(offsets.items())),
        "xcc_reg_values": sorted({r["xcc_reg"] for r in rows}),
        "distinct_cus": len(per_cu),
        "ctas_per_cu": dict(sorted(Counter(len(v) for v in per_cu.values()).items())),
        "max_ctas_at_once_on_one_cu": conc,
        "median_cta_time_us": round(spin / 100, 1),
        "span_us": round((max(r["t1"] for r in rows) - tmin) / 100, 1),
        "starts_by_round": dict(sorted(rnd.items())),
        "ctas_per_xcd": dict(sorted(Counter(r["xcc"] for r in rows).items())),
        "first_16": [(r["i"], r["bx"], r["by"], r["xcc"], r["se"], r["cu"], round((r["t0"] - tmin) / 100, 1)) for r in first],
    }


out = [analyze(p) for p in sorted(Path(sys.argv[1]).glob("*.csv"))]
for a in out:
    print(f"== {a['file']}  {a['header']}")
    for k in ("ctas", "xcd_eq_i_mod_8", "xcd_minus_i_mod_8", "xcc_reg_values", "distinct_cus", "ctas_per_cu", "max_ctas_at_once_on_one_cu",
              "median_cta_time_us", "span_us", "starts_by_round", "ctas_per_xcd"):
        print(f"   {k}: {a[k]}")
    print("   first 16 (i, bx, by, xcd, se, cu, start us):", a["first_16"])
if "--json" in sys.argv:
    Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
