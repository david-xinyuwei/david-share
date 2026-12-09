import sys
import torch

class TinyModel(torch.nn.Module):
    def __init__(self, w):
        super().__init__()
        self.register_buffer('w', w)

    def forward(self, x):
        return x * self.w + 2.0

def batch(arg):                   # 一个参数是一批：行之间用空格隔开
    rows = [[float(v) for v in r.split(',')] for r in arg.split()]
    return torch.tensor(rows, device='cuda')

w = torch.tensor([10., 20., 30., 40.], device='cuda')
m = TinyModel(w)
mc = torch.compile(m)             # 先编译
batches = [batch(a) for a in sys.argv[1:]]

static_x = batches[0].clone()     # 再录图。第一步：按第一批定死形状
s = torch.cuda.Stream()           # 第二步：热身 3 次，第一次调用 mc 时编译
s.wait_stream(torch.cuda.current_stream())
with torch.cuda.stream(s):
    for _ in range(3):
        mc(static_x)
torch.cuda.current_stream().wait_stream(s)
g = torch.cuda.CUDAGraph()        # 第三步：录图，录进去的是编译出的 kernel
with torch.cuda.graph(g):
    static_y = mc(static_x)
print('shape', tuple(static_x.shape))

for xb in batches:                # 以后每批：拷进去，再重放
    static_x.copy_(xb)            # 形状对不上，这一行报错
    g.replay()
    print(static_y)

with torch.profiler.profile() as prof:
    g.replay()
    torch.cuda.synchronize()
print('kernel', [e.name.split('<')[0] for e in prof.events() if e.device_type.name == 'CUDA'])
