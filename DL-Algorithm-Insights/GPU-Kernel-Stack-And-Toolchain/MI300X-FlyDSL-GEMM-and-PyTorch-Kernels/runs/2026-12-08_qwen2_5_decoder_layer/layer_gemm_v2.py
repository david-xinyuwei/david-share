# 千问2.5-7B 第 0 层：把 7 个线性层里的矩阵乘 C = A·Bᵀ 换成教程的 v2 kernel，看这一层的结果变不变、各用多少时间
# 运行：在教程仓库 kernels/gemm 目录下  python3 fetch_layer0.py && python3 layer_gemm_v2.py      （默认 2048 个 token）
import sys

import torch
import flydsl.compiler as flyc
import flydsl.expr as fx
import transformers.models.qwen2.modeling_qwen2 as mq
from safetensors.torch import load_file
from transformers import AutoConfig, AutoTokenizer

from bench import HINTS, timeit
from v2 import build_v2

REPO, REV = "Qwen/Qwen2.5-7B-Instruct", "a09a35458c702b33eeacc393d103063234e8bc28"
cfg = AutoConfig.from_pretrained(REPO, revision=REV)
cfg._attn_implementation = "sdpa"
ids = AutoTokenizer.from_pretrained(REPO, revision=REV)("我爱中国").input_ids
T = int(sys.argv[1]) if len(sys.argv) > 1 else 2048  # v2 每块算 C 的 256 行，token 数要是 256 的倍数
ids = (ids * T)[:T]
W = load_file("layer0.safetensors")
x = torch.stack([W[f"embed.{i}"] for i in ids])[None].cuda()  # [1, T, 3584]
layer = mq.Qwen2DecoderLayer(cfg, layer_idx=0)
layer.load_state_dict({k[15:]: v for k, v in W.items() if k.startswith("model.layers.0.")})
layer = layer.cuda().to(torch.bfloat16).eval()
pos = torch.arange(T, device="cuda")[None]
cos_sin = mq.Qwen2RotaryEmbedding(cfg, device="cuda")(x, pos)
stream = torch.cuda.current_stream().cuda_stream


def run():
    return layer(x, position_ids=pos, position_embeddings=cos_sin)[0]


linears = {n.split(".")[-1]: m for n, m in layer.named_modules() if isinstance(m, torch.nn.Linear)}
inputs = {}
hooks = [m.register_forward_pre_hook(lambda m, a, n=n: inputs.__setitem__(n, a[0].reshape(-1, m.in_features).contiguous()))
         for n, m in linears.items()]

with torch.no_grad():
    ref = run()  # 原来的这一层：线性层走 PyTorch 的 mm / addmm（hipBLASLt）
    for h in hooks:
        h.remove()
    us_ref = timeit(run)
    print(f"千问2.5-7B 第 0 层，{T} 个 token，{torch.cuda.get_device_name(0)}；教程 v2：C = A·Bᵀ，A、B 是 bf16，C 是 fp32")
    print("线性层 | M × N × K | 工作组 | bias | 对 fp32 参考 | 和 PyTorch 输出逐位相同 | 教程 v2 微秒 | PyTorch 微秒")
    kernels = {}
    for n, m in linears.items():
        A, B = inputs[n], m.weight  # B 就是线性层的权重：N 行 K 列，和教程存 B 的方式相同
        M, (N, K) = A.shape[0], B.shape
        C = torch.zeros(M, N, dtype=torch.float32, device="cuda")
        kernels[n] = flyc.compile[HINTS](build_v2(256, 256, 1, M, N, K), A, B, C, fx.Stream(stream))
        kernels[n](A, B, C, fx.Stream(stream))
        ref_c = A.float() @ B.float().T
        ok = torch.allclose(C, ref_c, atol=1e-5, rtol=1e-5)  # 教程 bench.py 的判据
        mine = (C + m.bias if m.bias is not None else C).to(torch.bfloat16)
        same = (mine == m(A)).float().mean().item()
        us_v2 = timeit(lambda: kernels[n](A, B, C, fx.Stream(stream)))
        us_pt = timeit(lambda: m(A))
        print(f"{n} | {M} × {N} × {K} | {(M // 256) * (N // 256)} | {'有' if m.bias is not None else '无'} | "
              f"{ok}（最大差 {(C - ref_c).abs().max().item():.1e}） | {100 * same:.2f}% | {us_v2:.1f} | {us_pt:.1f}")

    def v2_linear(m, n, a):  # 线性层 = 教程 v2 的 C = A·Bᵀ；有 bias 的，再加一次 bias
        A = a.reshape(-1, m.in_features).contiguous()
        C = torch.zeros(A.shape[0], m.out_features, dtype=torch.float32, device="cuda")
        kernels[n](A, m.weight, C, fx.Stream(stream))
        if m.bias is not None:
            C += m.bias
        return C.to(torch.bfloat16).view(*a.shape[:-1], m.out_features)

    for n, m in linears.items():
        m.forward = lambda a, m=m, n=n: v2_linear(m, n, a)
    out = run()
    us_new = timeit(run)
    same = (out == ref).float().mean().item()
    print(f"整层换成教程 v2 以后：输出 {list(out.shape)}，和原来逐位相同的数占 {100 * same:.2f}%，"
          f"最大差 {(out.float() - ref.float()).abs().max().item():.1e}")
    print(f"整层用时：原来 {us_ref:.1f} 微秒，换成教程 v2 以后 {us_new:.1f} 微秒")
