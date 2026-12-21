# int8_vs_fp8.py：INT8 和 FP8 都是 8 位，差在 256 个值怎么排；同一行权重、一组带离群值的激活，各存一次看差多少
# 运行：python int8_vs_fp8.py   （和 quant32.py 放在同一个文件夹；只要 CPU 和 PyTorch）
import torch

from quant32 import fp8, int8, w

codes = torch.arange(256, dtype=torch.uint8).view(torch.float8_e4m3fn).float()   # FP8 的 256 种写法逐个还原
pos = sorted({v for v in codes.tolist() if v == v and v >= 0})                   # 去掉 NaN 和负数
print("INT8：非负值 128 个（0 到 127），相邻两个值都差 1")
print(f"FP8（E4M3）：非负值 {len(pos)} 个，最大 {pos[-1]:g}，最小的正数 {pos[1]:g}")
for lo, hi in ((1, 2), (16, 32), (256, 448)):
    seg = [v for v in pos if lo <= v < hi or v == hi == 448]
    print(f"  {lo} 到 {hi} 之间：{len(seg)} 个值，每格 {seg[1] - seg[0]:g}")
low_i, low_f = sum(v < 127 / 14 for v in range(128)), sum(v < 448 / 14 for v in pos)   # 448/14 = 32：往上 FP8 一格比 INT8 宽
print(f"以最大值的 1/14 为界：以下 INT8 {low_i} 个值、FP8 {low_f} 个；以上 INT8 {128 - low_i} 个、FP8 {len(pos) - low_f} 个")


def fp8_step(v, s):                      # v 附近 FP8 的一格有多宽（比例尺 s 已乘上）
    t = abs(v) / s
    i = max(k for k, g in enumerate(pos) if g <= t + 1e-9)
    i = min(i, len(pos) - 2)
    return (pos[i + 1] - pos[i]) * s


wi, si = int8(w)
wf, sf = fp8(w)
print(f"同一行 32 个权重（quant32.py 的 w）：INT8 比例尺 {si:.6g}，FP8 比例尺 {sf:.6g}")
print("  原值    INT8 存回  INT8 一格   FP8 存回   FP8 一格")
for i in (16, 21, 11, 8):
    v = w[i].item()
    print(f"  {v:+.3f}   {wi[i]:+.4f}    {si:.4f}    {wf[i]:+.4f}    {fp8_step(v, sf):.4f}")
small, big = torch.arange(16, 32), torch.arange(0, 16)
for name, wh in (("INT8", wi), ("FP8", wf)):
    e = (wh - w).abs()
    print(f"{name:<4} 后 16 个小数平均差 {e[small].mean():.4f}，前 16 个平均差 {e[big].mean():.4f}，32 个平均差 {e.mean():.4f}")

torch.manual_seed(0)
a = torch.randn(32)                      # 示意的激活：32 个随机数，再把第 6 个换成离群值 60
a[5] = 60.0
normal = torch.arange(32) != 5
ai, sai = int8(a)
af, saf = fp8(a)
print(f"示意激活：31 个普通数（标准差 {a[normal].std():.2f}，最大绝对值 {a[normal].abs().max():.2f}；60 的 1/14 是 {60 / 14:.2f}），"
      "第 6 个是离群值 60")
print("  32 个数：" + " ".join(f"{v:.2f}" for v in a.tolist()))
print(f"  INT8 一格 {sai:.3f}；FP8 在 1 附近一格 {fp8_step(1.0, saf):.3f}")
for name, ah in (("INT8", ai), ("FP8", af)):
    e = (ah - a).abs()[normal]
    print(f"  {name:<4} 31 个普通数平均差 {e.mean():.4f}，其中被存成 0 的 {int(((ah == 0) & normal).sum())} 个；离群值存回 {ah[5]:.2f}")
