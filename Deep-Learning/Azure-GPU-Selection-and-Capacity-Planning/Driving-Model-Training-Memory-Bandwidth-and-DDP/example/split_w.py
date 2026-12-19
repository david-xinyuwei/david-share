# split_w.py: the other way to split, cut the weights so each process holds half (tensor parallelism)
import torch
import torch.distributed as dist

dist.init_process_group("gloo")
rank, world = dist.get_rank(), dist.get_world_size()


def show(msg):                         # process 0 prints both processes' lines in order
    msgs = [None] * world
    dist.all_gather_object(msgs, msg)
    if rank == 0:
        for r, m in enumerate(msgs):
            print(f"[process {r}] {m}", flush=True)


w = torch.load("steer.pt")["weight"].flatten()  # the 4 weights training learned
half = slice(rank * 2, rank * 2 + 2)   # process 0 holds the first 2, process 1 the last 2
new = torch.tensor([[0., 0., 1., 0.], [0., 0.5, 0.5, 0.]])
part = new[:, half] @ w[half]          # each process can compute only half of each sum
show(f"holds weights {w[half].tolist()}, half result {part.tolist()}")
dist.all_reduce(part)                  # the layer is finished only after adding the other half
show(f"after adding {part.tolist()}")
dist.destroy_process_group()
