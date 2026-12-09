# 调试用：和 linear_768.py 同一个例子。第一次 lin(A) 让 hipBLASLt 把代码对象装进 GPU；
# 然后用 HIP 的模块接口启动一个带调试信息的小 kernel（mfma_probe_g.hsaco 里的 two_mfma）当锚点：
# 调试器停在锚点的 wave 上，再给 hipBLASLt 的 kernel 下断点；第二次 lin(A) 就停在 hipBLASLt 的 wave 上。
# 运行：python3 linear_768_dbg.py mfma_probe_g.hsaco
import ctypes
import os
import sys

import torch

M, N, K = 32, 32, 32
A = torch.arange(1, M + 1).repeat_interleave(K).view(M, K).to(torch.bfloat16).cuda()  # A 第 m 行全是 m+1
B = torch.arange(1, N + 1).repeat_interleave(K).view(N, K).to(torch.bfloat16).cuda()  # B 第 n 行全是 n+1

lin = torch.nn.Linear(K, N, bias=False, dtype=torch.bfloat16, device="cuda")  # 权重 N 行 K 列
hip = ctypes.CDLL(os.path.join(os.path.dirname(torch.__file__), "lib", "libamdhip64.so"))  # torch 自带的 HIP 运行时
hip.hipModuleLoad.argtypes = [ctypes.POINTER(ctypes.c_void_p), ctypes.c_char_p]
hip.hipModuleGetFunction.argtypes = [ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p, ctypes.c_char_p]
hip.hipModuleLaunchKernel.argtypes = [ctypes.c_void_p] + [ctypes.c_uint] * 7 + [
    ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(ctypes.c_void_p)]
with torch.no_grad():
    lin.weight.copy_(B)
    C = lin(A)  # 第一次：hipBLASLt 装入代码对象
    torch.cuda.synchronize()
    mod, fn = ctypes.c_void_p(), ctypes.c_void_p()
    assert hip.hipModuleLoad(ctypes.byref(mod), sys.argv[1].encode()) == 0
    assert hip.hipModuleGetFunction(ctypes.byref(fn), mod, b"_Z8two_mfmaPKtS0_Pf") == 0
    out = torch.zeros(512, dtype=torch.float32, device="cuda")
    args = [ctypes.c_void_p(t.data_ptr()) for t in (A, B, out)]
    params = (ctypes.c_void_p * 3)(*[ctypes.addressof(a) for a in args])
    rc = hip.hipModuleLaunchKernel(fn, 1, 1, 1, 64, 1, 1, 0, None, params, None)  # 锚点：1 个 wave
    assert rc == 0, rc
    torch.cuda.synchronize()
    print("锚点 two_mfma：lane 5 的第 4 个累加值 =", out[256 + 5 * 4 + 3].item(), " 应为 768")
    C = lin(A)  # 第二次：调试器停在这里的 hipBLASLt wave 上
    torch.cuda.synchronize()
print("C[3,5] =", C[3, 5].item(), " 应为", K * 4 * 6)
