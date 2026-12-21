# quant32.py：同一行 32 个权重，换 6 种存法，各占几位、还原回来差多少
# 运行：python quant32.py   （只要 CPU 和 PyTorch；本片用 torch 2.11.0）
import torch

x = torch.tensor([1., 2., 3., 4.] * 8)                    # 激活：1 2 3 4 重复 8 遍，共 32 个
w = torch.tensor([0.12, -0.35, 0.58, -0.21, 0.44, -0.67, 0.29, -0.13,
                  2.9, -0.52, 0.17, 0.81, -0.38, 0.26, -0.74, 0.09,    # 前 16 个，第 9 个是大数 2.9
                  0.06, -0.11, 0.15, -0.04, 0.09, 0.13, -0.08, 0.05,
                  -0.14, 0.03, 0.12, -0.07, 0.10, -0.02, 0.07, -0.12]  # 后 16 个都很小
                 ).bfloat16().float()                     # 原模型存的就是 BF16
y = (x * w).sum().item()                                  # 准确答案

GRID = torch.tensor([0., 0.5, 1., 1.5, 2., 3., 4., 6.])   # FP4（E2M1）能表示的 8 个非负数


def fp4(v):          # 取最近的格子，超过 6 的截到 6；正好在两格中间时取编码为偶数的那格
    d = (v.abs().clamp(max=6).unsqueeze(-1) - GRID).abs() + torch.arange(8) % 2 * 1e-6
    return torch.sign(v) * GRID[d.argmin(-1)]


def int8(v):         # 一行一个 scale
    s = v.abs().max() / 127
    return (v / s).round().clamp(-127, 127) * s, s


def int4(v):         # 32 个一组，一组一个 scale
    s = v.abs().max() / 7
    return (v / s).round().clamp(-8, 7) * s, s


def fp8(v):          # 整个张量一个 scale，值存成 E4M3
    s = v.abs().max() / 448
    return (v / s).to(torch.float8_e4m3fn).float() * s, s


def mxfp4(v):        # 32 个一组，scale 只能是 2 的幂（E8M0）
    s = 2.0 ** (torch.floor(torch.log2(v.abs().max())) - 2)
    return fp4(v / s) * s, s


def nvfp4_parts(v):  # 16 个一组，每组一个 E4M3 scale，整个张量再一个 FP32 scale
    g = (v.abs().max() / (6 * 448)).item()
    b = v.view(-1, 16)
    s = (b.abs().amax(1, keepdim=True) / 6 / g).to(torch.float8_e4m3fn).float()
    return fp4(b / (s * g)).flatten(), s.flatten(), g     # 4 位的值、每组 scale、整体 scale


def nvfp4(v):
    q, s, g = nvfp4_parts(v)
    return (q.view(-1, 16) * s[:, None] * g).flatten(), s * g


FORMATS = [("BF16", "16", lambda v: (v.bfloat16().float(), None)),
           ("INT8", "8 +每行1个scale", int8),
           ("INT4", "4.5 =4+16/32", int4),
           ("FP8", "8 +整个张量1个", fp8),
           ("MXFP4", "4.25 =4+8/32", mxfp4),
           ("NVFP4", "4.5 =4+8/16", nvfp4)]


def fmt(s):
    if s is None:
        return "无"
    s = torch.as_tensor(s).flatten().tolist()
    return " ".join(f"{v:.6g}" for v in s)


if __name__ == "__main__":
    print(f"{'格式':<6}{'每个数几位':<16}{'scale':<22}{'平均每个数差':>12}")
    rows = []
    for name, bits, f in FORMATS:
        w_hat, s = f(w)
        err = (w_hat - w).abs().mean().item()
        print(f"{name:<6}{bits:<16}{fmt(s):<22}{err:>12.4f}")
        rows.append((name, w_hat))
    print("后 16 个小数里的前 8 个，还原成：")
    print(f"{'原值':<6}" + " ".join(f"{v:+.3f}" for v in w[16:24].tolist()))
    for name, w_hat in rows:
        print(f"{name:<6}" + " ".join(f"{v:+.3f}" for v in w_hat[16:24].tolist()))
