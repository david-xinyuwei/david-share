import sys, time
import torch

class TinyModel(torch.nn.Module):
    def __init__(self, w):
        super().__init__()
        self.register_buffer('w', w)

    def forward(self, x):
        return x * self.w + 2.0

# 运行时输入：每个参数是一行，4 个数用逗号隔开；rows=N 表示自动生成 N 行
if sys.argv[1].startswith('rows='):
    n = int(sys.argv[1][5:])
    x = (torch.arange(n * 4, device='cuda') % 100).float().reshape(n, 4)
else:
    rows = [[float(v) for v in arg.split(',')] for arg in sys.argv[1:]]
    x = torch.tensor(rows, device='cuda')
w = torch.tensor([10., 20., 30., 40.], device='cuda')
print('shape', tuple(x.shape))

m = TinyModel(w)
m = torch.compile(m)                      # 只多这一行：套上 torch.compile

torch.cuda.synchronize()
t0 = time.perf_counter()
y = m(x)
torch.cuda.synchronize()
print('第一次调用', round(time.perf_counter() - t0, 3), '秒')
print(y[:2])                              # 只打印前 2 行

iters = 20000 if x.numel() < 1000 else 2000
for _ in range(500):                      # 先调 500 次，不计时
    m(x)
torch.cuda.synchronize()
t0 = time.perf_counter()
for _ in range(iters):                    # 再连着调 iters 次，计时
    m(x)
torch.cuda.synchronize()
print('之后每次', round((time.perf_counter() - t0) / iters * 1e6, 2), '微秒（连着调', iters, '次的平均）')
