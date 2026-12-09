# Per-dispatch counter averages and the tutorial's summary line (same formulas as slides/measure.sh).
# usage: python3 counters_summary.py <counters dir with <case>__<first counter>/ subfolders>
import collections
import csv
import glob
import os
import sys

root = sys.argv[1]
vals = collections.defaultdict(dict)
for d in sorted(glob.glob(os.path.join(root, "*__*"))):
    if not os.path.isdir(d):
        continue
    case = os.path.basename(d).split("__")[0]
    for f in glob.glob(os.path.join(d, "**", "*counter_collection.csv"), recursive=True):
        per = collections.defaultdict(lambda: collections.defaultdict(float))
        with open(f, newline="") as fh:
            for r in csv.DictReader(fh):
                per[r["Dispatch_Id"]][r["Counter_Name"]] += float(r["Counter_Value"])
        for name in sorted({n for x in per.values() for n in x}):
            xs = [x[name] for x in per.values() if name in x]
            vals[case][name] = sum(xs) / len(xs)
            vals[case][name + " dispatches"] = len(xs)

print("# raw: per-dispatch average of each counter (dispatches averaged)")
for case, d in vals.items():
    for name, v in sorted(d.items()):
        print(case, name, f"{v:.6g}")
print("# summary, measure.sh formulas: L2 hit = HIT/(HIT+MISS); EA read = (RDREQ-RDREQ_32B)*64 + RDREQ_32B*32 bytes;"
      " MFMA busy = MFMA_BUSY_CYCLES / (GRBM_GUI_ACTIVE * 304)")
for case, d in vals.items():
    hit = d.get("TCC_HIT_sum", 0) / max(1, d.get("TCC_HIT_sum", 0) + d.get("TCC_MISS_sum", 0))
    rd = (d.get("TCC_EA0_RDREQ_sum", 0) - d.get("TCC_EA0_RDREQ_32B_sum", 0)) * 64 + d.get("TCC_EA0_RDREQ_32B_sum", 0) * 32
    busy = d.get("SQ_VALU_MFMA_BUSY_CYCLES", 0) / max(1, d.get("GRBM_GUI_ACTIVE", 0) * 304)
    print(case, f"bank_conflict={d.get('SQ_LDS_BANK_CONFLICT', 0):.0f}", f"L2_hit={hit * 100:.1f}%",
          f"EA_read={rd / 1e9:.2f}GB", f"MFMA_busy={busy * 100:.1f}%")
