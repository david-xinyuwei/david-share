"""The calls traced by rocprofv3 --kernel-trace, in this order: the 32 x 32 x 32 example as a Linear layer (3 times),
the same numbers through the tutorial's FlyDSL v0 kernel (compile runs it once, then 2 more), and the real size
8192 x 9728 x 8192 through F.linear (3 times) and bench.py's torch.matmul(A, B.T) (3 times).

  cd <tutorial>/kernels/gemm && rocprofv3 --kernel-trace --stats -f csv -d <dir> -o kt -- python3 op_kernels.py
"""
import torch
import torch.nn.functional as F

import flydsl.compiler as flyc
import flydsl.expr as fx
from v0 import build_v0

M = N = K = 32
A = torch.arange(1, M + 1).repeat_interleave(K).view(M, K).to(torch.bfloat16).cuda()
B = torch.arange(1, N + 1).repeat_interleave(K).view(N, K).to(torch.bfloat16).cuda()
lin = torch.nn.Linear(K, N, bias=False, device='cuda', dtype=torch.bfloat16)
with torch.no_grad():
    lin.weight.copy_(B)
    for _ in range(3):
        y = lin(A)
torch.cuda.synchronize()
print('linear_32 y[3,5] =', y[3, 5].item())

C = torch.zeros(M, N, dtype=torch.float32, device='cuda')
stream = torch.cuda.current_stream().cuda_stream
compiled = flyc.compile[{'opt_level': 2, 'llvm_options': {'amdgpu-mfma-vgpr-form': False}}](
    build_v0(32, 32, 1, M, N, K), A, B, C, fx.Stream(stream))
for _ in range(2):
    compiled(A, B, C, fx.Stream(stream))
torch.cuda.synchronize()
print('flydsl_v0_32 C[3,5] =', C[3, 5].item())

M2, N2, K2 = 8192, 9728, 8192
torch.manual_seed(0)
A2 = torch.randn(M2, K2, dtype=torch.bfloat16, device='cuda') / K2 ** 0.5
B2 = torch.randn(N2, K2, dtype=torch.bfloat16, device='cuda') / K2 ** 0.5
with torch.no_grad():
    for _ in range(3):
        y2 = F.linear(A2, B2)
    for _ in range(3):
        y3 = torch.matmul(A2, B2.T)
torch.cuda.synchronize()
print('real', tuple(y2.shape), y2.dtype, 'same as matmul:', torch.equal(y2, y3))
print('OP_KERNELS_DONE')
