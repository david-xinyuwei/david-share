# ATT 用：和 linear_768.py 同一个例子，同一个 lin(A) 连做 8 次；att_hblt.yaml 只跟踪第 5、6 次（前几次是预热）
# 运行：rocprofv3 -i att_hblt.yaml -- python3 linear_768_loop.py
import torch

M, N, K = 32, 32, 32
A = torch.arange(1, M + 1).repeat_interleave(K).view(M, K).to(torch.bfloat16).cuda()  # A 第 m 行全是 m+1
B = torch.arange(1, N + 1).repeat_interleave(K).view(N, K).to(torch.bfloat16).cuda()  # B 第 n 行全是 n+1

lin = torch.nn.Linear(K, N, bias=False, dtype=torch.bfloat16, device="cuda")
with torch.no_grad():
    lin.weight.copy_(B)
    for i in range(8):
        C = lin(A)
torch.cuda.synchronize()
print("8 次 launch 完成；C[3,5] =", C[3, 5].item())
