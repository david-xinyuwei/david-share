# Peak and efficiency from hipblaslt-bench output.
# usage: python maf_calc.py <hipblaslt-bench log> ...
# Peak = clock x 304 CUs x ops per clock per CU; ops per clock per CU on gfx942 = 2048 for BF16/FP16, 4096 for FP8
# (the table AMD's hipblaslt-bench uses: clients/common/src/argument_model.cpp, rocm-7.2.4).
import sys

CUS, MAX_MHZ = 304, 2100
OPS = {'bf16_r': 2048, 'f16_r': 2048, 'f8_fnuz_r': 4096}


def result(path):
    lines = open(path, encoding='utf-8', errors='replace').read().splitlines()
    for i, line in enumerate(lines):
        if 'hipblaslt-Gflops' in line:
            head = [h.replace('-', '_') for h in line.split(':', 1)[-1].split(',')]
            vals = lines[i + 1].split(':', 1)[-1].split(',')
            return dict(zip(head, vals))
    raise SystemExit(f'{path}: no hipblaslt-bench result line')


for path in sys.argv[1:]:
    r = result(path)
    ops = OPS[r['a_type']]
    tflops = float(r['hipblaslt_Gflops']) / 1000
    mhz = float(r['lowest_median_freq'])
    peak = MAX_MHZ * CUS * ops / 1e6
    peak_at = mhz * CUS * ops / 1e6
    print(f"{path}: {r['a_type']} {r['m']}x{r['n']}x{r['k']}, {float(r['us']):.1f} us, {tflops:.1f} TFLOPS, clock {mhz:.0f} MHz")
    print(f"  peak at {MAX_MHZ} MHz = {peak:.1f} TFLOPS -> {tflops / peak:.1%}")
    print(f"  peak at {mhz:.0f} MHz = {peak_at:.1f} TFLOPS -> {tflops / peak_at:.1%}")
