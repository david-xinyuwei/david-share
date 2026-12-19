# train_ddp.py: the same steering program as 2 processes (2 GPUs) with DistributedDataParallel
import torch
import torch.distributed as dist
from torch.nn.parallel import DistributedDataParallel as DDP
from torch.utils.data import DistributedSampler

dist.init_process_group("gloo")        # gloo on CPU; nccl on GPUs
rank, world = dist.get_rank(), dist.get_world_size()


def show(msg):                         # process 0 prints both processes' lines in order
    msgs = [None] * world
    dist.all_gather_object(msgs, msg)
    if rank == 0:
        for r, m in enumerate(msgs):
            print(f"[process {r}] {m}", flush=True)


def flat(v):
    return [round(n, 4) for n in v.flatten().tolist()]


frames = torch.tensor([[1., 0., 0., 0.],
                       [0., 1., 0., 0.],
                       [0., 0., 1., 0.],
                       [0., 0., 0., 1.]])
steer = torch.tensor([[-20.], [-10.], [10.], [20.]])
mine = list(DistributedSampler(range(4), shuffle=False))  # split the clips
show(f"got clips {[i + 1 for i in mine]}")
x, y = frames[mine], steer[mine]       # keep only this process's 2 clips

model = torch.nn.Linear(4, 1, bias=False)
torch.nn.init.zeros_(model.weight)
model = DDP(model)                     # each process holds a full copy of the model
opt = torch.optim.SGD(model.parameters(), lr=1.0)
w = model.module.weight

for step in range(1, 31):
    if step == 1:
        with model.no_sync():          # no sync yet: this process's own gradient
            ((model(x) - y) ** 2).mean().backward()
        show(f"own gradient {flat(w.grad)}")
    opt.zero_grad()
    ((model(x) - y) ** 2).mean().backward()  # gradient, averaged with the other process
    if step == 1:
        show(f"gradient after sync {flat(w.grad)}")
    opt.step()
    if step in (1, 2, 3, 30):
        show(f"weights after step {step} {flat(w)}")

new = torch.tensor([[0., 0., 1., 0.], [0., 0.5, 0.5, 0.]])
show(f"2 new frames, each process alone {flat(model.module(new))}")
if rank == 0:
    torch.save(model.module.state_dict(), "steer.pt")
    print("saved steer.pt", flush=True)
dist.destroy_process_group()
