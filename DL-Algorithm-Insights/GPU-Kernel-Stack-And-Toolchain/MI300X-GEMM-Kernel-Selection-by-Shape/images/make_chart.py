"""Draw images/tuned-table-vs-default.png from the run files of this chapter.

Usage: python images/make_chart.py   (needs matplotlib; reads only files under runs/)
"""
from __future__ import annotations

import json
import pathlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
RUN1 = HERE.parent / "runs" / "2026-12-14_kernel_selection_by_shape"
RUN2 = HERE.parent / "runs" / "2026-12-14_timing_paths_whole_model"
WINNER = {1: "CKTile\n16×64×512", 1024: "ASM\n128×128", 4096: "Opus\n128×128×128", 16384: "Opus\n128×128×128"}
BLUE, GREY, GREEN, ORANGE = "#0078D4", "#8A8886", "#107C10", "#CA5010"


def main() -> None:
    ab = json.loads((RUN1 / "out" / "ab_all.json").read_text(encoding="utf-8"))
    e2e = {tag: json.loads((RUN2 / "out" / "e2e" / f"{tag}.json").read_text(encoding="utf-8"))
           for tag in ("triton", "aiter_default_fix", "aiter_table_fix")}

    fig, axes = plt.subplots(1, 3, figsize=(16, 9), gridspec_kw={"width_ratios": [1.9, 1, 1]})
    fig.suptitle("FP8 matrix multiply on one Azure MI300X: aiter's tuned table against its default kernel",
                 fontsize=19, fontweight="bold", x=0.5, y=0.975)

    ax = axes[0]
    ms = [row["M"] for row in ab]
    ratios = [row["paired_ratio_median"] for row in ab]
    x = range(len(ms))
    bars = ax.bar(x, ratios, color=BLUE, width=0.62)
    for i in x:
        ax.text(i, ratios[i] + 0.03, f"{ratios[i]:.2f}×", ha="center", fontsize=17, fontweight="bold")
    ax.set_xticks(list(x), [f"M = {row['M']:,}\n{row['default_us']:.2f} → {row['table_us']:.2f} µs\n{WINNER[row['M']]}"
                            for row in ab], fontsize=11)
    ax.set_ylim(0, max(ratios) * 1.18)
    ax.set_ylabel("Speed-up of the tuned table (default time ÷ tuned time)", fontsize=12.5)
    ax.set_title("One multiply, N = 4,096, K = 2,048: default CK 64×64×128 → tuned winner\n"
                 "HIP graph, 30 calls × 7 alternating rounds, median", fontsize=13.5)
    ax.axhline(1, color=GREY, lw=1, ls="--")
    bars[0].set_label("tuned table (winner under each bar)")

    labels = ["SGLang Triton", "aiter default", "aiter + tuned"]
    colors = [GREY, ORANGE, GREEN]
    decode = [e2e[t]["decode_ms_per_token"] for t in ("triton", "aiter_default_fix", "aiter_table_fix")]
    prefill = [e2e[t]["prefill_median_ms"] for t in ("triton", "aiter_default_fix", "aiter_table_fix")]
    for ax, values, title, fmt in (
            (axes[1], decode, "Whole model: decode\nms per token (lower is better)", "{:.3f}"),
            (axes[2], prefill, "Whole model: prefill of 1,024 tokens\nms (lower is better)", "{:.2f}")):
        ax.bar(range(3), values, color=colors, width=0.62)
        for i, v in enumerate(values):
            ax.text(i, v * 1.02, fmt.format(v), ha="center", fontsize=15, fontweight="bold")
        ax.set_xticks(range(3), labels, fontsize=12)
        ax.set_ylim(0, max(values) * 1.18)
        ax.set_title(title, fontsize=13.5)
    fig.text(0.5, 0.015,
             "Runs of 14 December 2026 on an Azure Standard_ND96isr_MI300X_v5 VM, one GPU. Whole model: "
             "Qwen3-1.7B-FP8 served by SGLang, median of 5, after a one-line dtype fix.\nData: runs/"
             "2026-12-14_kernel_selection_by_shape/out/ab_all.json and runs/2026-12-14_timing_paths_whole_model/"
             "out/e2e/*.json in this folder.", ha="center", fontsize=11, color="#323130")
    for ax in axes:
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(axis="y", labelsize=11)
    fig.tight_layout(rect=(0, 0.06, 1, 0.93))
    out = HERE / "tuned-table-vs-default.png"
    fig.savefig(out, dpi=100)
    print(f"WROTE {out.name}")


if __name__ == "__main__":
    main()
