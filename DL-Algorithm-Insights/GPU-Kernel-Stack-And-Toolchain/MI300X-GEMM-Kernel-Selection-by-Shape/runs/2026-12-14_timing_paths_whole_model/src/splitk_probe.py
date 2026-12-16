"""table_check 第一次（14:50Z）：调好的表里 M = 1、N = 2,048、K = 6,144 这一行（ASM，split-K 8）不是每个输出都等于 150,528。
同一个 kernel 用表里的 split-K 8 和改成 split-K 1 的表各跑 5 次，数每次 2,048 个输出里各个值出现几次。
数据和 table_check.py 相同：x 每行第 b 段 128 个数是 b+1，W 全是 1，每个输出都应是 128 × (1 + 2 + … + 48) = 150,528。
运行：python3 splitk_probe.py <tuned_model.csv> 1 2048 6144     （两张表各起一个子进程，子进程：--child M N K 次数）
"""
import csv
import json
import os
import subprocess
import sys
from collections import Counter


def child(M, N, K, reps):
    import torch

    import aiter
    from aiter import dtypes
    from aiter.ops.shuffle import shuffle_weight

    FP8 = dtypes.fp8
    FMAX = torch.finfo(FP8).max
    x = (torch.arange(K, device="cuda") // 128 + 1).to(torch.bfloat16).repeat(M, 1)
    W = torch.ones(N, K, dtype=torch.bfloat16, device="cuda")
    wb = W.float().view(N // 128, 128, K // 128, 128)
    ws = wb.abs().amax(dim=(1, 3)) / FMAX
    wq = shuffle_weight((wb / ws[:, None, :, None]).to(FP8).view(N, K), layout=(16, 16))
    xb = x.float().view(M, K // 128, 128)
    xs = xb.abs().amax(-1) / FMAX
    xq = (xb / xs[..., None]).to(FP8).view(M, K)
    xs_t = xs.t().contiguous().view(M, K // 128)
    runs = []
    for _ in range(reps):
        y = aiter.gemm_a8w8_blockscale_bpreshuffle(xq, wq, xs_t, ws, dtype=torch.bfloat16)
        torch.cuda.synchronize()
        runs.append(sorted(Counter(y.float().flatten().tolist()).items()))
    print("COUNTS " + json.dumps(runs), flush=True)


def main():
    table, M, N, K = sys.argv[1], *map(int, sys.argv[2:5])
    rows = list(csv.DictReader(open(table, encoding="utf-8")))
    hit = [r for r in rows if (int(r["M"]), int(r["N"]), int(r["K"])) == (M, N, K)]
    if len(hit) != 1:
        raise SystemExit(f"row M={M} N={N} K={K}: {len(hit)} in {table}")
    print(f"表里这一行：{hit[0]['libtype']} {hit[0]['kernelName']} splitK={hit[0]['splitK']} us={hit[0].get('us')}")
    one = table.replace(".csv", "_splitk1.csv")
    with open(one, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        for r in rows:
            w.writerow({**r, "splitK": "1"} if r is hit[0] else r)
    want = 128 * (K // 128) * (K // 128 + 1) // 2
    out = {"shape": [M, N, K], "want": want, "kernel": hit[0]["kernelName"], "variants": {}}
    for label, path in ((f"split-K {hit[0]['splitK']}（表里原样）", table), ("split-K 1（只改这一格）", one)):
        env = dict(os.environ, AITER_CONFIG_GEMM_A8W8_BLOCKSCALE_BPRESHUFFLE=path, AITER_LOG_TUNED_CONFIG="1")
        p = subprocess.run([sys.executable, __file__, "--child", str(M), str(N), str(K), "5"], env=env,
                           capture_output=True, text=True, timeout=500)
        lines = (p.stdout + p.stderr).splitlines()
        for ln in lines:
            if "shape is M:" in ln:
                print("  " + ln.replace("\x1b[0m", "").replace("\x1b[93m", "").strip()[:220])
                break
        got = [json.loads(ln[7:]) for ln in lines if ln.startswith("COUNTS ")]
        out["variants"][label] = {"table": path, "rc": p.returncode, "runs": got[0] if got else None}
        print(f"{label}：子进程 rc={p.returncode}")
        if not got:
            print("\n".join(lines[-15:]))
            continue
        for i, run in enumerate(got[0], 1):
            parts = "，".join(f"{v:,.0f} × {n:,}（{(v - want) / 1024:+.0f} 格）" for v, n in run)
            print(f"  第 {i} 次：{parts}")
    print(f"每个输出应是 {want:,}；bf16 在 131,072 到 262,144 之间每格 1,024")
    json.dump(out, open("/work/out/splitk_probe.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    ok = all(v["runs"] for v in out["variants"].values())
    print(f"SPLITK_PROBE {'DONE' if ok else 'PARTIAL'}")
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    if sys.argv[1] == "--child":
        child(*map(int, sys.argv[2:6]))
    else:
        main()
