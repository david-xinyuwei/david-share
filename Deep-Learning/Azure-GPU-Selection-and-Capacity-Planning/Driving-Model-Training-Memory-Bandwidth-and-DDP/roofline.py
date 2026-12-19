"""The chapter's arithmetic: GPU ops:byte ratios, FLOPs per byte of the operations, UniAD's weight-side memory.

Inputs are the values quoted in evidence/sources.json and the outputs saved in runs/; standard library only.

    python roofline.py                  print the arithmetic
    python roofline.py --write-summary  rebuild evidence/summary.json from evidence/sources.json and runs/
    python roofline.py --check          exit 1 when evidence/summary.json differs from what --write-summary writes
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCES = HERE / "evidence" / "sources.json"
SUMMARY = HERE / "evidence" / "summary.json"
CPU_RUN = HERE / "runs" / "2026-12-19-cpu"
UNIAD_RUN = HERE / "runs" / "2026-12-19-uniad-checkpoint"
FRESH_RUN = HERE / "runs" / "2026-12-19-fresh-venv"


def gemm_flops_per_byte(m: int, k: int, n: int, bytes_per_value: int = 2) -> float:
    """(m x k) times (k x n): 2mkn FLOPs over reading both inputs and writing the output once (NVIDIA's counting)."""
    return 2 * m * k * n / (bytes_per_value * (m * k + k * n + m * n))


def values() -> dict:
    doc = json.loads(SOURCES.read_text(encoding="utf-8"))
    return {s["id"]: s["values"] for s in doc["sources"]}


def gpus(v: dict) -> dict:
    a, h, h2 = v["nvidia_a100"], v["nvidia_h100"], v["nvidia_h200"]
    table = {
        "a100_sxm": {"bf16_tflops": a["bf16_tflops"], "fp32_tflops": a["fp32_tflops"],
                     "bandwidth_tb_s": a["bandwidth_gb_s"] / 1000, "memory_gb": a["memory_gb"]},
        "h100_sxm": {"bf16_tflops": h["bf16_tflops_with_sparsity"] / 2, "fp32_tflops": h["fp32_tflops"],
                     "bandwidth_tb_s": h["bandwidth_tb_s"], "memory_gb": h["memory_gb"]},
        "h200_sxm": {"bf16_tflops": h2["bf16_tflops_with_sparsity"] / 2, "fp32_tflops": h2["fp32_tflops"],
                     "bandwidth_tb_s": h2["bandwidth_tb_s"], "memory_gb": h2["memory_gb"]},
    }
    for g in table.values():
        g["ops_per_byte_bf16"] = round(g["bf16_tflops"] / g["bandwidth_tb_s"])
        g["ops_per_byte_fp32"] = round(g["fp32_tflops"] / g["bandwidth_tb_s"], 1)
    return table


def ratios(t: dict) -> dict:
    out = {}
    for name, (x, base) in {"h100_over_a100": ("h100_sxm", "a100_sxm"), "h200_over_a100": ("h200_sxm", "a100_sxm"),
                            "h200_over_h100": ("h200_sxm", "h100_sxm")}.items():
        out[name] = {k: round(t[x][f] / t[base][f], 1) for k, f in
                     (("bf16_compute", "bf16_tflops"), ("fp32_compute", "fp32_tflops"),
                      ("bandwidth", "bandwidth_tb_s"), ("memory", "memory_gb"))}
    return out


def intensities(v: dict) -> dict:
    cfg = v["uniad_stage1_config"]
    cells = cfg["bev_h"] * cfg["bev_w"]
    d = cfg["dim"]
    f = d * cfg["ffn_dim_multiplier"]
    return {
        "example_fp32": {"flops": 7, "bytes": 36, "flops_per_byte": round(7 / 36, 2)},
        "check_nvidia_linear_batch512": round(gemm_flops_per_byte(512, 1024, 4096)),
        "check_nvidia_linear_batch1": round(gemm_flops_per_byte(1, 1024, 4096)),
        "bev_cells": cells,
        "bev_linear_256_256": {"bf16": round(gemm_flops_per_byte(cells, d, d)),
                               "fp32": round(gemm_flops_per_byte(cells, d, d, 4))},
        "bev_ffn_256_512": {"bf16": round(gemm_flops_per_byte(cells, d, f)),
                            "fp32": round(gemm_flops_per_byte(cells, d, f, 4))},
    }


def example_run() -> dict:
    def lists(name: str, pattern: str) -> list:
        text = (CPU_RUN / name).read_text(encoding="utf-8")
        return [json.loads(m) for m in re.findall(pattern, text)]

    one = (CPU_RUN / "01_train_one.txt").read_text(encoding="utf-8")
    weights = dict(re.findall(r"weights after step (\d+) (\[.*\])", one))
    ddp = (CPU_RUN / "02_train_ddp.txt").read_text(encoding="utf-8")
    int8 = (CPU_RUN / "06_quantize_int8.txt").read_text(encoding="utf-8")
    infer = (CPU_RUN / "05_infer.txt").read_text(encoding="utf-8")
    return {
        "gradient_step1": json.loads(re.search(r"gradient at step 1 (\[.*\])", one).group(1)),
        "weights_after_step": {k: json.loads(w) for k, w in weights.items()},
        "ddp_clips": lists("02_train_ddp.txt", r"got clips (\[.*\])"),
        "ddp_own_gradient": lists("02_train_ddp.txt", r"own gradient (\[.*\])"),
        "ddp_gradient_after_sync": lists("02_train_ddp.txt", r"gradient after sync (\[.*\])"),
        "ddp_weights_after_step30": lists("02_train_ddp.txt", r"weights after step 30 (\[.*\])"),
        "ddp_new_frames": lists("02_train_ddp.txt", r"each process alone (\[.*\])"),
        "tp_holds": lists("03_split_w.txt", r"holds weights (\[.*?\])"),
        "tp_half": lists("03_split_w.txt", r"half result (\[.*\])"),
        "tp_after_adding": lists("03_split_w.txt", r"after adding (\[.*\])"),
        "onnx_operator": re.search(r"operator (\w+)", (CPU_RUN / "04_export_onnx.txt").read_text()).group(1),
        "onnx_weights": lists("04_export_onnx.txt", r"weights (\[.*\])")[0],
        "infer_steering": [float(x) for x in re.findall(r"-> steering (-?[\d.]+) degrees", infer)],
        "infer_microseconds_per_frame": float(re.search(r"([\d.]+) microseconds", infer).group(1)),
        "int8_scale": float(re.search(r"scale \[([\d.]+)\]", int8).group(1)),
        "int8_weights": json.loads(re.search(r"quantized (\[.*\])", int8).group(1)),
        "int8_steering": [float(x) for x in re.findall(r"-> steering (-?[\d.]+) degrees", int8)],
        "int8_weight_10_over_scale": round(10 / float(re.search(r"scale \[([\d.]+)\]", int8).group(1)), 1),
        "int8_error_degrees": round(float(re.findall(r"-> steering (-?[\d.]+) degrees", int8)[0]) - 10, 4),
        "saved_steer_pt": "saved steer.pt" in ddp,
        "exit_codes": re.findall(r"exit=(\d+)", (CPU_RUN / "exit_codes.txt").read_text()),
    }


def uniad(v: dict) -> dict:
    text = (UNIAD_RUN / "output.txt").read_text(encoding="utf-8")
    total = int(re.search(r"state_dict: ([\d,]+)", text).group(1).replace(",", ""))
    groups = {k: int(n.replace(",", "")) for k, n in re.findall(r"^  (\w+): ([\d,]+)$", text, re.M)}
    backbone = groups["img_backbone"]
    te, c1, c2 = v["uniad_train_eval"], v["uniad_stage1_config"], v["uniad_stage2_config"]
    fp32 = 4
    per = fp32 * 4  # weight, gradient and AdamW's two states, FP32 each
    upper = total * per / 1e9
    return {
        "checkpoint_numbers": total, "img_backbone_numbers": backbone, "groups": groups,
        "training_bytes_per_number": per,
        "fp32_weights_gb": round(total * fp32 / 1e9, 2),
        "weights_grads_adamw_gb_at_most": round(upper, 1),
        "weights_grads_adamw_gb_frozen_backbone": round(((total - backbone) * per + backbone * fp32) / 1e9, 1),
        "stage1_gpu_memory_gb": te["stage1_gpu_memory_gb"], "stage1_queue_length": c1["queue_length"],
        "stage1_queue3_gpu_memory_gb": te["stage1_queue3_gpu_memory_gb"],
        "stage2_gpu_memory_gb": te["stage2_gpu_memory_gb"], "stage2_queue_length": c2["queue_length"],
        "gb_per_frame_stage1": round((te["stage1_gpu_memory_gb"] - te["stage1_queue3_gpu_memory_gb"])
                                     / (c1["queue_length"] - 3)),
        "rest_of_stage1_gb": round(te["stage1_gpu_memory_gb"] - round(upper, 1), 1),
        "rest_of_stage1_gb_shown": round(te["stage1_gpu_memory_gb"] - round(upper, 1)),
        "stage1_saving_5_to_3_frames_gb": te["stage1_gpu_memory_gb"] - te["stage1_queue3_gpu_memory_gb"],
        "camera_images_per_step": c1["queue_length"] * v["nuscenes"]["cameras"],
        "stage1_share_of_weights_side_percent": round(round(upper, 1) / te["stage1_gpu_memory_gb"] * 100, 1),
    }


def seconds(start: str, end: str) -> int:
    return round((datetime.fromisoformat(end) - datetime.fromisoformat(start)).total_seconds())


def build() -> dict:
    v = values()
    t = gpus(v)
    fresh = json.loads((FRESH_RUN / "run.json").read_text(encoding="utf-8"))
    count = json.loads((UNIAD_RUN / "run.json").read_text(encoding="utf-8"))
    env = (CPU_RUN / "env.txt").read_text(encoding="utf-8").split()
    stamps = [w for w in env if re.match(r"\d{4}-\d\d-\d\dT", w)]
    return {
        "about": "Every number in the Results of README.md and README-CN.md. Inputs: evidence/sources.json (quoted "
                 "specifications and configurations) and runs/ (the 19 December 2026 CPU runs). Built by "
                 "roofline.py --write-summary; values are stored as the pages show them.",
        "example_run": example_run(),
        "gpus": t,
        "ratios": ratios(t),
        "nvidia_table1_fp16_v100": v["nvidia_gpu_background"],
        "intensity": intensities(v),
        "uniad": uniad(v),
        "uniad_training_gpus": {"stage1_days": v["uniad_train_eval"]["stage1_days"],
                                "stage1_epochs": v["uniad_train_eval"]["stage1_epochs"],
                                "stage2_days": v["uniad_train_eval"]["stage2_days"],
                                "stage2_epochs": v["uniad_train_eval"]["stage2_epochs"],
                                "gpus": v["uniad_train_eval"]["gpus"]},
        "times": {"run_all_seconds_first_run": seconds(stamps[0], stamps[-1]),
                  "run_all_seconds_fresh_venv": fresh["run_all_seconds"],
                  "pip_install_seconds": fresh["pip_install_seconds"],
                  "uniad_count_seconds": seconds(count["started"], count["finished"]),
                  "infer_microseconds_fresh_venv": float(re.search(r"([\d.]+) microseconds",
                                                                    fresh["outputs_that_differ"]["05_infer.txt"]).group(1)),
                  "cpu_run_started": stamps[0], "vcpus": int(env[env.index("vcpu") + 1])},
    }


def report(s: dict) -> str:
    t, r, i, u, n = s["gpus"], s["ratios"], s["intensity"], s["uniad"], s["nvidia_table1_fp16_v100"]
    rows = [("A100 SXM", t["a100_sxm"]), ("H100 SXM", t["h100_sxm"]), ("H200 SXM", t["h200_sxm"])]
    lines = ["GPU       BF16 TFLOPS (dense)  FP32 TFLOPS  bandwidth TB/s  memory GB  ops:byte BF16  ops:byte FP32"]
    for name, g in rows:
        lines.append(f"{name:<9} {g['bf16_tflops']:<20g} {g['fp32_tflops']:<12g} {g['bandwidth_tb_s']:<15g} "
                     f"{g['memory_gb']:<10} {g['ops_per_byte_bf16']:<14} {g['ops_per_byte_fp32']:.1f}")
    for key, label in (("h100_over_a100", "H100 over A100"), ("h200_over_a100", "H200 over A100"),
                       ("h200_over_h100", "H200 over H100")):
        x = r[key]
        lines.append(f"{label}: BF16 compute {x['bf16_compute']:.1f}x, memory bandwidth {x['bandwidth']:.1f}x, "
                     f"memory capacity {x['memory']:.1f}x")
    lines.append(f"NVIDIA Table 1, FLOPs per byte (FP16): ReLU {n['relu']:g}, max pooling {n['max_pooling_3x3']:g}, "
                 f"layer normalization < {n['layer_normalization_below']}, linear batch 1: {n['linear_batch1']}, "
                 f"linear batch 512: {n['linear_batch512']}")
    lines.append(f"Same counting, BEV encoder over {i['bev_cells']:,} cells (BF16): linear 256 to 256: "
                 f"{i['bev_linear_256_256']['bf16']}, feed-forward 256 to 512: {i['bev_ffn_256_512']['bf16']}")
    e = i["example_fp32"]
    lines.append(f"This chapter's example, one frame in FP32: {e['flops']} FLOPs / {e['bytes']} bytes = "
                 f"{e['flops_per_byte']:g} FLOPs per byte")
    lines.append(f"UniAD stage-1 checkpoint: {u['checkpoint_numbers']:,} numbers; weights + gradients + AdamW "
                 f"states at most {u['weights_grads_adamw_gb_at_most']:g} GB "
                 f"({u['weights_grads_adamw_gb_frozen_backbone']:g} GB with the frozen image backbone)")
    lines.append(f"UniAD, per GPU: stage 1 about {u['stage1_gpu_memory_gb']} GB with {u['stage1_queue_length']} "
                 f"frames, about {u['stage1_queue3_gpu_memory_gb']} GB with 3: about {u['gb_per_frame_stage1']} GB "
                 f"per frame; stage 2 about {u['stage2_gpu_memory_gb']} GB")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    if "--write-summary" in argv:
        SUMMARY.write_bytes((json.dumps(build(), indent=1) + "\n").encode("utf-8"))
        print(f"wrote {SUMMARY.relative_to(HERE)}")
        return 0
    if "--check" in argv:
        same = SUMMARY.read_bytes() == (json.dumps(build(), indent=1) + "\n").encode("utf-8")
        print("SUMMARY=" + ("CURRENT" if same else "STALE: run python roofline.py --write-summary"))
        return 0 if same else 1
    print(report(json.loads(SUMMARY.read_text(encoding="utf-8"))))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
