"""Which PyTorch operators and which GPU kernels run for C = A·Bᵀ on MI300X, next to the tutorial's FlyDSL v0 kernel.

  cd <tutorial>/kernels/gemm && python3 op_profile.py <out dir>
  OP_TEST_CPU=1 python3 op_profile.py <out dir>     # code-path check without a GPU (Linear case only)

Per case it writes trace_<case>.json (torch.profiler Chrome trace), table_<case>.txt (key_averages) and
events_<case>.json (every profiler event: name, device type, start/end, input shapes, CPU parent, kernels attributed).
"""
import json
import os
import statistics
import sys

import torch
import torch.nn.functional as F
from torch.profiler import ProfilerActivity, profile

OUT = sys.argv[1] if len(sys.argv) > 1 else 'op_out'
TEST_CPU = os.environ.get('OP_TEST_CPU') == '1'
DEV = 'cpu' if TEST_CPU else 'cuda'
os.makedirs(OUT, exist_ok=True)
summary = {}


def sync():
    if not TEST_CPU:
        torch.cuda.synchronize()


def dump(prof, case):
    prof.export_chrome_trace(os.path.join(OUT, f'trace_{case}.json'))
    ka = prof.key_averages(group_by_input_shape=True)
    try:
        table = ka.table(sort_by='cpu_time_total', row_limit=40, max_name_column_width=160)
    except TypeError:
        table = ka.table(sort_by='cpu_time_total', row_limit=40)
    with open(os.path.join(OUT, f'table_{case}.txt'), 'w', encoding='utf-8') as f:
        f.write(table)
    rows = []
    for e in prof.events():
        tr = getattr(e, 'time_range', None)
        parent = getattr(e, 'cpu_parent', None)
        rows.append({
            'id': getattr(e, 'id', None), 'name': e.name, 'device_type': str(getattr(e, 'device_type', '')),
            'start_us': getattr(tr, 'start', None), 'end_us': getattr(tr, 'end', None),
            'input_shapes': getattr(e, 'input_shapes', None), 'thread': getattr(e, 'thread', None),
            'cpu_parent': parent.name if parent is not None else None,
            'kernels': [{'name': k.name, 'device': k.device, 'duration_us': k.duration} for k in getattr(e, 'kernels', [])],
        })
    with open(os.path.join(OUT, f'events_{case}.json'), 'w', encoding='utf-8') as f:
        json.dump(rows, f, ensure_ascii=False, indent=1, default=str)
    kernels = sorted({k['name'] for r in rows for k in r['kernels']})
    summary[case] = {'events': len(rows), 'kernels': kernels}
    print(f'{case}: {len(rows)} events; kernels attributed to CPU events: {kernels}')


def record(case, fn, warm=5):
    for _ in range(warm):
        fn()
    sync()
    acts = [ProfilerActivity.CPU] if TEST_CPU else [ProfilerActivity.CPU, ProfilerActivity.CUDA]
    with profile(activities=acts, record_shapes=True) as prof:
        out = fn()
        sync()
    dump(prof, case)
    return out


def time_us(fn, n=20):
    starts = [torch.cuda.Event(enable_timing=True) for _ in range(n)]
    ends = [torch.cuda.Event(enable_timing=True) for _ in range(n)]
    for s, e in zip(starts, ends):
        s.record()
        fn()
        e.record()
    torch.cuda.synchronize()
    return statistics.median(s.elapsed_time(e) * 1000 for s, e in zip(starts, ends))


info = {'torch': torch.__version__, 'hip': getattr(torch.version, 'hip', None),
        'TORCH_BLAS_PREFER_HIPBLASLT': os.environ.get('TORCH_BLAS_PREFER_HIPBLASLT')}
try:
    info['preferred_blas_library'] = str(torch.backends.cuda.preferred_blas_library())
except Exception as ex:  # noqa: BLE001 - record whatever this torch build says
    info['preferred_blas_library'] = f'error: {ex!r}'
if not TEST_CPU:
    info['device'] = torch.cuda.get_device_name(0)
print(json.dumps(info))
summary['info'] = info

# 1. The 32 x 32 x 32 example as a Linear layer: weight = B (N rows, K columns), y = A · Bᵀ.
M = N = K = 32
A = torch.arange(1, M + 1).repeat_interleave(K).view(M, K).to(torch.bfloat16).to(DEV)
B = torch.arange(1, N + 1).repeat_interleave(K).view(N, K).to(torch.bfloat16).to(DEV)
lin = torch.nn.Linear(K, N, bias=False, device=DEV, dtype=torch.bfloat16)
with torch.no_grad():
    lin.weight.copy_(B)
    y = record('linear_32', lambda: lin(A))
print('linear_32: weight', tuple(lin.weight.shape), 'y', tuple(y.shape), y.dtype, 'y[3,5] =', y[3, 5].item())
summary['linear_32_y35'] = y[3, 5].item()

if not TEST_CPU:
    # 2. The same numbers through the tutorial's FlyDSL v0 kernel (as in example_32x32x32.py).
    import flydsl.compiler as flyc
    import flydsl.expr as fx
    from v0 import build_v0
    C = torch.zeros(M, N, dtype=torch.float32, device=DEV)
    launcher = build_v0(32, 32, 1, M, N, K)
    stream = torch.cuda.current_stream().cuda_stream
    hints = {'opt_level': 2, 'llvm_options': {'amdgpu-mfma-vgpr-form': False}}
    compiled = flyc.compile[hints](launcher, A, B, C, fx.Stream(stream))
    record('flydsl_v0_32', lambda: compiled(A, B, C, fx.Stream(stream)))
    print('flydsl_v0_32: C[3,5] =', C[3, 5].item(), C.dtype)
    summary['flydsl_v0_32_c35'] = C[3, 5].item()

    # 3. The real size of bench.py on 304 CUs, bf16 inputs made as in bench.py; torch.matmul(A, B.T) is bench.py's torch row.
    M2, N2, K2 = 8192, 9728, 8192
    torch.manual_seed(0)
    A2 = torch.randn(M2, K2, dtype=torch.bfloat16, device=DEV) / K2 ** 0.5
    B2 = torch.randn(N2, K2, dtype=torch.bfloat16, device=DEV) / K2 ** 0.5
    flop = 2 * M2 * N2 * K2
    with torch.no_grad():
        for case, fn in (('linear_real', lambda: F.linear(A2, B2)), ('matmul_real', lambda: torch.matmul(A2, B2.T))):
            y2 = record(case, fn)
            us = time_us(fn)
            summary[f'{case}_timing'] = {'median_us': round(us, 1), 'tflops': round(flop / us / 1e6, 1),
                                         'out_shape': list(y2.shape), 'out_dtype': str(y2.dtype)}
            print(f'{case}: y {tuple(y2.shape)} {y2.dtype}; median of 20: {us:.1f} us, {flop / us / 1e6:.1f} TFLOPS')

with open(os.path.join(OUT, 'summary.json'), 'w', encoding='utf-8') as f:
    json.dump(summary, f, ensure_ascii=False, indent=1, default=str)
print('OP_PROFILE_DONE')
