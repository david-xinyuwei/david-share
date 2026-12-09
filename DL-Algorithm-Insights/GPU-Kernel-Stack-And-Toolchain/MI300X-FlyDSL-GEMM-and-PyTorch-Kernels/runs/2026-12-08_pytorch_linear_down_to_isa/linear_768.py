# C = A·Bᵀ 用 PyTorch 的 Linear 层算；M = N = K = 32 时 C[3,5] = 32 × 4 × 6 = 768
# 运行：python3 linear_768.py            （真实尺寸：python3 linear_768.py 8192 9728 8192）
import sys

import torch

M, N, K = (int(v) for v in sys.argv[1:4]) if len(sys.argv) > 3 else (32, 32, 32)
A = torch.arange(1, M + 1).repeat_interleave(K).view(M, K).to(torch.bfloat16).cuda()  # A 第 m 行全是 m+1
B = torch.arange(1, N + 1).repeat_interleave(K).view(N, K).to(torch.bfloat16).cuda()  # B 第 n 行全是 n+1

lin = torch.nn.Linear(K, N, bias=False, dtype=torch.bfloat16, device="cuda")  # 权重 N 行 K 列
with torch.no_grad():
    lin.weight.copy_(B)
    C = lin(A)  # C = A · Bᵀ
torch.cuda.synchronize()

print(torch.__version__, torch.cuda.get_device_name(0))
print("C 的形状", tuple(C.shape), C.dtype)
print("C[3,5] =", C[3, 5].item(), " 应为", K * 4 * 6)
