import sys
import torch

class TinyModel(torch.nn.Module):
    def __init__(self, w):
        super().__init__()
        self.register_buffer('w', w)

    def forward(self, x):
        return x * self.w + 2.0

w = torch.tensor([10., 20., 30., 40.], device='cuda')
m = TinyModel(w)
rows = [[float(v) for v in r.split(',')] for r in sys.argv[1].split()]

# 不先定义 static_x：热身和录图时才把输入建出来
s = torch.cuda.Stream()
s.wait_stream(torch.cuda.current_stream())
with torch.cuda.stream(s):
    for _ in range(3):
        m(torch.tensor(rows, device='cuda'))
torch.cuda.current_stream().wait_stream(s)
g = torch.cuda.CUDAGraph()
with torch.cuda.graph(g):
    static_y = m(torch.tensor(rows, device='cuda'))
g.replay()
print(static_y)
