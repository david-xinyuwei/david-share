"""CuTe DSL kernels for y = x * w + 2 on the H100, in one process next to PyTorch eager, torch.compile and the
hand-written CUDA C++ operator of the last episode (muladd_op.cu).

  python cute_demo.py <out_dir>
writes <out_dir>/result.json, trace_big.json, trace_tiny.json, cute_demo.log
Kernels: cute_muladd.py. Data as in op_demo.py and cg_demo.py: 4 numbers x=[1,2,3,4], w=[10,20,30,40];
2^26 numbers, torch.randn on the GPU with seeds 0 (x) and 1 (w).
"""
import collections
import importlib.metadata
import json
import os
import platform
import statistics
import subprocess
import sys
import time
import traceback

import torch
from torch.profiler import ProfilerActivity, profile, record_function

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cutlass  # noqa: E402,F401
import cutlass.cute as cute  # noqa: E402
from cutlass.cute.runtime import from_dlpack  # noqa: E402

from cute_muladd import muladd, muladd_loop  # noqa: E402

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'cute_demo.log'), 'w', encoding='utf-8')
RESULT = os.path.join(OUT, 'result.json')
DUMP = os.environ.get('CUTE_DSL_DUMP_DIR', '')
R = {'time_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'errors': {}}
BIG_BYTES = 3 * (1 << 26) * 4  # read x, read w, write y


def say(*parts):
    line = ' '.join(str(p) for p in parts)
    print(line, flush=True)
    LOG.write(line + '\n')
    LOG.flush()


def save():
    json.dump(R, open(RESULT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


def sh(cmd):
    try:
        return subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=120).stdout.strip()
    except Exception as exc:  # noqa: BLE001 - recorded, not fatal
        return f'ERR {exc}'


def fail(key, exc):
    R['errors'][key] = traceback.format_exc()[-3000:]
    say('ERROR', key, repr(exc)[:300])


def diff(a, b):
    a, b = a.reshape(-1), b.reshape(-1)
    d = (a.float() - b.float()).abs()
    return {'equal': bool(torch.equal(a, b)), 'n_diff': int((a != b).sum()), 'max_abs_diff': float(d.max())}


# ---- timing, as in cg_demo.py; iteration counts follow the cost of one call ----
def one_call_s(fn):
    torch.cuda.synchronize()
    t0 = time.perf_counter()
    fn()
    torch.cuda.synchronize()
    return time.perf_counter() - t0


def gpu_us(fn, warm=10, iters=100):
    """Median of CUDA events around one call, in microseconds."""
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
        times.append(s.elapsed_time(e) * 1000.0)
    return statistics.median(times)


def wall_us(fn, iters=2000):
    """Wall time per call when calls run back to back."""
    for _ in range(min(200, iters)):
        fn()
    torch.cuda.synchronize()
    t0 = time.perf_counter()
    for _ in range(iters):
        fn()
    torch.cuda.synchronize()
    return (time.perf_counter() - t0) / iters * 1e6


def measure(fn, budget_s=1.0):
    t1 = one_call_s(fn)
    iters = int(min(100, max(5, budget_s / max(t1, 1e-6))))
    wall_iters = int(min(20000, max(10, budget_s / max(t1, 1e-6))))
    return {'first_timed_call_us': round(t1 * 1e6, 1), 'gpu_us_median': round(gpu_us(fn, min(10, iters), iters), 2),
            'gpu_iters': iters, 'wall_us_per_call': round(wall_us(fn, wall_iters), 2), 'wall_iters': wall_iters}


KERNEL_ARGS = ('registers per thread', 'shared memory', 'blocks per SM', 'warps per SM',
               'est. achieved occupancy %', 'stream', 'device')


def summarize(path, tags):
    """Per labelled call: launch calls on the CPU and the GPU work they caused (matched by correlation id)."""
    events = [e for e in json.load(open(path, encoding='utf-8'))['traceEvents'] if e.get('ph') == 'X']
    ann = {e['name']: e for e in events if e.get('cat') == 'user_annotation' and e.get('name') in tags}
    host = [e for e in events if e.get('cat') in ('cuda_runtime', 'cuda_driver')]
    by_corr = collections.defaultdict(list)
    for e in events:
        if e.get('cat') in ('kernel', 'gpu_memcpy', 'gpu_memset'):
            by_corr[e.get('args', {}).get('correlation')].append(e)
    res = {}
    for tag in tags:
        a = ann.get(tag)
        if not a:
            res[tag] = {'missing': True}
            continue
        t0, t1 = a['ts'], a['ts'] + a['dur']
        calls = [e for e in host if t0 <= e['ts'] <= t1]
        gpu = [k for c in calls for k in by_corr.get(c.get('args', {}).get('correlation'), [])]
        rows = []
        for e in sorted(gpu, key=lambda e: e['ts']):
            r = {'name': e['name'][:240], 'cat': e.get('cat'), 't_us': round(e['ts'] - t0, 2), 'dur_us': round(e['dur'], 2),
                 'grid': e.get('args', {}).get('grid'), 'block': e.get('args', {}).get('block')}
            r.update({k: e['args'][k] for k in KERNEL_ARGS if k in e.get('args', {})})
            rows.append(r)
        res[tag] = {
            'cpu_us': round(a['dur'], 2),
            'launch_calls': [c['name'] for c in calls if 'Launch' in c['name'] or 'Memcpy' in c['name']],
            'gpu': rows,
            'n_gpu_kernels': sum(r['cat'] == 'kernel' for r in rows),
            'gpu_kernel_us': round(sum(r['dur_us'] for r in rows if r['cat'] == 'kernel'), 2),
        }
    return res


def profile_tags(fns, trace_name, reps=3):
    tags = []
    with profile(activities=[ProfilerActivity.CPU, ProfilerActivity.CUDA]) as prof:
        for name, fn in fns.items():
            for k in range(reps):
                tag = f'{name}#{k + 1}'
                torch.cuda.synchronize()
                with record_function(tag):
                    fn()
                torch.cuda.synchronize()
                tags.append(tag)
    path = os.path.join(OUT, trace_name)
    prof.export_chrome_trace(path)
    summary = summarize(path, tags)
    for tag in tags:
        t = summary[tag]
        if t.get('missing'):
            say('TRACE', tag, 'missing')
            continue
        say('TRACE', tag, f"cpu {t['cpu_us']}us launches {t['launch_calls']} kernels {t['n_gpu_kernels']} kernel_us {t['gpu_kernel_us']}",
            '|', '; '.join(f"{g['name'][:60]} {g['dur_us']}us grid {g['grid']} block {g['block']} "
                           f"regs {g.get('registers per thread')} occ {g.get('est. achieved occupancy %')}" for g in t['gpu']))
    return summary


def dump_files():
    return set(os.listdir(DUMP)) if DUMP and os.path.isdir(DUMP) else set()


# ---- environment ----
props = torch.cuda.get_device_properties(0)
R['env'] = {
    'host': platform.node(), 'python': platform.python_version(), 'torch': torch.__version__, 'torch_cuda': torch.version.cuda,
    'nvidia_cutlass_dsl': importlib.metadata.version('nvidia-cutlass-dsl'),
    'cuda_bindings': importlib.metadata.version('cuda-bindings'),
    'gpu': props.name, 'sm_count': props.multi_processor_count,
    'max_threads_per_sm': props.max_threads_per_multi_processor, 'regs_per_sm': getattr(props, 'regs_per_multiprocessor', None),
    'l2_bytes': getattr(props, 'L2_cache_size', None), 'total_memory': props.total_memory,
    'nvidia_smi': sh('nvidia-smi --query-gpu=name,driver_version,memory.total,clocks.max.sm,clocks.max.mem --format=csv,noheader'),
    'nvcc': sh('nvcc --version | tail -2'), 'dsl_env': {k: v for k, v in os.environ.items() if k.startswith('CUTE_DSL')},
}
try:
    from cuda.bindings import driver as cu
    cu.cuInit(0)
    _, dev = cu.cuDeviceGet(0)
    A = cu.CUdevice_attribute
    R['env']['max_blocks_per_sm'] = cu.cuDeviceGetAttribute(A.CU_DEVICE_ATTRIBUTE_MAX_BLOCKS_PER_MULTIPROCESSOR, dev)[1]
    R['env']['max_threads_per_block'] = cu.cuDeviceGetAttribute(A.CU_DEVICE_ATTRIBUTE_MAX_THREADS_PER_BLOCK, dev)[1]
except Exception as exc:  # noqa: BLE001
    fail('device_attributes', exc)
say('ENV', json.dumps(R['env'], ensure_ascii=False))
dev = 'cuda'
SM = R['env']['sm_count']


class TinyModel(torch.nn.Module):
    """The model of the last episode: y = x * w + 2."""

    def __init__(self, w):
        super().__init__()
        self.register_buffer('w', w)

    def forward(self, x):
        return x * self.w + 2.0


# ---- the CuTe DSL kernel as a PyTorch operator; the model changes one line ----
_COMPILED = {}


@torch.library.custom_op('cute_demo::muladd', mutates_args=())
def cute_muladd(x: torch.Tensor, w: torch.Tensor) -> torch.Tensor:
    y = torch.empty_like(x)
    cols = min(x.numel(), 8192)
    x2, w2, y2 = (t.view(-1, cols) for t in (x, w, y))
    args = [from_dlpack(t, assumed_align=16) for t in (x2, w2, y2)]
    key = tuple(x2.shape)
    if key not in _COMPILED:  # first call with this shape: compile once
        _COMPILED[key] = cute.compile(muladd, *args, per_thread=4, threads=min(256, x2.numel() // 4))
    _COMPILED[key](*args)
    return y


class TinyModelCute(torch.nn.Module):
    """The same model; its one step now calls the CuTe DSL operator."""

    def __init__(self, w):
        super().__init__()
        self.register_buffer('w', w)

    def forward(self, x):
        return torch.ops.cute_demo.muladd(x, self.w)


# ---- data ----
N = 1 << 26
D = {
    'tiny': (torch.tensor([1.0, 2.0, 3.0, 4.0], device=dev), torch.tensor([10.0, 20.0, 30.0, 40.0], device=dev)),
    'big': (torch.randn(N, device=dev, generator=torch.Generator(device=dev).manual_seed(0)),
            torch.randn(N, device=dev, generator=torch.Generator(device=dev).manual_seed(1))),
}
REF = {}
for size, (x, w) in D.items():
    m = TinyModel(w)
    REF[size] = {'eager': m(x).clone(), 'single_rounding': (x.double() * w.double() + 2.0).float()}
say('EAGER tiny y =', REF['tiny']['eager'].tolist())
R['checks'] = {}

# ---- the CUDA C++ operator of the last episode, same source ----
HAVE_CPP = False
try:
    from torch.utils.cpp_extension import load_inline
    t0 = time.time()
    load_inline(name='demo_muladd', cpp_sources='', cuda_sources=open(os.path.join(HERE, 'muladd_op.cu'), encoding='utf-8').read(),
                is_python_module=False, extra_cuda_cflags=['-O3'], verbose=False)
    R['cuda_cpp_compile_s'] = round(time.time() - t0, 1)
    HAVE_CPP = True
    say('CPP compiled in', R['cuda_cpp_compile_s'], 's')
except Exception as exc:  # noqa: BLE001
    fail('cuda_cpp', exc)

# ---- CuTe DSL operator inside the model ----
for size, (x, w) in D.items():
    try:
        t0 = time.perf_counter()
        y = TinyModelCute(w)(x)
        torch.cuda.synchronize()
        R['checks'][f'cute_model_{size}'] = {'first_call_s': round(time.perf_counter() - t0, 3),
                                             'vs_eager': diff(y, REF[size]['eager']),
                                             'vs_single_rounding': diff(y, REF[size]['single_rounding'])}
        if size == 'tiny':
            R['checks']['cute_model_tiny']['y'] = y.tolist()
        if HAVE_CPP:
            R['checks'][f'cute_model_{size}']['vs_cuda_cpp'] = diff(y, torch.ops.demo.mymuladd(x, w, 2.0))
        say('CUTE MODEL', size, json.dumps(R['checks'][f'cute_model_{size}']))
    except Exception as exc:  # noqa: BLE001
        fail(f'cute_model_{size}', exc)
save()

# ---- CuTe DSL: change the shape (numbers per thread, threads per block, number of blocks) ----
per_sm = R['env']['max_threads_per_sm'] // 256
VARIANTS = [('grid', v, 256, None) for v in (1, 2, 4, 8, 16)]
VARIANTS += [('grid', 4, t, None) for t in (32, 64, 128, 512, 1024)]
VARIANTS += [('grid', 8, 128, None)]  # the shape TorchInductor chose for this model
VARIANTS += [('loop', 4, 256, b) for b in (1, SM, SM * per_sm)]
x, w = D['big']
x2, w2 = x.view(8192, 8192), w.view(8192, 8192)
y2 = torch.empty_like(x2)
xa, wa, ya = (from_dlpack(t, assumed_align=16) for t in (x2, w2, y2))
R['big_variants'] = []
FNS_BIG = {}
for kind, per_thread, threads, blocks in VARIANTS:
    name = f'cute_v{per_thread}_t{threads}' + (f'_b{blocks}' if kind == 'loop' else '')
    rec = {'name': name, 'kind': kind, 'per_thread': per_thread, 'threads': threads}
    pieces = N // per_thread
    rec['grid'] = blocks if kind == 'loop' else pieces // threads
    rec['pieces_per_thread'] = pieces / (rec['grid'] * threads)
    try:
        before = dump_files()
        t0 = time.perf_counter()
        if kind == 'loop':
            fn = cute.compile(muladd_loop, xa, wa, ya, per_thread=per_thread, threads=threads, blocks=blocks)
        else:
            fn = cute.compile(muladd, xa, wa, ya, per_thread=per_thread, threads=threads)
        rec['compile_s'] = round(time.perf_counter() - t0, 3)
        rec['dump_files'] = sorted(dump_files() - before)
        y2.zero_()
        fn(xa, wa, ya)
        torch.cuda.synchronize()
        rec['vs_single_rounding'] = diff(y2, REF['big']['single_rounding'])
        rec['vs_eager'] = diff(y2, REF['big']['eager'])
        call = (lambda f: (lambda: f(xa, wa, ya)))(fn)
        rec.update(measure(call))
        rec['GBps_events'] = round(BIG_BYTES / rec['gpu_us_median'] / 1e3, 1)
        FNS_BIG[name] = call
        say('VARIANT', json.dumps(rec))
    except Exception as exc:  # noqa: BLE001
        fail(name, exc)
    R['big_variants'].append(rec)
    save()

# ---- the same model four ways, 2^26 numbers ----
R['big_models'] = {}
mods = {'eager': TinyModel(w), 'cute_op': TinyModelCute(w)}
try:
    mc = torch.compile(TinyModel(w))
    t0 = time.perf_counter()
    yc = mc(x)
    torch.cuda.synchronize()
    R['compile_first_call_s'] = round(time.perf_counter() - t0, 2)
    R['checks']['torch_compile_big_vs_cute_op'] = diff(yc, TinyModelCute(w)(x))
    mods['torch_compile'] = mc
except Exception as exc:  # noqa: BLE001
    fail('torch_compile', exc)
FNS_MODEL_BIG = {f'model_{k}': (lambda mm: (lambda: mm(x)))(v) for k, v in mods.items()}
if HAVE_CPP:
    FNS_MODEL_BIG['model_cuda_cpp'] = lambda: torch.ops.demo.mymuladd(x, w, 2.0)
for name, fn in FNS_MODEL_BIG.items():
    try:
        R['big_models'][name] = measure(fn)
        R['big_models'][name]['GBps_events'] = round(BIG_BYTES / R['big_models'][name]['gpu_us_median'] / 1e3, 1)
        say('MODEL big', name, json.dumps(R['big_models'][name]))
    except Exception as exc:  # noqa: BLE001
        fail(f'big_{name}', exc)
save()

# ---- 4 numbers: kernel shapes, and the whole call from Python ----
xt, wt = D['tiny']
xt2, wt2 = xt.view(1, 4), wt.view(1, 4)
yt2 = torch.empty_like(xt2)
ta = [from_dlpack(t, assumed_align=16) for t in (xt2, wt2, yt2)]
R['tiny'] = {}
m_eager_t, m_cute_t = TinyModel(wt), TinyModelCute(wt)
FNS_TINY = {'model_eager': lambda: m_eager_t(xt), 'model_cute_op': lambda: m_cute_t(xt)}
if HAVE_CPP:
    FNS_TINY['model_cuda_cpp'] = lambda: torch.ops.demo.mymuladd(xt, wt, 2.0)
for per_thread, threads in ((4, 1), (1, 4)):
    name = f'cute_v{per_thread}_t{threads}'
    try:
        t0 = time.perf_counter()
        fn = cute.compile(muladd, *ta, per_thread=per_thread, threads=threads)
        compile_s = round(time.perf_counter() - t0, 3)
        yt2.zero_()
        fn(*ta)
        torch.cuda.synchronize()
        R['tiny'][name] = {'compile_s': compile_s, 'y': yt2.view(-1).tolist(), 'vs_eager': diff(yt2, REF['tiny']['eager'])}
        FNS_TINY[name] = (lambda f: (lambda: f(*ta)))(fn)
    except Exception as exc:  # noqa: BLE001
        fail(f'tiny_{name}', exc)
for name, fn in FNS_TINY.items():
    try:
        R['tiny'].setdefault(name, {}).update(measure(fn, budget_s=0.5))
        say('TINY', name, json.dumps(R['tiny'][name]))
    except Exception as exc:  # noqa: BLE001
        fail(f'tiny_time_{name}', exc)
save()

# ---- profiler: every variant called 3 times under its own label ----
try:
    R['trace_big'] = profile_tags({**FNS_MODEL_BIG, **FNS_BIG}, 'trace_big.json')
except Exception as exc:  # noqa: BLE001
    fail('profile_big', exc)
save()
try:
    R['trace_tiny'] = profile_tags(FNS_TINY, 'trace_tiny.json')
except Exception as exc:  # noqa: BLE001
    fail('profile_tiny', exc)
save()
status = 'PASS' if not R['errors'] else 'PARTIAL'
say(f'CUTEDEMO={status} big_variants={len(FNS_BIG)}/{len(VARIANTS)} errors={list(R["errors"])}')
sys.exit(0 if status == 'PASS' else 1)
