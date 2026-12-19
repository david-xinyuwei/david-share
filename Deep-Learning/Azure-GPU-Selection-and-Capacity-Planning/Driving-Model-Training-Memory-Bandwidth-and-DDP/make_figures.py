"""Draw the chapter's three figures from evidence/summary.json (needs matplotlib; drawn with matplotlib 3.10.8).

    python make_figures.py      writes images/flops-per-byte-a100-h100.png, images/uniad-gpu-memory.png,
                                images/a100-h100-h200.png
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
S = json.loads((HERE / "evidence" / "summary.json").read_text(encoding="utf-8"))
OUT = HERE / "images"
INK, GREY, BLUE, AMBER, GREEN, RED = "#1F2328", "#57606A", "#0F6CBD", "#C77700", "#2E7D32", "#C62828"
plt.rcParams.update({"font.size": 15, "axes.edgecolor": "#D0D7DE", "axes.labelcolor": INK, "xtick.color": INK,
                     "ytick.color": INK, "axes.spines.top": False, "axes.spines.right": False})


def save(fig, name: str) -> None:
    OUT.mkdir(exist_ok=True)
    fig.savefig(OUT / name, dpi=100, metadata={"Software": None})
    plt.close(fig)
    print(f"wrote images/{name}")


def flops_per_byte() -> None:
    n, i, g = S["nvidia_table1_fp16_v100"], S["intensity"], S["gpus"]
    a100, h100 = g["a100_sxm"]["ops_per_byte_bf16"], g["h100_sxm"]["ops_per_byte_bf16"]
    rows = [
        (f"This chapter's example, one frame (FP32)", i["example_fp32"]["flops_per_byte"], False),
        ("ReLU activation (NVIDIA Table 1)", n["relu"], False),
        ("Linear layer, batch 1 (NVIDIA Table 1)", n["linear_batch1"], False),
        ("Max pooling 3x3 (NVIDIA Table 1)", n["max_pooling_3x3"], False),
        ("Layer normalization (NVIDIA Table 1)", n["layer_normalization_below"], True),
        (f"BEV encoder linear 256 to 256, {i['bev_cells']:,} cells", i["bev_linear_256_256"]["bf16"], False),
        (f"BEV encoder feed-forward 256 to 512, {i['bev_cells']:,} cells", i["bev_ffn_256_512"]["bf16"], False),
        ("Linear layer, batch 512 (NVIDIA Table 1)", n["linear_batch512"], False),
    ]
    fig, ax = plt.subplots(figsize=(16, 9))
    fig.subplots_adjust(left=0.36, right=0.97, top=0.80, bottom=0.17)
    for y, (label, v, below) in enumerate(rows):
        color = BLUE if v < a100 else AMBER if v < h100 else GREEN
        ax.barh(y, v - 0.1, left=0.1, height=0.62, color=color, alpha=0.45 if below else 1.0,
                hatch="//" if below else None, edgecolor=color)
        ax.text(v * 1.12, y, f"< {v:g}" if below else f"{v:g}", va="center", fontsize=16, fontweight="bold", color=color)
    ax.set_yticks(range(len(rows)), [r[0] for r in rows])
    ax.invert_yaxis()
    ax.set_xscale("log")
    ax.set_xlim(0.1, 1000)
    ax.set_xticks([0.1, 1, 10, 100, 1000], ["0.1", "1", "10", "100", "1000"])
    ax.set_xlabel("FLOPs per byte moved to or from GPU memory (log scale)")
    for x, name, ha in ((a100, "A100", "right"), (h100, "H100", "left")):
        ax.axvline(x, color=RED, linestyle="--", linewidth=2)
        ax.text(x * (0.95 if ha == "right" else 1.05), -0.75, f"{name} line {x}", color=RED, ha=ha, fontsize=15,
                fontweight="bold")
    fig.text(0.02, 0.94, "FLOPs per byte of training operations against the A100 and H100 lines", fontsize=24,
             fontweight="bold", color=INK)
    fig.text(0.02, 0.89, "Line = dense BF16 TFLOPS / memory bandwidth (NVIDIA spec sheets, SXM). Left of a line: "
             "limited by memory bandwidth on that GPU.", fontsize=15, color=GREY)
    fig.text(0.02, 0.855, "Blue: under both lines. Amber: above A100's line, under H100's. Green: above both.",
             fontsize=15, color=GREY)
    fig.text(0.02, 0.05, "NVIDIA Table 1: FP16 data on V100 (GPU Performance Background guide). BEV rows: the same counting "
             "(each operand read once, BF16), UniAD stage-1 encoder", fontsize=13, color=GREY)
    fig.text(0.02, 0.02, "sizes (200 x 200 grid, 256 channels, feed-forward 512). Arithmetic from published numbers, "
             "not profiled on a GPU. Data: evidence/summary.json.", fontsize=13, color=GREY)
    save(fig, "flops-per-byte-a100-h100.png")


def uniad_memory() -> None:
    u = S["uniad"]
    w = u["weights_grads_adamw_gb_at_most"]
    rows = [(f"Stage 1, {u['stage1_queue_length']} frames per sample", u["stage1_gpu_memory_gb"], True),
            ("Stage 1, 3 frames (UniAD's memory hint)", u["stage1_queue3_gpu_memory_gb"], True),
            (f"Stage 2, {u['stage2_queue_length']} frames, BEV encoder frozen", u["stage2_gpu_memory_gb"], False)]
    fig, ax = plt.subplots(figsize=(16, 9))
    fig.subplots_adjust(left=0.30, right=0.96, top=0.78, bottom=0.20)
    for y, (label, total, split) in enumerate(rows):
        if split:
            ax.barh(y, w, height=0.55, color=RED)
            ax.barh(y, total - w, left=w, height=0.55, color=BLUE)
        else:
            ax.barh(y, total, height=0.55, color="#8C959F")
        ax.text(total + 1, y, f"about {total} GB", va="center", fontsize=17, fontweight="bold", color=INK)
    ax.set_yticks(range(len(rows)), [r[0] for r in rows])
    ax.invert_yaxis()
    ax.set_xlim(0, 90)
    ax.axvline(80, color=GREY, linestyle="--", linewidth=2)
    ax.text(80, -0.62, "80 GB: one A100 or H100", ha="center", color=GREY, fontsize=15)
    ax.set_xlabel("GPU memory per GPU, GB (UniAD docs/TRAIN_EVAL.md, 1 sample per GPU)")
    fig.text(0.02, 0.93, "UniAD training: the weights are a small part of GPU memory", fontsize=24, fontweight="bold",
             color=INK)
    fig.text(0.02, 0.88, f"Red: weights + gradients + AdamW states of the stage-1 checkpoint, at most {w:g} GB "
             f"({u['checkpoint_numbers']:,} numbers x 16 bytes).", fontsize=15, color=GREY)
    fig.text(0.02, 0.84, f"Blue: the rest. 5 frames to 3 frames saves about 20 GB: about {u['gb_per_frame_stage1']} GB "
             "per frame of the clip.", fontsize=15, color=GREY)
    fig.text(0.02, 0.06, "Grey: stage 2 is not split (its checkpoint was not counted). Totals are UniAD's own approximate "
             "figures; the split is arithmetic, not a GPU profile.", fontsize=13, color=GREY)
    fig.text(0.02, 0.03, "Data: evidence/summary.json (from runs/2026-12-19-uniad-checkpoint and evidence/sources.json).",
             fontsize=13, color=GREY)
    save(fig, "uniad-gpu-memory.png")


def gpus() -> None:
    g, r = S["gpus"], S["ratios"]
    names = [("A100 SXM", "a100_sxm"), ("H100 SXM", "h100_sxm"), ("H200 SXM", "h200_sxm")]
    metrics = [("Dense BF16 compute", "bf16_tflops", "TFLOPS", "bf16_compute"),
               ("Memory bandwidth", "bandwidth_tb_s", "TB/s", "bandwidth"),
               ("Memory capacity", "memory_gb", "GB", "memory")]
    colors = ["#8C959F", "#0F6CBD", "#76B900"]
    fig, ax = plt.subplots(figsize=(16, 9))
    fig.subplots_adjust(left=0.07, right=0.97, top=0.80, bottom=0.16)
    width = 0.26
    for m, (_, key, unit, rkey) in enumerate(metrics):
        for k, (name, gk) in enumerate(names):
            ratio = 1.0 if gk == "a100_sxm" else r[f"{gk.split('_')[0]}_over_a100"][rkey]
            x = m + (k - 1) * width
            ax.bar(x, ratio, width=width * 0.92, color=colors[k], label=name if m == 0 else None)
            ax.text(x, ratio + 0.06, f"{ratio:.1f}x", ha="center", fontsize=16, fontweight="bold", color=INK)
            ax.text(x, 0.08, f"{g[gk][key]:g}\n{unit}", ha="center", va="bottom", fontsize=13, color="white",
                    fontweight="bold")
    ax.set_xticks(range(len(metrics)), [m[0] for m in metrics], fontsize=18)
    ax.set_ylim(0, 3.7)
    ax.set_ylabel("relative to A100 SXM")
    ax.legend(loc="upper right", frameon=False, fontsize=16)
    fig.text(0.02, 0.93, "A100 to H100 and H200: compute 3.2x, memory bandwidth 1.6x and 2.4x", fontsize=24,
             fontweight="bold", color=INK)
    fig.text(0.02, 0.88, "A step limited by memory bandwidth speeds up at most by the bandwidth ratio; one limited by "
             "compute, at most by the compute ratio.", fontsize=15, color=GREY)
    fig.text(0.02, 0.06, "Dense BF16 = half of the 'with sparsity' figure NVIDIA lists for H100 and H200 (A100 lists both: "
             "312 and 624).", fontsize=13, color=GREY)
    fig.text(0.02, 0.03, "NVIDIA product pages (SXM columns), read 19 December 2026. Data: evidence/summary.json.",
             fontsize=13, color=GREY)
    save(fig, "a100-h100-h200.png")


if __name__ == "__main__":
    flops_per_byte()
    uniad_memory()
    gpus()
