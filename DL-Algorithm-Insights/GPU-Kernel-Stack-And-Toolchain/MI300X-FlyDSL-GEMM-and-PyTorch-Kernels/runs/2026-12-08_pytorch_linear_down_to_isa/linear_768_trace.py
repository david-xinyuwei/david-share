# linear_768.py 加一个 profiler：录下这一次 Linear 走过的算子、launch 和 GPU 上的 kernel
# 运行：python3 linear_768_trace.py <输出目录>            （真实尺寸：再加 8192 9728 8192）
import json
import os
import sys

import torch
from torch.profiler import ProfilerActivity, profile

out = sys.argv[1]
M, N, K = (int(v) for v in sys.argv[2:5]) if len(sys.argv) > 4 else (32, 32, 32)
A = torch.arange(1, M + 1).repeat_interleave(K).view(M, K).to(torch.bfloat16).cuda()  # A 第 m 行全是 m+1
B = torch.arange(1, N + 1).repeat_interleave(K).view(N, K).to(torch.bfloat16).cuda()  # B 第 n 行全是 n+1

lin = torch.nn.Linear(K, N, bias=False, dtype=torch.bfloat16, device="cuda")  # 权重 N 行 K 列
with torch.no_grad():
    lin.weight.copy_(B)
    lin(A)  # 第一次调用：hipBLASLt 先把要用的 kernel 载入
    torch.cuda.synchronize()
    with profile(activities=[ProfilerActivity.CPU, ProfilerActivity.CUDA], record_shapes=True) as prof:
        C = lin(A)  # 录这一次
        torch.cuda.synchronize()

os.makedirs(out, exist_ok=True)
prof.export_chrome_trace(os.path.join(out, "trace.json"))


def show(e, depth):
    print("  " * depth + e.name, e.input_shapes if any(e.input_shapes) else "")
    for c in e.cpu_children:
        show(c, depth + 1)


for e in prof.events():
    if e.cpu_parent is None and e.name.startswith("aten::"):
        show(e, 0)

trace = json.load(open(os.path.join(out, "trace.json")))["traceEvents"]
kernels = [{"name": e["name"], "grid": e["args"].get("grid"), "block": e["args"].get("block"), "dur_us": e.get("dur")}
           for e in trace if e.get("cat") == "kernel"]
json.dump(kernels, open(os.path.join(out, "kernels.json"), "w"), indent=1)
for k in kernels:
    print("GPU 上的 kernel:", k["name"])
    print("  grid", k["grid"], "block", k["block"], "用时", k["dur_us"], "微秒")
print("C[3,5] =", C[3, 5].item())
