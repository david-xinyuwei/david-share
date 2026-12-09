# 同一条规则放大到 256×256×192：v0 切成 4 块（4 个 CTA），v1、v2 一块（1 个 CTA）
# 运行：在教程仓库 kernels/gemm 目录下  python3 example_256x256x192.py
import torch
import flydsl.compiler as flyc
import flydsl.expr as fx
from v0 import build_v0
from v1 import build_v1
from v2 import build_v2

M, N, K = 256, 256, 192
A = torch.arange(1, M + 1).repeat_interleave(K).view(M, K).to(torch.bfloat16).cuda()  # A 第 m 行全是 m+1
B = torch.arange(1, N + 1).repeat_interleave(K).view(N, K).to(torch.bfloat16).cuda()  # B 第 n 行全是 n+1
ref = A.float() @ B.float().T
stream = torch.cuda.current_stream().cuda_stream
hints = {"opt_level": 2, "llvm_options": {"amdgpu-mfma-vgpr-form": False}}

for name, launcher in [("v0 128x128", build_v0(128, 128, 1, M, N, K)),
                       ("v1 256x256", build_v1(256, 256, 1, M, N, K)),
                       ("v2 256x256", build_v2(256, 256, 1, M, N, K))]:
    C = torch.zeros(M, N, dtype=torch.float32, device="cuda")
    compiled = flyc.compile[hints](launcher, A, B, C, fx.Stream(stream))
    compiled(A, B, C, fx.Stream(stream))
    torch.cuda.synchronize()
    print(f"{name}: C[3,5] = {C[3, 5].item():.0f}  C[255,255] = {C[255, 255].item():.0f}"
          f"  same as torch: {torch.equal(C, ref)}")
