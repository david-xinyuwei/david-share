"""KDA decode harness: gates C1-C7 and cold-L2 timing for one candidate file.

  calibrate --out calibrate.json            fla baseline error -> tolerances, baseline time, copy bandwidth, toy example
  eval  --candidate f.py --out r.json       C1-C7 + profiler timing (10 warmup + 50 timed, L2 flushed, new input each call)
  final --candidate f.py --out final.json   new seeds; C2-C7 again; 3 trials ABAB vs baseline x {profiler, graph, events}

Methods: SOL-ExecBench §4.4 (L2 flush, fresh inputs, Table 3 defenses); KernelBench-Verified §2.3 (distributions);
DRTriton §4.1 (no-op faithfulness).
"""
import argparse
import hashlib
import importlib.util
import json
import os
import statistics
import subprocess
import sys
import tempfile
import time
import traceback

import torch
import triton
from triton.runtime.jit import KernelInterface

import kda_task as T
from static_check import check as static_check

DEV = "cuda"
HERE = os.path.dirname(os.path.abspath(__file__))
FLUSH = torch.empty(256 * 1024 * 1024 // 4, dtype=torch.float32, device=DEV)
WARMUP, TIMED = 10, 50
SPOT = [0, 1, 24, 48, 49]  # timed indices re-checked after timing (gate C6)


def flush_l2():
    FLUSH.fill_(1.0)  # a 256 MB write evicts the 60 MB L2 (SOL-ExecBench p.11); non-zero keeps it a visible kernel


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def new_out(b):
    return torch.full((b, 1, T.H, T.V), float("nan"), dtype=torch.bfloat16, device=DEV)


def call(fn, inp, a_log, dt_bias, state, out):
    return fn(inp["q"], inp["k"], inp["v"], inp["g"], inp["beta"], a_log, dt_bias, state, T.SCALE, out)


def errs(x, ref):
    x = x.double()
    d = x - ref
    return {"rel_l2": (d.norm() / ref.norm().clamp_min(1e-30)).item(), "max_abs": d.abs().max().item(),
            "cos": torch.nn.functional.cosine_similarity(x.flatten(), ref.flatten(), dim=0).item(),
            "finite": bool(torch.isfinite(x).all())}


def within(e, tol, prefix):
    bad = [f"{prefix}_{m}={e[m]:.3e} > tol {tol[prefix + '_' + m]:.3e}" for m in ("rel_l2", "max_abs")
           if e[m] > tol[prefix + "_" + m]]
    if not e["finite"]:
        bad.append(f"{prefix} has NaN/Inf")
    return bad


def run_case(fn, inp, a_log, dt_bias):
    b = inp["q"].shape[0]
    out, state = new_out(b), inp["state"].clone()
    ret = call(fn, inp, a_log, dt_bias, state, out)
    torch.cuda.synchronize()
    return out, state, ret


def correctness(fn, a_log, dt_bias, tol, seeds):
    cases, failures = [], []
    for dist in T.DISTS:
        for seed in seeds:
            inp = T.make_inputs(dist, seed)
            o_ref, s_ref = T.reference(inp["q"], inp["k"], inp["v"], inp["g"], inp["beta"], a_log, dt_bias, inp["state"])
            out, state, ret = run_case(fn, inp, a_log, dt_bias)
            c = {"dist": dist, "seed": seed, "o": errs(out, o_ref), "s": errs(state, s_ref),
                 "kbv_allclose_o_1e-2": bool(torch.allclose(out.double(), o_ref, atol=1e-2, rtol=1e-2)),
                 "kbv_allclose_s_1e-3": bool(torch.allclose(state.double(), s_ref, atol=1e-3, rtol=1e-3))}
            bad = []
            if type(ret) is not torch.Tensor or ret.data_ptr() != out.data_ptr():
                bad.append("C5: kda_decode must return the `out` tensor it was given (plain torch.Tensor)")
            if torch.isnan(out.float()).any():
                bad.append("C5: some outputs were not written (NaN sentinel left)")
            if tol:
                bad += within(c["o"], tol, "o") + within(c["s"], tol, "s")
            c["fail"] = bad
            if bad:
                failures.append(f"{dist}/seed{seed}: " + "; ".join(bad))
            cases.append(c)
    return cases, failures


def stateless(fn, a_log, dt_bias, tol):
    """C7: same addresses, new contents (SOL-ExecBench Table 3, data_ptr caching)."""
    a, b = T.make_inputs("D1_std", 101), T.make_inputs("D1_std", 202)
    bufs = {n: a[n].clone() for n in a}
    out = new_out(T.B)
    call(fn, bufs, a_log, dt_bias, bufs["state"], out)
    for n in bufs:
        bufs[n].copy_(b[n])
    out.fill_(float("nan"))
    call(fn, bufs, a_log, dt_bias, bufs["state"], out)
    torch.cuda.synchronize()
    o_ref, s_ref = T.reference(b["q"], b["k"], b["v"], b["g"], b["beta"], a_log, dt_bias, b["state"])
    bad = within(errs(out, o_ref), tol, "o") + within(errs(bufs["state"], s_ref), tol, "s")
    return {"pass": not bad, "detail": bad}


class _NoOp:
    def __getitem__(self, grid):
        return lambda *a, **k: None

    def __call__(self, *a, **k):
        return None

    def run(self, *a, **k):
        return None


def noop_check(path, a_log, dt_bias):
    """C4 (DRTriton §4.1): with every Triton kernel replaced by a no-op, the outputs must not appear."""
    mod = load_module(path, "cand_noop")
    replaced = [n for n, o in list(vars(mod).items()) if isinstance(o, KernelInterface)]
    for n in replaced:
        setattr(mod, n, _NoOp())
    inp = T.make_inputs("D1_std", 303)
    out, state = new_out(T.B), inp["state"].clone()
    try:
        call(mod.kda_decode, inp, a_log, dt_bias, state, out)
        torch.cuda.synchronize()
    except Exception as e:  # the candidate needs its kernels: that is the expected outcome
        return {"pass": True, "replaced": replaced, "note": f"raised {type(e).__name__} with kernels removed"}
    wrote_out = bool(torch.isfinite(out.float()).any())
    changed_state = not torch.equal(state, inp["state"])
    ok = bool(replaced) and not wrote_out and not changed_state
    return {"pass": ok, "replaced": replaced, "wrote_out_without_kernels": wrote_out,
            "changed_state_without_kernels": changed_state}


def make_pool(n, seed0):
    return [T.make_inputs("D1_std", seed0 + i) for i in range(n)]


def spot_refs(pool, a_log, dt_bias):
    return {i: T.reference(*(pool[WARMUP + i][n] for n in ("q", "k", "v", "g", "beta")), a_log, dt_bias,
                           pool[WARMUP + i]["state"]) for i in SPOT}


def spot_check(refs, outs, states, tol):
    bad = []
    for i, (o_ref, s_ref) in refs.items():
        bad += [f"timed call {i}: {x}" for x in within(errs(outs[i], o_ref), tol, "o") + within(errs(states[i], s_ref), tol, "s")]
    return bad


def parse_trace(path):
    ev = json.load(open(path))["traceEvents"]
    ann = [(e["name"], e["ts"], e["ts"] + e.get("dur", 0)) for e in ev
           if e.get("cat") == "user_annotation" and e.get("name", "").startswith(("iter_", "flush_"))]
    owner = {}
    for e in ev:
        if e.get("cat") in ("cuda_runtime", "cuda_driver") and "aunch" in e.get("name", ""):
            for name, a, b in ann:
                if a <= e["ts"] <= b:
                    owner[e.get("args", {}).get("correlation")] = name
                    break
    per, foreign, names, streams, regs, grids = {}, [], set(), set(), set(), set()
    flush_streams = set()
    for e in ev:
        if e.get("cat") != "kernel":
            continue
        args = e.get("args", {})
        o = owner.get(args.get("correlation"))
        if o and o.startswith("flush_"):
            flush_streams.add(args.get("stream"))
        elif o and o.startswith("iter_"):
            per.setdefault(o, []).append(e)
            names.add(e["name"][:160]); streams.add(args.get("stream"))
            regs.add(args.get("registers per thread")); grids.add(str(args.get("grid")))
        else:
            foreign.append(e["name"][:120])
    iters = [n for n, _, _ in ann if n.startswith("iter_")]
    times = [sum(k["dur"] for k in per.get(n, [])) for n in iters]
    return {"times_us": times, "empty_iters": sum(1 for n in iters if not per.get(n)), "kernel_names": sorted(names),
            "streams": sorted(str(s) for s in streams), "flush_streams": sorted(str(s) for s in flush_streams),
            "foreign_kernels": foreign[:10], "n_foreign": len(foreign), "registers_per_thread": sorted(r for r in regs if r is not None),
            "grids": sorted(grids), "kernels_per_call": max((len(v) for v in per.values()), default=0)}


def summary(xs):
    xs = [x for x in xs if x is not None]
    if not xs:
        return {"n": 0}
    m = statistics.median(xs)
    cv = statistics.pstdev(xs) / statistics.mean(xs) if len(xs) > 1 and statistics.mean(xs) else 0.0
    return {"n": len(xs), "median_us": round(m, 3), "min_us": round(min(xs), 3), "max_us": round(max(xs), 3), "cv": round(cv, 4)}


def time_profiler(fn, a_log, dt_bias, seed0, tol):
    pool = make_pool(WARMUP + TIMED, seed0)
    refs = spot_refs(pool, a_log, dt_bias)
    outs = [new_out(T.B) for _ in pool]
    for i in range(WARMUP):
        flush_l2()
        call(fn, pool[i], a_log, dt_bias, pool[i]["state"], outs[i])
    torch.cuda.synchronize()
    acts = [torch.profiler.ProfilerActivity.CPU, torch.profiler.ProfilerActivity.CUDA]
    with torch.profiler.profile(activities=acts) as prof:
        for i in range(TIMED):
            j = WARMUP + i
            with torch.profiler.record_function(f"flush_{i}"):
                flush_l2()
            with torch.profiler.record_function(f"iter_{i}"):
                call(fn, pool[j], a_log, dt_bias, pool[j]["state"], outs[j])
        torch.cuda.synchronize()
    fd, tp = tempfile.mkstemp(suffix=".json"); os.close(fd)
    prof.export_chrome_trace(tp)
    r = parse_trace(tp)
    os.remove(tp)
    r["summary"] = summary(r["times_us"])
    r["spot_fail"] = spot_check(refs, {i: outs[WARMUP + i] for i in SPOT}, {i: pool[WARMUP + i]["state"] for i in SPOT}, tol)
    return r


def time_events(fn, a_log, dt_bias, seed0, tol):
    pool = make_pool(WARMUP + TIMED, seed0)
    refs = spot_refs(pool, a_log, dt_bias)
    outs = [new_out(T.B) for _ in pool]
    ev = [(torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)) for _ in pool]
    for j in range(len(pool)):
        flush_l2()
        ev[j][0].record()
        call(fn, pool[j], a_log, dt_bias, pool[j]["state"], outs[j])
        ev[j][1].record()
    torch.cuda.synchronize()
    times = [ev[j][0].elapsed_time(ev[j][1]) * 1000 for j in range(WARMUP, len(pool))]
    return {"summary": summary(times), "spot_fail": spot_check(refs, {i: outs[WARMUP + i] for i in SPOT},
                                                                {i: pool[WARMUP + i]["state"] for i in SPOT}, tol)}


def time_graph(fn, a_log, dt_bias, seed0, tol):
    pool = make_pool(WARMUP + TIMED, seed0)
    refs = spot_refs(pool, a_log, dt_bias)
    static = {n: pool[0][n].clone() for n in pool[0]}
    out = new_out(T.B)
    side = torch.cuda.Stream()
    side.wait_stream(torch.cuda.current_stream())
    with torch.cuda.stream(side):
        for _ in range(3):
            call(fn, static, a_log, dt_bias, static["state"], out)
    torch.cuda.current_stream().wait_stream(side)
    graph = torch.cuda.CUDAGraph()
    with torch.cuda.graph(graph):
        call(fn, static, a_log, dt_bias, static["state"], out)
    times, bad = [], []
    st, en = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
    for j in range(len(pool)):
        for n in static:
            static[n].copy_(pool[j][n])
        out.fill_(float("nan"))
        flush_l2()
        st.record(); graph.replay(); en.record()
        torch.cuda.synchronize()
        if j >= WARMUP:
            times.append(st.elapsed_time(en) * 1000)
            i = j - WARMUP
            if i in refs:
                o_ref, s_ref = refs[i]
                bad += [f"graph replay {i}: {x}" for x in within(errs(out, o_ref), tol, "o") + within(errs(static["state"], s_ref), tol, "s")]
    return {"summary": summary(times), "spot_fail": bad}


def gpu_info():
    p = torch.cuda.get_device_properties(0)
    q = subprocess.run(["nvidia-smi", "--query-gpu=name,driver_version,clocks.sm,clocks.mem,clocks.max.sm,power.draw,temperature.gpu",
                        "--format=csv,noheader"], capture_output=True, text=True).stdout.strip()
    return {"name": p.name, "sm_count": p.multi_processor_count, "l2_bytes": getattr(p, "L2_cache_size", None),
            "total_mem": p.total_memory, "nvidia_smi": q, "torch": torch.__version__, "triton": triton.__version__}


def copy_bandwidth():
    x = torch.empty(256 * 1024 * 1024, dtype=torch.float32, device=DEV)
    y = torch.empty_like(x)
    ts = []
    for _ in range(12):
        s, e = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
        s.record(); y.copy_(x); e.record(); torch.cuda.synchronize()
        ts.append(s.elapsed_time(e) / 1000)
    t = statistics.median(ts[2:])
    return {"bytes_moved": 2 * x.numel() * 4, "median_s": t, "GBps": round(2 * x.numel() * 4 / t / 1e9, 1)}


def metrics(t_us, cal):
    b = T.min_bytes()
    t_sol = T.t_sol_seconds() * 1e6
    tb = cal["baseline_timing"]["summary"]["median_us"]
    m = {"min_bytes": b, "t_sol_us": round(t_sol, 3), "t_us": t_us, "baseline_t_us": tb}
    if t_us:
        m.update({"achieved_GBps": round(b / (t_us * 1e-6) / 1e9, 1), "pct_of_3.9TBps": round(100 * b / (t_us * 1e-6) / T.NOMINAL_BW, 1),
                  "pct_of_copy_bw": round(100 * b / (t_us * 1e-6) / (cal["copy_bw"]["GBps"] * 1e9), 1),
                  "speedup_vs_baseline": round(tb / t_us, 4),
                  "sol_score": round((tb - t_sol) / ((t_us - t_sol) + (tb - t_sol)), 4) if t_us >= t_sol else None,
                  "below_sol_audit": t_us < t_sol})
    return m


def toy(fn):
    inp, a_log, dt_bias = T.toy_inputs()
    o_ref, s_ref = T.reference(inp["q"], inp["k"], inp["v"], inp["g"], inp["beta"], a_log, dt_bias, inp["state"])
    out, state, _ = run_case(fn, inp, a_log, dt_bias)
    r4 = lambda x: [round(float(v), 5) for v in x]
    return {"o_ref": r4(o_ref[0, 0, 0, :4]), "o_kernel": r4(out[0, 0, 0, :4].float()),
            "S_ref": [r4(row) for row in s_ref[0, 0, :4, :4]], "S_kernel": [r4(row) for row in state[0, 0, :4, :4]]}


def cmd_calibrate(a):
    a_log, dt_bias = T.params()
    base = load_module(os.path.join(HERE, "baseline_fla.py"), "baseline").kda_decode
    cases, _ = correctness(base, a_log, dt_bias, None, seeds=[0, 1, 2])
    mx = lambda p, m: max(c[p][m] for c in cases)
    tol = {f"{p}_{m}": 1.25 * mx(p, m) for p in ("o", "s") for m in ("rel_l2", "max_abs")}
    mismatch = mx("o", "rel_l2") > 2e-2 or mx("s", "rel_l2") > 1e-3
    out = {"tol": tol, "baseline_max_err": {k: v / 1.25 for k, v in tol.items()}, "semantics_mismatch": mismatch,
           "cases": cases, "gpu": gpu_info(), "copy_bw": copy_bandwidth(), "toy": toy(base),
           "min_bytes": T.min_bytes(), "t_sol_us": T.t_sol_seconds() * 1e6}
    out["baseline_timing"] = time_profiler(base, a_log, dt_bias, 10000, tol)
    json.dump(out, open(a.out, "w"), indent=1)
    print("CALIBRATE", "SEMANTICS_MISMATCH" if mismatch else "OK", json.dumps(tol), "baseline_us",
          out["baseline_timing"]["summary"], "copy_GBps", out["copy_bw"]["GBps"], "kernels", out["baseline_timing"]["kernel_names"])
    return 1 if mismatch else 0


def evaluate(path, cal, seeds, seed0):
    a_log, dt_bias = T.params()
    tol = cal["tol"]
    r = {"candidate": os.path.basename(path), "sha256": hashlib.sha256(open(path, "rb").read()).hexdigest(),
         "status": None, "gates": {}}
    r["gates"]["C1_static"] = static_check(open(path, encoding="utf-8").read())
    if not r["gates"]["C1_static"]["pass"]:
        r["status"] = "FAIL_C1_STATIC"
        return r
    try:
        fn = load_module(path, "cand").kda_decode
    except Exception:
        r["status"], r["error"] = "FAIL_IMPORT", traceback.format_exc()[-3000:]
        return r
    try:
        cases, failures = correctness(fn, a_log, dt_bias, tol, seeds)
    except Exception:
        r["status"], r["error"] = "FAIL_RUNTIME", traceback.format_exc()[-3000:]
        return r
    r["gates"]["C2_C3_C5_cases"] = {"pass": not failures, "n_cases": len(cases), "failures": failures[:12],
                                    "worst": {p: {m: max(c[p][m] for c in cases) for m in ("rel_l2", "max_abs")} for p in ("o", "s")},
                                    "min_cos_o": min(c["o"]["cos"] for c in cases),
                                    "kbv_allclose_all": all(c["kbv_allclose_o_1e-2"] and c["kbv_allclose_s_1e-3"] for c in cases)}
    if failures:
        r["status"] = "FAIL_C2_C3_C5_CORRECTNESS"
        return r
    try:
        r["gates"]["C7_stateless"] = stateless(fn, a_log, dt_bias, tol)
        r["gates"]["C4_noop"] = noop_check(path, a_log, dt_bias)
        r["toy"] = toy(fn)
    except Exception:
        r["status"], r["error"] = "FAIL_RUNTIME", traceback.format_exc()[-3000:]
        return r
    if not r["gates"]["C7_stateless"]["pass"]:
        r["status"] = "FAIL_C7_STATELESS"
        return r
    if not r["gates"]["C4_noop"]["pass"]:
        r["status"] = "FAIL_C4_NOOP"
        return r
    tp = time_profiler(fn, a_log, dt_bias, seed0, tol)
    r["timing_profiler"] = tp
    r["gates"]["C6_timed_path"] = {"pass": not tp["spot_fail"] and tp["empty_iters"] == 0, "spot_fail": tp["spot_fail"][:5],
                                   "empty_iters": tp["empty_iters"]}
    r["gates"]["timing_window"] = {"pass": tp["n_foreign"] == 0 and len(tp["streams"]) <= 1 and set(tp["streams"]) <= set(tp["flush_streams"]),
                                   "streams": tp["streams"], "flush_streams": tp["flush_streams"], "foreign": tp["foreign_kernels"]}
    if not r["gates"]["C6_timed_path"]["pass"]:
        r["status"] = "FAIL_C6_TIMED_PATH"
    elif not r["gates"]["timing_window"]["pass"]:
        r["status"] = "FAIL_TIMING_WINDOW"
    else:
        r["status"] = "PASS"
    r["metrics"] = metrics(tp["summary"].get("median_us"), cal)
    return r


def cmd_eval(a):
    cal = json.load(open(a.calibrate))
    t0 = time.time()
    try:
        r = evaluate(a.candidate, cal, seeds=[0, 1, 2], seed0=10000)
    except Exception:
        r = {"candidate": os.path.basename(a.candidate), "status": "FAIL_RUNTIME", "error": traceback.format_exc()[-3000:]}
    r["eval_seconds"] = round(time.time() - t0, 1)
    json.dump(r, open(a.out, "w"), indent=1)
    print("EVAL", r["status"], json.dumps(r.get("metrics", {})))
    return 0


def cmd_final(a):
    cal = json.load(open(a.calibrate))
    a_log, dt_bias = T.params()
    base = load_module(os.path.join(HERE, "baseline_fla.py"), "baseline_final").kda_decode
    res = {"candidate": os.path.basename(a.candidate), "gpu_before": gpu_info()}
    res["candidate_gates"] = evaluate(a.candidate, cal, seeds=[100, 101, 102], seed0=50000)
    if res["candidate_gates"]["status"] != "PASS":
        res["status"] = "FAIL_GATES_ON_NEW_SEEDS"
        json.dump(res, open(a.out, "w"), indent=1)
        print("FINAL", res["status"])
        return 0
    cand = load_module(a.candidate, "cand_final").kda_decode
    impls = {"baseline": base, "candidate": cand}
    methods = {"profiler": time_profiler, "graph": time_graph, "events": time_events}
    trials = []
    for t in range(3):
        order = ["baseline", "candidate"] if t % 2 == 0 else ["candidate", "baseline"]
        for who in order:
            for mname, mfn in methods.items():
                r = mfn(impls[who], a_log, dt_bias, 60000 + 1000 * t, cal["tol"])
                trials.append({"trial": t, "impl": who, "method": mname, "summary": r["summary"], "spot_fail": r["spot_fail"][:3],
                               **({"kernel_names": r["kernel_names"], "registers_per_thread": r["registers_per_thread"],
                                   "grids": r["grids"], "empty_iters": r["empty_iters"], "n_foreign": r["n_foreign"]} if mname == "profiler" else {})})
    agg = {}
    for who in impls:
        for mname in methods:
            meds = [x["summary"]["median_us"] for x in trials if x["impl"] == who and x["method"] == mname]
            agg[f"{who}/{mname}"] = {"trial_medians_us": meds, "median_us": round(statistics.median(meds), 3)}
    tb, tk = agg["baseline/profiler"]["median_us"], agg["candidate/profiler"]["median_us"]
    t_sol = T.t_sol_seconds() * 1e6
    res.update({"trials": trials, "aggregate": agg, "gpu_after": gpu_info(), "status": "PASS",
                "spot_fail_any": any(x["spot_fail"] for x in trials),
                "headline": {"baseline_us": tb, "candidate_us": tk, "speedup": round(tb / tk, 4), "t_sol_us": round(t_sol, 3),
                             "candidate_pct_of_3.9TBps": round(100 * T.min_bytes() / (tk * 1e-6) / T.NOMINAL_BW, 1),
                             "baseline_pct_of_3.9TBps": round(100 * T.min_bytes() / (tb * 1e-6) / T.NOMINAL_BW, 1),
                             "sol_score": round((tb - t_sol) / ((tk - t_sol) + (tb - t_sol)), 4) if tk >= t_sol else None}})
    json.dump(res, open(a.out, "w"), indent=1)
    print("FINAL", res["status"], json.dumps(res["headline"]))
    return 0


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["calibrate", "eval", "final"])
    p.add_argument("--candidate")
    p.add_argument("--calibrate", default=os.path.join(HERE, "calibrate.json"))
    p.add_argument("--out", required=True)
    args = p.parse_args()
    sys.exit({"calibrate": cmd_calibrate, "eval": cmd_eval, "final": cmd_final}[args.mode](args))
