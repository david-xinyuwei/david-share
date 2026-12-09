import sys
import torch

class TinyModel(torch.nn.Module):
    def __init__(self, w):
        super().__init__()
        self.register_buffer('w', w)

    def forward(self, x):
        return x * self.w + 2.0

# 运行时输入：每个参数是一行，4 个数用逗号隔开；给几个参数就是几行
rows = [[float(v) for v in arg.split(',')] for arg in sys.argv[1:]]
x = torch.tensor(rows, device='cuda')
w = torch.tensor([10., 20., 30., 40.], device='cuda')
print('shape', tuple(x.shape))
y = TinyModel(w)(x)
print(y)
