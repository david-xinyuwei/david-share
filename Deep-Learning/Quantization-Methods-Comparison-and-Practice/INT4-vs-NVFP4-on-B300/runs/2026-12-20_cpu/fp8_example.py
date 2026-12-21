# fp8_example.py：同一组 32 个数（quant32.py 的激活 x 和权重 w）存成 FP8 以后怎么乘：两边都是 FP8，张量核直接乘、
# 在 FP32 里累加，比例尺留到乘完再乘；结果和“先把每个数还原成小数再乘”一样，所以 FP8 不用先反量化。
# 运行：python fp8_example.py   （和 quant32.py 放在同一个文件夹；只要 CPU 和 PyTorch）
# 张量核那一步在 CPU 上用 FP32 算：两个 FP8 数的乘积在 FP32 里是精确的，累加也在 FP32 里做。
import torch
from quant32 import x, w, y


def to_fp8(v):                                   # 一组数一个比例尺：绝对值最大的那个对到 FP8 的最大值 448
    s = v.abs().max().item() / 448
    return (v / s).to(torch.float8_e4m3fn).float(), s


def show(v):
    return " ".join(f"{t:g}" for t in v.tolist())


print(f"准确答案：y = {y:.4f}（激活 x 是 1 2 3 4 重复 8 遍，权重 w 是 quant32.py 那一行 32 个）")

# 1. 整个张量一个比例尺（本片 kernels.py 的 mm_fp8 就是这样）
qx, sx = to_fp8(x)                               # 激活：运行时从 BF16 量化成 FP8
qw, sw = to_fp8(w)                               # 权重：文件里存的就是 FP8
acc = (qx * qw).sum().item()                     # 张量核：FP8 × FP8，FP32 累加
y1 = acc * sx * sw                               # 乘完再乘一次 sx × sw
y1_ref = ((qx * sx) * (qw * sw)).sum().item()    # 对照：先把 64 个数都还原成小数再乘
print("一、整个张量一个比例尺")
print(f"  激活：x ÷ sx（sx = {sx:.6f}），前 4 个 = {show(x[:4] / sx)}，存成 FP8 = {show(qx[:4])}")
print(f"  权重：w ÷ sw（sw = {sw:.6f}），前 4 个 = {show((w[:4] / sw).round(decimals=2))}，存成 FP8 = {show(qw[:4])}")
print(f"  FP8 × FP8，32 个乘积在 FP32 里累加 = {acc:g}")
print(f"  乘完再乘一次 sx × sw：y = {y1:.4f}；先把 64 个数都还原成小数再乘：y = {y1_ref:.4f}")

# 2. 每 16 个一组一个比例尺（缩小版：千问3-8B 官方 FP8 版是每 128 个一组）
parts = []
for g in range(2):
    qxg, sxg = to_fp8(x[16 * g:16 * g + 16])
    qwg, swg = to_fp8(w[16 * g:16 * g + 16])
    parts.append(((qxg * qwg).sum().item(), sxg, swg, ((qxg * sxg) * (qwg * swg)).sum().item()))
y2 = sum(a * s1 * s2 for a, s1, s2, _ in parts)
y2_ref = sum(r for *_, r in parts)
print("二、每 16 个一组一个比例尺")
print(f"  第 2 组权重的比例尺 sw = {parts[1][2]:.6f}（第 1 组 {parts[0][2]:.6f}）")
print(f"  两段各自 FP8 × FP8 累加 = {parts[0][0]:g}、{parts[1][0]:g}；每段乘本段的 sx × sw 再相加：y = {y2:.4f}")
print(f"  先把每个数都还原成小数再乘：y = {y2_ref:.4f}")
