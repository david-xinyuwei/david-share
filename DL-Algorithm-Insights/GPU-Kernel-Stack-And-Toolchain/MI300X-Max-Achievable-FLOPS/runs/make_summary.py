"""Collect every number the README quotes from the run files into runs/summary.json.

Usage: python runs/make_summary.py          (standard library only; writes runs/summary.json)
       python runs/make_summary.py --check  (exit 1 if runs/summary.json differs from a fresh build)
Each value is read from a raw file of runs/ or computed here from such values; "source" names the file.
Peak at a clock = clock x compute units x operations per clock per compute unit, with the per-clock counts hipblaslt-bench
itself uses for gfx942 (2,048 for BF16 and FP16, 4,096 for FP8; clients/common/src/argument_model.cpp, rocm-7.2.4).
"""
from __future__ import annotations

import csv
import json
import pathlib
import re
import statistics
import sys

HERE = pathlib.Path(__file__).resolve().parent
RUN = HERE / "2026-12-17_maf_hipblaslt_bench"
OPS = {"bf16_r": 2048, "f16_r": 2048, "f8_fnuz_r": 4096}
AMD_PART2 = "https://rocm.blogs.amd.com/software-tools-optimization/measuring-max-achievable-flops-part2/README.html"


def text(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def r1(x: float) -> float:
    return round(x + 0.0, 1)


def device() -> dict:
    roc = text(RUN / "env/rocminfo_gpu0.txt").split("Name:                    gfx942", 1)[1]  # first GPU agent; CPU agents come first
    host = text(RUN / "logs/host_env.log")
    cap = re.search(r"Max Graphics Package Power \(W\): ([\d.]+)", host)
    return {"source": "env/rocminfo_gpu0.txt, logs/host_env.log, logs/bf16_1.log, env/rocm_version.txt, env/image_digest.txt",
            "compute_units": int(re.search(r"Compute Unit:\s+(\d+)", roc)[1]),
            "max_clock_mhz": int(re.search(r"Max Clock Freq\. \(MHz\):\s+(\d+)", roc)[1]),
            "power_cap_w": float(cap[1]),
            "rocm_version": text(RUN / "env/rocm_version.txt").strip(),
            "hipblaslt_git_version": re.search(r"hipBLASLt git version: (\w+)", text(RUN / "logs/bf16_1.log"))[1],
            "image_digest": re.search(r"sha256:[0-9a-f]{64}", text(RUN / "env/image_digest.txt"))[0],
            "xcds": 8}


def bench(name: str) -> dict:
    lines = text(RUN / "logs" / f"{name}.log").splitlines()
    out: dict = {}
    for i, line in enumerate(lines):
        if line.startswith("BENCH_START "):
            out["start"] = float(line.split()[1])
        elif line.startswith("BENCH_END "):
            out["end"] = float(line.split()[1])
        elif "hipblaslt-Gflops" in line:
            head = [h.strip() for h in line.split(":", 1)[-1].split(",")]
            vals = [v.strip() for v in lines[i + 1].split(":", 1)[-1].split(",")]
            row = dict(zip(head, vals))
            out["row"] = row
            out["tflops"] = r1(float(row["hipblaslt-Gflops"]) / 1000)
            out["ops"] = OPS[row["a_type"]]
            out["mnk"] = [int(row["m"]), int(row["n"]), int(row["k"])]
            if "lowest_median_freq" in row:
                out["mhz"] = float(row["lowest_median_freq"])
                out["lowest_avg_mhz"] = float(row["lowest_avg_freq"])
            out["bench_efficiency"] = float(row["efficiency"])
    return out


def peak(mhz: float, ops: int, cus: int) -> float:
    return mhz * cus * ops / 1e6


def smi(name: str) -> list[dict]:
    rows, cur, gfx = [], None, None
    for line in text(RUN / "smi" / f"{name}.txt").splitlines():
        s = line.strip()
        if s.startswith("T "):
            if cur:
                rows.append(cur)
            cur, gfx = {"t": float(s.split()[1]), "clk": {}}, None
        elif cur is None:
            continue
        elif s.startswith("GFX_ACTIVITY:"):
            m = re.findall(r"[\d.]+", s)
            cur["act"] = float(m[0]) if m else None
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
    return [r for r in rows if len(r["clk"]) == 8]


def series(name: str) -> dict:
    """amd-smi samples of one step relative to the bench start: mean clock of the 8 XCDs, socket power, GFX activity."""
    b = bench(name)
    pts = smi(name)
    t0 = b["start"]
    s = {"t": [round(p["t"] - t0, 2) for p in pts], "clk": [r1(statistics.mean(p["clk"].values())) for p in pts],
         "power": [p.get("power") for p in pts], "act": [p.get("act") for p in pts],
         "bench_seconds": round(b["end"] - t0, 1)}
    busy = [i for i, a in enumerate(s["act"]) if (a or 0) >= 90]
    s["busy_samples"] = len(busy)
    s["busy_clk_median"] = r1(statistics.median(s["clk"][i] for i in busy))
    s["busy_clk_min"] = min(s["clk"][i] for i in busy)
    s["busy_clk_max"] = max(s["clk"][i] for i in busy)
    s["busy_power_median"] = r1(statistics.median(s["power"][i] for i in busy))
    s["busy_power_max"] = max(s["power"][i] for i in busy)
    return s


def precision_table(cus: int) -> dict:
    out = {}
    for p, label in (("bf16", "BF16"), ("fp16", "FP16"), ("fp8", "FP8")):
        runs = [bench(f"{p}_{i}") for i in (1, 2, 3)]
        mid = sorted(runs, key=lambda r: r["tflops"])[1]
        ops = mid["ops"]
        pk = peak(2100, ops, cus)
        pk_clock = peak(mid["mhz"], ops, cus)
        out[label] = {
            "source": f"logs/{p}_1.log, logs/{p}_2.log, logs/{p}_3.log",
            "m_n_k": mid["mnk"], "ops_per_clock_per_cu": ops,
            "tflops_runs": [r["tflops"] for r in runs], "mhz_runs": [r["mhz"] for r in runs],
            "median_run": runs.index(mid) + 1, "tflops_median": mid["tflops"], "mhz_of_median_run": mid["mhz"],
            "gflops_column_of_median_run": float(mid["row"]["hipblaslt-Gflops"]), "us_of_median_run": float(mid["row"]["us"]),
            "spread_percent": r1((max(r["tflops"] for r in runs) / min(r["tflops"] for r in runs) - 1) * 100),
            "peak_at_2100_mhz": r1(pk), "percent_of_peak_at_2100": r1(mid["tflops"] / pk * 100),
            "lost_percent": r1(100 - r1(mid["tflops"] / pk * 100)),
            "peak_at_measured_clock": r1(pk_clock), "percent_at_measured_clock": r1(mid["tflops"] / pk_clock * 100),
            "clock_loss_percent": r1((1 - mid["mhz"] / 2100) * 100),
            "software_loss_percent": r1((pk_clock - mid["tflops"]) / pk * 100),
            "bench_efficiency_column": mid["bench_efficiency"], "bench_lowest_avg_mhz": mid["lowest_avg_mhz"],
        }
    return out


def amd_published() -> dict:
    return {"source": AMD_PART2 + " (MAF table and footnotes [1], [2]; ROCm 6.2.2, hipBLASLt commit db8e93b4fd6)",
            "BF16": {"tflops": 708, "mhz": 1207}, "FP16": {"tflops": 654, "mhz": 1115}, "FP8": {"tflops": 1273, "mhz": 1230},
            "fp8_4096_trig_float_mhz": 1188, "fp8_4096_zero_mhz": 1792,
            "fp8_4096_zero_clock_gain_percent": r1((1792 / 1188 - 1) * 100),
            "footnote2_bf16_peak_at_1207_mhz_tflops": 751, "footnote2_bf16_efficiency_percent": 94,
            "part1_gap_estimate_percent": [44, 70],
            "part1_url": "https://rocm.blogs.amd.com/software-tools-optimization/Understanding_Peak_and_Max-Achievable_FLOPS/README.html"}


def xcd() -> dict:
    row = bench("bf16_xcd")["row"]
    med = [float(row[f"median_freq{j}"]) for j in range(8)]
    lo = min(med)
    return {"source": "logs/bf16_xcd.log (HIPBLASLT_BENCH_FREQ_ALL=1)", "median_mhz": med, "lowest_mhz": lo,
            "lowest_xcd": med.index(lo), "highest_mhz": max(med), "spread_mhz": r1(max(med) - lo),
            "tflops": r1(float(row["hipblaslt-Gflops"]) / 1000)}


def power(cus: int) -> dict:
    steps = [r["step"] for r in csv.DictReader(text(RUN / "steps.tsv").splitlines(), delimiter="\t")
             if (RUN / "smi" / f"{r['step']}.txt").exists()]
    per = {s: series(s) for s in steps}
    long = per["bf16_long"]
    first_busy = next(i for i, a in enumerate(long["act"]) if (a or 0) >= 90)
    pre_i = max(range(first_busy), key=lambda i: long["clk"][i])  # highest clock before the multiply loads the GPU
    idle = [long["power"][i] for i, a in enumerate(long["act"]) if a is not None and a <= 2]
    zl = per["bf16_zero_long"]
    return {"source": "smi/<step>.txt (amd-smi metric -g 0 -c -p -u on the host), logs/<step>.log, logs/host_env.log",
            "runs_sampled": len(per),
            "busy_power_median_min": min(s["busy_power_median"] for s in per.values()),
            "busy_power_median_max": max(s["busy_power_median"] for s in per.values()),
            "busy_power_sample_max": max(s["busy_power_max"] for s in per.values()),
            "sample_interval_median_s": round(statistics.median(
                b - a for s in per.values() for a, b in zip(s["t"], s["t"][1:])), 2),
            "bf16_long": {"bench_seconds": long["bench_seconds"], "busy_samples": long["busy_samples"],
                          "busy_clk_median": long["busy_clk_median"], "busy_clk_min": long["busy_clk_min"],
                          "busy_clk_max": long["busy_clk_max"], "busy_power_median": long["busy_power_median"],
                          "first_busy_t": long["t"][first_busy],
                          "pre_busy_t": long["t"][pre_i], "pre_busy_clk": long["clk"][pre_i],
                          "pre_busy_power": long["power"][pre_i], "pre_busy_act": long["act"][pre_i],
                          "idle_power_median": r1(statistics.median(idle))},
            "bf16_zero_long": {"bench_seconds": zl["bench_seconds"], "busy_clk_median": zl["busy_clk_median"],
                               "busy_power_median": zl["busy_power_median"]},
            "series_for_chart": {k: {f: per[k][f] for f in ("t", "clk", "power", "act")} for k in ("bf16_long", "bf16_zero_long")}}


def zero(cus: int) -> dict:
    z = [bench(f"bf16_zero_{i}") for i in (1, 2, 3)]
    mid = sorted(z, key=lambda r: r["tflops"])[1]
    pk = peak(mid["mhz"], mid["ops"], cus)
    real = sorted((bench(f"bf16_{i}") for i in (1, 2, 3)), key=lambda r: r["tflops"])[1]
    t = [bench(f"fp8_4096_{i}")["mhz"] for i in (1, 2, 3)]
    zz = [bench(f"fp8_4096_zero_{i}")["mhz"] for i in (1, 2, 3)]
    return {"source": "logs/bf16_zero_<n>.log, logs/fp8_4096_<n>.log, logs/fp8_4096_zero_<n>.log",
            "bf16_zero_tflops_runs": [r["tflops"] for r in z], "bf16_zero_mhz_runs": [r["mhz"] for r in z],
            "bf16_zero_tflops_median": mid["tflops"], "bf16_zero_mhz_of_median_run": mid["mhz"],
            "bf16_zero_peak_at_clock": r1(pk), "bf16_zero_percent_at_clock": r1(mid["tflops"] / pk * 100),
            "bf16_zero_vs_real_tflops_percent": r1((mid["tflops"] / real["tflops"] - 1) * 100),
            "bf16_zero_vs_real_clock_percent": r1((mid["mhz"] / real["mhz"] - 1) * 100),
            "fp8_4096_trig_float_mhz_runs": t, "fp8_4096_trig_float_mhz_median": statistics.median(t),
            "fp8_4096_zero_mhz_runs": zz, "fp8_4096_zero_mhz_median": statistics.median(zz),
            "fp8_4096_zero_clock_gain_percent": r1((statistics.median(zz) / statistics.median(t) - 1) * 100)}


def kernels() -> dict:
    out = {"source": "kernel_info/logs_k/kinfo_<precision>.log (--print_kernel_info)"}
    for p in ("bf16", "fp16", "fp8"):
        log = text(RUN / "kernel_info" / "logs_k" / f"kinfo_{p}.log")
        name = re.search(r"--kernel name:\s*(\S+)", log)[1]
        idx = int(re.search(r"--Solution index:\s*(\d+)", log)[1])
        mt = [int(v) for v in re.search(r"_MT(\d+)x(\d+)x(\d+)_", name).groups()]
        m, n, _ = [int(v) for v in re.search(r"-m (\d+) -n (\d+) -k (\d+)", log).groups()]
        out[p] = {"solution_index": idx, "macro_tile": mt, "tiles_m": m // mt[0], "tiles_n": n // mt[1],
                  "tiles": (m // mt[0]) * (n // mt[1])}
    return out


def durations() -> dict:
    secs = {}
    for row in csv.DictReader(text(RUN / "steps.tsv").splitlines(), delimiter="\t"):
        b = bench(row["step"]) if (RUN / "smi" / f"{row['step']}.txt").exists() else {}
        if "start" in b and "end" in b:
            secs[row["step"]] = round(b["end"] - b["start"], 1)
    return {"source": "BENCH_START and BENCH_END lines of logs/<step>.log", "bench_seconds": secs,
            "shortest": min(secs.values()), "longest": max(secs.values()), "longest_step": max(secs, key=secs.get)}


def build() -> dict:
    dev = device()
    cus = dev["compute_units"]
    prec, amd = precision_table(cus), amd_published()
    vs_amd = {k: {"tflops_percent": r1((prec[k]["tflops_median"] / amd[k]["tflops"] - 1) * 100),
                  "mhz_percent": r1((prec[k]["mhz_of_median_run"] / amd[k]["mhz"] - 1) * 100)} for k in prec}
    return {"note": "Built by runs/make_summary.py from the files of runs/; see each section's source.",
            "device": dev, "peak_2100_bf16": r1(peak(2100, 2048, cus)), "peak_2100_fp8": r1(peak(2100, 4096, cus)),
            "precisions": prec, "amd_published": amd, "vs_amd": vs_amd, "xcd": xcd(), "power": power(cus),
            "zero_input": zero(cus), "kernels": kernels(), "durations": durations(),
            "bench_build_seconds": int(re.search(r"^BUILD_SECONDS=(\d+)", text(RUN / "local/build_logs/build.log"), re.M)[1]),
            "time_and_cost": json.loads(text(HERE / "runs.json"))}


def main() -> int:
    fresh = json.dumps(build(), indent=1, ensure_ascii=False) + "\n"
    target = HERE / "summary.json"
    if "--check" in sys.argv:
        same = target.exists() and target.read_text(encoding="utf-8") == fresh
        print("SUMMARY_UP_TO_DATE" if same else "SUMMARY_DIFFERS")
        return 0 if same else 1
    target.write_text(fresh, encoding="utf-8", newline="\n")
    print(f"WROTE {target.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
