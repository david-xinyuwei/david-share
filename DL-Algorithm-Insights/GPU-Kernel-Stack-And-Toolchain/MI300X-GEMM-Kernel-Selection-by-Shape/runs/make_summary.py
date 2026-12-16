"""Collect every number the README quotes from the run files into runs/summary.json.

Usage: python runs/make_summary.py          (standard library only; writes runs/summary.json)
       python runs/make_summary.py --check  (exit 1 if runs/summary.json differs from a fresh build)
Each value is read from a raw file of runs/ or computed here from such values; "source" names the file.
"""
from __future__ import annotations

import csv
import json
import pathlib
import re
import statistics
import sys

HERE = pathlib.Path(__file__).resolve().parent
R1 = HERE / "2026-12-14_kernel_selection_by_shape"
R2 = HERE / "2026-12-14_timing_paths_whole_model"
MS = (1, 1024, 4096, 16384)


def text(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


def load(path: pathlib.Path):
    return json.loads(text(path))


def steps_seconds(run: pathlib.Path) -> dict[str, float]:
    out: dict[str, float] = {}
    for row in csv.DictReader(text(run / "steps.tsv").splitlines(), delimiter="\t"):
        out[row["step"]] = float(row["seconds"])  # a later row of the same step replaces an earlier one
    return out


def result1() -> dict:
    ab = {r["M"]: r for r in load(R1 / "out/ab_all.json")}
    rows = {}
    for m in MS:
        log = text(R1 / f"logs/ex_default_{m}.log")
        k = ab[m]["kernels_default"][0]
        rows[f"M_{m}"] = {"lookup_not_found": "not found tuned config" in log,
                          "all_17408": "all 17408: True" in log,
                          "workgroups": k["grid"][0], "threads_per_workgroup": k["block"][0]}
    scales = re.search(r"x_scale\[0,:3\]=\[([\d.]+), ([\d.]+), ([\d.]+)\]", text(R1 / "logs/ex_default_1.log"))
    cu = int(re.search(r"CU (\d+)", text(R1 / "env/device.txt"))[1])
    return {"source": "logs/ex_default_<M>.log, out/ab_all.json, env/device.txt", "N": 4096, "K": 2048, "M_values": list(MS),
            "compute_units": cu, "pull_seconds": steps_seconds(R1)["pull"],
            "expected_output": 128 * sum(range(1, 17)), "fp8_max": 240,
            "x_scale_group1": float(scales[1]), "x_scale_group2": float(scales[2]), "per_M": rows}


def result2() -> dict:
    derive = text(R1 / "logs/derive.log")
    per_m = {}
    for m, total, asm, ck, cktile, opus in re.findall(
            r"M=(\d+): (\d+) 个候选，asm (\d+) 个（通过 \d+）；ck (\d+) 个（通过 \d+）；cktile (\d+) 个（通过 \d+）；opus (\d+) 个", derive):
        line = re.search(rf"^M={m}: .*$", derive, re.M)[0]
        passed = sum(int(n) for n in re.findall(r"通过 (\d+)", line))
        per_m[f"M_{m}"] = {"candidates": int(total), "passed": passed, "ck": int(ck), "cktile": int(cktile),
                           "asm": int(asm), "opus": int(opus)}
    profile = list(csv.DictReader(text(R1 / "out/tune/profile_all.csv").splitlines()))
    asm_rows = [r for r in profile if r["libtype"] == "asm" and r["M"] == "1"]
    winners = {f"M_{r['M']}": {"libtype": r["libtype"], "kernel": r["kernelName"], "splitK": int(r["splitK"]),
                               "tuner_us": float(r["us"]), "errRatio": float(r["errRatio"])}
               for r in csv.DictReader(text(R1 / "out/tune/tuned_all.csv").splitlines())}
    tune_log = text(R1 / "logs/tune.log")
    isa = {name: int(n) for name, n in re.findall(r"^== \w+: (dis_\w+\.s) \d+ lines, (\d+) mfma", text(
        R1 / "analysis/isa/excerpts.log"), re.M)}
    kinds = set()
    for p in (R1 / "analysis/isa").glob("dis_*.s"):
        kinds |= set(re.findall(r"\bv_mfma_\w+", text(p)))
    r2_tune = text(R2 / "logs/tune_model.log")
    derive_best_ckasm_m1 = float(re.search(r"M=1: .*?CK/ASM 里最快：\S+ \S+ splitK=\d+ ([\d.]+) us", derive, re.S)[1])
    return {"source": "logs/derive.log, out/tune/*.csv, logs/tune.log, steps.tsv, analysis/isa/; run 2 logs/prebuild_ck.log, "
                      "logs/tune_model.log",
            "per_M": per_m, "total_candidates": sum(v["candidates"] for v in per_m.values()),
            "total_passed": sum(v["passed"] for v in per_m.values()),
            "asm_kernels": len({r["kernelName"] for r in asm_rows}), "asm_splitk_settings": len({r["splitK"] for r in asm_rows}),
            "winners": winners, "ckasm_best_M1_us": derive_best_ckasm_m1,
            "tune_step_seconds": steps_seconds(R1)["tune"],
            "ck_tune_module_build_seconds": float(re.search(r"bpreshuffle_tune\], cost ([\d.]+)s", tune_log)[1]),
            "run2_prebuild_ck_seconds": float(re.search(r"PREBUILD_DONE \S+ ([\d.]+)s", text(R2 / "logs/prebuild_ck.log"))[1]),
            "run2_prebuild_jobs": int(re.search(r"AITER_MAX_JOBS=(\d+) python3 prebuild_tune_module.py "
                                                r"module_gemm_a8w8_blockscale_bpreshuffle_tune", text(R2 / "src/run_vm.sh"))[1]),
            "run2_tune_model_shapes": int(re.search(r"tune (\d+) shapes", r2_tune)[1]),
            "run2_tune_model_tasks": int(re.search(r"Grouped (\d+) tasks", r2_tune)[1]),
            "run2_tune_model_seconds": float(re.search(r"total tuning time is ([\d.]+) seconds", r2_tune)[1]),
            "isa_mfma_count": isa, "isa_kernels": len(isa), "isa_mfma_kinds": sorted(kinds)}


def result3() -> dict:
    rows = {}
    for r in load(R1 / "out/ab_all.json"):
        rows[f"M_{r['M']}"] = {"default_us": r["default_us"], "table_us": r["table_us"],
                               "speedup_ratio_median": r["paired_ratio_median"],
                               "err_share_default": r["err_default"], "err_share_table": r["err_table"],
                               "err_share_table_percent": r["err_table"] * 100}
    ckasm = {f"M_{r['M']}": r["table_us"] for r in load(R1 / "out/ab_ckasm.json")}
    return {"source": "out/ab_all.json, out/ab_ckasm.json", "calls_per_graph": 30, "rounds": 7, "per_M": rows,
            "speedup_min": min(v["speedup_ratio_median"] for v in rows.values()),
            "speedup_max": max(v["speedup_ratio_median"] for v in rows.values()), "ckasm_table_us": ckasm}


def result4() -> dict:
    rows = load(R2 / "out/timing_methods.json")["rows"]
    med: dict[str, dict] = {}
    for key in sorted({(r["M"], r["label"]) for r in rows}):
        group = [r for r in rows if (r["M"], r["label"]) == key]
        med[f"M_{key[0]} {key[1]}"] = {m: statistics.median(r[f] for r in group) for m, f in (
            ("A_us", "A_tuner_us"), ("B_us", "B_one_copy_us"), ("C_us", "C_graph_same_us"), ("D_us", "D_graph_rotate_us"))}
    ck, tile = med["M_1 CK 16×64×256"], med["M_1 CKTile 16×64×512"]
    bytes_one = int(re.search(r"M=1 N=4096 K=2048  一份输入加输出 ([\d,]+) 字节", text(R2 / "logs/timing_methods.log"))[1]
                    .replace(",", ""))
    return {"source": "out/timing_methods.json, logs/timing_methods.log", "passes": 3, "copies_A": 101,
            "median_of_passes": med,
            # differences of the medians as displayed (two decimals), so that the page's subtraction is the one shown
            "ck16x64x256_gain_A_to_B_us": round(round(ck["A_us"], 2) - round(ck["B_us"], 2), 2),
            "cktile_gain_A_to_B_us": round(round(tile["A_us"], 2) - round(tile["B_us"], 2), 2),
            "bytes_one_copy_M1": bytes_one, "bytes_101_copies_M1": bytes_one * 101,
            "mi300x_last_level_cache_MB": 256,
            "mi300x_last_level_cache_source": "https://www.amd.com/en/products/accelerators/instinct/mi300/mi300x.html"}


def result5() -> dict:
    out, ratios = {}, {}
    for row in load(R2 / "out/torch_paths.json"):
        out[f"M_{row['M']}"] = {name: {"us": p["us"], "ratio_vs_ck": p["ratio_vs_ck_median"],
                                       "kernels_per_call": len(p["kernels"]), "all_17408": p["all_17408"]}
                                for name, p in row["paths"].items()}
        for name, p in row["paths"].items():
            ratios.setdefault(name, []).append(p["ratio_vs_ck_median"])
    probe = text(R2 / "logs/torch_ck_probe.log")
    return {"source": "out/torch_paths.json, logs/torch_ck_probe.log", "per_M": out,
            "ratio_vs_ck_range": {k: [min(v), max(v)] for k, v in ratios.items()},
            "inductor_ck_library_missing": "gemm_universal does not exist" in probe}


def result6() -> dict:
    runs = {}
    for p in sorted((R2 / "out/e2e").glob("*.json")):
        d = load(p)
        runs[p.stem] = {"decode_ms_per_token": d["decode_ms_per_token"], "prefill_median_ms": d["prefill_median_ms"],
                        "completion_tokens": [t["completion_tokens"] for t in d["texts"]]}
    texts = {p.stem: [t["text"] for t in load(p)["texts"]] for p in (R2 / "out/e2e").glob("*.json")}
    dflt, table = runs["aiter_default_fix"], runs["aiter_table_fix"]
    lookups = re.search(r"aiter lookups: found (\d+)  not found (\d+)", text(R2 / "logs/e2e_aiter_table_fix.log"))
    sk = load(R2 / "out/splitk_probe.json")
    v8, v1 = (sk["variants"][k] for k in sorted(sk["variants"], key=lambda k: "1（" in k))
    low = [sum(n for value, n in run if value != sk["want"]) for run in v8["runs"]]
    as_shipped = {name: "Weights and activations should have the same dtype!" in text(R2 / f"logs/e2e_{name}.log")
                  for name in ("aiter_default", "aiter_table", "aiter_default2")}
    patch = text(R2 / "logs/patch_fusion_dtype.log")
    hunk = int(re.search(r"^@@ -(\d+),", patch, re.M)[1])
    body = patch.split("@@\n", 1)[1].splitlines()
    changed_line = hunk + next(i for i, s in enumerate(body) if s.startswith("-"))
    missed = sorted({int(m) for m in re.findall(r"shape is M:(\d+), .*not found tuned config",
                                                 text(R2 / "logs/e2e_aiter_table_fix.log"))})
    bracket = re.search(r"bf16 在 ([\d,]+) 到 ([\d,]+) 之间每格 ([\d,]+)", text(R2 / "logs/splitk_probe.log"))
    shapes = [(int(r["N"]), int(r["K"])) for r in csv.DictReader(text(R2 / "src/untuned_model.csv").splitlines())]
    return {"source": "out/e2e/*.json, logs/e2e_*.log, out/splitk_probe.json, out/tune/tuned_model.csv",
            "model_revision": "1641e6c1b620b7ed7e8711b443990429a23b1b99", "runs": runs,
            "decode_speedup_table": dflt["decode_ms_per_token"] / table["decode_ms_per_token"],
            "prefill_slowdown_percent_table": (table["prefill_median_ms"] / dflt["prefill_median_ms"] - 1) * 100,
            "as_shipped_dtype_error": as_shipped,
            "code_prompt_same_in_all_runs": len({t[2] for t in texts.values()}) == 1,
            "default_runs_identical": texts["aiter_default_fix"] == texts["aiter_default2_fix"],
            "lookups_found": int(lookups[1]), "lookups_not_found": int(lookups[2]), "lookup_missed_M": missed,
            "patched_line_in_silu_mul_fp8_group_quant": changed_line,
            "layer_shapes_N_K": sorted(set(shapes), key=shapes.index),
            "tuned_rows": len(list(csv.DictReader(text(R2 / "out/tune/tuned_model.csv").splitlines()))),
            "splitk8": {"want": sk["want"], "outputs": sum(n for _, n in v8["runs"][0]), "low_counts_per_call": low,
                        "low_value": min(value for run in v8["runs"] for value, _ in run),
                        "bf16_bracket_low": int(bracket[1].replace(",", "")),
                        "bf16_bracket_high": int(bracket[2].replace(",", "")),
                        "bf16_step": int(bracket[3].replace(",", "")),
                        "low_percent": (sk["want"] - min(value for run in v8["runs"] for value, _ in run)) / sk["want"] * 100},
            "splitk1_all_exact_calls": sum(all(value == sk["want"] for value, _ in run) for run in v1["runs"])}


def build() -> dict:
    return {"note": "Built by runs/make_summary.py from the files of runs/; see each section's source.",
            "result1": result1(), "result2": result2(), "result3": result3(), "result4": result4(),
            "result5": result5(), "result6": result6(), "time_and_cost": load(HERE / "runs.json")}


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
    raise SystemExit(main())
