"""Read the returned profiler traces and the rocprofv3 kernel trace; print, per case, the chain
operator (aten::…) -> launch (HIP runtime call) -> kernel, and every dispatch with grid, workgroup, LDS and registers.

  python op_chain.py <run dir>      writes <run dir>\\analysis\\op_chain.txt and op_chain.json
"""
import csv
import json
import sys
from pathlib import Path

RUN = Path(sys.argv[1])
OP = RUN / 'vm' / 'results' / 'out' / 'op'
CASES = ['linear_32', 'flydsl_v0_32', 'linear_real', 'matmul_real']
lines, data = [], {}


def say(s=''):
    lines.append(s)
    print(s)


def chain(case):
    p = OP / f'trace_{case}.json'
    if not p.exists():
        say(f'{case}: no trace')
        return
    ev = json.loads(p.read_text(encoding='utf-8')).get('traceEvents', [])
    x = [e for e in ev if e.get('ph') == 'X']
    ops = [e for e in x if e.get('cat') == 'cpu_op']
    rt = [e for e in x if e.get('cat') in ('cuda_runtime', 'cuda_driver')]
    ks = [e for e in x if e.get('cat') == 'kernel']
    out = []
    for k in ks:
        corr = (k.get('args') or {}).get('correlation')
        launch = next((r for r in rt if (r.get('args') or {}).get('correlation') == corr), None)
        stack = []
        if launch:
            t0, tid = launch['ts'], launch.get('tid')
            stack = sorted((o for o in ops if o.get('tid') == tid and o['ts'] <= t0 <= o['ts'] + o.get('dur', 0)),
                           key=lambda o: o['ts'])
        row = {'operators': [o['name'] for o in stack], 'launch': launch['name'] if launch else None,
               'launch_us': round(launch.get('dur', 0), 1) if launch else None, 'kernel': k['name'],
               'kernel_us': round(k.get('dur', 0), 1),
               'kernel_args': {a: v for a, v in (k.get('args') or {}).items() if a in ('grid', 'block', 'registers per thread', 'shared memory', 'device', 'stream', 'queue')}}
        out.append(row)
        say(f'{case}: ' + ' > '.join(row['operators'] or ['(no PyTorch operator)']) + f' | launch {row["launch"]} {row["launch_us"]} us'
            + f' | kernel {row["kernel"]} {row["kernel_us"]} us {row["kernel_args"]}')
    if not ks:
        say(f'{case}: no kernel events in the trace; cpu ops: {sorted({o["name"] for o in ops})}; runtime: {sorted({r["name"] for r in rt})}')
    data[case] = out


say('== torch.profiler: operator > launch > kernel')
for c in CASES:
    chain(c)
s = OP / 'summary.json'
if s.exists():
    data['summary'] = json.loads(s.read_text(encoding='utf-8'))
    say('== summary.json')
    say(json.dumps(data['summary'], ensure_ascii=False))
say('== rocprofv3 kernel trace (op_kernels.py, in dispatch order)')
kt = sorted((OP / 'rocprof').rglob('kt_kernel_trace.csv'))
data['rocprof'] = []
for f in kt:
    with f.open(encoding='utf-8', newline='') as fh:
        for r in csv.DictReader(fh):
            d = {'kernel': r.get('Kernel_Name'), 'grid': [r.get('Grid_Size_X'), r.get('Grid_Size_Y'), r.get('Grid_Size_Z')],
                 'workgroup': [r.get('Workgroup_Size_X'), r.get('Workgroup_Size_Y'), r.get('Workgroup_Size_Z')],
                 'lds': r.get('LDS_Block_Size'), 'vgpr': r.get('VGPR_Count'), 'agpr': r.get('Accum_VGPR_Count'),
                 'sgpr': r.get('SGPR_Count'), 'ns': int(r['End_Timestamp']) - int(r['Start_Timestamp'])}
            data['rocprof'].append(d)
            say(f"{d['kernel'][:150]} | grid {d['grid']} wg {d['workgroup']} lds {d['lds']} vgpr {d['vgpr']} agpr {d['agpr']} | {d['ns']} ns")
if not kt:
    say('no kt_kernel_trace.csv')
(RUN / 'analysis').mkdir(exist_ok=True)
(RUN / 'analysis' / 'op_chain.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')
(RUN / 'analysis' / 'op_chain.json').write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8')
print('OP_CHAIN=DONE')
