"""Print the measured numbers of out/result.json and the SASS/resource dumps as compact tables (read-only)."""
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
r = json.load(open(os.path.join(HERE, 'out', 'result.json'), encoding='utf-8'))
BYTES = 3 * 8192 * 8192 * 4  # x, w read + y written, float32

print('time_utc', r['time_utc'], 'errors', r['errors'])
print('compile_first_call_s', r['compile_first_call_s'], 'cuda_cpp_compile_s', r['cuda_cpp_compile_s'])
print('checks', json.dumps(r['checks'], ensure_ascii=False))

print('\n## big variants (8192 x 8192 float32, %d bytes moved per call)' % BYTES)
print('name | kind | per_thread | threads | grid | pieces/thread | compile_s | first_us | gpu_us_med | wall_us | GB/s(events) | GB/s(wall) | =single | dump')
for v in r['big_variants']:
    print(' | '.join(str(x) for x in [
        v['name'], v['kind'], v['per_thread'], v['threads'], v['grid'], v.get('pieces_per_thread'), v.get('compile_s'),
        v.get('first_timed_call_us'), v.get('gpu_us_median'), v.get('wall_us_per_call'), v.get('GBps_events'),
        round(BYTES / v['wall_us_per_call'] / 1e3, 1) if v.get('wall_us_per_call') else None,
        v.get('vs_single_rounding', {}).get('equal'), len(v.get('dump_files') or [])]))

print('\n## big models')
print('name | first_us | gpu_us_med | wall_us | GB/s(events) | iters')
for k, v in r['big_models'].items():
    print(' | '.join(str(x) for x in [k, v.get('first_timed_call_us'), v.get('gpu_us_median'), v.get('wall_us_per_call'), v.get('GBps_events'), v.get('wall_iters')]))

print('\n## tiny (4 elements)')
print('name | first_us | gpu_us_med | wall_us | iters')
for k, v in r['tiny'].items():
    print(' | '.join(str(x) for x in [k, v.get('first_timed_call_us'), v.get('gpu_us_median'), v.get('wall_us_per_call'), v.get('wall_iters')]))


def short(name):
    name = re.sub(r'tensorptrf32gmemalign16o\w+?_', 'T_', name)
    return name[:90]


for tk in ('trace_big', 'trace_tiny'):
    print('\n## %s (one profiled call each)' % tk)
    for k, v in r[tk].items():
        if not k.endswith('#2'):
            continue
        print('%s cpu_us=%s launches=%s n_gpu=%s gpu_kernel_us=%s' % (k, v.get('cpu_us'), v.get('launch_calls'), v.get('n_gpu_kernels'), v.get('gpu_kernel_us')))
        for g in v.get('gpu', []):
            print('   %s dur=%s grid=%s block=%s regs=%s blocks/SM=%s occ%%=%s' % (
                short(g['name']), g.get('dur_us'), g.get('grid'), g.get('block'), g.get('registers per thread'),
                g.get('blocks per SM'), g.get('est. achieved occupancy %')))

print('\n## SASS / resource usage per compiled kernel')
dump = os.path.join(HERE, 'out', 'dsl_dump')
for sass in sorted(glob.glob(os.path.join(dump, '*.sass.txt'))):
    text = open(sass, encoding='utf-8', errors='replace').read()
    tag = re.sub(r'^.*?Tensorgmem\w+?_(\w+?)\.sm_90a.*$', r'\1', os.path.basename(sass))
    ops = {op: len(re.findall(r'\b' + re.escape(op) + r'\b', text)) for op in ('LDG.E.128', 'LDG.E', 'STG.E.128', 'STG.E', 'FFMA', 'FMUL', 'FADD')}
    res = sass.replace('.sass.txt', '.res.txt')
    reg = ''
    if os.path.exists(res):
        m = re.findall(r'REG:(\d+)', open(res, encoding='utf-8', errors='replace').read())
        reg = ','.join(m)
    print(os.path.basename(sass)[:20], '...', tag, 'REG', reg, ops)
