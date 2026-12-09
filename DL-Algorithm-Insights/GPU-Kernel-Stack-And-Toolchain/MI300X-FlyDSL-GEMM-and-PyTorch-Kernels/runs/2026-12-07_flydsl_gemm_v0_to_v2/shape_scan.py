# Shape scan: M = 4864 (19 blocks of 256 rows), K = 8192, N = 256 * n, so v1 / v2 launch 19 * n CTAs.
# Timing and correctness check are the tutorial's own (bench.timeit, allclose 1e-5).
# usage (in kernels/gemm): python3 shape_scan.py [n,n,...]
import math
import sys

import torch
import flydsl.compiler as flyc
import flydsl.expr as fx
from bench import HINTS, timeit
from v1 import build_v1
from v2 import build_v2

M, K = 19 * 256, 8192
NS = [int(x) for x in sys.argv[1].split(",")] if len(sys.argv) > 1 else \
    [8, 12, 15, 16, 17, 20, 24, 28, 31, 32, 33, 36, 40, 47, 48, 49, 64]
V1_NS = {16, 17, 32, 33}
stream = torch.cuda.current_stream().cuda_stream
torch.manual_seed(0)
A = torch.randn(M, K, dtype=torch.bfloat16, device="cuda") / math.sqrt(K)
print("version,n,M,N,K,ctas,us,tflops,correct", flush=True)
for n in NS:
    N = 256 * n
    B = torch.randn(N, K, dtype=torch.bfloat16, device="cuda") / math.sqrt(K)
    ref = A.float() @ B.float().T
    for ver, build in (("v2", build_v2), ("v1", build_v1)):
        if ver == "v1" and n not in V1_NS:
            continue
        C = torch.zeros(M, N, dtype=torch.float32, device="cuda")
        compiled = flyc.compile[HINTS](build(256, 256, 1, M, N, K), A, B, C, fx.Stream(stream))
        compiled(A, B, C, fx.Stream(stream))
        ok = torch.allclose(C, ref, atol=1e-5, rtol=1e-5)
        us = timeit(lambda: compiled(A, B, C, fx.Stream(stream)))
        print(f"{ver},{n},{M},{N},{K},{19 * n},{us:.1f},{2 * M * N * K / us / 1e6:.1f},{ok}", flush=True)
    del B, ref, C
    torch.cuda.empty_cache()
