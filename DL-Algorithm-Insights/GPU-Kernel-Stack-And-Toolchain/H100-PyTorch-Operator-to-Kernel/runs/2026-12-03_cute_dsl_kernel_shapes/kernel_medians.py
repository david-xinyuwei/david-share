"""Per variant: the kernel time of the 3 profiled calls (median, min, max) and bytes / median time; read-only."""
import json
import os
import statistics

HERE = os.path.dirname(os.path.abspath(__file__))
r = json.load(open(os.path.join(HERE, 'out', 'result.json'), encoding='utf-8'))
BYTES = 3 * 8192 * 8192 * 4
for tk in ('trace_big', 'trace_tiny'):
    groups = {}
    for k, v in r[tk].items():
        name = k.rsplit('#', 1)[0]
        groups.setdefault(name, []).append(v)
    print(f'## {tk}: name | kernel_us median (min-max) of 3 | kernels per call | cpu_us median | GB/s from median')
    for name, vs in groups.items():
        ks = [v['gpu_kernel_us'] for v in vs]
        med = statistics.median(ks)
        cpu = statistics.median(v['cpu_us'] for v in vs)
        gbps = round(BYTES / med / 1e3, 1) if tk == 'trace_big' else ''
        print(f"{name} | {med} ({min(ks)}-{max(ks)}) | {vs[0]['n_gpu_kernels']} | {cpu} | {gbps}")
