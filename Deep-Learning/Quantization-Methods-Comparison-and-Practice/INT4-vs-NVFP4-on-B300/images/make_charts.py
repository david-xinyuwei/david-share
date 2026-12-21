"""Draw the two figures of the README from runs/summary.json.

  python images/make_charts.py     writes images/gb300-isa-en.png and images/error-en.png (matplotlib, DejaVu Sans)
"""
import json
import pathlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
S = json.loads((HERE.parent / "runs" / "summary.json").read_text(encoding="utf-8"))
BLUE, CYAN, GRAY, DARK = "#0078D4", "#50E6FF", "#605E5C", "#201F1E"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False, "axes.spines.right": False})


def save(fig, name):
    fig.savefig(HERE / name, dpi=150, metadata={"Software": None})
    plt.close(fig)


def isa_chart():
    k = S["isa"]["kernels"]
    cases = [("BF16", "BF16 × BF16"), ("FP8(E4M3)", "FP8 × FP8"), ("W4A16(INT4)", "BF16 × INT4 weights"), ("MXFP4", "MXFP4 × MXFP4")]
    fig, ax = plt.subplots(figsize=(10, 5.6))
    xs = range(len(cases))
    lop3 = [k[c]["GB300"]["convert"]["LOP3.LUT"] for c, _ in cases]
    prmt = [k[c]["GB300"]["convert"]["PRMT"] for c, _ in cases]
    b1 = ax.bar([x - 0.19 for x in xs], lop3, 0.36, color=BLUE, label="LOP3 (logic op, unpacks bits)")
    b2 = ax.bar([x + 0.19 for x in xs], prmt, 0.36, color=CYAN, label="PRMT (byte permute)")
    for bars in (b1, b2):
        for b in bars:
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 15, f"{int(b.get_height()):,}", ha="center", fontsize=10, color=DARK)
    labels = []
    for c, name in cases:
        mma = next(iter(k[c]["GB300"]["mma"]))
        kind = next(iter(k[c]["GB300"]["ptx"])).split("kind::")[1].split(".")[0]
        labels.append(f"{name}\n{mma}, kind::{kind}")
    ax.set_xticks(list(xs), labels, fontsize=9.5)
    ax.set_ylabel("Instructions in the machine code (static count)")
    ax.set_ylim(0, max(lop3 + prmt) * 1.22)
    d = S["isa"]["gb300_w4a16_minus_bf16"]
    ax.annotate(f"INT4 weights are unpacked and multiplied as BF16:\n+{d['LOP3']:,} LOP3, +{d['PRMT']:,} PRMT over the BF16 kernel",
                xy=(2 - 0.19, lop3[2] + 25), xytext=(0.35, max(lop3 + prmt) * 1.1), fontsize=9.5, color=DARK,
                arrowprops={"arrowstyle": "->", "color": GRAY})
    ax.set_title("One Triton GEMM, four input types, compiled for GB300 (sm_103a, the B300 instruction set)", fontsize=11.5, loc="left")
    ax.legend(loc="upper right", frameon=False, fontsize=9.5)
    fig.text(0.01, 0.01, "Triton 3.6.0, 128 × 128 × 128 tiles, 4 warps; machine code read with cuobjdump 13.5. Compiled on a CPU, not run. "
             "Source: runs/2026-12-20_cpu/out/probe_isa.log", fontsize=8, color=GRAY)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    save(fig, "gb300-isa-en.png")


def error_chart():
    r = S["real_weights_4bit"]
    bits = r["bits_per_weight_from_layout"]
    rows = [(k, name, bits[k]) for k, name in (
        ("int4_g128_symmetric", "INT4, BF16 scale per 128, symmetric"),
        ("int4_g128_zero_point", "INT4, BF16 scale + zero point per 128 (AWQ layout)"),
        ("mxfp4", "MXFP4, E8M0 scale per 32"),
        ("int4_g16_e4m3_scale", "INT4, E4M3 scale per 16"),
        ("nvfp4", "NVFP4, E4M3 scale per 16 + FP32 per matrix"))]
    vals = [r["mean_times_nvfp4"][k] for k, _, _ in rows]
    fig, ax = plt.subplots(figsize=(10, 4.6))
    ys = list(range(len(rows)))[::-1]
    colors = [GRAY, GRAY, CYAN, BLUE, BLUE]
    ax.barh(ys, vals, 0.6, color=colors)
    for y, v, (_, _, bits) in zip(ys, vals, rows):
        ax.text(v + 0.02, y, f"{v:.2f}   ({bits:g} bits per weight)", va="center", fontsize=10, color=DARK)
    ax.set_yticks(ys, [name for _, name, _ in rows], fontsize=9.5)
    ax.set_xlim(0, 2.4)
    ax.set_xlabel("Mean absolute error, relative to NVFP4 (NVFP4 = 1.00), lower is better")
    fig.suptitle("Real weights in five 4-bit layouts: group size matters more than integer vs float", fontsize=11.5, x=0.01, ha="left")
    fig.text(0.01, 0.01, "Qwen2.5-7B-Instruct layer 0: q_proj, gate_proj, down_proj, 8 rows each; round to nearest, no calibration. "
             "Source: runs/2026-12-20_cpu/out/real_weights_4bit.log", fontsize=8, color=GRAY)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    save(fig, "error-en.png")


if __name__ == "__main__":
    isa_chart()
    error_chart()
    print("CHARTS_WRITTEN gb300-isa-en.png error-en.png")
