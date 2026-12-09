# 千问2.5-7B 的第 0 层 decoder（真实权重）算一遍「我爱中国」：按执行顺序列出这一层发出的每个 PyTorch 算子、
# 它出自模型代码的哪一块、GPU 上跑的 kernel，并标出它是矩阵乘、矩阵乘加、加，还是别的
# 运行：在教程仓库 kernels/gemm 目录下  python3 fetch_layer0.py && python3 decoder_layer.py      （长输入：python3 decoder_layer.py 2048）
import inspect
import sys

import torch
import transformers.models.qwen2.modeling_qwen2 as mq
from safetensors.torch import load_file
from torch.profiler import ProfilerActivity, profile
from transformers import AutoConfig, AutoTokenizer

REPO, REV = "Qwen/Qwen2.5-7B-Instruct", "a09a35458c702b33eeacc393d103063234e8bc28"
dev = "cuda" if torch.cuda.is_available() else "cpu"  # ROCm 版的 PyTorch 也用 "cuda" 这个名字
cfg = AutoConfig.from_pretrained(REPO, revision=REV)
cfg._attn_implementation = "sdpa"
ids = AutoTokenizer.from_pretrained(REPO, revision=REV)("我爱中国").input_ids
T = int(sys.argv[1]) if len(sys.argv) > 1 else len(ids)
ids = (ids * T)[:T]  # 长输入：同一句话重复到 T 个 token
W = load_file("layer0.safetensors")
x = torch.stack([W[f"embed.{i}"] for i in ids])[None].to(dev)  # [1, T, 3584]：一个 token 一行
layer = mq.Qwen2DecoderLayer(cfg, layer_idx=0)
layer.load_state_dict({k[15:]: v for k, v in W.items() if k.startswith("model.layers.0.")})
layer = layer.to(dev, torch.bfloat16).eval()
pos = torch.arange(T, device=dev)[None]
cos_sin = mq.Qwen2RotaryEmbedding(cfg, device=dev)(x, pos)
seen, calls = {}, []
for name in ("input_layernorm", "self_attn.q_proj", "self_attn.o_proj", "post_attention_layernorm"):
    layer.get_submodule(name).register_forward_hook(lambda m, a, o, n=name: seen.__setitem__(n, (a[0], o)))
for name, m in layer.named_modules():
    if isinstance(m, torch.nn.Linear):  # 记下 7 个线性层被调用的先后
        m.register_forward_pre_hook(lambda m, a, n=name.split(".")[-1]: calls.append(n))
sync = torch.cuda.synchronize if dev == "cuda" else (lambda: None)
acts = [ProfilerActivity.CPU] + ([ProfilerActivity.CUDA] if dev == "cuda" else [])
with torch.no_grad():
    layer(x, position_ids=pos, position_embeddings=cos_sin)  # 第一次：库把要用的 kernel 载入
    sync()
    calls.clear()
    with profile(activities=acts, record_shapes=True, with_stack=True) as prof:
        y = layer(x, position_ids=pos, position_embeddings=cos_sin)[0]
        sync()

VIEWS = {"aten::view", "aten::transpose", "aten::reshape", "aten::t", "aten::slice", "aten::unsqueeze", "aten::expand",
         "aten::detach", "aten::_unsafe_view", "aten::size", "aten::empty", "aten::as_strided"}
PARTS = [("RMSNorm", mq.Qwen2RMSNorm.forward), ("残差", mq.Qwen2DecoderLayer.forward), ("注意力层", mq.Qwen2Attention.forward),
         ("MLP", mq.Qwen2MLP.forward), ("RoPE", mq.apply_rotary_pos_emb), ("RoPE", mq.rotate_half)]
SPANS = [(s, s + len(src), label) for label, f in PARTS for src, s in [inspect.getsourcelines(f)]]


def tree(e):
    yield e
    for c in e.cpu_children:
        yield from tree(c)


def ancestors(e):
    while e.cpu_parent is not None:
        e = e.cpu_parent
        yield e


def part(e):  # 这个算子是模型代码里哪一块发出的：沿 profiler 记下的 Python 调用链往上找
    for p in ancestors(e):
        if "sdpa_attention.py(" in p.name:
            return "注意力层"
        if "modeling_qwen2.py(" in p.name:
            n = int(p.name.rsplit("(", 1)[1].split(")")[0])
            return next((label for s, t, label in SPANS if s <= n < t), "?")
    return "?"


def kind(e):
    if e.name == "aten::scaled_dot_product_attention":
        return "注意力"
    names = {c.name for c in tree(e)}
    if "aten::addmm" in names:
        return "矩阵乘加"
    if names & {"aten::mm", "aten::bmm"}:
        return "矩阵乘"
    return {"aten::add": "加", "aten::mul": "逐元素乘"}.get(e.name, "其他")


print(f"千问2.5-7B 第 0 层，{T} 个 token，x 的形状 {list(x.shape)}，设备 {torch.cuda.get_device_name(0) if dev == 'cuda' else 'CPU'}")
gpu, count, k = {}, {}, 0
for e in prof.events():
    if not e.name.startswith("aten::") or e.name in VIEWS or any(p.name.startswith("aten::") for p in ancestors(e)):
        continue
    who = calls[k] if e.name == "aten::linear" else part(e)
    k += e.name == "aten::linear"
    ks = [kn for c in tree(e) for kn in c.kernels]
    gpu[kind(e)] = gpu.get(kind(e), 0.0) + sum(kn.duration for kn in ks)
    count[kind(e)] = count.get(kind(e), 0) + 1
    print(f"{kind(e)} | {who} | {e.name} {' '.join(str(s) for s in e.input_shapes[:3] if s)}")
    for kn in ks:
        print(f"    GPU kernel {kn.name[:90]}  {kn.duration:.1f} 微秒")
total = sum(gpu.values())
for kd in sorted(count, key=lambda kd: -gpu[kd]):
    print(f"{kd}：{count[kd]} 个算子，GPU 用时 {gpu[kd]:.1f} 微秒，占 {100 * gpu[kd] / total if total else 0:.1f}%")

a, q = seen["self_attn.q_proj"]
wq, bq = layer.self_attn.q_proj.weight, layer.self_attn.q_proj.bias
s = (a[0, 0].float() @ wq[0].float()).item()
r = torch.tensor(s + bq[0].float().item()).to(torch.bfloat16).item()
print(f"q_proj 第 0 个 token 第 0 个数：A 第 0 行 · W 第 0 行 = {s:.4f}，加 bias {bq[0].item():.4f} 得 {s + bq[0].item():.4f}，"
      f"存成 bf16 是 {r:.4f}；层里算出 {q[0, 0, 0].item():.4f}")
r0, o0, h0 = seen["input_layernorm"][0][0, 0, 0], seen["self_attn.o_proj"][1][0, 0, 0], seen["post_attention_layernorm"][0][0, 0, 0]
print(f"残差 第 0 个 token 第 0 个数：{r0.item():.4f} + {o0.item():.4f} = {r0.item() + o0.item():.4f}，"
      f"存成 bf16 是 {(r0 + o0).item():.4f}；层里算出 {h0.item():.4f}")
print("输出形状", list(y.shape), "第 0 个 token 的前 4 个数", [round(v, 4) for v in y[0, 0, :4].float().tolist()])
