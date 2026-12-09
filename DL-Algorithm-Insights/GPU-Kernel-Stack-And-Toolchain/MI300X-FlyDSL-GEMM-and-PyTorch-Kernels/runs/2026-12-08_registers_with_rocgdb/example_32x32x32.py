# 一个能手算的矩阵乘：C = A·Bᵀ，M = N = K = 32
# 运行：在教程仓库 kernels/gemm 目录下  python3 example_32x32x32.py
import torch
import flydsl.compiler as flyc
import flydsl.expr as fx
from v0 import build_v0

M, N, K = 32, 32, 32
A = torch.arange(1, M + 1).repeat_interleave(K).view(M, K).to(torch.bfloat16).cuda()  # A 第 m 行全是 m+1
B = torch.arange(1, N + 1).repeat_interleave(K).view(N, K).to(torch.bfloat16).cuda()  # B 第 n 行全是 n+1
C = torch.zeros(M, N, dtype=torch.float32, device="cuda")

launcher = build_v0(32, 32, 1, M, N, K)  # 一块 32×32：网格 1×1，一个 wave
stream = torch.cuda.current_stream().cuda_stream
hints = {"opt_level": 2, "llvm_options": {"amdgpu-mfma-vgpr-form": False}}
compiled = flyc.compile[hints](launcher, A, B, C, fx.Stream(stream))
compiled(A, B, C, fx.Stream(stream))
torch.cuda.synchronize()

print("C[3,5] =", C[3, 5].item())  # 32 × 4 × 6 = 768
print("C[0,0] =", C[0, 0].item(), " C[31,31] =", C[31, 31].item())
print("same as torch:", torch.equal(C, A.float() @ B.float().T))
