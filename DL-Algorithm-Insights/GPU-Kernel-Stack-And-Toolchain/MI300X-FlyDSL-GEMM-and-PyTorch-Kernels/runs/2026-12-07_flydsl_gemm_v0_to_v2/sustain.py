# One case of bench.py (or torch.matmul) back to back for a fixed time on the full shape, timing every 100 calls,
# so that amd-smi can sample the clock and power under a steady load.  usage (in kernels/gemm): python3 sustain.py v2 12
import math
import sys
import time

import torch
import flydsl.compiler as flyc
import flydsl.expr as fx
from bench import CASES, HINTS, M, N, K

name, secs = sys.argv[1], float(sys.argv[2])
torch.manual_seed(0)
A = torch.randn(M, K, dtype=torch.bfloat16, device="cuda") / math.sqrt(K)
B = torch.randn(N, K, dtype=torch.bfloat16, device="cuda") / math.sqrt(K)
C = torch.zeros(M, N, dtype=torch.float32, device="cuda")
stream = torch.cuda.current_stream().cuda_stream
if name == "torch":
    fn = lambda: torch.matmul(A, B.T)
else:
    compiled = flyc.compile[HINTS](CASES[name](), A, B, C, fx.Stream(stream))
    fn = lambda: compiled(A, B, C, fx.Stream(stream))
fn()
torch.cuda.synchronize()
s, e = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
print(f"START {name} {M}x{N}x{K} {time.time():.3f}", flush=True)
n, t0 = 0, time.time()
while time.time() - t0 < secs:
    s.record()
    for _ in range(100):
        fn()
    e.record()
    torch.cuda.synchronize()
    n += 100
    us = s.elapsed_time(e) * 1e3 / 100
    print(f"T {time.time():.3f} us_per_call {us:.1f} TFLOPS {2 * M * N * K / us / 1e6:.1f}", flush=True)
print(f"END {name} {time.time():.3f} calls {n}", flush=True)
