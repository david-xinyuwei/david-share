# 探针：和 linear_768.py 同一个例子，第二次 lin(A) 前后各写一行标记（strace 里就是两行 write），
# 用来看 launch 这一下有没有系统调用、HIP 运行时往队列里写了什么。
# 运行：strace -f -tt -e trace=ioctl,write -o ioctl32.txt python3 linear_768_mark.py
#       AMD_LOG_LEVEL=4 python3 linear_768_mark.py 2> amdlog32.txt
import os

import torch

M, N, K = 32, 32, 32
A = torch.arange(1, M + 1).repeat_interleave(K).view(M, K).to(torch.bfloat16).cuda()  # A 第 m 行全是 m+1
B = torch.arange(1, N + 1).repeat_interleave(K).view(N, K).to(torch.bfloat16).cuda()  # B 第 n 行全是 n+1

lin = torch.nn.Linear(K, N, bias=False, dtype=torch.bfloat16, device="cuda")  # 权重 N 行 K 列
with torch.no_grad():
    lin.weight.copy_(B)
    C = lin(A)  # 第一次：加载 hipBLASLt、挑 kernel、分配显存
    torch.cuda.synchronize()
    os.write(2, b"MARK 1 before launch\n")
    C = lin(A)  # 第二次：只看这一次 launch
    os.write(2, b"MARK 2 after launch\n")
    torch.cuda.synchronize()
    os.write(2, b"MARK 3 after synchronize\n")
print("C[3,5] =", C[3, 5].item(), " 应为", K * 4 * 6)
