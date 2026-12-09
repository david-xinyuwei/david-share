"""CUDA Graph and torch.compile on the simplest model y = x * w + 2, one size per process.

Same model, inputs and timing method as op_demo.py in 验证结果/H100算子实测_20261202-232000.

  python cg_demo.py <out_dir> tiny|big
writes <out_dir>/result_<size>.json, trace_<size>.json, cg_<size>.log, fx_graph_<size>.py, inductor_code_<size>.py

Variants, each called the same way many times:
  eager            the model as written
  graph            the eager call recorded once into torch.cuda.CUDAGraph, then replayed (input already in place)
  graph_copy       copy a new input into the recorded input, then replay
  compile          torch.compile(model), default mode (TorchInductor)
  compile_graph    the compiled call recorded into a torch.cuda.CUDAGraph by hand, then replayed
  reduce_overhead  torch.compile(..., mode="reduce-overhead"), PyTorch's own compile + CUDA graph
"""
import collections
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

OUT, SIZE = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, f'cg_{SIZE}.log'), 'w', encoding='utf-8')
RESULT = os.path.join(OUT, f'result_{SIZE}.json')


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


def save():
    json.dump(R, open(RESULT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


# ---- timing: the three functions of op_demo.py, unchanged except that launch_vs_done also keeps min and max ----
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
    """Wall time per call when calls run back to back."""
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
    return {'return_us_median': round(statistics.median(ret), 1), 'done_us_median': round(statistics.median(done), 1),
            'return_us_min_max': [round(min(ret), 1), round(max(ret), 1)], 'done_us_min_max': [round(min(done), 1), round(max(done), 1)]}


def summarize(path, tags):
    """Per labelled call: host-side launch calls, the GPU work they caused (matched by correlation id), CPU operators."""
    events = [e for e in json.load(open(path, encoding='utf-8'))['traceEvents'] if e.get('ph') == 'X']
    ann = {e['name']: e for e in events if e.get('cat') == 'user_annotation' and e.get('name') in tags}
    host = [e for e in events if e.get('cat') in ('cuda_runtime', 'cuda_driver')]
    ops = [e for e in events if e.get('cat') == 'cpu_op']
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

        def row(e, kind):
            r = {'kind': kind, 'name': e['name'][:220], 't_us': round(e['ts'] - t0, 2), 'dur_us': round(e['dur'], 2)}
            if kind == 'gpu':
                r['cat'] = e.get('cat')
                r['grid'], r['block'] = e.get('args', {}).get('grid'), e.get('args', {}).get('block')
            return r

        res[tag] = {
            'cpu_us': round(a['dur'], 2),
            'calls': [row(e, 'call') for e in calls if any(k in e['name'] for k in ('Launch', 'Memcpy', 'Memset'))],
            'gpu': [row(e, 'gpu') for e in sorted(gpu, key=lambda e: e['ts'])],
            'cpu_ops': [row(e, 'op') for e in ops if t0 <= e['ts'] <= t1][:40],
            'n_kernel_launch': sum('Launch' in e['name'] and 'Graph' not in e['name'] for e in calls),
            'n_graph_launch': sum('GraphLaunch' in e['name'] for e in calls),
            'n_memcpy_call': sum('Memcpy' in e['name'] for e in calls),
            'n_gpu_kernels': sum(e.get('cat') == 'kernel' for e in gpu),
            'gpu_kernel_us': round(sum(e['dur'] for e in gpu if e.get('cat') == 'kernel'), 2),
            'last_gpu_end_us': round(max((e['ts'] + e['dur'] for e in gpu), default=t0) - t0, 2),
        }
    return res


def diff(a, b):
    d = (a.float() - b.float()).abs()
    return {'equal': bool(torch.equal(a, b)), 'n_diff': int((a != b).sum()), 'max_abs_diff': float(d.max())}


try:
    import triton
    triton_version = triton.__version__
except Exception as exc:  # noqa: BLE001
    triton_version = f'ERR {exc}'
R = {'time_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'size': SIZE, 'errors': {}}
R['env'] = {
    'host': platform.node(), 'python': platform.python_version(), 'torch': torch.__version__, 'torch_cuda': torch.version.cuda,
    'triton': triton_version, 'gpu': torch.cuda.get_device_name(0),
    'nvidia_smi': sh('nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader'),
    'gcc': sh('gcc --version | head -1'),
    'dynamo_cache_size_limit': getattr(torch._dynamo.config, 'cache_size_limit', None),
    'dynamo_recompile_limit': getattr(torch._dynamo.config, 'recompile_limit', None),
}
say('ENV', json.dumps(R['env'], ensure_ascii=False))
dev = 'cuda'


class TinyModel(torch.nn.Module):
    """y = x * w + 2"""

    def __init__(self, w):
        super().__init__()
        self.register_buffer('w', w)

    def forward(self, x):
        return x * self.w + 2.0


if SIZE == 'tiny':
    x = torch.tensor([1.0, 2.0, 3.0, 4.0], device=dev)
    w = torch.tensor([10.0, 20.0, 30.0, 40.0], device=dev)
    x_new = torch.tensor([5.0, 6.0, 7.0, 8.0], device=dev)
    WALL_ITERS = 20000
else:
    N = 1 << 26
    x = torch.randn(N, device=dev, generator=torch.Generator(device=dev).manual_seed(0))
    w = torch.randn(N, device=dev, generator=torch.Generator(device=dev).manual_seed(1))
    x_new = torch.randn(N, device=dev, generator=torch.Generator(device=dev).manual_seed(2))
    WALL_ITERS = 2000
R['N'] = x.numel()
V = {}

# ---- eager ----
m = TinyModel(w)
for _ in range(3):
    m(x)
torch.cuda.synchronize()
y_eager = m(x).clone()
V['eager'] = lambda: m(x)
R['y_eager_head'] = y_eager[:4].tolist()


def build_graph(call, inp, tag):
    """Warm up on a side stream, then record one call into a CUDA graph with a static input (PyTorch docs recipe)."""
    static_x = inp.clone()
    s = torch.cuda.Stream()
    s.wait_stream(torch.cuda.current_stream())
    with torch.cuda.stream(s):
        for _ in range(3):
            call(static_x)
    torch.cuda.current_stream().wait_stream(s)
    torch.cuda.synchronize()
    g = torch.cuda.CUDAGraph()
    mem0, res0 = torch.cuda.memory_allocated(), torch.cuda.memory_reserved()
    t0 = time.perf_counter()
    with torch.cuda.graph(g):
        static_y = call(static_x)
    torch.cuda.synchronize()
    info = {'capture_ms': round((time.perf_counter() - t0) * 1e3, 3),
            'allocated_delta_bytes': torch.cuda.memory_allocated() - mem0,
            'reserved_delta_bytes': torch.cuda.memory_reserved() - res0}
    say('GRAPH', tag, json.dumps(info))
    return g, static_x, static_y, info


# ---- CUDA graph of the eager call ----
try:
    g, gx, gy, R['graph_capture'] = build_graph(lambda t: m(t), x, 'eager')
    g.replay()
    torch.cuda.synchronize()
    R['check_graph_vs_eager'] = diff(gy, y_eager)
    V['graph'] = g.replay

    def graph_copy():
        gx.copy_(x_new)
        g.replay()

    graph_copy()
    torch.cuda.synchronize()
    R['check_graph_copy_vs_eager_new_input'] = diff(gy, m(x_new))
    V['graph_copy'] = graph_copy
except Exception as exc:  # noqa: BLE001
    R['errors']['graph'] = traceback.format_exc()[-2000:]
    say('ERROR graph', exc)

# ---- the graph TorchDynamo hands to the backend (before any other compile; run_and_get_code resets Dynamo next) ----
try:
    fx_codes = []

    def show_graph(gm, example_inputs):
        fx_codes.append(gm.code)
        return gm.forward

    t0 = time.perf_counter()
    torch.compile(TinyModel(w), backend=show_graph)(x)
    torch.cuda.synchronize()
    R['fx_capture_first_call_s'] = round(time.perf_counter() - t0, 3)
    open(os.path.join(OUT, f'fx_graph_{SIZE}.py'), 'w', encoding='utf-8').write('\n# ----\n'.join(fx_codes))
    R['fx_graphs'] = len(fx_codes)
    say('FX', fx_codes[0] if fx_codes else 'none')
except Exception as exc:  # noqa: BLE001
    R['errors']['fx'] = traceback.format_exc()[-2000:]
    say('ERROR fx', exc)

# ---- torch.compile, default mode: first call compiles; keep the generated code ----
try:
    from torch._inductor.utils import run_and_get_code

    mc = torch.compile(m)
    torch.cuda.synchronize()
    t0 = time.perf_counter()
    y_c, codes = run_and_get_code(mc, x)
    torch.cuda.synchronize()
    first_s = time.perf_counter() - t0
    t0 = time.perf_counter()
    mc(x)
    torch.cuda.synchronize()
    second_us = (time.perf_counter() - t0) * 1e6
    open(os.path.join(OUT, f'inductor_code_{SIZE}.py'), 'w', encoding='utf-8').write('\n# ----\n'.join(codes))
    R['compile'] = {'first_call_s': round(first_s, 2), 'second_call_us': round(second_us, 1), 'code_modules': len(codes),
                    'triton_kernels_in_code': sum(c.count('@triton.jit') for c in codes)}
    say('COMPILE', json.dumps(R['compile']))
    y_c = mc(x).clone()
    R['check_compile_vs_eager'] = diff(y_c, y_eager)
    ref = (x.double() * w.double() + 2.0).float()
    R['check_compile_vs_single_rounding'] = diff(y_c, ref)
    R['check_eager_vs_single_rounding'] = diff(y_eager, ref)
    V['compile'] = lambda: mc(x)
except Exception as exc:  # noqa: BLE001
    R['errors']['compile'] = traceback.format_exc()[-2000:]
    say('ERROR compile', exc)

# ---- the compiled call recorded into a CUDA graph by hand ----
if 'compile' in V:
    try:
        g2, g2x, g2y, R['compile_graph_capture'] = build_graph(lambda t: mc(t), x, 'compiled')
        g2.replay()
        torch.cuda.synchronize()
        R['check_compile_graph_vs_compile'] = diff(g2y, y_c)
        V['compile_graph'] = g2.replay
    except Exception as exc:  # noqa: BLE001
        R['errors']['compile_graph'] = traceback.format_exc()[-2000:]
        say('ERROR compile_graph', exc)

# ---- torch.compile(mode="reduce-overhead"): a lambda gives it its own code object, so it never shares a cache entry ----
try:
    m_ro = TinyModel(w)
    mro = torch.compile(lambda t: m_ro(t), mode='reduce-overhead')
    times = []
    for _ in range(5):
        torch.compiler.cudagraph_mark_step_begin()
        t0 = time.perf_counter()
        mro(x)
        torch.cuda.synchronize()
        times.append(round(time.perf_counter() - t0, 4))
    R['reduce_overhead_first_calls_s'] = times
    torch.compiler.cudagraph_mark_step_begin()
    y_ro = mro(x).clone()
    R['check_reduce_overhead_vs_compile'] = diff(y_ro, y_c) if 'compile' in V else None

    def ro_call():
        torch.compiler.cudagraph_mark_step_begin()
        mro(x)

    V['reduce_overhead'] = ro_call
    say('REDUCE_OVERHEAD first calls (s):', times)
except Exception as exc:  # noqa: BLE001
    R['errors']['reduce_overhead'] = traceback.format_exc()[-2000:]
    say('ERROR reduce_overhead', exc)
save()

# ---- timing, every variant the same way ----
R['timing'] = {}
for name, fn in V.items():
    try:
        r = {'launch_vs_done': launch_vs_done(fn), 'gpu_ms_median': round(gpu_ms(fn), 5),
             'wall_us_per_call': round(wall_us(fn, WALL_ITERS), 2), 'wall_iters': WALL_ITERS}
        R['timing'][name] = r
        say('TIMING', name, json.dumps(r))
    except Exception as exc:  # noqa: BLE001
        R['errors'][f'timing_{name}'] = traceback.format_exc()[-2000:]
        say('ERROR timing', name, exc)
save()

# ---- one profiler session, every variant called 3 times under its own label ----
try:
    tags = []
    with profile(activities=[ProfilerActivity.CPU, ProfilerActivity.CUDA]) as prof:
        for name, fn in V.items():
            for k in range(3):
                tag = f'{name}#{k + 1}'
                torch.cuda.synchronize()
                with record_function(tag):
                    fn()
                torch.cuda.synchronize()
                tags.append(tag)
    path = os.path.join(OUT, f'trace_{SIZE}.json')
    prof.export_chrome_trace(path)
    R['trace'] = summarize(path, tags)
    for tag in tags:
        t = R['trace'][tag]
        if t.get('missing'):
            say('TRACE', tag, 'missing')
            continue
        say('TRACE', tag, f"cpu {t['cpu_us']}us launches {t['n_kernel_launch']} graph_launches {t['n_graph_launch']} "
                          f"memcpy {t['n_memcpy_call']} kernels {t['n_gpu_kernels']} kernel_us {t['gpu_kernel_us']} "
                          f"gpu_end {t['last_gpu_end_us']}us", '|', '; '.join(f"{g['name'][:70]} {g['dur_us']}us" for g in t['gpu']))
except Exception as exc:  # noqa: BLE001
    R['errors']['profile'] = traceback.format_exc()[-2000:]
    say('ERROR profile', exc)
save()

# ---- what a new input shape costs the default-mode compiled model ----
if SIZE == 'tiny' and 'compile' in V:
    try:
        before = dict(torch._dynamo.utils.counters.get('stats', {}))
        shapes = {}
        # w has 4 numbers, so a new input shape is a batch of rows: (2, 4), then (3, 4), then the original (4,) again
        for rows in (2, 3, 0):
            shape = (rows, 4) if rows else (4,)
            t0 = time.perf_counter()
            mc(torch.ones(shape, device=dev))
            torch.cuda.synchronize()
            shapes[str(shape)] = round(time.perf_counter() - t0, 4)
        R['new_shape_call_s'] = shapes
        R['dynamo_stats_before_after'] = [before, dict(torch._dynamo.utils.counters.get('stats', {}))]
        say('NEW SHAPE first call (s):', shapes)
    except Exception as exc:  # noqa: BLE001
        R['errors']['new_shape'] = traceback.format_exc()[-2000:]
        say('ERROR new_shape', exc)

save()
status = 'PASS' if not R['errors'] else 'PARTIAL'
say(f'CGDEMO_{SIZE.upper()}={status} variants={list(V)} errors={list(R["errors"])}')
sys.exit(0 if status == 'PASS' else 1)
