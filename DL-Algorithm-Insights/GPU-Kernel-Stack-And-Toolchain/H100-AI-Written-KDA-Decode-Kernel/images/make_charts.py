#!/usr/bin/env python3
"""Draw the chapter's two figures from runs/summary.json (needs matplotlib).

  python3 images/make_charts.py                       writes images/retest-en.png and images/rounds-en.png
  python3 images/make_charts.py <summary.json> <dir>  the same figures for a run of your own
"""
import json
import pathlib
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
SRC = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent / "runs" / "summary.json"
OUT = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else HERE
S = json.loads(SRC.read_text(encoding="utf-8"))
plt.rcParams.update({"font.family": "DejaVu Sans", "svg.hashsalt": "kda"})
NOMINAL = S["task"]["t_sol_us"]
COPY = S["bandwidth"]["copy_floor_us"]
COPY_TBPS = S["calibrate"]["copy_TBps"]
MB = S["task"]["min_MB"]


def save(fig, name):
    fig.savefig(OUT / name, dpi=150, metadata={"Software": None})
    plt.close(fig)
    print("WROTE", name)


# Figure 1: clock-locked retest, each kernel next to the fla run alternated with it.
groups = [("AI, stage 1 best\n(from scratch, round 1)", "ai_stage1_best", "#0078D4"),
          ("AI, stage 2 best\n(from fla's source, round 3)", "ai_stage2_best", "#8661C5"),
          ("Hand-written control\n(128 x 32 tiles, 4 warps, no tuning)", "hand_written", "#76B900")]
fig, ax = plt.subplots(figsize=(10, 5.6))
ticks, labels = [], []
for i, (name, key, color) in enumerate(groups):
    f = S["finals"][key]
    y = i * 1.3
    ax.barh(y + 0.2, f["fla_us"], height=0.38, color="#9e9e9e")
    ax.barh(y - 0.2, f["candidate_us"], height=0.38, color=color)
    ax.text(f["fla_us"] + 0.15, y + 0.2, f"fla {f['fla_us_2dp']:.2f} µs", va="center", fontsize=9)
    word = "faster" if f["faster_pct"] >= 0 else "slower"
    ax.text(f["candidate_us"] + 0.15, y - 0.2, f"{f['candidate_us_2dp']:.2f} µs ({abs(f['faster_pct']):.1f}% {word} than fla)", va="center", fontsize=9)
    ticks.append(y)
    labels.append(name)
ax.axvline(NOMINAL, color="#d13438", ls="--", lw=1.2, label=f"floor at the 3.9 TB/s nominal bandwidth: {NOMINAL:.2f} µs ({MB} MB ÷ 3.9 TB/s)")
ax.axvline(COPY, color="#ca5010", ls="--", lw=1.2, label=f"floor at the measured 1 GiB copy speed: {COPY:.2f} µs ({MB} MB ÷ {COPY_TBPS:.2f} TB/s)")
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=1, fontsize=8.5, frameon=False)
ax.set_yticks(ticks)
ax.set_yticklabels(labels, fontsize=9.5)
ax.set_xlim(24, 41)
ax.set_xlabel("GPU time of one decode step (µs, median of 3 rounds x 50 calls, L2 flushed before every call; shorter is better)", fontsize=9)
ax.set_title("KDA decode step (B=8, 96 heads, 128 x 128 FP32 state) on an H100 NVL:\nclock-locked retest, each kernel alternated with fla", fontsize=11)
ax.invert_yaxis()
fig.tight_layout()
save(fig, "retest-en.png")

# Figure 2: every round of both stages against fla and the copy-speed floor.
fig, ax = plt.subplots(figsize=(10, 4.6))
fla = S["calibrate"]["fla_median_us"]
by = {st: {r["round"]: r["t_us"] for r in S["rounds"][st]["rows"]} for st in ("stage1", "stage2")}
for st, other, color, lab in (("stage1", "stage2", "#0078D4", "stage 1: written from scratch"),
                              ("stage2", "stage1", "#8661C5", "stage 2: fla's kernel source as the starting point")):
    rows = S["rounds"][st]["rows"]
    xs, ts = [r["round"] for r in rows], [r["t_us"] for r in rows]
    ax.plot(xs, ts, marker="o", color=color, label=lab)
    for x, t in zip(xs, ts):
        o = by[other].get(x)
        dy = 7 if o is None or t > o or (t == o and st == "stage2") else -13
        ax.annotate(f"{t:.2f}", (x, t), textcoords="offset points", xytext=(0, dy), ha="center", fontsize=8, color=color)
slow = max((r for r in S["rounds"]["stage2"]["rows"]), key=lambda r: r["t_us"])
ax.annotate(f"round {slow['round']}: {slow['cols_per_block']} columns per block, {slow['num_warps']} warps,\n"
            f"only {slow['ctas']} CTAs for {S['gpu']['sm_count']} SMs", (slow["round"], slow["t_us"]), textcoords="offset points",
            xytext=(40, -32), fontsize=8.5, color="#8661C5")
ax.axhline(fla, color="#9e9e9e", ls="--", lw=1.2, label=f"fla, measured at calibration: {fla:.2f} µs")
ax.axhline(COPY, color="#ca5010", ls="--", lw=1.2, label=f"floor at the measured 1 GiB copy speed ({COPY_TBPS:.2f} TB/s): {COPY:.2f} µs")
ax.set_xlabel("round (one round = the model sends a kernel, the H100 harness judges it, the result goes back to the model)", fontsize=9)
ax.set_ylabel("µs, median of 50 calls")
ax.set_xticks(range(1, 7))
ax.set_ylim(27.5, 58.5)
ax.set_title("Every round: all 10 versions passed the correctness gates; a stage stops after 3 rounds without a 1% gain", fontsize=10.5)
ax.legend(fontsize=8.5, loc="upper left")
fig.tight_layout()
save(fig, "rounds-en.png")
