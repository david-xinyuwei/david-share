# real_weights_4bit.py：千问2.5-7B 第 0 层三个矩阵各前 8 行真权重，存成几种 4 位，看谁差得少、每个权重占几位
# INT4 按 AWQ、GPTQ 常用的切法：沿输入方向 128 个一组，一组一个 16 位比例尺（带零点的再加 4 位零点）；NVFP4：16 个一组，
# E4M3 比例尺，整个张量再一个 FP32；另加“INT4、16 个一组、E4M3 比例尺”，和 NVFP4 只差格子的形状。
# 都是直接四舍五入（RTN），没做 AWQ、GPTQ 那种拿数据校准的调整
# 运行：python real_weights_4bit.py   （联网到 huggingface.co，读约 1.4 MB；和 quant32.py 放在同一个文件夹）
import json
import struct
import urllib.request

import torch

from quant32 import fp4

REPO = "Qwen/Qwen2.5-7B-Instruct"
NAMES = ["model.layers.0.self_attn.q_proj.weight", "model.layers.0.mlp.gate_proj.weight",
         "model.layers.0.mlp.down_proj.weight"]
ROWS = 8


def get(url, rng=None):
    req = urllib.request.Request(url, headers={"Range": rng} if rng else {})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def nonzero(s):
    return torch.where(s == 0, torch.ones_like(s), s)


def int4_g128_sym(x):      # 128 个一组，比例尺 = 组内最大绝对值 ÷ 7（BF16 存），取 -7..7
    g = x.reshape(-1, 128)
    s = nonzero((g.abs().amax(1, keepdim=True) / 7).bfloat16().float())
    return ((g / s).round().clamp(-7, 7) * s).reshape(x.shape)


def int4_g128_zero(x):     # 128 个一组，最小到最大摊成 0..15，一个 16 位比例尺 + 一个 4 位零点（AWQ 存的就是这三样）
    g = x.reshape(-1, 128)
    lo, hi = g.amin(1, keepdim=True), g.amax(1, keepdim=True)
    s = nonzero(((hi - lo) / 15).bfloat16().float())
    z = (-lo / s).round().clamp(0, 15)
    return ((((g / s).round() + z).clamp(0, 15) - z) * s).reshape(x.shape)


def int4_g16_e4m3(x):      # 和 NVFP4 一样 16 个一组、E4M3 比例尺、整体一个 FP32，只是格子换成 -7..7 的整数
    t = x.abs().max() / (7 * 448)
    b = x.reshape(-1, 16)
    s = nonzero((b.abs().amax(1, keepdim=True) / 7 / t).to(torch.float8_e4m3fn).float()) * t
    return ((b / s).round().clamp(-7, 7) * s).reshape(x.shape)


def nvfp4_t(x):            # NVFP4：16 个一组 E4M3 比例尺，整个张量再一个 FP32 比例尺，值取 FP4（E2M1）的格子
    t = x.abs().max() / (6 * 448)
    b = x.reshape(-1, 16)
    s = nonzero((b.abs().amax(1, keepdim=True) / 6 / t).to(torch.float8_e4m3fn).float()) * t
    return (fp4(b / s) * s).reshape(x.shape)


def mxfp4_t(x):            # MXFP4：32 个一组，比例尺只能是 2 的幂（E8M0）
    b = x.reshape(-1, 32)
    s = 2.0 ** (torch.floor(torch.log2(b.abs().amax(1, keepdim=True).clamp(min=1e-30))) - 2)
    return (fp4(b / s) * s).reshape(x.shape)


FORMATS = [("INT4 128组 对称", 4 + 16 / 128, int4_g128_sym), ("INT4 128组 带零点", 4 + 20 / 128, int4_g128_zero),
           ("INT4 16组 E4M3", 4 + 8 / 16, int4_g16_e4m3), ("NVFP4", 4 + 8 / 16, nvfp4_t), ("MXFP4", 4 + 8 / 32, mxfp4_t)]

base = f"https://huggingface.co/{REPO}/resolve/main/"
wmap = json.loads(get(base + "model.safetensors.index.json"))["weight_map"]
print(f"{REPO}：第 0 层，每个矩阵读前 {ROWS} 行，直接四舍五入（没有 AWQ、GPTQ 的校准）")
print("每个权重占几位：" + "，".join(f"{n} {b:.3g}" for n, b, _ in FORMATS))
total = {n: [] for n, _, _ in FORMATS}
for name in NAMES:
    url = base + wmap[name]
    n = struct.unpack("<Q", get(url, "bytes=0-7"))[0]
    t = json.loads(get(url, f"bytes=8-{7 + n}"))[name]
    rows, cols = t["shape"]
    start = 8 + n + t["data_offsets"][0]
    raw = get(url, f"bytes={start}-{start + ROWS * cols * 2 - 1}")
    x = torch.frombuffer(bytearray(raw), dtype=torch.bfloat16).float().view(ROWS, cols)
    err = {fn: (f(x) - x).abs().mean().item() for fn, _, f in FORMATS}
    print(f"== {name.split('layers.0.')[1]} {t['dtype']} [{rows}, {cols}]，平均绝对值 {x.abs().mean():.6f}")
    for fn, _, _ in FORMATS:
        total[fn].append(err[fn] / err["NVFP4"])
        print(f"   {fn:<14} 平均差 {err[fn]:.6f}，是 NVFP4 的 {err[fn] / err['NVFP4']:.2f} 倍")
print("三个矩阵平均：" + "，".join(f"{fn} {sum(v) / len(v):.2f} 倍" for fn, v in total.items()))

torch.manual_seed(0)
a = torch.randn(32)                        # 示意的激活：和 int8_vs_fp8.py 同一组 32 个数，第 6 个是离群值 60
a[5] = 60.0
normal = torch.arange(32) != 5
s_tok = 60.0 / 7
ia = ((a / s_tok).round().clamp(-7, 7) * s_tok)
na = nvfp4_t(a)
for fn, ah in (("INT4 一行一个比例尺", ia), ("NVFP4 16 个一组", na)):
    e = (ah - a).abs()[normal]
    zero = ((ah == 0) & normal)
    print(f"示意激活 {fn}：31 个普通数平均差 {e.mean():.4f}，被存成 0 的 {int(zero.sum())} 个"
          f"（离群值那一组 {int(zero[:16].sum())} 个，另一组 {int(zero[16:].sum())} 个）")
