"""一个 FP8 块缩放矩阵乘 y = x · Wᵀ：N = 4096，K = 2048，M 由命令行给（1 = decode 一个 token）。
x 每行第 b 段 128 个数都是 b+1，W 全是 1，所以每个输出都应是 128 × (1 + 2 + … + 16) = 17,408。
运行：AITER_LOG_TUNED_CONFIG=1 python3 example_17408.py 1     （再换 1024、4096、16384）
"""
import json
import sys
import tempfile

import torch

import aiter
from aiter import dtypes
from aiter.ops.shuffle import shuffle_weight

M = int(sys.argv[1]) if len(sys.argv) > 1 else 1
N, K = 4096, 2048
FP8 = dtypes.fp8                      # MI300X（gfx942）上是 float8_e4m3fnuz
FMAX = torch.finfo(FP8).max           # 240.0

x = (torch.arange(K, device="cuda") // 128 + 1).to(torch.bfloat16).repeat(M, 1)
W = torch.ones(N, K, dtype=torch.bfloat16, device="cuda")

wb = W.float().view(N // 128, 128, K // 128, 128)           # 权重每 128 × 128 一块
w_scale = wb.abs().amax(dim=(1, 3)) / FMAX                   # [32, 16]
wq = (wb / w_scale[:, None, :, None]).to(FP8).view(N, K)
wq_shuf = shuffle_weight(wq, layout=(16, 16))                # 只改摆放，不改数值

xb = x.float().view(M, K // 128, 128)                        # 输入每行每 128 个数一块
x_scale = xb.abs().amax(-1) / FMAX                           # [M, 16]
xq = (xb / x_scale[..., None]).to(FP8).view(M, K)
x_scale_t = x_scale.t().contiguous().view(M, K // 128)       # 按列存

y = aiter.gemm_a8w8_blockscale_bpreshuffle(xq, wq_shuf, x_scale_t, w_scale, dtype=torch.bfloat16)
torch.cuda.synchronize()
acts = [torch.profiler.ProfilerActivity.CPU, torch.profiler.ProfilerActivity.CUDA]
with torch.profiler.profile(activities=acts) as prof:
    y = aiter.gemm_a8w8_blockscale_bpreshuffle(xq, wq_shuf, x_scale_t, w_scale, dtype=torch.bfloat16)
    torch.cuda.synchronize()
trace = tempfile.mktemp(suffix=".json")
prof.export_chrome_trace(trace)
events = json.load(open(trace))["traceEvents"]

print(f"M={M} N={N} K={K}  device={torch.cuda.get_device_name(0)}  CU={torch.cuda.get_device_properties(0).multi_processor_count}")
print(f"xq[0,0]={xq[0, 0].float().item():g}  x_scale[0,:3]={[round(v, 6) for v in x_scale[0, :3].tolist()]}")
print(f"wq[0,0]={wq[0, 0].float().item():g}  w_scale[0,0]={w_scale[0, 0].item():.6f}")
for e in events:
    if e.get("cat") == "kernel":
        a = e.get("args", {})
        print(f"kernel: {e['name']}  grid={a.get('grid')} block={a.get('block')}  {e['dur']:.2f} us")
print(f"y[0,5]={y[0, 5].item():g}  all 17408: {bool((y == 17408).all())}")
