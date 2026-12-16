"""调优器怎样给一个 kernel 计时，和 HIP graph 计时差在哪。N = 4096，K = 2048；M = 1（名次反过来的形状）和 16,384（对照）。
数据用调优器自己的 generate_data（随机数，种子 0），kernel 也按调优器的方式按编号调用（调优模块），四种计时：
  A 调优器原样：run_perftest(..., num_warmup=5, num_iters=101)。torch.profiler 记下 101 次调用里每个 kernel 在 GPU 上的时长；
    输入轮换（按 L2 大小推算份数，上限 101 份副本）；丢掉第 1 次，再按 IQR（1.5 倍）去掉离群的，取平均
  B 同一个 run_perftest，只给 1 份输入（num_rotate_args=1）：每次读同一块显存
  C HIP graph：同一份输入连放 30 次，重放 7 轮，取每次调用的中位数（第一次运行 ab_graph.py 的做法）
  D HIP graph：101 份输入副本轮流用，连放 101 次，重放 7 轮，取中位数
每个 kernel 四种各测 3 遍，kernel 之间交替。运行：python3 timing_methods.py
"""
import copy
import json
import statistics
import sys

import pandas as pd
import torch

sys.path.insert(0, "/sgl-workspace/aiter/csrc/ck_gemm_a8w8_blockscale")
import aiter.test_common as tc  # noqa: E402
import gemm_a8w8_blockscale_tune as tune  # noqa: E402  调优器本身：造数据、参考答案、按编号调 kernel

N, K, REPEATS, ITERS, WARMUP = 4096, 2048, 3, 101, 5
CASES = {
    1: [("ck", 15, "默认 CK 64×64×128"), ("ck", 7, "CK 16×64×256"), ("cktile", 26, "CKTile 16×64×512")],
    16384: [("ck", 15, "默认 CK 64×64×128"), ("opus", 0, "Opus 128×128×128")],
}

CAP = {}
_get_trace_perf = tc.get_trace_perf
_run_iters_rotate = tc.run_iters_rotate


def get_trace_perf(prof, num_iters, warm_iter=1):  # 原样计算，顺手留下 profiler 的原始记录
    CAP["device"] = [(e.name, e.self_device_time_total) for e in prof.events() if str(e.device_type) == "DeviceType.CUDA"]
    CAP["avg"] = _get_trace_perf(prof, num_iters, warm_iter)
    return CAP["avg"]


def run_iters_rotate(num_iters, func, rotate_args):
    CAP["copies"] = len(rotate_args)
    return _run_iters_rotate(num_iters, func, rotate_args)


tc.get_trace_perf = get_trace_perf
tc.run_iters_rotate = run_iters_rotate


def call(lib, kid, d):
    """和调优器的任务一样的函数和参数（预重排的 W、按列存的 x scale）。"""
    head = (d["x"], d["weight_shuffle"], d["x_scale_t"], d["w_scale"], d["out"])
    if lib == "ck":
        return tune.run_gemm_a8w8_blockscale, head + (kid, 0, True)
    if lib == "cktile":
        return tune.run_gemm_a8w8_blockscale_cktile, head + (kid, 0, True)
    return tune.run_gemm_a8w8_blockscale_opus, head + (kid,)


def per_iteration(device):
    """profiler 记录按调用分组：每次调用的 kernel 时长相加（aiter post_process_data 的分组）。"""
    if not device or len(device) % ITERS:
        return None, len(device)
    k = len(device) // ITERS
    return [sum(t for _, t in device[i * k:(i + 1) * k]) for i in range(ITERS)], k


def iqr_mean(times):
    """丢第 1 次，IQR 1.5 倍以外的去掉，剩下的取平均：返回中间量，和 aiter 返回值对照。"""
    s = pd.Series(times[1:])
    q1, q3 = s.quantile(0.25), s.quantile(0.75)
    lo, hi = q1 - 1.5 * (q3 - q1), q3 + 1.5 * (q3 - q1)
    kept = s[(s >= lo) & (s <= hi)]
    return {"q1": q1, "q3": q3, "lower": lo, "upper": hi, "dropped": int(len(s) - len(kept)), "kept": int(len(kept)), "mean": float(kept.mean())}


def graph_us(calls):
    s = torch.cuda.Stream()
    s.wait_stream(torch.cuda.current_stream())
    with torch.cuda.stream(s):
        for c in calls[:3]:
            c()
    torch.cuda.current_stream().wait_stream(s)
    g = torch.cuda.CUDAGraph()
    with torch.cuda.graph(g):
        for c in calls:
            c()
    ts = []
    for _ in range(7):
        a, b = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
        a.record()
        g.replay()
        b.record()
        torch.cuda.synchronize()
        ts.append(a.elapsed_time(b) * 1000 / len(calls))
    del g
    return statistics.median(ts), ts


def err_ratio(y, r):
    y, r = y.float(), r.float()
    return float(((y - r).abs() > 1e-2 + 1e-2 * r.abs()).float().mean())


props = torch.cuda.get_device_properties(0)
print(f"device={torch.cuda.get_device_name(0)} CU={props.multi_processor_count} L2_cache_size={getattr(props, 'L2_cache_size', None)}")
rows, raw = [], {}
for m, kernels in CASES.items():
    d = tune.generate_data(m, N, K, 0)
    ref = tune.run_torch(d["x"], d["weight"], d["x_scale"], d["w_scale"])
    in_bytes = sum(t.numel() * t.element_size() for t in (d["x"], d["weight_shuffle"], d["x_scale_t"], d["w_scale"], d["out"]))
    print(f"\nM={m} N={N} K={K}  一份输入加输出 {in_bytes:,} 字节")
    for rep in range(REPEATS):
        for lib, kid, label in kernels:
            func, args = call(lib, kid, d)
            CAP.clear()
            _, a_us = tc.run_perftest(func, *args, num_warmup=WARMUP, num_iters=ITERS)
            cap_a = dict(CAP)
            CAP.clear()
            _, b_us = tc.run_perftest(func, *args, num_warmup=WARMUP, num_iters=ITERS, num_rotate_args=1)
            cap_b = dict(CAP)
            c_us, c_rounds = graph_us([lambda: func(*args)] * 30)
            copies = [copy.deepcopy(args) for _ in range(ITERS)]
            d_us, d_rounds = graph_us([(lambda a=a: func(*a)) for a in copies])
            del copies
            torch.cuda.synchronize()
            torch.cuda.empty_cache()
            err = err_ratio(args[4], ref)
            it_a, k_a = per_iteration(cap_a.get("device"))
            it_b, _ = per_iteration(cap_b.get("device"))
            stats_a = iqr_mean(it_a) if it_a else None
            row = {
                "M": m, "lib": lib, "kernelId": kid, "label": label, "repeat": rep + 1,
                "A_tuner_us": a_us, "A_copies": cap_a.get("copies"), "A_replicated": stats_a, "kernels_per_call": k_a,
                "B_one_copy_us": b_us, "B_copies": cap_b.get("copies"),
                "C_graph_same_us": c_us, "C_rounds_us": c_rounds,
                "D_graph_rotate_us": d_us, "D_rounds_us": d_rounds, "err_ratio": err,
                "kernel_names": sorted({n for n, _ in (cap_a.get("device") or [])}),
            }
            rows.append(row)
            if m == 1 and lib == "ck" and kid == 15 and rep == 0 and it_a:
                raw = {"label": label, "per_iteration_us": it_a, "stats": stats_a, "aiter_avg": a_us, "copies": cap_a.get("copies")}
            print(f"M={m:>5} 第{rep + 1}遍 {label:<18} A 调优器 {a_us:8.2f}（{cap_a.get('copies')} 份输入）  B 一份输入 {b_us:8.2f}  "
                  f"C graph 同一份 {c_us:8.2f}  D graph 轮换 {d_us:8.2f} us  误差占比 {err:.4f}")
            if stats_a:
                print(f"      A 复算：每次调用 {k_a} 个 kernel，丢第 1 次后 Q1 {stats_a['q1']:.2f} Q3 {stats_a['q3']:.2f}，"
                      f"去掉 {stats_a['dropped']} 次，剩 {stats_a['kept']} 次平均 {stats_a['mean']:.2f} us")

if raw:
    print("\nprofiler 原始记录（M = 1，默认 CK，第 1 遍，A 的 101 次调用，单位 us）：")
    print(" ".join(f"{t:.2f}" for t in raw["per_iteration_us"]))

summary = {}
for r in rows:
    key = (r["M"], r["label"])
    summary.setdefault(key, {"A": [], "B": [], "C": [], "D": []})
    for col, name in (("A", "A_tuner_us"), ("B", "B_one_copy_us"), ("C", "C_graph_same_us"), ("D", "D_graph_rotate_us")):
        summary[key][col].append(r[name])
print("\n三遍的中位数（us）：")
for (m, label), v in summary.items():
    print(f"M={m:>5} {label:<18} " + "  ".join(f"{c} {statistics.median(v[c]):8.2f}" for c in "ABCD"))

with open("/work/out/timing_methods.json", "w", encoding="utf-8") as f:
    json.dump({"rows": rows, "raw_example": raw}, f, ensure_ascii=False, indent=1)
print("TIMING_METHODS_DONE")
