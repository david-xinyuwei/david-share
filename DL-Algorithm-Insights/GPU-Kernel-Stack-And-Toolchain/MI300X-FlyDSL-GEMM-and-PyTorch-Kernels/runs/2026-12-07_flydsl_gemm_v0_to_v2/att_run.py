# Run one bench.py case 8 times on the tutorial's full shape, for the ATT thread trace
# (trace.yaml keeps kernel iterations [5,6]).  usage (in kernels/gemm): python3 att_run.py v2
import math
import sys

import torch
import flydsl.compiler as flyc
import flydsl.expr as fx
from bench import CASES, HINTS, M, N, K, PRESHUFFLED
from v0_preshuffle import preshuffle

name = sys.argv[1]
torch.manual_seed(0)
A = torch.randn(M, K, dtype=torch.bfloat16, device="cuda") / math.sqrt(K)
B = torch.randn(N, K, dtype=torch.bfloat16, device="cuda") / math.sqrt(K)
C = torch.zeros(M, N, dtype=torch.float32, device="cuda")
a, b = (preshuffle(A), preshuffle(B)) if name in PRESHUFFLED else (A, B)
stream = torch.cuda.current_stream().cuda_stream
compiled = flyc.compile[HINTS](CASES[name](), a, b, C, fx.Stream(stream))
for _ in range(8):
    compiled(a, b, C, fx.Stream(stream))
torch.cuda.synchronize()
print(f"att_run {name} {M}x{N}x{K}: 8 launches done")
