# amd-smi samples taken every 0.5 s on GPU 0 while bench.py ran three times: time, GFX activity, socket power and
# the clock of each of the 8 XCDs (GFX_0..GFX_7).  usage: python smi_parse.py <smi_gpu0_bench.txt> <out.csv>
import csv
import re
import statistics
import sys

rows, cur, gfx = [], None, None
for line in open(sys.argv[1], encoding="utf-8", errors="replace"):
    s = line.strip()
    if s.startswith("T "):
        if cur:
            rows.append(cur)
        cur, gfx = {"t": float(s.split()[1]), "clk": {}}, None
    elif cur is None:
        continue
    elif s.startswith("GFX_ACTIVITY:"):
        cur["act"] = float(re.findall(r"[\d.]+", s)[0])
    elif s.startswith("SOCKET_POWER:"):
        m = re.findall(r"[\d.]+", s)
        cur["power"] = float(m[0]) if m else None
    elif re.match(r"GFX_\d+:$", s):
        gfx = int(s[4:-1])
    elif s.startswith("CLK:") and gfx is not None and "MHz" in s:
        cur["clk"][gfx] = float(re.findall(r"[\d.]+", s)[0])
        gfx = None
if cur:
    rows.append(cur)
t0 = rows[0]["t"]
with open(sys.argv[2], "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["seconds", "gfx_activity_pct", "socket_power_w"] + [f"xcd{i}_mhz" for i in range(8)])
    for r in rows:
        w.writerow([round(r["t"] - t0, 2), r.get("act"), r.get("power")] + [r["clk"].get(i) for i in range(8)])
busy = [r for r in rows if (r.get("act") or 0) >= 90 and len(r["clk"]) == 8]
print(f"samples {len(rows)} over {rows[-1]['t'] - t0:.1f} s; samples with GFX activity >= 90%: {len(busy)}")
if busy:
    clk = [statistics.mean(r["clk"].values()) for r in busy]
    pw = [r["power"] for r in busy if r.get("power") is not None]
    print(f"busy: mean XCD clock median {statistics.median(clk):.0f} MHz (min {min(clk):.0f}, max {max(clk):.0f}); "
          f"socket power median {statistics.median(pw):.0f} W (min {min(pw):.0f}, max {max(pw):.0f})")
idle = [r for r in rows if (r.get("act") or 0) <= 2 and len(r["clk"]) == 8]
if idle:
    print(f"idle (activity <= 2%): {len(idle)} samples, power median {statistics.median([r['power'] for r in idle]):.0f} W")
