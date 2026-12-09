# Median time per call of the steady runs (sustain.py prints one line per 100 calls).
# usage: python sustain_stats.py out3/sustain_v2.txt out3/sustain_v0_128x128.txt out3/sustain_torch.txt
import re
import statistics
import sys

FLOP = 2 * 8192 * 9728 * 8192
for path in sys.argv[1:]:
    us = [float(m.group(1)) for m in re.finditer(r"us_per_call ([\d.]+)", open(path, encoding="utf-8").read())]
    med = statistics.median(us)
    name = path.replace("\\", "/").rsplit("/", 1)[-1]
    print(f"{name}: {len(us)} blocks of 100 calls, us_per_call median {med:.1f} (min {min(us):.1f}, max {max(us):.1f}) "
          f"-> {FLOP / med / 1e6:.1f} TFLOPS")
