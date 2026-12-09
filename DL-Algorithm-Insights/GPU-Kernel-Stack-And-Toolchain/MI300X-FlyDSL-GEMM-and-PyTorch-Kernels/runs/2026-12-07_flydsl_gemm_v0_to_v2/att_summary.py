# ATT per-instruction statistics (rocprofv3 stats_*.csv: Hitcount, Latency, Stall, Idle, Source) summed by
# instruction kind, for the whole kernel and for the main loop (instructions executed most often).
# usage: python att_summary.py <stats_*.csv> [<stats_*.csv> ...]
import csv
import sys
from collections import defaultdict

KINDS = [("v_mfma", "MFMA 矩阵乘"), ("s_waitcnt", "s_waitcnt 等数据"), ("s_barrier", "s_barrier 等同伴"),
         ("ds_read", "ds_read 读 LDS"), ("ds_write", "ds_write 写 LDS"), ("global_load", "global_load 读显存"),
         ("buffer_load", "buffer_load 读显存"), ("global_store", "global_store 写显存"), ("s_nop", "s_nop 空转")]


def kind(ins):
    op = ins.split()[0] if ins.split() else ""
    for k, _ in KINDS:
        if op.startswith(k):
            return k
    return "other"


for path in sys.argv[1:]:
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["Instruction"].startswith(";"):
                continue
            rows.append((r["Instruction"], int(r["Hitcount"]), int(r["Latency"]), int(r["Stall"]), int(r["Idle"]), r["Source"]))
    top = max(h for _, h, *_ in rows)
    loop = [r for r in rows if r[1] >= 0.5 * top]
    print(f"== {path.split(chr(92))[-1].split('/')[-1]}: {len(rows)} instructions, max hitcount {top}, loop body (hitcount >= {top // 2}): {len(loop)}")
    for label, sel in (("kernel", rows), ("loop", loop)):
        agg = defaultdict(lambda: [0, 0, 0, 0, 0])
        for ins, h, lat, st, idle, _ in sel:
            a = agg[kind(ins)]
            a[0] += 1; a[1] += h; a[2] += lat; a[3] += st; a[4] += idle
        tot = sum(a[2] for a in agg.values())
        print(f"  [{label}] total latency {tot:,} cycles")
        for k, a in sorted(agg.items(), key=lambda kv: -kv[1][2]):
            print(f"    {k:<13} instr {a[0]:>4}  hits {a[1]:>9,}  latency {a[2]:>13,} ({a[2] / tot * 100:5.1f}%)  stall {a[3]:>12,}  idle {a[4]:>11,}")
    src = defaultdict(int)
    for ins, h, lat, *_ , s in [(r[0], r[1], r[2], r[3], r[4], r[5]) for r in loop]:
        src[s] += lat
    print("  loop latency by source line (top 6):", ", ".join(f"{k.rsplit('/', 1)[-1]} {v:,}" for k, v in sorted(src.items(), key=lambda kv: -kv[1])[:6]))
