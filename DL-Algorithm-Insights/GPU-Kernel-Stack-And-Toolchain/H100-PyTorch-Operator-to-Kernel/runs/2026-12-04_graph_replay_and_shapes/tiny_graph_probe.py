import sys
import torch

# Two more ways of "not defining a static input", for the record (not shown on screen):
#   direct     capture with the first batch itself, then replay while batches change: does replay see the new data?
#   replay_arg pass the new batch to g.replay(...): does replay take inputs?
class TinyModel(torch.nn.Module):
    def __init__(self, w):
        super().__init__()
        self.register_buffer('w', w)

    def forward(self, x):
        return x * self.w + 2.0

mode = sys.argv[1]
w = torch.tensor([10., 20., 30., 40.], device='cuda')
m = TinyModel(w)
batches = [torch.tensor([[float(v) for v in a.split(',')]], device='cuda') for a in sys.argv[2:]]
s = torch.cuda.Stream()
s.wait_stream(torch.cuda.current_stream())
with torch.cuda.stream(s):
    for _ in range(3):
        m(batches[0])
torch.cuda.current_stream().wait_stream(s)
g = torch.cuda.CUDAGraph()
with torch.cuda.graph(g):
    static_y = m(batches[0])
for xb in batches:
    if mode == 'direct':
        g.replay()
    else:
        g.replay(xb)
    print(static_y)
