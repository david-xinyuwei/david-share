"""同一个乘法 y = x · Wᵀ（N = 4096，K = 2048；x 每行第 b 段 128 个数是 b+1，W 全是 1，每个输出都应是 17,408），
交给六条路去算，看每条路在 GPU 上 launch 了哪些 kernel、各花多久：
  ck_default          aiter 的 CK 模块，默认实例 64×64×128（不查表），FP8 块缩放
  triton              SGLang 的 Triton kernel w8a8_block_fp8_matmul_triton（这个形状在 MI300X 上没有调好的 JSON，用默认配置），FP8 块缩放
  torch_ref           调优器的参考实现 run_torch：先按块把 scale 乘回去，在 fp32 里 F.linear
  torch_ref_compiled  同一个 run_torch 交给 torch.compile（默认模式）
  bf16_linear         不量化：bf16 的 F.linear（PyTorch 交给 hipBLASLt）
  bf16_autotune       同一个 bf16 F.linear 交给 torch.compile(mode="max-autotune-no-cudagraphs")：Inductor 在 ATen 和 Triton 里按形状挑
计时同第一次运行的 ab_graph.py：每条路录一个 HIP graph（同一份输入连放 30 次），7 轮轮换重放，取每次调用的中位数。
torch.compile 生成的代码和 max-autotune 的候选表打到 stderr（output_code、AUTOTUNE）。
运行：python3 torch_paths.py 1 1024 4096 16384
"""
import json
import statistics
import sys
import tempfile
import time

import torch
import torch.nn.functional as F

sys.path.insert(0, "/sgl-workspace/aiter/csrc/ck_gemm_a8w8_blockscale")
from aiter import dtypes  # noqa: E402
from aiter.ops.gemm_op_a8w8 import gemm_a8w8_blockscale_bpreshuffle_ck  # noqa: E402
from aiter.ops.shuffle import shuffle_weight  # noqa: E402
from sglang.kernels.ops.gemm.fp8_kernel import w8a8_block_fp8_matmul_triton  # noqa: E402

import gemm_a8w8_blockscale_tune as tune  # noqa: E402

torch._logging.set_logs(output_code=True)
MS = [int(v) for v in sys.argv[1:]] or [1, 1024, 4096, 16384]
N, K, CALLS, ROUNDS = 4096, 2048, 30, 7
FP8 = dtypes.fp8
FMAX = torch.finfo(FP8).max
EXPECT = 17408.0
ref_compiled = torch.compile(tune.run_torch, dynamic=False)
lin_autotune = torch.compile(lambda a, b: F.linear(a, b), mode="max-autotune-no-cudagraphs", dynamic=False)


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
    a, b = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
    a.record()
    g.replay()
    b.record()
    torch.cuda.synchronize()
    return a.elapsed_time(b) * 1000 / CALLS


rows = []
for m in MS:
    x = (torch.arange(K, device="cuda") // 128 + 1).to(torch.bfloat16).repeat(m, 1)
    W = torch.ones(N, K, dtype=torch.bfloat16, device="cuda")
    wb = W.float().view(N // 128, 128, K // 128, 128)
    ws = wb.abs().amax(dim=(1, 3)) / FMAX                                 # [32, 16]
    wq = (wb / ws[:, None, :, None]).to(FP8).view(N, K)
    wq_shuf = shuffle_weight(wq, layout=(16, 16))
    xb = x.float().view(m, K // 128, 128)
    xs = xb.abs().amax(-1) / FMAX                                         # [M, 16]，按行存（SGLang、run_torch 用）
    xq = (xb / xs[..., None]).to(FP8).view(m, K)
    xs_t = xs.t().contiguous().view(m, K // 128)                          # 按列存（aiter CK 用）
    y_ck = torch.empty(m, N, dtype=torch.bfloat16, device="cuda")

    def ck_default():
        gemm_a8w8_blockscale_bpreshuffle_ck(xq, wq_shuf, xs_t, ws, y_ck)
        return y_ck

    paths = {
        "ck_default": ck_default,
        "triton": lambda: w8a8_block_fp8_matmul_triton(xq, wq, xs, ws, [128, 128], output_dtype=torch.bfloat16),
        "torch_ref": lambda: tune.run_torch(xq, wq, xs, ws),
        "torch_ref_compiled": lambda: ref_compiled(xq, wq, xs, ws),
        "bf16_linear": lambda: F.linear(x, W),
        "bf16_autotune": lambda: lin_autotune(x, W),
    }
    info, graphs = {}, {}
    for name, fn in paths.items():
        try:
            print(f"== M={m} {name}: first call", file=sys.stderr, flush=True)
            t0 = time.time()
            y = fn()
            torch.cuda.synchronize()
            first_s = time.time() - t0
            ok = bool((y.float() == EXPECT).all())
            info[name] = {"first_call_s": first_s, "y05": float(y[0, 5]), "all_17408": ok,
                          "max_abs_err": float((y.float() - EXPECT).abs().max()), "kernels": kernels_of(fn)}
            graphs[name] = graph(fn)
        except Exception as e:  # 一条路失败不影响别的路
            info[name] = {"error": f"{type(e).__name__}: {e}"[:600]}
            print(f"PATH_FAIL M={m} {name}: {info[name]['error']}", flush=True)
    names = list(graphs)
    times = {n: [] for n in names}
    for r in range(ROUNDS):
        for n in names[r % len(names):] + names[:r % len(names)]:
            times[n].append(replay_us(graphs[n]))
    for n in names:
        info[n]["us"] = statistics.median(times[n])
        info[n]["rounds_us"] = times[n]
        if "ck_default" in times:
            info[n]["ratio_vs_ck_median"] = statistics.median(a / b for a, b in zip(times[n], times["ck_default"]))
    rows.append({"M": m, "N": N, "K": K, "calls_per_graph": CALLS, "rounds": ROUNDS, "paths": info})
    for n, v in info.items():
        if "error" in v:
            print(f"M={m:>5}  {n:<19} 失败：{v['error'][:120]}")
            continue
        ks = v["kernels"]
        print(f"M={m:>5}  {n:<19} {v['us']:9.2f} us  是 CK 的 {v.get('ratio_vs_ck_median', float('nan')):.2f} 倍  "
              f"{len(ks)} 个 kernel  y[0,5]={v['y05']:g} 全是 17408: {v['all_17408']}  第一次调用 {v['first_call_s']:.1f} s")
        for k in ks:
            print(f"        {k['name'][:150]}  grid={k['grid']} block={k['block']}")
    del graphs
    torch.cuda.empty_cache()

with open("/work/out/torch_paths.json", "w", encoding="utf-8") as f:
    json.dump(rows, f, ensure_ascii=False, indent=1)
print(f"TORCH_PATHS_DONE shapes={len(rows)}")
