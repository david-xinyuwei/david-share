"""调好的表逐行验收：AITER_CONFIG_GEMM_A8W8_BLOCKSCALE_BPRESHUFFLE 指向这张表，用生产入口把每个形状跑一遍。
x 每行第 b 段 128 个数是 b+1，W 全是 1：每个输出都应是 128 × (1 + 2 + … + K/128)，K = 2048 时 17,408，K = 6144 时 150,528。
运行：AITER_CONFIG_GEMM_A8W8_BLOCKSCALE_BPRESHUFFLE=<表> AITER_LOG_TUNED_CONFIG=1 python3 table_check.py <表>
"""
import csv
import sys

import torch

import aiter
from aiter import dtypes
from aiter.ops.shuffle import shuffle_weight

FP8 = dtypes.fp8
FMAX = torch.finfo(FP8).max
rows = list(csv.DictReader(open(sys.argv[1], encoding="utf-8")))
bad = 0
for r in rows:
    M, N, K = int(r["M"]), int(r["N"]), int(r["K"])
    x = (torch.arange(K, device="cuda") // 128 + 1).to(torch.bfloat16).repeat(M, 1)
    W = torch.ones(N, K, dtype=torch.bfloat16, device="cuda")
    wb = W.float().view(N // 128, 128, K // 128, 128)
    ws = wb.abs().amax(dim=(1, 3)) / FMAX
    wq = shuffle_weight((wb / ws[:, None, :, None]).to(FP8).view(N, K), layout=(16, 16))
    xb = x.float().view(M, K // 128, 128)
    xs = xb.abs().amax(-1) / FMAX
    xq = (xb / xs[..., None]).to(FP8).view(M, K)
    xs_t = xs.t().contiguous().view(M, K // 128)
    y = aiter.gemm_a8w8_blockscale_bpreshuffle(xq, wq, xs_t, ws, dtype=torch.bfloat16)
    torch.cuda.synchronize()
    want = 128 * (K // 128) * (K // 128 + 1) // 2
    ok = bool((y.float() == want).all())
    bad += not ok
    print(f"M={M:>5} N={N:>5} K={K}  表里：{r['libtype']:<6} {r['kernelName'][:70]}  splitK={r['splitK']}  "
          f"y[0,5]={y[0, 5].item():g}  全是 {want:,}: {ok}")
print(f"TABLE_CHECK {'PASS' if not bad else 'FAIL'} rows={len(rows)} bad={bad}")
raise SystemExit(1 if bad else 0)
