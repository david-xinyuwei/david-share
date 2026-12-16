"""默认 CK 对 按表选出的 kernel：同一形状、同一批数据，各录进一个 HIP graph（连放 30 次），
交替重放 7 轮，取每次调用的中位数和成对比值的中位数。只计矩阵乘，不含量化、重排、通信。
运行：AITER_CONFIG_GEMM_A8W8_BLOCKSCALE_BPRESHUFFLE=<调好的表> python3 ab_graph.py <标签> 1 1024 4096 16384
"""
import json
import statistics
import sys
import tempfile

import torch

from aiter import dtypes
from aiter.ops.gemm_op_a8w8 import (
    gemm_a8w8_blockscale_bpreshuffle,
    gemm_a8w8_blockscale_bpreshuffle_ck,
)
from aiter.ops.shuffle import shuffle_weight

TAG = sys.argv[1]
MS = [int(v) for v in sys.argv[2:]] or [1, 1024, 4096, 16384]
N, K, CALLS, ROUNDS = 4096, 2048, 30, 7


def data(m, n, k, seed=0):
    """和 aiter 调优器的 generate_data 相同的随机数据（种子 0）。"""
    torch.manual_seed(seed)
    x = (torch.rand((m, k), dtype=dtypes.fp16, device="cuda") / 10).to(dtypes.fp8)
    w = (torch.rand((n, k), dtype=dtypes.fp16, device="cuda") / 10).to(dtypes.fp8)
    xs = torch.rand([m, k // 128], dtype=dtypes.fp32, device="cuda")
    ws = torch.rand([n // 128, k // 128], dtype=dtypes.fp32, device="cuda")
    return x, w, xs, ws


def reference(x, w, xs, ws):
    """先按块还原成 fp32 再乘，和调优器 run_torch 同一做法。"""
    m, k = x.shape
    n = w.shape[0]
    xf = (x.float().view(m, k // 128, 128) * xs.unsqueeze(-1)).view(m, k)
    wf = (w.float().view(n // 128, 128, k // 128, 128) * ws[:, None, :, None]).view(n, k)
    return (xf @ wf.t()).to(torch.bfloat16)


def err_ratio(y, r):
    """超出 atol 1e-2 + rtol 1e-2 的元素占比（aiter checkAllclose 的默认口径）。"""
    y, r = y.float(), r.float()
    return float(((y - r).abs() > 1e-2 + 1e-2 * r.abs()).float().mean())


def kernels_of(fn):
    with torch.profiler.profile(activities=[torch.profiler.ProfilerActivity.CUDA]) as p:
        fn()
        torch.cuda.synchronize()
    f = tempfile.mktemp(suffix=".json")
    p.export_chrome_trace(f)
    return [
        {"name": e["name"], "grid": e.get("args", {}).get("grid"), "block": e.get("args", {}).get("block"), "us": e["dur"]}
        for e in json.load(open(f))["traceEvents"]
        if e.get("cat") == "kernel"
    ]


def graph(fn):
    s = torch.cuda.Stream()
    s.wait_stream(torch.cuda.current_stream())
    with torch.cuda.stream(s):
        for _ in range(3):
            fn()
    torch.cuda.current_stream().wait_stream(s)
    g = torch.cuda.CUDAGraph()
    with torch.cuda.graph(g):
        for _ in range(CALLS):
            fn()
    return g


def replay_us(g):
    a = torch.cuda.Event(enable_timing=True)
    b = torch.cuda.Event(enable_timing=True)
    a.record()
    g.replay()
    b.record()
    torch.cuda.synchronize()
    return a.elapsed_time(b) * 1000 / CALLS


rows = []
for m in MS:
    x, w, xs, ws = data(m, N, K)
    w_shuf = shuffle_weight(w, layout=(16, 16))
    xs_t = xs.t().contiguous().view(m, K // 128)
    y_a = torch.empty(m, N, dtype=torch.bfloat16, device="cuda")
    y_b = torch.empty_like(y_a)

    def run_default():  # 直接调 CK 模块、不给名字：走默认 64x64x128，不查表
        gemm_a8w8_blockscale_bpreshuffle_ck(x, w_shuf, xs_t, ws, y_a)

    def run_table():  # 生产入口：按 (gfx, CU 数, M, N, K) 查表，再按名字取 kernel
        gemm_a8w8_blockscale_bpreshuffle(x, w_shuf, xs_t, ws, dtype=torch.bfloat16, out=y_b)

    run_default()
    run_table()
    torch.cuda.synchronize()
    ref = reference(x, w, xs, ws)
    k_a, k_b = kernels_of(run_default), kernels_of(run_table)
    g_a, g_b = graph(run_default), graph(run_table)
    t_a, t_b = [], []
    for i in range(ROUNDS):
        if i % 2 == 0:
            t_a.append(replay_us(g_a))
            t_b.append(replay_us(g_b))
        else:
            t_b.append(replay_us(g_b))
            t_a.append(replay_us(g_a))
    row = {
        "tag": TAG, "M": m, "N": N, "K": K, "calls_per_graph": CALLS, "rounds": ROUNDS,
        "default_us": statistics.median(t_a), "table_us": statistics.median(t_b),
        "paired_ratio_median": statistics.median(a / b for a, b in zip(t_a, t_b)),
        "default_rounds_us": t_a, "table_rounds_us": t_b,
        "err_default": err_ratio(y_a, ref), "err_table": err_ratio(y_b, ref),
        "kernels_default": k_a, "kernels_table": k_b,
    }
    rows.append(row)
    print(f"M={m:>5}  默认 CK {row['default_us']:8.2f} us   按表 {row['table_us']:8.2f} us   "
          f"成对比值中位数 {row['paired_ratio_median']:.2f}   误差占比 {row['err_default']:.4f} / {row['err_table']:.4f}")
    for k in k_a:
        print(f"   默认: {k['name']}  grid={k['grid']} block={k['block']}")
    for k in k_b:
        print(f"   按表: {k['name']}  grid={k['grid']} block={k['block']}")
    del g_a, g_b
    torch.cuda.empty_cache()

with open(f"/work/out/ab_{TAG}.json", "w", encoding="utf-8") as f:
    json.dump(rows, f, ensure_ascii=False, indent=1)
print(f"AB_GRAPH_DONE tag={TAG} shapes={len(rows)}")
