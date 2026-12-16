"""读调优器的全部候选（-o2 profile），按 M 统计各类实现的候选数、通过校验数和最快者；
另写一张只在 CK 和 ASM 里挑的表（培训那一页只比了这两类）。
运行：python3 derive_ckasm.py profile_all.csv tuned_ckasm.csv summary.json [errRatio 上限，默认 0.05]
"""
import csv
import json
import math
import sys

src, dst, summ = sys.argv[1], sys.argv[2], sys.argv[3]
limit = float(sys.argv[4]) if len(sys.argv) > 4 else 0.05
rows = list(csv.DictReader(open(src, encoding="utf-8")))
cols = ["gfx", "cu_num", "M", "N", "K", "libtype", "kernelId", "splitK", "us", "kernelName", "tflops", "bw", "errRatio"]


def valid(r):
    try:
        us, err = float(r["us"]), float(r["errRatio"])
    except (TypeError, ValueError):
        return False
    return r.get("kernelName") not in ("", "None", "nan") and us > 0 and math.isfinite(us) and err <= limit


out, summary = [], []
for m in sorted({int(r["M"]) for r in rows}):
    rs = [r for r in rows if int(r["M"]) == m]
    per = {}
    for lib in sorted({r["libtype"] for r in rs}):
        cand = [r for r in rs if r["libtype"] == lib]
        ok = sorted((r for r in cand if valid(r)), key=lambda r: float(r["us"]))
        per[lib] = {"candidates": len(cand), "valid": len(ok),
                    "best": ({k: ok[0][k] for k in ("kernelName", "splitK", "us", "errRatio", "kernelId")} if ok else None)}
    ckasm = sorted((r for r in rs if r["libtype"] in ("ck", "asm") and valid(r)), key=lambda r: float(r["us"]))
    every = sorted((r for r in rs if valid(r)), key=lambda r: float(r["us"]))
    if ckasm:
        out.append({c: ckasm[0].get(c, "") for c in cols})
    summary.append({"M": m, "total": len(rs), "valid": sum(p["valid"] for p in per.values()), "by_libtype": per,
                    "best_overall": ({k: every[0][k] for k in ("libtype", "kernelName", "splitK", "us")} if every else None),
                    "best_ck_or_asm": ({k: ckasm[0][k] for k in ("libtype", "kernelName", "splitK", "us")} if ckasm else None)})
    print(f"M={m}: {len(rs)} 个候选，" + "；".join(f"{lib} {p['candidates']} 个（通过 {p['valid']}）" for lib, p in per.items()))
    if every:
        print(f"   最快：{every[0]['libtype']} {every[0]['kernelName']} splitK={every[0]['splitK']} {float(every[0]['us']):.2f} us")
    if ckasm:
        print(f"   CK/ASM 里最快：{ckasm[0]['libtype']} {ckasm[0]['kernelName']} splitK={ckasm[0]['splitK']} {float(ckasm[0]['us']):.2f} us")

with open(dst, "w", newline="", encoding="utf-8") as f:
    wr = csv.DictWriter(f, fieldnames=cols)
    wr.writeheader()
    wr.writerows(out)
with open(summ, "w", encoding="utf-8") as f:
    json.dump(summary, f, ensure_ascii=False, indent=1)
print(f"DERIVE_DONE rows={len(out)}")
