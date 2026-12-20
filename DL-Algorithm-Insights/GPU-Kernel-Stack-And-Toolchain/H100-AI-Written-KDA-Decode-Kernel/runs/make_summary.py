#!/usr/bin/env python3
"""Recompute every number the README quotes from the run files into runs/summary.json.

  python3 runs/make_summary.py              write runs/summary.json
  python3 runs/make_summary.py --check      rebuild in memory, print SUMMARY_UP_TO_DATE or SUMMARY_STALE (exit 1)
  python3 runs/make_summary.py --run DIR --out FILE    summarize a run of your own with the same layout

Standard library only. Values shown on the page are stored as they are shown (rounded once from the raw value).
"""
import argparse
import json
import pathlib
import re
import statistics
import sys

HERE = pathlib.Path(__file__).resolve().parent
RUN = HERE / "2026-12-19_kda_decode_h100"
NOMINAL_BW = 3.9e12  # bytes/s, vm/kda_task.py NOMINAL_BW
KERNELS = {"ai_stage1_best": ("cache_final_s1", "_kda_decode_kernel"), "ai_stage2_best": ("cache_final_s2", "_kda_decode_kernel"),
           "hand_written": ("cache_final_pos", "_kda_kernel"), "fla": ("cache_baseline", "fused_recurrent_kda_fwd_kernel")}
FINALS = {"final_s1": "ai_stage1_best", "final_s2": "ai_stage2_best", "final_pos": "hand_written"}


def load(p):
    return json.loads(p.read_text(encoding="utf-8"))


def mant(x):
    """Mantissa and exponent of x as shown on the page, e.g. 0.0016705 -> (1.6705, -3)."""
    e = 0
    while abs(x) < 1:
        x, e = x * 10, e - 1
    while abs(x) >= 10:
        x, e = x / 10, e + 1
    return {"mantissa": x, "exponent": e}


def ctas(grid):
    n = 1
    for x in re.findall(r"\d+", grid):
        n *= int(x)
    return n


def err_block(worst):
    return {f"{p}_{m}": {"value": worst[p][m], **mant(worst[p][m])} for p in ("o", "s") for m in ("rel_l2", "max_abs")}


def first_failure_numbers(text):
    return {f"{p}_{m}": {"value": float(v), **mant(float(v))} for p, m, v in re.findall(r"\b([os])_(rel_l2|max_abs)=([0-9.e+-]+)", text)}


def sass(run, cache, kernel):
    d = next((run / "results" / cache).glob(f"*/{kernel}.sass.txt")).parent
    ins = []
    for line in (d / f"{kernel}.sass.txt").read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.search(r"/\*([0-9a-f]{4,})\*/\s+(.*?);", line)
        if m:
            ins.append(m.group(2).strip())
    idx = lambda pat: [i for i, s in enumerate(ins) if re.search(pat, s)]
    ldg, stg = idx(r"LDG\.E[\.\w]*\.128"), idx(r"STG\.E[\.\w]*\.128")
    ptx = (d / f"{kernel}.ptx").read_text(encoding="utf-8")
    ttgir = (d / f"{kernel}.ttgir").read_text(encoding="utf-8")
    res = (d / f"{kernel}.res.txt").read_text(encoding="utf-8")
    meta = load(d / f"{kernel}.json")
    return {"cache_dir": f"results/{cache}/{d.name}", "instructions": len(ins), "registers": int(re.search(r"REG:(\d+)", res).group(1)),
            "num_warps": meta["num_warps"], "LDG_128": len(ldg), "STG_128": len(stg), "first_LDG_128_index": ldg[0],
            "LDG_variants": sorted({re.search(r"LDG\.E[\.\w]*", ins[i]).group(0) for i in ldg}),
            "MUFU_RSQ": len(idx(r"MUFU\.RSQ")), "MUFU_EX2": len(idx(r"MUFU\.EX2")),
            "ptx_ld_global_v4": len(re.findall(r"ld\.global(\.\w+)*\.v4", ptx)), "ptx_st_global_v4": len(re.findall(r"st\.global(\.\w+)*\.v4", ptx)),
            "ttgir_first_blocked_layout": re.search(r"#ttg\.blocked<\{[^}]*\}>", ttgir).group(0)}


def times(run):
    if not (run / "vm_run.log").is_file() or not (run / "pipeline.log").is_file():
        return None
    vm = (run / "vm_run.log").read_text(encoding="utf-8")
    pl = (run / "pipeline.log").read_text(encoding="utf-8")
    t = lambda pat, txt: re.search(r"T(\d\d:\d\d:\d\d)\+08:00 " + pat, txt).group(1)
    sec = lambda hms: sum(int(x) * f for x, f in zip(hms.split(":"), (3600, 60, 1)))
    out = {"vm_start_submitted": t(r"P vm start submitted", vm), "vm_running": t(r"P power .*PowerState/running", vm),
           "harness_copied": t(r"VM_UP=READY", vm), "final_retests_first": t(r"FINAL final_s1", pl), "final_retests_last": t(r"FINAL final_pos", pl),
           "return_checked": t(r"RETURN pass=True", pl), "deallocate_submitted": t(r"POWER deallocate submitted", pl),
           "deallocated_read_back": t(r"POWER DEALLOCATED", pl)}
    out["loops_done"] = t(r"LOOPS_DONE", pl)
    out["layers_done"] = t(r"LAYERS", pl)
    out["vm_up_seconds"] = sec(out["harness_copied"]) - sec(out["vm_start_submitted"])
    out["vm_up_minutes"], out["vm_up_rest_seconds"] = divmod(out["vm_up_seconds"], 60)
    out["layers_dumped"] = int(re.search(r"LAYERS=(\d+)", pl).group(1))
    finals = [t(rf"FINAL {tag}", pl) for tag in ("final_s1", "final_s2", "final_pos")]
    out["retests_finished"] = finals
    marks = [out["loops_done"]] + finals + [out["layers_done"]]
    out["retest_and_layers_seconds"] = [sec(b) - sec(a) for a, b in zip(marks, marks[1:])]
    secs = sec(out["deallocated_read_back"]) - sec(out["vm_running"])
    out["vm_running_to_deallocated_s"] = secs
    out["vm_running_to_deallocated_min"] = round(secs / 60)
    if (run / "return_check.json").is_file():
        rc = load(run / "return_check.json")
        out["returned_files"], out["returned_mismatches"] = rc["files"], len(rc["mismatches"])
    return out


def build(run):
    cal = load(run / "results" / "calibrate.json")
    src = (run / "vm" / "kda_task.py" if (run / "vm" / "kda_task.py").is_file() else RUN / "vm" / "kda_task.py").read_text(encoding="utf-8")
    b, h, k, v = (int(x) for x in re.search(r"B, H, K, V = (\d+), (\d+), (\d+), (\d+)", src).groups())
    min_bytes = cal["min_bytes"]
    state_bytes = b * h * k * v * 4
    t_sol = cal["t_sol_us"]
    copy_gbps = cal["copy_bw"]["GBps"]
    copy_floor_us = min_bytes / (copy_gbps * 1e9) * 1e6
    fla_cal = cal["baseline_timing"]["summary"]["median_us"]
    smi = (run / "results" / "nvidia_smi.txt").read_text(encoding="utf-8")
    harness = (run / "vm" / "harness.py" if (run / "vm" / "harness.py").is_file() else RUN / "vm" / "harness.py").read_text(encoding="utf-8")
    num = lambda pat, txt: [float(x) if "." in x else int(x) for x in re.findall(r"-?\d+(?:\.\d+)?", re.search(pat, txt).group(1))]
    toy_src = re.search(r"def toy_inputs.*?bf = torch\.bfloat16", src, re.S).group(0)
    s = {"run": run.name}
    s["task"] = {"B": b, "H": h, "K": k, "V": v, "gate_lower_bound": num(r"LOWER_BOUND = (-?[\d.]+)", src)[0],
                 "eval_seeds": num(r"seeds=(\[[\d, ]+\]), seed0=10000", harness), "retest_seeds": num(r"seeds=(\[[\d, ]+\]), seed0=50000", harness),
                 "spot_checked_calls": len(num(r"SPOT = (\[[\d, ]+\])", harness)),
                 "semantics_mismatch_output_pct": 100 * num(r'mx\("o", "rel_l2"\) > ([\d.e-]+)', harness.replace("2e-2", "0.02"))[0],
                 "semantics_mismatch_state_pct": 100 * num(r'mx\("s", "rel_l2"\) > ([\d.e-]+)', harness.replace("1e-3", "0.001"))[0],
                 "copy_runs": num(r"for _ in range\((\d+)\):\s+s, e = torch\.cuda\.Event", harness)[0],
                 "copy_warmup": num(r"statistics\.median\(ts\[(\d+):\]\)", harness)[0],
                 "toy_inputs": {n: num(rf"{n}4 = t\((\[[^\]]*\])\)", toy_src) for n in ("q", "k", "v", "z")},
                 "toy_state_diagonal": 0.5 if "[0.5, 0.0, 0.0, 0.0]" in toy_src else None,
                 "heads_total": b * h, "state_bytes_per_head": k * v * 4, "state_bytes": state_bytes,
                 "state_MB": round(state_bytes / 1e6, 1), "state_read_write_bytes": 2 * state_bytes,
                 "state_read_write_MB": round(2 * state_bytes / 1e6, 1), "min_bytes": min_bytes, "min_MB": round(min_bytes / 1e6, 1),
                 "other_bytes": min_bytes - 2 * state_bytes, "other_MB": round((min_bytes - 2 * state_bytes) / 1e6, 1),
                 "nominal_TBps": NOMINAL_BW / 1e12, "t_sol_us": round(t_sol, 3), "t_sol_us_2dp": round(t_sol, 2), "t_sol_us_1dp": round(t_sol, 1),
                 "flush_MB": 256, "warmup_calls": 10, "timed_calls": 50, "input_sets": 27, "distributions": 9, "seeds": 3,
                 "cols_per_block_numerator": b * h * v}
    s["gpu"] = {"name": cal["gpu"]["name"], "sm_count": cal["gpu"]["sm_count"], "l2_bytes": cal["gpu"]["l2_bytes"],
                "l2_MB": round(cal["gpu"]["l2_bytes"] / 1e6, 1), "memory_MiB": int(re.search(r"/\s*(\d+)MiB", smi).group(1)),
                "torch": cal["gpu"]["torch"], "triton": cal["gpu"]["triton"],
                "calibrate_smi": cal["gpu"]["nvidia_smi"]}
    s["calibrate"] = {"fla_median_us": fla_cal, "fla_median_us_2dp": round(fla_cal, 2), "fla_cv_pct": round(100 * cal["baseline_timing"]["summary"]["cv"], 1),
                      "copy_GBps": copy_gbps, "copy_TBps": round(copy_gbps / 1000, 2), "copy_bytes_moved": cal["copy_bw"]["bytes_moved"],
                      "copy_GiB_moved": cal["copy_bw"]["bytes_moved"] / 2**30, "tolerance": err_block({p: {m: cal["tol"][f"{p}_{m}"] for m in ("rel_l2", "max_abs")} for p in "os"}),
                      "tolerance_factor": 1.25, "semantics_mismatch": cal["semantics_mismatch"]}
    rounds, totals = {}, {"versions": 0, "passed": 0, "in_tok": 0, "out_tok": 0, "reason_tok": 0, "model_seconds": 0.0}
    for st in (1, 2):
        state = load(run / f"stage{st}" / "state.json")
        rows = []
        for rd in state["rounds"]:
            rj = load(run / f"stage{st}" / f"r{rd['round']:02d}.json")
            code = (run / f"stage{st}" / f"r{rd['round']:02d}.py").read_text(encoding="utf-8")
            tp = rj["timing_profiler"]
            n_ctas = ctas(tp["grids"][0])
            warps = re.findall(r"num_warps\s*=\s*(\d+)", code)
            maxnreg = re.findall(r"maxnreg\s*=\s*(\d+)", code)
            u = rd["usage"]
            rows.append({"round": rd["round"], "status": rd["status"], "t_us": rd["t_us"], "t_us_2dp": round(rd["t_us"], 2),
                         "speedup_vs_calibrated_fla": round(fla_cal / rd["t_us"], 3), "sol_score": rd["sol"],
                         "registers": tp["registers_per_thread"][0], "ctas": n_ctas, "cols_per_block": b * h * v // n_ctas,
                         "num_warps": int(warps[0]) if warps else None, "maxnreg": int(maxnreg[0]) if maxnreg else None,
                         "model_seconds": rd["model_seconds"], "model_seconds_int": round(rd["model_seconds"]),
                         "input_tokens": u["input_tokens"], "output_tokens": u["output_tokens"],
                         "reasoning_tokens": u["output_tokens_details"]["reasoning_tokens"], "model": rd["model"]})
            totals["versions"] += 1
            totals["passed"] += rd["status"] == "PASS"
        tot = {"rounds": len(rows), "model_seconds": round(sum(r["model_seconds"] for r in rows)),
               "input_tokens": sum(r["input_tokens"] for r in rows), "output_tokens": sum(r["output_tokens"] for r in rows),
               "reasoning_tokens": sum(r["reasoning_tokens"] for r in rows), "best_round": state["best"]["round"],
               "best_t_us": state["best"]["t_us"], "stop_reason": state["stop_reason"]}
        rounds[f"stage{st}"] = {"rows": rows, "totals": tot}
        totals["in_tok"] += tot["input_tokens"]; totals["out_tok"] += tot["output_tokens"]
        totals["reason_tok"] += tot["reasoning_tokens"]; totals["model_seconds"] += sum(r["model_seconds"] for r in rows)
    totals["model_seconds"] = round(totals["model_seconds"])
    totals["messages_sent_by_the_loop"] = 2 + totals["versions"]
    fla_src = run / "results" / "fla_fused_recurrent.py"
    totals["fla_source_bytes"] = fla_src.stat().st_size if fla_src.is_file() else None
    all_t = [r["t_us"] for st in rounds.values() for r in st["rows"]]
    totals["slowest_t_us"], totals["fastest_t_us"] = max(all_t), min(all_t)
    totals["slowest_ctas_per_sm"] = round(min(r["ctas"] for st in rounds.values() for r in st["rows"]) / s["gpu"]["sm_count"], 1)
    s["rounds"], s["round_totals"] = rounds, totals
    finals, cvs = {}, []
    for tag, name in FINALS.items():
        f = load(run / "results" / f"{tag}.json")
        hd, agg = f["headline"], f["aggregate"]
        cg = f["candidate_gates"]
        base_tp = next(t for t in f["trials"] if t["impl"] == "baseline" and t["method"] == "profiler")
        cvs += [t["summary"]["cv"] for t in f["trials"]]
        methods = {}
        for m in ("profiler", "graph", "events"):
            c_us, b_us = agg[f"candidate/{m}"]["median_us"], agg[f"baseline/{m}"]["median_us"]
            methods[m] = {"candidate_us": c_us, "fla_us": b_us, "candidate_us_2dp": round(c_us, 2), "fla_us_2dp": round(b_us, 2),
                          "speedup": round(b_us / c_us, 4), "speedup_3dp": round(b_us / c_us, 3)}
        cand_bw, fla_bw = min_bytes / (hd["candidate_us"] * 1e-6), min_bytes / (hd["baseline_us"] * 1e-6)
        finals[name] = {"file": f"results/{tag}.json", "status": f["status"], "gates_passed": all(g["pass"] for g in cg["gates"].values()),
                        "gates": sorted(cg["gates"]), "candidate_us": hd["candidate_us"], "fla_us": hd["baseline_us"],
                        "candidate_us_2dp": round(hd["candidate_us"], 2), "fla_us_2dp": round(hd["baseline_us"], 2),
                        "speedup": hd["speedup"], "speedup_3dp": round(hd["speedup"], 3), "faster_pct": round(100 * (hd["speedup"] - 1), 1),
                        "abs_diff_pct": abs(round(100 * (hd["speedup"] - 1), 1)),
                        "candidate_TBps": round(cand_bw / 1e12, 2), "fla_TBps": round(fla_bw / 1e12, 2),
                        "candidate_pct_of_3_9_TBps": hd["candidate_pct_of_3.9TBps"], "fla_pct_of_3_9_TBps": hd["baseline_pct_of_3.9TBps"],
                        "candidate_pct_of_copy": round(100 * copy_floor_us / hd["candidate_us"], 1),
                        "fla_pct_of_copy": round(100 * copy_floor_us / hd["baseline_us"], 1), "sol_score": hd["sol_score"],
                        "sol_score_3dp": round(hd["sol_score"], 3), "methods": methods, "worst_error": err_block(cg["gates"]["C2_C3_C5_cases"]["worst"]),
                        "kernelbench_allclose_all": cg["gates"]["C2_C3_C5_cases"]["kbv_allclose_all"],
                        "registers": cg["timing_profiler"]["registers_per_thread"][0],
                        "ctas": ctas(cg["timing_profiler"]["grids"][0]), "grid": cg["timing_profiler"]["grids"][0],
                        "fla_registers": base_tp["registers_per_thread"][0], "fla_ctas": ctas(base_tp["grids"][0]), "fla_grid": base_tp["grids"][0],
                        "smi_before": f["gpu_before"]["nvidia_smi"], "smi_after": f["gpu_after"]["nvidia_smi"]}
    fla_us = [x["fla_us"] for x in finals.values()]
    s["finals"] = finals
    s["finals_fla_range_us"] = [min(fla_us), max(fla_us)]
    s["finals_fla_pct_range"] = [min(x["fla_pct_of_3_9_TBps"] for x in finals.values()), max(x["fla_pct_of_3_9_TBps"] for x in finals.values())]
    other = [finals["ai_stage1_best"]["methods"][m]["speedup"] for m in ("graph", "events")] + \
            [finals["ai_stage2_best"]["methods"][m]["speedup"] for m in ("graph", "events")]
    s["other_methods_speedup_range"] = [round(min(other), 3), round(max(other), 3)]
    s["timing_cv"] = {"groups": len(cvs), "min_pct": round(100 * min(cvs), 1), "max_pct": round(100 * max(cvs), 1)}
    s1 = finals["ai_stage1_best"]
    s["bandwidth"] = {"copy_floor_us": round(copy_floor_us, 2), "copy_pct_of_nominal": round(100 * copy_gbps * 1e9 / NOMINAL_BW, 1),
                      "ai_vs_copy_floor": round(s1["candidate_us"] / copy_floor_us, 3),
                      "ai_headroom_to_copy_floor_pct": round(100 * (s1["candidate_us"] / copy_floor_us - 1), 1),
                      "fla_over_copy_floor": round(s1["fla_us"] / copy_floor_us, 3),
                      "openai_kda_gain_pct": 21.25, "openai_kda_factor": 1.2125, "openai_kda_target_us": round(s1["fla_us"] / 1.2125, 2),
                      "openai_kda_target_TBps": round(min_bytes / (s1["fla_us"] / 1.2125 * 1e-6) / 1e12, 2),
                      "work_MFLOP": 88, "flops_per_byte": round(88e6 / min_bytes, 2)}
    ctl = {}
    for p in sorted((run / "results").glob("ctl_*.json")):
        c = load(p)
        g = c.get("gates", {})
        fails = (g.get("C2_C3_C5_cases") or {}).get("failures") or []
        viol = (g.get("C1_static") or {}).get("violations") or []
        first = fails[0] if fails else (viol[0] if viol else None)
        ctl[p.stem[4:]] = {"status": c["status"], "first_failure": first, "first_failure_numbers": first_failure_numbers(first or ""),
                          "eval_t_us": (c.get("metrics") or {}).get("t_us")}
    s["controls"] = ctl
    s["controls_rejected"] = sum(1 for n, c in ctl.items() if n.startswith("neg_") and c["status"] != "PASS")
    s["sass"] = {n: sass(run, cache, kern) for n, (cache, kern) in KERNELS.items()}
    sa, sh = s["sass"]["ai_stage1_best"], s["sass"]["hand_written"]
    s["sass_diff"] = {"ai_fewer_instructions_than_hand": sh["instructions"] - sa["instructions"],
                      "ai_first_load_earlier_than_hand": sh["first_LDG_128_index"] - sa["first_LDG_128_index"]}
    toy = load(run / "results" / "final_s1.json")["candidate_gates"]["toy"]
    s["toy"] = {**toy, "o_ref_abs": [abs(x) for x in toy["o_ref"]], "o_kernel_abs": [abs(x) for x in toy["o_kernel"]],
                "state_equal": toy["S_ref"] == toy["S_kernel"],
                "o_max_diff_last_digit": round(max(abs(a - b) for a, b in zip(toy["o_ref"], toy["o_kernel"])) * 1e5)}
    lock = (run / "results" / "lock_clocks_final_s1.log").read_text(encoding="utf-8")
    s["clocks"] = {"lock_requested_MHz": int(re.search(r"gpuClkMax (\d+)", lock).group(1)), "lock_exit": int(re.search(r"LOCK_EXIT=(\d+)", lock).group(1)),
                   "read_during_final_MHz": int(re.search(r"\n(\d+) MHz, \d+ MHz", lock).group(1)),
                   "read_during_calibrate_MHz": int(re.search(r", (\d+) MHz, \d+ MHz, \d+ MHz", cal["gpu"]["nvidia_smi"]).group(1))}
    s["times"] = times(run)
    return s


def dump(s):
    return (json.dumps(s, ensure_ascii=False, indent=1) + "\n").encode("utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default=str(RUN))
    ap.add_argument("--out", default=str(HERE / "summary.json"))
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    data = dump(build(pathlib.Path(a.run)))
    out = pathlib.Path(a.out)
    if a.check:
        ok = out.is_file() and out.read_bytes() == data
        print("SUMMARY_UP_TO_DATE" if ok else "SUMMARY_STALE")
        return 0 if ok else 1
    out.write_bytes(data)
    print("WROTE", out.name, len(data), "bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
