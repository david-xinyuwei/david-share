"""Collect every number the READMEs quote from the run's logs and sources.json into runs/summary.json.

  python runs/make_summary.py           write runs/summary.json
  python runs/make_summary.py --check   exit 1 if runs/summary.json differs from what the logs give now

Standard library only. The logs print Chinese labels; the keys here are English.
"""
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
RUN = HERE / "2026-12-20_cpu"
OUT = RUN / "out"
CHIPS = ("A100", "H100", "B200", "GB300", "MI300X", "MI355X")


def log(name):
    return (OUT / f"{name}.log").read_text(encoding="utf-8")


def counted(text):
    """'UTCHMMA×16, PRMT×448' -> {'UTCHMMA': 16, 'PRMT': 448}"""
    return {k: int(v) for k, v in re.findall(r"([\w.:]+)×(\d+)", text)}


def isa():
    t = log("probe_isa")
    head = re.search(r"^triton (\S+)；反汇编 \{'cuobjdump': '([^']+)'", t, re.M)
    rows = {}
    for case, chip, rest in re.findall(rf"^(\S+)\s+({'|'.join(CHIPS)})\s+(.+)$", t, re.M):
        if rest.startswith("编译失败"):
            rows.setdefault(case, {})[chip] = {"compiles": False, "error": rest.split("：", 1)[1][:120]}
            continue
        mma = re.search(r"矩阵乘指令：(.+?)(?:\s{3}|$)", rest).group(1)
        cvt = re.search(r"类型转换指令：(.+?)(?:\s{3}|$)", rest).group(1)
        ptx = re.search(r"PTX：(.+)$", rest)
        rows.setdefault(case, {})[chip] = {"compiles": True, "mma": counted(mma), "convert": counted(cvt),
                                           **({"ptx": counted(ptx.group(1))} if ptx else {})}
    g = {c: rows[c]["GB300"] for c in rows}
    lop3 = {c: v["convert"].get("LOP3.LUT") for c, v in g.items() if v["compiles"]}
    prmt = {c: v["convert"].get("PRMT") for c, v in g.items() if v["compiles"]}
    return {"triton": head.group(1), "cuobjdump": head.group(2), "kernels": rows,
            "gb300_lop3": lop3, "gb300_prmt": prmt,
            "gb300_w4a16_minus_bf16": {"LOP3": lop3["W4A16(INT4)"] - lop3["BF16"], "PRMT": prmt["W4A16(INT4)"] - prmt["BF16"]},
            "gb300_w8a16_minus_bf16": {"LOP3": lop3["W8A16(INT8)"] - lop3["BF16"], "PRMT": prmt["W8A16(INT8)"] - prmt["BF16"]}}


def tcgen05():
    t = log("probe_tcgen05_fp4")
    out = {"ptxas": re.search(r"^Build (\S+)", t, re.M).group(1), "fp4_kinds": []}
    for kind, fmt, chip, arch, what in re.findall(r"^tcgen05\.mma (kind::\S+)\s+(.+?)\s+(B200|B300)\((sm_\w+)\)\s+(.+)$", t, re.M):
        row = {"kind": kind, "format": fmt.strip(), "chip": chip, "arch": arch, "compiles": what.startswith("编译通过")}
        row["sass" if row["compiles"] else "error"] = counted(what) if row["compiles"] else re.search(r"error : ([^;]+?)(?: ptxas|$)", what).group(1).strip()
        out["fp4_kinds"].append(row)
    t8 = log("probe_tcgen05_i8")
    out["i8_kinds"] = [{"kind": k, "chip": c, "arch": a, "compiles": w.startswith("编译通过"),
                        **({} if w.startswith("编译通过") else {"error": re.search(r"error : (.+?)(?: ptxas|$)", w).group(1).strip()})}
                       for k, c, a, w in re.findall(r"^tcgen05\.mma (kind::\S+)\s+(B200|GB300)\s+\((sm_\w+)\)\s+(.+)$", t8, re.M)]
    return out


def mma_sync():
    t = log("probe_mma_types")
    out = {}
    for name, chip, rest in re.findall(r"^(BF16|FP8 E4M3|INT8|INT4)\s+(A100|H100|B200|GB300)\s+(.+)$", t, re.M):
        if rest.startswith("编译失败"):
            out.setdefault(name, {})[chip] = {"compiles": False, "error": re.search(r"error : (.+?) ptxas fatal", rest).group(1)}
            continue
        ops, n = re.search(r"机器指令：(.+?)（(\d+) 条）", rest).groups()
        out.setdefault(name, {})[chip] = {"compiles": True, "sass": ops, "count": int(n)}
    return out


def quant32():
    t = log("quant32")
    rows = {}
    for fmt, bits, scale, err in re.findall(r"^(BF16|INT8|INT4|FP8|MXFP4|NVFP4)\s+(\S+).*?\s{2,}(\S+(?: \S+)?)\s{2,}(\d\.\d{4})$", t, re.M):
        rows[fmt] = {"bits": bits, "scale": scale, "mean_abs_error": float(err)}
    small = {}
    for fmt, vals in re.findall(r"^(原值|BF16|INT8|INT4|FP8|MXFP4|NVFP4)\s+((?:[+-]\d\.\d{3}\s*){8})$", t, re.M):
        small["original" if fmt == "原值" else fmt] = [float(v) for v in vals.split()]
    return {"formats": rows, "small_values_restored": small,
            "int4_zeros_of_8": sum(1 for v in small["INT4"] if v == 0), "mxfp4_zeros_of_8": sum(1 for v in small["MXFP4"] if v == 0)}


def fp8_example():
    t = log("fp8_example")
    exact = float(re.search(r"准确答案：y = ([\d.]+)", t).group(1))
    sx = float(re.search(r"sx = ([\d.]+)", t).group(1))
    sw = float(re.search(r"（sw = ([\d.]+)）", t).group(1))
    first4 = [int(v) for v in re.search(r"前 4 个 = ([\d ]+)，存成 FP8 = ([\d ]+)", t).group(1).split()]
    first4_fp8 = [int(v) for v in re.search(r"前 4 个 = ([\d ]+)，存成 FP8 = ([\d ]+)", t).group(2).split()]
    acc = int(re.search(r"在 FP32 里累加 = (\d+)", t).group(1))
    y_t = [float(v) for v in re.findall(r"乘完再乘一次 sx × sw：y = ([\d.]+)；先把 64 个数都还原成小数再乘：y = ([\d.]+)", t)[0]]
    sw2, sw1 = (float(v) for v in re.search(r"第 2 组权重的比例尺 sw = ([\d.]+)（第 1 组 ([\d.]+)）", t).groups())
    parts = [int(v) for v in re.search(r"累加 = (\d+)、(\d+)", t).groups()]
    y_g = float(re.search(r"再相加：y = ([\d.]+)", t).group(1))
    y_g2 = float(re.search(r"先把每个数都还原成小数再乘：y = ([\d.]+)", t).group(1))
    return {"exact": exact, "per_tensor": {"sx": sx, "sw": sw, "activation_first4_scaled": first4, "activation_first4_fp8": first4_fp8,
                                           "fp8_products_sum": acc, "y_scale_after": y_t[0], "y_dequantize_first": y_t[1],
                                           "error_pct": round(abs(y_t[0] - exact) / exact * 100, 2)},
            "per_16": {"sw_group1": sw1, "sw_group2": sw2, "fp8_products_sums": parts, "y_scale_after": y_g, "y_dequantize_first": y_g2,
                       "error_pct": round(abs(y_g - exact) / exact * 100, 2)}}


def int8_vs_fp8():
    t = log("int8_vs_fp8")
    head = re.search(r"非负值 (\d+) 个，最大 (\d+)，最小的正数 ([\d.]+)", t)
    seg = {f"{a}-{b}": {"values": int(n), "step": float(s)} for a, b, n, s in re.findall(r"^\s+(\d+) 到 (\d+) 之间：(\d+) 个值，每格 ([\d.]+)", t, re.M)}
    act = re.search(r"示意激活：(\d+) 个普通数（标准差 ([\d.]+)，最大绝对值 ([\d.]+)；.*?第 (\d+) 个是离群值 (\d+)", t)
    return {"fp8_nonnegative_values": int(head.group(1)), "fp8_max": int(head.group(2)), "fp8_min_positive": float(head.group(3)),
            "fp8_segments": seg,
            "activation_example": {"normal_values": int(act.group(1)), "normal_std": float(act.group(2)), "normal_max_abs": float(act.group(3)),
                                   "outlier_position": int(act.group(4)), "outlier": int(act.group(5))}}


def real_weights():
    t = log("real_weights_4bit")
    names = {"INT4 128组 对称": "int4_g128_symmetric", "INT4 128组 带零点": "int4_g128_zero_point", "INT4 16组 E4M3": "int4_g16_e4m3_scale",
             "NVFP4": "nvfp4", "MXFP4": "mxfp4"}
    bits = dict(re.findall(r"(INT4 128组 对称|INT4 128组 带零点|INT4 16组 E4M3|NVFP4|MXFP4) ([\d.]+)", t.split("\n")[2]))
    mats = {}
    for block in re.split(r"^== ", t, flags=re.M)[1:]:
        name, shape, mean = re.match(r"(\S+) BF16 \[(\d+, \d+)\]，平均绝对值 ([\d.]+)", block).groups()
        rows = {names[k.strip()]: {"mean_abs_error": float(e), "times_nvfp4": float(r)}
                for k, e, r in re.findall(r"^\s+(INT4 128组 对称|INT4 128组 带零点|INT4 16组 E4M3|NVFP4|MXFP4)\s+平均差 ([\d.]+)，是 NVFP4 的 ([\d.]+) 倍", block, re.M)}
        mats[name.replace(".weight", "")] = {"shape": [int(v) for v in shape.split(", ")], "mean_abs_weight": float(mean), "schemes": rows}
    avg = {names[k.strip()]: float(v) for k, v in re.findall(r"(INT4 128组 对称|INT4 128组 带零点|INT4 16组 E4M3|NVFP4|MXFP4) ([\d.]+) 倍", t.split("三个矩阵平均：")[1].split("\n")[0])}
    act = {}
    for fmt, err, z in re.findall(r"示意激活 (INT4|NVFP4) .*?平均差 ([\d.]+)，被存成 0 的 (\d+) 个", t):
        act[fmt] = {"mean_abs_error_31_normal": float(err), "stored_as_zero": int(z)}
    # 4 bits per value plus the scale (and zero point) bits shared by one group; the log prints these rounded to 2 decimals
    layout = {"int4_g128_symmetric": 4 + 16 / 128, "int4_g128_zero_point": 4 + (16 + 4) / 128, "int4_g16_e4m3_scale": 4 + 8 / 16,
              "nvfp4": 4 + 8 / 16, "mxfp4": 4 + 8 / 32}
    return {"model": "Qwen/Qwen2.5-7B-Instruct", "layer": 0, "rows_per_matrix": 8, "bits_per_weight": {names[k]: float(v) for k, v in bits.items()},
            "bits_per_weight_from_layout": {k: round(v, 3) for k, v in layout.items()},
            "matrices": mats, "mean_times_nvfp4": avg, "activation_example": act}


def model_parts():
    t = log("model_parts")
    models = {}
    for block in re.split(r"^== ", t, flags=re.M)[1:]:
        repo = block.split("（", 1)[0].strip()
        gb = re.search(r"全模型按部件.*?：(.+?)；共 ([\d.]+)", block)
        if not gb:
            continue
        parts = {name: float(v) for name, v in re.findall(r"([^；：]+?) ([\d.]+)（[\d.]+%", gb.group(1))}
        tail = re.search(r"线性层权重 ([\d.]+)B 个，算上比例尺和零点平均每个 ([\d.]+) 位；不压的 embedding \+ lm_head \+ norm 共 ([\d.]+) GB，占 (\d+)%", block)
        models[repo] = {"parts_gb": {"mlp": parts["MLP / 专家"], "attention_projections": parts["注意力投影"], "embedding": parts["embedding"],
                                     "lm_head": parts["lm_head"], "scales_and_zero_points": parts["权重的比例尺、零点等"], "norm": parts["norm"]},
                        "total_gb": float(gb.group(2)), "linear_weights_billion": float(tail.group(1)),
                        "linear_weights_yi": round(float(tail.group(1)) * 10, 2), "bits_per_weight": float(tail.group(2)),
                        "unquantized_gb": float(tail.group(3)), "unquantized_pct": int(tail.group(4))}
    return models


def read_headers():
    t = log("read_headers")
    q = re.search(r"== Qwen/Qwen3-8B-FP8\n\s+config\.json 里的量化配置：(\{.+\})", t)
    return {"Qwen/Qwen3-8B-FP8": json.loads(q.group(1))}


def vllm():
    t = log("vllm_block_fp8")
    head = re.search(r"@ (\w+)：(\S+)，共 (\d+) 行", t)
    return {"commit_prefix": head.group(1), "file": head.group(2), "lines_in_file": int(head.group(3)),
            "lines": {int(n): s for n, s in re.findall(r"^\s*(\d+): (.+)$", t, re.M)}}


def build():
    src = json.loads((HERE / "sources.json").read_text(encoding="utf-8"))
    vals = {s["id"]: s.get("values", {}) for s in src["sources"]}
    rack = vals["nvidia-gb300-nvl72"]
    per_gpu = {k.replace("_pflops", "").replace("_pops", ""): round(rack[k] / rack["gpus_per_rack"], 3)
               for k in ("fp4_pflops_sparse", "fp4_pflops_dense", "fp8_fp6_pflops", "bf16_pflops", "int8_pops")}
    hgx = vals["nvidia-hgx"]
    b300 = {k[len("b300_"):].replace("_pflops", "").replace("_pops", ""): round(hgx[k] / hgx["gpus_per_system"], 3)
            for k in ("b300_fp4_pflops_sparse", "b300_fp4_pflops_dense", "b300_fp8_fp6_pflops", "b300_bf16_pflops", "b300_int8_pops")}
    mp = model_parts()
    i4, n4 = mp["Qwen/Qwen3-8B-AWQ"], mp["nvidia/Qwen3-8B-NVFP4"]
    lin = round(i4["parts_gb"]["mlp"] + i4["parts_gb"]["attention_projections"], 3)
    dec_i4 = round(lin + i4["parts_gb"]["scales_and_zero_points"] + i4["parts_gb"]["lm_head"], 3)
    dec_n4 = round(lin + n4["parts_gb"]["scales_and_zero_points"] + n4["parts_gb"]["lm_head"], 3)
    return {
        "run": RUN.name, "isa": isa(), "tcgen05": tcgen05(), "mma_sync": mma_sync(), "quant32": quant32(), "fp8_example": fp8_example(),
        "int8_vs_fp8": int8_vs_fp8(), "real_weights_4bit": real_weights(), "model_parts": mp, "read_headers": read_headers(),
        "vllm_block_fp8": vllm(),
        "spec": {"hgx": hgx, "b300_per_gpu_with_sparsity_unless_dense": b300,
                 "b300_fp4_over_bf16": round(hgx["b300_fp4_pflops_sparse"] / hgx["b300_bf16_pflops"], 3),
                 "b300_fp8_over_int8": round(hgx["b300_fp8_fp6_pflops"] / hgx["b300_int8_pops"], 3),
                 "b200_fp8_over_int8": round(hgx["b200_fp8_fp6_pflops"] / hgx["b200_int8_pops"], 3),
                 "gb300_rack": rack, "gb300_per_gpu_with_sparsity_unless_dense": per_gpu,
                 "gb300_fp4_over_bf16": round(rack["fp4_pflops_sparse"] / rack["bf16_pflops"], 3),
                 "gb300_fp8_over_int8": round(rack["fp8_fp6_pflops"] / rack["int8_pops"], 3),
                 "gb300_fp4_over_fp8": round(rack["fp4_pflops_sparse"] / rack["fp8_fp6_pflops"], 3),
                 "nvfp4_post_figure1": vals["nvidia-blog-nvfp4"],
                 "redhat_w4a16_recovery_pct": vals["hf-redhat-qwen3-8b-w4a16"], "redhat_nvfp4_recovery_pct": vals["hf-redhat-qwen3-8b-nvfp4"]},
        "projection": {"linear_weights_gb": lin, "decode_bytes_per_token_gb": {"int4": dec_i4, "nvfp4": dec_n4},
                       "nvfp4_over_int4_decode_bytes_pct": round((dec_n4 / dec_i4 - 1) * 100, 1),
                       "lm_head_share_pct": {"int4": round(i4["parts_gb"]["lm_head"] / dec_i4 * 100, 1),
                                             "nvfp4": round(n4["parts_gb"]["lm_head"] / dec_n4 * 100, 1)},
                       "file_gb": {"int4": i4["total_gb"], "nvfp4": n4["total_gb"]},
                       "nvfp4_minus_int4_scales_gb": round(n4["parts_gb"]["scales_and_zero_points"] - i4["parts_gb"]["scales_and_zero_points"], 3)},
    }


def main():
    text = json.dumps(build(), ensure_ascii=False, indent=1) + "\n"
    path = HERE / "summary.json"
    if "--check" in sys.argv:
        same = path.is_file() and path.read_text(encoding="utf-8") == text
        print("SUMMARY_UP_TO_DATE" if same else "SUMMARY_STALE")
        return 0 if same else 1
    path.write_text(text, encoding="utf-8", newline="\n")
    print("SUMMARY_WRITTEN", path.name, len(text), "bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
