"""推理引擎这一层：SGLang 的 FP8 块缩放线性层在 MI300X 上怎样走到 aiter 的查表入口。
权重的准备和 SGLang 加载 FP8 权重时一样（每 128 × 128 一个 scale，再按 16 × 16 重排）；
输入是 bf16，由 SGLang 自己量化。例子同 example_17408.py：每个输出都应是 17,408。
运行：AITER_LOG_TUNED_CONFIG=1 python3 sglang_layer.py 1 <trace 输出文件>
"""
import gzip
import json
import sys
import tempfile

import torch

from aiter import dtypes
from aiter.ops.shuffle import shuffle_weight
from sglang.srt.layers.quantization.fp8_utils import aiter_w8a8_block_fp8_linear

M = int(sys.argv[1]) if len(sys.argv) > 1 else 1
OUT = sys.argv[2] if len(sys.argv) > 2 else None
N, K = 4096, 2048
FP8 = dtypes.fp8
FMAX = torch.finfo(FP8).max

x = (torch.arange(K, device="cuda") // 128 + 1).to(torch.bfloat16).repeat(M, 1)
W = torch.ones(N, K, dtype=torch.bfloat16, device="cuda")
wb = W.float().view(N // 128, 128, K // 128, 128)
w_scale = wb.abs().amax(dim=(1, 3)) / FMAX
wq = (wb / w_scale[:, None, :, None]).to(FP8).view(N, K)
wq_shuf = shuffle_weight(wq, layout=(16, 16))

y = aiter_w8a8_block_fp8_linear(x, wq_shuf, [128, 128], w_scale, bpreshuffled=True)
torch.cuda.synchronize()
acts = [torch.profiler.ProfilerActivity.CPU, torch.profiler.ProfilerActivity.CUDA]
with torch.profiler.profile(activities=acts, with_stack=True) as prof:
    y = aiter_w8a8_block_fp8_linear(x, wq_shuf, [128, 128], w_scale, bpreshuffled=True)
    torch.cuda.synchronize()
trace = tempfile.mktemp(suffix=".json")
prof.export_chrome_trace(trace)
events = json.load(open(trace))["traceEvents"]
if OUT:
    with gzip.open(OUT, "wt", encoding="utf-8") as f:
        json.dump(events, f)

keep = ("fp8_utils.py", "gemm_op_a8w8.py", "quant.py", "aiter::", "hipModuleLaunchKernel", "hipLaunchKernel", "hipExtModuleLaunchKernel")
host = sorted((e for e in events if e.get("ph") == "X" and e.get("cat") in ("python_function", "cpu_op", "cuda_runtime")
               and any(s in e["name"] for s in keep)), key=lambda e: (e["ts"], -e["dur"]))
stack = []
print(f"M={M} N={N} K={K}")
for e in host:
    while stack and e["ts"] >= stack[-1]:
        stack.pop()
    print(f"{'  ' * len(stack)}[{e['cat']}] {e['name'][:150]}")
    stack.append(e["ts"] + e["dur"])
for e in events:
    if e.get("cat") == "kernel":
        a = e.get("args", {})
        print(f"kernel: {e['name']}  grid={a.get('grid')} block={a.get('block')}  {e['dur']:.2f} us")
print(f"y[0,5]={y[0, 5].item():g}  all 17408: {bool((y == 17408).all())}")
