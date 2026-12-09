"""Second pass on the same H100, fresh process: the new operator's kernel row, why big-N bits differ, 3 timing repeats.

python op_trace2.py <out_dir>   reads <out_dir>/muladd_op.cu (stage-3 source of op_demo.py); writes result2.json,
trace2_*.json, sass_muladd.txt, sass_muladd_nofma.txt and op_trace2.log into <out_dir>

Why: in op_demo.py the profiler recorded no GPU kernel event for demo::mymuladd (only the operator and its
cudaLaunchKernel), and on 2^26 numbers 10,664,192 results differed from the two-operator path by at most 9.5e-07.
"""
import json
import os
import statistics
import subprocess
import sys
import time

import torch
from torch.profiler import ProfilerActivity, profile
from torch.utils.cpp_extension import load_inline

OUT = sys.argv[1] if len(sys.argv) > 1 else 'out'
LOG = open(os.path.join(OUT, 'op_trace2.log'), 'w', encoding='utf-8')


def say(*parts):
    line = ' '.join(str(p) for p in parts)
    print(line, flush=True)
    LOG.write(line + '\n')
    LOG.flush()


SRC = open(os.path.join(OUT, 'muladd_op.cu'), encoding='utf-8').read()
t0 = time.time()
lib = load_inline(name='demo_muladd', cpp_sources='', cuda_sources=SRC, is_python_module=False,
                  extra_cuda_cflags=['-O3'], verbose=False)
load_s = round(time.time() - t0, 2)
say('LOAD cached build in', load_s, 's ->', lib)

NOFMA_SRC = r'''
#include <torch/all.h>
#include <torch/library.h>
#include <ATen/cuda/CUDAContext.h>

// same kernel, but multiply and add are rounded separately, as the two-operator path does
__global__ void muladd_nofma_kernel(int64_t numel, const float* a, const float* b, float c, float* result) {
  int64_t idx = (int64_t)blockIdx.x * blockDim.x + threadIdx.x;
  if (idx < numel) result[idx] = __fadd_rn(__fmul_rn(a[idx], b[idx]), c);
}

at::Tensor mymuladd_nofma_cuda(const at::Tensor& a, const at::Tensor& b, double c) {
  TORCH_CHECK(a.sizes() == b.sizes(), "a and b must have the same shape");
  at::Tensor a_c = a.contiguous();
  at::Tensor b_c = b.contiguous();
  at::Tensor result = at::empty(a_c.sizes(), a_c.options());
  int64_t numel = a_c.numel();
  int threads = 256;
  int64_t blocks = (numel + threads - 1) / threads;
  muladd_nofma_kernel<<<blocks, threads, 0, at::cuda::getCurrentCUDAStream()>>>(
      numel, a_c.data_ptr<float>(), b_c.data_ptr<float>(), (float)c, result.data_ptr<float>());
  return result;
}

TORCH_LIBRARY(demo_nofma, m) {
  m.def("mymuladd(Tensor a, Tensor b, float c) -> Tensor");
}
TORCH_LIBRARY_IMPL(demo_nofma, CUDA, m) {
  m.impl("mymuladd", &mymuladd_nofma_cuda);
}
'''
t0 = time.time()
lib2 = load_inline(name='demo_muladd_nofma', cpp_sources='', cuda_sources=NOFMA_SRC, is_python_module=False,
                   extra_cuda_cflags=['-O3'], verbose=False)
say('BUILD nofma in', round(time.time() - t0, 1), 's ->', lib2)


def sass(path, tag):
    text = subprocess.run(f'cuobjdump -sass {path}', shell=True, capture_output=True, text=True).stdout
    open(os.path.join(OUT, f'sass_{tag}.txt'), 'w', encoding='utf-8').write(text)
    rows = [ln.strip() for ln in text.splitlines() if any(op in ln for op in (' FFMA', ' FMUL', ' FADD', 'Function :'))]
    for r in rows:
        say('  SASS', tag, r[:160])
    return rows


R = {'time_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'load_cached_s': load_s,
     'sass_muladd': sass(lib, 'muladd'), 'sass_muladd_nofma': sass(lib2, 'muladd_nofma')}

dev = 'cuda'
op, op_nofma = torch.ops.demo.mymuladd, torch.ops.demo_nofma.mymuladd
x = torch.tensor([1.0, 2.0, 3.0, 4.0], device=dev)
w = torch.tensor([10.0, 20.0, 30.0, 40.0], device=dev)
N = 1 << 26
a = torch.randn(N, device=dev, generator=torch.Generator(device=dev).manual_seed(0))
b = torch.randn(N, device=dev, generator=torch.Generator(device=dev).manual_seed(1))
for _ in range(3):
    op(x, w, 2.0)
    op(a, b, 2.0)
    op_nofma(a, b, 2.0)
torch.cuda.synchronize()


def trace(tag, fn, names):
    with profile(activities=[ProfilerActivity.CPU, ProfilerActivity.CUDA]) as prof:
        fn()
        torch.cuda.synchronize()
    path = os.path.join(OUT, f'trace2_{tag}.json')
    prof.export_chrome_trace(path)
    cats, rows = {}, []
    for e in json.load(open(path, encoding='utf-8'))['traceEvents']:
        cat, name, args = e.get('cat', ''), e.get('name', ''), e.get('args', {})
        cats[cat] = cats.get(cat, 0) + 1
        if e.get('ph') != 'X':
            continue
        if cat == 'cpu_op' and name in names:
            rows.append({'kind': 'operator', 'name': name, 'ts': e['ts'], 'dur_us': e['dur']})
        elif cat == 'cuda_runtime' and 'LaunchKernel' in name:
            rows.append({'kind': 'launch', 'name': name, 'ts': e['ts'], 'dur_us': e['dur'], 'correlation': args.get('correlation')})
        elif cat == 'kernel':
            rows.append({'kind': 'kernel', 'name': name, 'ts': e['ts'], 'dur_us': e['dur'], 'grid': args.get('grid'),
                         'block': args.get('block'), 'correlation': args.get('correlation')})
    rows.sort(key=lambda r: r['ts'])
    start = rows[0]['ts'] if rows else 0
    for r in rows:
        r['t_us'] = round(r.pop('ts') - start, 2)
        r['dur_us'] = round(r['dur_us'], 2)
        extra = f" grid={r.get('grid')} block={r.get('block')}" if r['kind'] == 'kernel' else ''
        say(f'  TRACE2 {tag} t={r["t_us"]:>9}us dur={r["dur_us"]:>9}us {r["kind"]:<8} {r["name"][:120]}{extra}')
    say('  CATS', tag, json.dumps(cats))
    return {'rows': rows, 'cats': cats}


R['trace_tiny_newop'] = trace('tiny_newop', lambda: op(x, w, 2.0), {'demo::mymuladd'})
R['trace_big_newop'] = trace('big_newop', lambda: op(a, b, 2.0), {'demo::mymuladd'})

# Why big-N results differ: FFMA rounds a*b+c once; the two-operator path rounds a*b, stores it, then adds.
y_eager = a * b + 2.0
y_new = op(a, b, 2.0)
y_nofma = op_nofma(a, b, 2.0)
y_once = (a.double() * b.double() + 2.0).float()  # exact product in float64, then one rounding to float32
torch.cuda.synchronize()
R['bits'] = {
    'N': N,
    'new_vs_eager_differ': int((y_new != y_eager).sum()),
    'new_vs_eager_max_abs': float((y_new - y_eager).abs().max()),
    'nofma_vs_eager_differ': int((y_nofma != y_eager).sum()),
    'new_vs_one_rounding_differ': int((y_new != y_once).sum()),
    'eager_vs_one_rounding_differ': int((y_eager != y_once).sum()),
}
say('BITS', json.dumps(R['bits']))


class TinyModel(torch.nn.Module):
    def __init__(self, w):
        super().__init__()
        self.register_buffer('w', w)

    def forward(self, x):
        return x * self.w + 2.0


class TinyModelNewOp(TinyModel):
    def forward(self, x):
        return torch.ops.demo.mymuladd(x, self.w, 2.0)


def gpu_ms(fn, warm=10, iters=100):
    for _ in range(warm):
        fn()
    torch.cuda.synchronize()
    s, e = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
    times = []
    for _ in range(iters):
        s.record()
        fn()
        e.record()
        e.synchronize()
        times.append(s.elapsed_time(e))
    return statistics.median(times)


def wall_us(fn, iters=20000):
    for _ in range(500):
        fn()
    torch.cuda.synchronize()
    t = time.perf_counter()
    for _ in range(iters):
        fn()
    torch.cuda.synchronize()
    return (time.perf_counter() - t) / iters * 1e6


mbig, m2big, m1, m2 = TinyModel(b), TinyModelNewOp(b), TinyModel(w), TinyModelNewOp(w)
reps = []
for i in range(3):
    e_ms, n_ms = gpu_ms(lambda: mbig(a)), gpu_ms(lambda: m2big(a))
    nf_ms = gpu_ms(lambda: op_nofma(a, b, 2.0))
    te, tn = wall_us(lambda: m1(x)), wall_us(lambda: m2(x))
    rep = {'eager_ms': round(e_ms, 4), 'newop_ms': round(n_ms, 4), 'nofma_ms': round(nf_ms, 4),
           'speedup_big': round(e_ms / n_ms, 2), 'tiny_eager_us': round(te, 2), 'tiny_newop_us': round(tn, 2),
           'speedup_tiny': round(te / tn, 2)}
    reps.append(rep)
    say('REPEAT', i + 1, json.dumps(rep))
R['repeats'] = reps
json.dump(R, open(os.path.join(OUT, 'result2.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
say('OPTRACE2=PASS')
