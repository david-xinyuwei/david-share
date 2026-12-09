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

def kernels(call, x):             # 调用一次，列出 GPU 上跑了哪些 kernel
    with torch.profiler.profile() as prof:
        call(x)
        torch.cuda.synchronize()
    gpu = [e for e in prof.events() if e.device_type.name == 'CUDA']
    return [e.name.split('<')[0] for e in gpu]   # 名字只留尖括号前面

w = torch.tensor([10., 20., 30., 40.], device='cuda')
m = TinyModel(w)
mc = torch.compile(m)             # 编译后的模型：第一次调用 mc 时才编译

for x in [batch(a) for a in sys.argv[1:]]:
    print('shape', tuple(x.shape))
    print('编译前', m(x))
    print('  kernel', kernels(m, x))
    print('编译后', mc(x))
    print('  kernel', kernels(mc, x))
