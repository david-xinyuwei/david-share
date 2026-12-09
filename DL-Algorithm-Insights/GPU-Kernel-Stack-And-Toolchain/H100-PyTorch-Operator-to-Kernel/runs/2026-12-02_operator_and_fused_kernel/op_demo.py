"""Simplest model -> GPU operators -> kernels -> a new GPU operator (entry + kernel), measured on one GPU.

python op_demo.py <out_dir>   writes <out_dir>/result.json, trace_*.json, muladd_op.cu and op_demo.log
"""
import json
import os
import platform
import statistics
import subprocess
import sys
import time

import torch
from torch.profiler import ProfilerActivity, profile

OUT = sys.argv[1] if len(sys.argv) > 1 else 'out'
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'op_demo.log'), 'w', encoding='utf-8')


def say(*parts):
    line = ' '.join(str(p) for p in parts)
    print(line, flush=True)
    LOG.write(line + '\n')
    LOG.flush()


def sh(cmd):
    try:
        return subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=120).stdout.strip()
    except Exception as exc:  # noqa: BLE001 - recorded, not fatal
        return f'ERR {exc}'


def trace_rows(path, ops):
    """Operator calls, kernel launches and kernels from a chrome trace, in time order."""
    events = json.load(open(path, encoding='utf-8'))['traceEvents']
    rows = []
    for e in events:
        if e.get('ph') != 'X':
            continue
        cat, name, args = e.get('cat', ''), e.get('name', ''), e.get('args', {})
        if cat == 'cpu_op' and name in ops:
            rows.append({'kind': 'operator', 'name': name, 'ts': e['ts'], 'dur_us': e['dur']})
        elif cat == 'cuda_runtime' and 'LaunchKernel' in name:
            rows.append({'kind': 'launch', 'name': name, 'ts': e['ts'], 'dur_us': e['dur'], 'correlation': args.get('correlation')})
        elif cat == 'kernel':
            rows.append({'kind': 'kernel', 'name': name, 'ts': e['ts'], 'dur_us': e['dur'], 'grid': args.get('grid'),
                         'block': args.get('block'), 'correlation': args.get('correlation')})
    rows.sort(key=lambda r: r['ts'])
    t0 = rows[0]['ts'] if rows else 0
    for r in rows:
        r['t_us'] = round(r.pop('ts') - t0, 2)
        r['dur_us'] = round(r['dur_us'], 2)
    return rows


def profiled(tag, fn, ops):
    with profile(activities=[ProfilerActivity.CPU, ProfilerActivity.CUDA]) as prof:
        out = fn()
        torch.cuda.synchronize()
    path = os.path.join(OUT, f'trace_{tag}.json')
    prof.export_chrome_trace(path)
    rows = trace_rows(path, ops)
    for r in rows:
        extra = f" grid={r.get('grid')} block={r.get('block')}" if r['kind'] == 'kernel' else ''
        say(f'  TRACE {tag} t={r["t_us"]:>9}us dur={r["dur_us"]:>9}us {r["kind"]:<8} {r["name"][:150]}{extra}')
    return out, rows


def gpu_ms(fn, warm=10, iters=100):
    """Median GPU time of one call, CUDA events around it."""
    for _ in range(warm):
        fn()
    torch.cuda.synchronize()
    start, end = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
    times = []
    for _ in range(iters):
        start.record()
        fn()
        end.record()
        end.synchronize()
        times.append(start.elapsed_time(end))
    return statistics.median(times)


def wall_us(fn, iters=20000):
    """Wall time per call when calls run back to back: what a small model step costs."""
    for _ in range(500):
        fn()
    torch.cuda.synchronize()
    t0 = time.perf_counter()
    for _ in range(iters):
        fn()
    torch.cuda.synchronize()
    return (time.perf_counter() - t0) / iters * 1e6


def launch_vs_done(fn, reps=30):
    """How long the call takes to return on the CPU, against when the GPU has finished."""
    ret, done = [], []
    for _ in range(reps):
        torch.cuda.synchronize()
        t0 = time.perf_counter()
        fn()
        t1 = time.perf_counter()
        torch.cuda.synchronize()
        t2 = time.perf_counter()
        ret.append((t1 - t0) * 1e6)
        done.append((t2 - t0) * 1e6)
    return {'return_us_median': round(statistics.median(ret), 1), 'done_us_median': round(statistics.median(done), 1)}


R = {'time_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}
R['env'] = {
    'host': platform.node(), 'python': platform.python_version(), 'torch': torch.__version__, 'torch_cuda': torch.version.cuda,
    'gpu': torch.cuda.get_device_name(0),
    'nvidia_smi': sh('nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader'),
    'nvcc': sh('nvcc --version | tail -2'),
}
say('ENV', json.dumps(R['env'], ensure_ascii=False))
dev = 'cuda'


# ---- Stage 1: the simplest model, written with ready-made operators ----
class TinyModel(torch.nn.Module):
    """y = x * w + 2"""

    def __init__(self, w):
        super().__init__()
        self.register_buffer('w', w)

    def forward(self, x):
        return x * self.w + 2.0


x = torch.tensor([1.0, 2.0, 3.0, 4.0], device=dev)
w = torch.tensor([10.0, 20.0, 30.0, 40.0], device=dev)
m1 = TinyModel(w)
for _ in range(3):
    y = m1(x)
torch.cuda.synchronize()
say('STAGE1 x =', x.tolist(), 'w =', w.tolist(), '-> y = x*w+2 =', y.tolist())
y, rows = profiled('tiny_eager', lambda: m1(x), {'aten::mul', 'aten::add'})
R['stage1'] = {'x': x.tolist(), 'w': w.tolist(), 'y': y.tolist(), 'trace': rows}

# ---- Stage 2: the same two operators on 2^26 numbers: their kernels and launch configuration ----
N = 1 << 26
a = torch.randn(N, device=dev, generator=torch.Generator(device=dev).manual_seed(0))
b = torch.randn(N, device=dev, generator=torch.Generator(device=dev).manual_seed(1))
mbig = TinyModel(b)
for _ in range(3):
    mbig(a)
torch.cuda.synchronize()
yb, rows_big = profiled('big_eager', lambda: mbig(a), {'aten::mul', 'aten::add'})
R['stage2'] = {'N': N, 'bytes_per_tensor': N * 4, 'trace': rows_big,
               'launch_vs_done_big': launch_vs_done(lambda: mbig(a)),
               'launch_vs_done_tiny': launch_vs_done(lambda: m1(x))}
say('STAGE2 launch vs done (big, us):', R['stage2']['launch_vs_done_big'], ' tiny:', R['stage2']['launch_vs_done_tiny'])

# ---- Stage 3: a new GPU operator: entry (C++, CPU) + kernel (GPU), registered as demo::mymuladd ----
CUDA_SRC = r'''
#include <torch/all.h>
#include <torch/library.h>
#include <ATen/cuda/CUDAContext.h>

// kernel: runs on the GPU, one thread per number
__global__ void muladd_kernel(int64_t numel, const float* a, const float* b, float c, float* result) {
  int64_t idx = (int64_t)blockIdx.x * blockDim.x + threadIdx.x;
  if (idx < numel) result[idx] = a[idx] * b[idx] + c;
}

// entry: runs on the CPU, checks, allocates the output, sets grid and block, launches the kernel
at::Tensor mymuladd_cuda(const at::Tensor& a, const at::Tensor& b, double c) {
  TORCH_CHECK(a.sizes() == b.sizes(), "a and b must have the same shape");
  TORCH_CHECK(a.dtype() == at::kFloat && b.dtype() == at::kFloat, "float32 only");
  at::Tensor a_c = a.contiguous();
  at::Tensor b_c = b.contiguous();
  at::Tensor result = at::empty(a_c.sizes(), a_c.options());
  int64_t numel = a_c.numel();
  int threads = 256;
  int64_t blocks = (numel + threads - 1) / threads;
  cudaStream_t stream = at::cuda::getCurrentCUDAStream();
  muladd_kernel<<<blocks, threads, 0, stream>>>(numel, a_c.data_ptr<float>(), b_c.data_ptr<float>(), (float)c,
                                                result.data_ptr<float>());
  return result;
}

// registration: the name demo::mymuladd, and which entry to use on CUDA devices
TORCH_LIBRARY(demo, m) {
  m.def("mymuladd(Tensor a, Tensor b, float c) -> Tensor");
}
TORCH_LIBRARY_IMPL(demo, CUDA, m) {
  m.impl("mymuladd", &mymuladd_cuda);
}
'''
open(os.path.join(OUT, 'muladd_op.cu'), 'w', encoding='utf-8').write(CUDA_SRC)
from torch.utils.cpp_extension import load_inline  # noqa: E402

t0 = time.time()
lib_path = load_inline(name='demo_muladd', cpp_sources='', cuda_sources=CUDA_SRC, is_python_module=False,
                       extra_cuda_cflags=['-O3'], verbose=False)
compile_s = round(time.time() - t0, 1)
say('STAGE3 compiled in', compile_s, 's ->', lib_path)

reg = {}
for key in ('CUDA', 'CPU'):
    try:
        reg[key] = bool(torch._C._dispatch_has_kernel_for_dispatch_key('demo::mymuladd', key))
    except Exception as exc:  # noqa: BLE001
        reg[key] = f'ERR {exc}'
try:
    torch.ops.demo.mymuladd(torch.ones(4), torch.ones(4), 2.0)
    cpu_call = 'no error'
except Exception as exc:  # noqa: BLE001
    cpu_call = str(exc).strip().splitlines()[0][:300]
say('STAGE3 registered for CUDA:', reg.get('CUDA'), ' CPU:', reg.get('CPU'), ' | call with CPU tensors ->', cpu_call)


class TinyModelNewOp(torch.nn.Module):
    """The same model, its one step now calls the new GPU operator."""

    def __init__(self, w):
        super().__init__()
        self.register_buffer('w', w)

    def forward(self, x):
        return torch.ops.demo.mymuladd(x, self.w, 2.0)


m2 = TinyModelNewOp(w)
for _ in range(3):
    y2 = m2(x)
torch.cuda.synchronize()
say('STAGE3 new op: y =', y2.tolist(), ' same as stage 1:', torch.equal(y, y2))
y2, rows2 = profiled('tiny_newop', lambda: m2(x), {'demo::mymuladd'})
m2big = TinyModelNewOp(b)
yb2, rows2b = profiled('big_newop', lambda: m2big(a), {'demo::mymuladd'})
diff = (yb - yb2).abs()
R['stage3'] = {'compile_s': compile_s, 'lib': lib_path, 'registered': reg, 'cpu_call': cpu_call, 'y': y2.tolist(),
               'equal_tiny': torch.equal(y, y2), 'equal_big': torch.equal(yb, yb2), 'max_abs_diff_big': float(diff.max()),
               'n_diff_big': int((diff > 0).sum()), 'trace_tiny': rows2, 'trace_big': rows2b,
               'launch_vs_done_big': launch_vs_done(lambda: m2big(a)), 'launch_vs_done_tiny': launch_vs_done(lambda: m2(x))}
say('STAGE3 big: equal', R['stage3']['equal_big'], 'max abs diff', R['stage3']['max_abs_diff_big'],
    'numbers that differ', R['stage3']['n_diff_big'], 'of', N)

# ---- Stage 4: why write it: time and memory traffic, big and tiny ----
eager_ms, newop_ms = gpu_ms(lambda: mbig(a)), gpu_ms(lambda: m2big(a))
moved_eager, moved_newop = 5 * N * 4, 3 * N * 4
tiny_eager_us, tiny_newop_us = wall_us(lambda: m1(x)), wall_us(lambda: m2(x))
R['stage4'] = {
    'big': {'N': N, 'eager_ms': round(eager_ms, 4), 'newop_ms': round(newop_ms, 4), 'speedup': round(eager_ms / newop_ms, 2),
            'bytes_eager': moved_eager, 'bytes_newop': moved_newop,
            'GBps_eager': round(moved_eager / eager_ms / 1e6, 1), 'GBps_newop': round(moved_newop / newop_ms / 1e6, 1)},
    'tiny': {'N': 4, 'eager_us_per_call': round(tiny_eager_us, 2), 'newop_us_per_call': round(tiny_newop_us, 2),
             'speedup': round(tiny_eager_us / tiny_newop_us, 2)},
}
say('STAGE4', json.dumps(R['stage4'], ensure_ascii=False))
json.dump(R, open(os.path.join(OUT, 'result.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
say('OPDEMO=PASS')
