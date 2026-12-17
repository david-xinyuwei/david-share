"""Draw images/peak-clock-power.png from the run files of this chapter.

Usage: python images/make_chart.py   (needs matplotlib; reads only files under runs/ through runs/make_summary.py)
"""
from __future__ import annotations

import pathlib
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "runs"))
import make_summary  # noqa: E402

BLUE, LIGHT, GREY, ORANGE, RED = "#0078D4", "#83BEEC", "#8A8886", "#CA5010", "#C50F1F"


def main() -> None:
    d = make_summary.build()
    prec = d["precisions"]
    series = d["power"]["series_for_chart"]

    fig, axes = plt.subplots(1, 2, figsize=(16, 9), gridspec_kw={"width_ratios": [1.15, 1]})
    fig.suptitle("Why an Azure MI300X runs a large matrix multiply at about half its datasheet peak",
                 fontsize=19, fontweight="bold", x=0.5, y=0.975)

    ax = axes[0]
    names = ["BF16", "FP16", "FP8"]
    groups = [("Peak at 2,100 MHz\n(datasheet)", "peak_at_2100_mhz", GREY),
              ("Peak at the measured clock", "peak_at_measured_clock", LIGHT),
              ("Measured", "tflops_median", BLUE)]
    width = 0.26
    for j, (label, key, color) in enumerate(groups):
        xs = [i + (j - 1) * width for i in range(3)]
        vals = [prec[n][key] for n in names]
        ax.bar(xs, vals, width, color=color, label=label)
        for x, v in zip(xs, vals):
            ax.text(x, v + 25, f"{v:,.1f}", ha="center", fontsize=11.5, fontweight="bold" if key == "tflops_median" else None)
    ax.set_xticks(range(3), [f"{n}, clock {prec[n]['mhz_of_median_run']:,.0f} MHz\n"
                             f"{prec[n]['percent_of_peak_at_2100']}% of datasheet peak\n"
                             f"{prec[n]['percent_at_measured_clock']}% at that clock" for n in names], fontsize=11.5)
    ax.set_ylabel("TFLOPS (dense)", fontsize=12.5)
    ax.set_ylim(0, max(prec[n]["peak_at_2100_mhz"] for n in names) * 1.12)
    ax.set_title("AMD's hipblaslt-bench commands, median of 3 runs\n"
                 "peak = clock × 304 compute units × 2,048 (FP8: 4,096) per clock", fontsize=13.5)
    ax.legend(fontsize=11.5, frameon=False, loc="upper left")

    ax = axes[1]
    for key, label, color in (("bf16_long", "BF16, real data (trig_float)", BLUE),
                              ("bf16_zero_long", "BF16, all-zero input", ORANGE)):
        s = series[key]
        ax.plot(s["t"], s["clk"], color=color, lw=2.4, label=f"clock, {label}")
    ax.set_xlabel("seconds since the benchmark started", fontsize=12.5)
    ax.set_ylabel("mean clock of the 8 XCDs (MHz)", fontsize=12.5)
    ax.set_ylim(0, 2300)
    ax.axhline(2100, color=GREY, lw=1, ls=":")
    ax.text(0.1, 2130, "2,100 MHz used for the datasheet peak", fontsize=10.5, color=GREY)
    ax2 = ax.twinx()
    for key, color in (("bf16_long", BLUE), ("bf16_zero_long", ORANGE)):
        s = series[key]
        ax2.plot(s["t"], s["power"], color=color, lw=1.2, ls="--", alpha=0.75)
    ax2.axhline(d["device"]["power_cap_w"], color=RED, lw=1.2)
    ax2.text(max(series["bf16_long"]["t"]), d["device"]["power_cap_w"] + 12, f"power cap {d['device']['power_cap_w']:.0f} W",
             ha="right", fontsize=10.5, color=RED)
    ax2.set_ylim(0, 1150)
    ax2.set_ylabel("socket power (W), dashed lines", fontsize=12.5)
    long, zero = d["power"]["bf16_long"], d["power"]["bf16_zero_long"]
    ax.set_title(f"Same multiply for about 9 s: both runs sit at {long['busy_power_median']:.0f} W;\n"
                 f"real data {long['busy_clk_median']:,.1f} MHz, zero input {zero['busy_clk_median']:,.1f} MHz (median under load)",
                 fontsize=13.5)
    ax.legend(fontsize=11, frameon=False, loc="center right", bbox_to_anchor=(1.0, 0.36))
    for a in (axes[0], axes[1], ax2):
        a.spines[["top"]].set_visible(False)
        a.tick_params(axis="y", labelsize=11)
    axes[0].spines[["right"]].set_visible(False)
    fig.text(0.5, 0.015,
             "Run of 17 December 2026 on an Azure Standard_ND96isr_MI300X_v5 VM, GPU 0, ROCm 7.2.4, hipBLASLt dabb6df2b9.\n"
             "Clock: hipblaslt-bench's lowest median XCD clock (left); amd-smi samples about every 0.13 s (right).\n"
             "Data: runs/2026-12-17_maf_hipblaslt_bench/logs/*.log and smi/*.txt in this folder.",
             ha="center", fontsize=10.5, color="#323130")
    fig.tight_layout(rect=(0, 0.085, 1, 0.93))
    out = HERE / "peak-clock-power.png"
    fig.savefig(out, dpi=100)
    print(f"WROTE {out.name}")


if __name__ == "__main__":
    main()
