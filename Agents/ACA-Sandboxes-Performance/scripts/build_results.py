#!/usr/bin/env python3
"""Turn the measurement records into the numbers, tables and charts of this repository.

  python scripts/build_results.py import --raw <run folder>   copy a run's records into results/raw (shortened IDs)
  python scripts/build_results.py                              results/summary.json, results/tables_*.md, images/*.png

The second form reads only results/raw, so everything in the README can be rebuilt from the published records.
A run folder holds raw/ (laptop client) and raw_inregion/ (client inside the region) as written by aca_sbx_perf.py.
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
RAW = REPO / "results" / "raw"
GUID = re.compile(r"\b([0-9a-f]{8})-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b")
CLIENTS = ("laptop", "inregion")
TESTS = ("boot", "suspend", "fork", "burst", "wake")


def shorten(text: str) -> str:
    """Sandbox, snapshot, image and boot IDs are random GUIDs; the first 8 hex digits keep them comparable."""
    return GUID.sub(lambda m: m.group(1), text)


def cmd_import(raw_run: Path) -> int:
    RAW.mkdir(parents=True, exist_ok=True)
    copied = 0
    for sub, client in (("raw", "laptop"), ("raw_inregion", "inregion")):
        for test in TESTS:
            for pattern in (f"{test}_{client}.jsonl", f"{test}_{client}_summary.json", f"{test}*_{client}_per_sandbox.json"):
                for f in sorted((raw_run / sub).glob(pattern)):
                    (RAW / f.name).write_text(shorten(f.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
                    copied += 1
    images = raw_run / "raw" / "public_disk_images.json"
    if images.exists():
        (RAW / images.name).write_text(images.read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
        copied += 1
    print(f"imported {copied} files into {RAW}")
    return 0


# --------------------------------------------------------------------------- numbers
def jl(name: str) -> list[dict]:
    p = RAW / name
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()] if p.exists() else []


def st(values, unit: str = "ms") -> dict:
    """Median, range and (from 100 values) nearest-rank P90/P99; keys carry the unit, e.g. median_ms."""
    v = sorted(x for x in values if isinstance(x, (int, float)))
    if not v:
        return {"n": 0}
    near = lambda q: v[max(0, min(len(v) - 1, -(-len(v) * q // 100) - 1))]
    nd = 1 if unit == "ms" else 2
    out = {"n": len(v), f"median_{unit}": round(statistics.median(v), nd), f"min_{unit}": round(v[0], nd),
           f"max_{unit}": round(v[-1], nd)}
    if len(v) >= 100:
        out.update({f"p90_{unit}": round(near(90), nd), f"p99_{unit}": round(near(99), nd)})
    return out


def _utc(text: str) -> float:
    import datetime as dt
    return dt.datetime.fromisoformat(text).timestamp()


def under(values, limit=1000.0) -> str:
    v = [x for x in values if isinstance(x, (int, float))]
    return f"{sum(1 for x in v if x < limit)}/{len(v)}"


def summarize() -> dict:
    s = {"units": "keys ending in _ms are milliseconds, _s seconds, _mb megabytes; 'a/b' strings count a of b runs",
         "boot": {}, "suspend": {}, "fork": {}, "burst": {}, "wake": {}}
    for c in CLIENTS:
        rows = [r for r in jl(f"boot_{c}.jsonl") if r["step"] == "sample"]
        warm = [r for r in jl(f"boot_{c}.jsonl") if r["step"] == "warm_up"]
        if rows:
            s["boot"][c] = {
                "samples": len(rows),
                "create_call": st([r["create_call_ms"] for r in rows]),
                "create_call_under_1s": under([r["create_call_ms"] for r in rows]),
                "running_seen": st([r["running_seen_ms"] for r in rows]),
                "first_command_done": st([r["first_exec_done_ms"] for r in rows]),
                "first_command_attempts_max": max(r["first_exec_attempts"] for r in rows),
                "guest_uptime_at_first_command": st([r["guest"].get("uptime") for r in rows], "s"),
                "warm_exec_round_trip": st([v for r in rows for v in r["warm_exec_ms"]]),
                "running_on_first_get": sum(1 for r in rows if r["polls"] == 1 and r["final_state"] == "Running"),
                "distinct_boot_ids": len({r["guest"].get("boot_id") for r in rows if r["guest"].get("boot_id")}),
                "list_round_trip": st(warm[0]["list_rtt_ms"]) if warm and "list_rtt_ms" in warm[0] else None,
            }
            env = next((r.get("env_probe") for r in rows if r.get("env_probe")), None)
            if env:
                s["boot"][c]["guest_environment"] = env
        cyc = [r for r in jl(f"suspend_{c}.jsonl") if r["step"] == "cycle"]
        if cyc:
            s["suspend"][c] = {}
            for mode in ("Memory", "Disk"):
                r = [x for x in cyc if x["mode"] == mode]
                deltas = [x["counter_delta"] for x in r if isinstance(x.get("counter_delta"), int)]
                s["suspend"][c][mode] = {
                    "cycles": len(r),
                    "stop": st([x["stopped_seen_ms"] for x in r]),
                    "resume_call": st([x["resume_call_ms"] for x in r]),
                    "resume_to_running": st([x["running_seen_ms"] for x in r]),
                    "resume_to_running_under_1s": under([x["running_seen_ms"] for x in r]),
                    "resume_to_first_command": st([x["first_exec_done_ms"] for x in r]),
                    "same_boot_id": f"{sum(1 for x in r if x['same_boot_id'])}/{len(r)}",
                    "same_process_alive": f"{sum(1 for x in r if x['same_pid_alive'])}/{len(r)}",
                    "disk_marker_kept": f"{sum(1 for x in r if x['marker_kept'])}/{len(r)}",
                    "counter_delta": {"min": min(deltas), "max": max(deltas)} if deltas else None,
                    "guest_uptime_after": st([x["after"].get("uptime") for x in r], "s"),
                    # wall time from the stop call to the first command after the resume, and how far the guest's
                    # own clock moved between the two reads of the guest state
                    "cycle_wall": st([(x["stopped_seen_ms"] + x["stopped_gap_s"] * 1000 + x["first_exec_done_ms"]) / 1000
                                      for x in r], "s"),
                    "uptime_gain_across_cycle": st([x["after"]["uptime"] - x["before"]["uptime"] for x in r
                                                    if isinstance(x["after"].get("uptime"), float)
                                                    and isinstance(x["before"].get("uptime"), float)], "s"),
                    "stopped_gap_s": r[0]["stopped_gap_s"] if r else None,
                }
        fk = jl(f"fork_{c}.jsonl")
        if fk:
            snap = next(x for x in fk if x["step"] == "snapshot")
            s["fork"][c] = {"snapshot_call_ms": snap["snapshot_call_ms"], "snapshot_size_mb": snap["snapshot"].get("sizeInMB"),
                            "source_state_after_snapshot": snap.get("source_state_after")}
            for k in ("10", "25"):
                res = next((x for x in fk if x["step"] == f"fork{k}_result"), None)
                if not res:
                    continue
                rows = [x for x in res["rows"] if x.get("sandbox_id")]
                dur = [x["accept_ms"] - x["submit_ms"] for x in rows]
                sub = next(x for x in fk if x["step"] == f"fork{k}_submitted")
                fan_start = _utc(sub["utc"]) - sub["last_accept_ms"] / 1000  # t0 of this fan-out
                s["fork"][c][k] = {
                    "fanout_started_after_snapshot_step_s": round(fan_start - _utc(snap["utc"]), 2),
                    "clones": len(rows), "clone_create_call": st(dur), "clone_create_under_1s": under(dur),
                    "all_first_command_done_s": round(max(x["exec_done_ms"] for x in rows) / 1000, 2),
                    "same_boot_id_as_source": f"{sum(1 for x in rows if x['same_boot_id_as_source'])}/{len(rows)}",
                    "source_process_alive": f"{sum(1 for x in rows if x['pid_state'] == 'alive')}/{len(rows)}",
                }
        w = jl(f"wake_{c}.jsonl")
        cyc = [x for x in w if x["step"] == "cycle"]
        if cyc:
            warm = next((x for x in w if x["step"] == "warm_requests"), {"results": []})["results"]
            ok = [x for x in cyc if x["wake_status"] == 200]
            s["wake"][c] = {
                "cycles": len(cyc), "http_200": f"{len(ok)}/{len(cyc)}",
                "stopped_before_request": f"{sum(1 for x in cyc if x['state_before_request'] == 'Stopped')}/{len(cyc)}",
                "wake_request_to_headers": st([x["wake_headers_ms"] for x in ok]),
                "running_request_to_headers": st([x["headers_ms"] for x in warm if x.get("status") == 200]),
                "same_server_process": f"{sum(1 for x in cyc if x['same_server_pid'])}/{len(cyc)}",
                "same_boot_id": f"{sum(1 for x in cyc if x['same_boot_id'])}/{len(cyc)}",
            }
    for n in ("10", "100", "1000"):
        p = RAW / f"burst{n}_inregion_per_sandbox.json"
        if not p.exists():
            continue
        rows = [r for r in json.loads(p.read_text(encoding="utf-8")) if r.get("sandbox_id")]
        dur = [r["accept_ms"] - r["submit_ms"] for r in rows]
        order = sorted(rows, key=lambda r: r["submit_ms"])
        s["burst"][n] = {
            "requested": int(n), "running": len(rows), "failed": int(n) - len(rows),
            "retries_429": sum(r.get("retries", 0) for r in rows),
            "all_running_s": round(max(r["accept_ms"] for r in rows) / 1000, 2),
            "requests_sent_over_s": round((order[-1]["submit_ms"] - order[0]["submit_ms"]) / 1000, 1),
            "create_call": st(dur), "create_call_under_1s": under(dur),
            "first100_median_ms": round(statistics.median([r["accept_ms"] - r["submit_ms"] for r in order[:100]]), 1),
            "last100_median_ms": round(statistics.median([r["accept_ms"] - r["submit_ms"] for r in order[-100:]]), 1),
        }
    for r in jl("burst_inregion.jsonl"):
        n = re.match(r"burst(\d+)_(result|deleted)$", r["step"])
        if n and n.group(1) in s["burst"]:
            if n.group(2) == "result":
                s["burst"][n.group(1)]["list_shows_all_running_s"] = round(r["all_running_ms"] / 1000, 2)
            else:
                s["burst"][n.group(1)]["delete_all_s"] = r["seconds"]
        elif r["step"] == "hold_for_portal":
            s["burst"]["settings"] = {"held_for_portal_s": r["seconds"]}
    bsum = RAW / "burst_inregion_summary.json"
    if bsum.exists():
        b = json.loads(bsum.read_text(encoding="utf-8"))
        s["burst"].setdefault("settings", {}).update(create_rate_per_s=b["create_rate_per_s"], concurrency=b["concurrency"],
                                                     cpu=b["cpu"], memory=b["memory"], image=b["image"])
        for n, v in b["by_n"].items():
            if n in s["burst"]:
                s["burst"][n]["exec_check"] = f"{v['exec_sample_ok']}/{len(v['exec_sample'])} sampled sandboxes ran a command"
    return s


# --------------------------------------------------------------------------- charts
LANG = {
    "en": {
        "font": None,
        "title": "Time until a sandbox can be used (each dot is one measurement)",
        "rows": ["New sandbox: create call returns Running", "New sandbox: create → first command done",
                 "Resume, memory snapshot → Running", "Resume, memory snapshot → first command",
                 "Resume, disk only (guest reboots) → Running", "Fork: 10 clones from one snapshot at once",
                 "Fork: 25 clones from one snapshot at once", "Burst: 1,000 at once, create call each",
                 "Wake: HTTP request to a stopped sandbox → response"],
        "laptop": "client in Beijing (laptop; one list call {rtt} ms)", "inregion": "client in East Asia (a sandbox; one list call {rtt} ms)",
        "x": "seconds", "line": "1 s (Ignite 2026: \"under a second\")", "median": "median",
        "burst_title": "1,000 XS sandboxes created at once in one sandbox group (client in East Asia)",
        "sent": "create requests sent (35 per second)", "running": "sandboxes Running (create call returned)",
        "bx": "seconds since the first create request", "by": "sandboxes",
        "all": "all 1,000 Running at {s} s", "hist": "create call per sandbox", "hx": "seconds", "hy": "sandboxes",
        "hmed": "median {m} s",
    },
    "zh": {
        "font": "Microsoft YaHei",
        "title": "沙箱从发起到可用的时间（每个点是一次测量）",
        "rows": ["新建：创建调用返回时已 Running", "新建：发起创建到第一条命令完成",
                 "内存快照恢复：到 Running", "内存快照恢复：到第一条命令完成",
                 "只保留磁盘（重新开机）恢复：到 Running", "从一个快照同时复制 10 个",
                 "从一个快照同时复制 25 个", "一次突发 1,000 个：每个创建调用",
                 "HTTP 请求唤醒已停止的沙箱：到响应"],
        "laptop": "北京的笔记本客户端（一次 list 调用 {rtt} 毫秒）", "inregion": "东亚区域内的客户端（一个沙箱；一次 list 调用 {rtt} 毫秒）",
        "x": "秒", "line": "1 秒（Ignite 2026：「1 秒以内」）", "median": "中位数",
        "burst_title": "同一个 sandbox group 一次创建 1,000 个 XS 沙箱（区域内客户端）",
        "sent": "已发出的创建请求（每秒 35 个）", "running": "已 Running 的沙箱（创建调用已返回）",
        "bx": "从第一个创建请求起的秒数", "by": "沙箱数",
        "all": "{s} 秒时 1,000 个全部 Running", "hist": "每个沙箱的创建调用", "hx": "秒", "hy": "沙箱数",
        "hmed": "中位数 {m} 秒",
    },
}
BLUE, ORANGE, GREY = "#0078D4", "#D86613", "#605E5C"


def chart_rows() -> list[list[tuple[str, list[float]]]]:
    def boot(c, key):
        return [r[key] / 1000 for r in jl(f"boot_{c}.jsonl") if r["step"] == "sample"]

    def sus(c, mode, key):
        return [r[key] / 1000 for r in jl(f"suspend_{c}.jsonl") if r["step"] == "cycle" and r["mode"] == mode]

    def fork(c, k):
        res = next((x for x in jl(f"fork_{c}.jsonl") if x["step"] == f"fork{k}_result"), None)
        return [(x["accept_ms"] - x["submit_ms"]) / 1000 for x in res["rows"] if x.get("sandbox_id")] if res else []

    def burst(c):
        p = RAW / "burst1000_inregion_per_sandbox.json"
        return [(r["accept_ms"] - r["submit_ms"]) / 1000 for r in json.loads(p.read_text(encoding="utf-8"))
                if r.get("sandbox_id")] if c == "inregion" and p.exists() else []

    def wake(c):
        return [r["wake_headers_ms"] / 1000 for r in jl(f"wake_{c}.jsonl") if r["step"] == "cycle" and r["wake_status"] == 200]

    getters = [lambda c: boot(c, "create_call_ms"), lambda c: boot(c, "first_exec_done_ms"),
               lambda c: sus(c, "Memory", "running_seen_ms"), lambda c: sus(c, "Memory", "first_exec_done_ms"),
               lambda c: sus(c, "Disk", "running_seen_ms"), lambda c: fork(c, "10"), lambda c: fork(c, "25"),
               burst, wake]
    return [[(c, g(c)) for c in CLIENTS] for g in getters]


def draw_charts(lang: str, s: dict) -> list[Path]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    L = dict(LANG[lang])
    for c in CLIENTS:
        L[c] = L[c].format(rtt=f"{s['boot'][c]['list_round_trip']['median_ms']:.0f}")
    if L["font"]:
        plt.rcParams["font.family"] = [L["font"], "DejaVu Sans"]
    plt.rcParams["axes.spines.top"] = False
    plt.rcParams["axes.spines.right"] = False
    out = []
    rng = np.random.default_rng(7)
    rows = chart_rows()
    fig, ax = plt.subplots(figsize=(13, 7.2), dpi=150)
    n = len(rows)
    for i, row in enumerate(rows):
        y0 = n - 1 - i
        for c, vals in row:
            if not vals:
                continue
            off, color = (0.17, ORANGE) if c == "laptop" else (-0.17, BLUE)
            jitter = rng.uniform(-0.07, 0.07, len(vals))
            ax.scatter(vals, y0 + off + jitter, s=10 if len(vals) > 100 else 26, alpha=0.25 if len(vals) > 100 else 0.85,
                       color=color, edgecolors="none", zorder=3)
            med = statistics.median(vals)
            ax.plot([med, med], [y0 + off - 0.15, y0 + off + 0.15], color="black", lw=2, zorder=4)
            up = c == "laptop"
            ax.text(med, y0 + off + (0.17 if up else -0.17), f"{med:.2f}", fontsize=8, ha="center",
                    va="bottom" if up else "top", color="black", zorder=5,
                    bbox={"boxstyle": "round,pad=0.1", "fc": "white", "ec": "none", "alpha": 0.8})
    ax.axvline(1.0, color=GREY, ls="--", lw=1.2, zorder=1)
    ax.text(1.02, n - 0.45, L["line"], fontsize=9, color=GREY, va="center")
    ax.set_yticks(range(n))
    ax.set_yticklabels(list(reversed(L["rows"])), fontsize=10)
    ax.set_xlim(0, 4.0)
    ax.set_ylim(-0.7, n - 0.2)
    ax.set_xlabel(L["x"])
    ax.grid(axis="x", color="#e1dfdd", lw=0.8, zorder=0)
    ax.set_title(L["title"], fontsize=13, loc="left")
    from matplotlib.lines import Line2D
    ax.legend(handles=[Line2D([], [], marker="o", ls="", color=ORANGE, label=L["laptop"]),
                       Line2D([], [], marker="o", ls="", color=BLUE, label=L["inregion"]),
                       Line2D([], [], color="black", lw=2, label=L["median"])],
              loc="lower right", fontsize=9, frameon=False)
    fig.tight_layout()
    p = REPO / "images" / f"time-to-ready-{lang}.png"
    p.parent.mkdir(exist_ok=True)
    fig.savefig(p)
    plt.close(fig)
    out.append(p)

    rows = [r for r in json.loads((RAW / "burst1000_inregion_per_sandbox.json").read_text(encoding="utf-8")) if r.get("sandbox_id")]
    sent = sorted(r["submit_ms"] / 1000 for r in rows)
    done = sorted(r["accept_ms"] / 1000 for r in rows)
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, 5.2), dpi=150, gridspec_kw={"width_ratios": [2.1, 1]})
    a1.step(sent, range(1, len(sent) + 1), where="post", color=GREY, lw=1.6, label=L["sent"])
    a1.step(done, range(1, len(done) + 1), where="post", color=BLUE, lw=2.2, label=L["running"])
    a1.annotate(L["all"].format(s=f"{done[-1]:.1f}"), xy=(done[-1], len(done)), xytext=(done[-1] - 14, len(done) - 80),
                arrowprops={"arrowstyle": "->", "color": "black"}, fontsize=10)
    a1.set_xlabel(L["bx"])
    a1.set_ylabel(L["by"])
    a1.set_xlim(0, max(done[-1] + 1, 31))
    a1.set_ylim(0, 1060)
    a1.grid(color="#e1dfdd", lw=0.8)
    a1.legend(loc="upper left", fontsize=9, frameon=False)
    a1.set_title(L["burst_title"], fontsize=12, loc="left")
    dur = [(r["accept_ms"] - r["submit_ms"]) / 1000 for r in rows]
    a2.hist(dur, bins=np.arange(0.5, 1.9, 0.05), color=BLUE, alpha=0.85)
    m = statistics.median(dur)
    a2.axvline(m, color="black", lw=1.5)
    a2.axvline(1.0, color=GREY, ls="--", lw=1.2)
    a2.text(m + 0.03, a2.get_ylim()[1] * 0.92, L["hmed"].format(m=f"{m:.2f}"), fontsize=9)
    a2.set_xlabel(L["hx"])
    a2.set_ylabel(L["hy"])
    a2.set_title(L["hist"], fontsize=11, loc="left")
    a2.grid(axis="y", color="#e1dfdd", lw=0.8)
    fig.tight_layout()
    p = REPO / "images" / f"burst-1000-{lang}.png"
    fig.savefig(p)
    plt.close(fig)
    out.append(p)
    return out


# --------------------------------------------------------------------------- tables
def fmt(d: dict | None, unit: str = "s", div: float = 1000.0) -> str:
    if not d or not d.get("n"):
        return "not measured"
    f = lambda x: f"{x / div:.2f}"
    return f"{f(d['median_ms'])} {unit} ({f(d['min_ms'])}–{f(d['max_ms'])})"


def tables(s: dict, lang: str) -> str:
    zh = lang == "zh"
    sec = "秒" if zh else "s"
    head = ("| 测量（中位数，括号内最小–最大） | 北京的笔记本客户端 | 东亚区域内客户端 | 次数（笔记本 + 区域内） |\n|---|---|---|---|\n" if zh else
            "| Measurement (median, min–max in brackets) | Client in Beijing (laptop) | Client in East Asia (a sandbox) | Runs (laptop + East Asia) |\n|---|---|---|---|\n")
    b, su, fk, wk = s["boot"], s["suspend"], s["fork"], s["wake"]
    g = lambda dct, *keys: (lambda x: x)(_dig(dct, keys))
    rows = [
        ("新建：创建调用返回（此时已 Running）" if zh else "New: create call returns (sandbox already Running)",
         fmt(g(b, "laptop", "create_call"), sec), fmt(g(b, "inregion", "create_call"), sec), "10 + 10"),
        ("新建：到第一条命令完成" if zh else "New: create → first command done",
         fmt(g(b, "laptop", "first_command_done"), sec), fmt(g(b, "inregion", "first_command_done"), sec), "10 + 10"),
        ("内存模式恢复：到 Running" if zh else "Resume, Memory mode → Running",
         fmt(g(su, "laptop", "Memory", "resume_to_running"), sec), fmt(g(su, "inregion", "Memory", "resume_to_running"), sec), "10 + 10"),
        ("内存模式恢复：到第一条命令完成" if zh else "Resume, Memory mode → first command",
         fmt(g(su, "laptop", "Memory", "resume_to_first_command"), sec), fmt(g(su, "inregion", "Memory", "resume_to_first_command"), sec), "10 + 10"),
        ("内存模式停止（做内存+磁盘快照）" if zh else "Stop, Memory mode (memory + disk snapshot)",
         fmt(g(su, "laptop", "Memory", "stop"), sec), fmt(g(su, "inregion", "Memory", "stop"), sec), "10 + 10"),
        ("磁盘模式恢复：到 Running（重新开机）" if zh else "Resume, Disk mode → Running (guest reboots)",
         fmt(g(su, "laptop", "Disk", "resume_to_running"), sec), fmt(g(su, "inregion", "Disk", "resume_to_running"), sec), "10 + 10"),
        ("从快照同时复制 10 个（快照后第一次恢复）：每个创建调用" if zh else "Fork 10 from one snapshot (first restore after the snapshot): create call each",
         fmt(g(fk, "laptop", "10", "clone_create_call"), sec), fmt(g(fk, "inregion", "10", "clone_create_call"), sec), "10 + 10"),
        ("从同一快照再同时复制 25 个：每个创建调用" if zh else "Fork 25 from the same snapshot: create call each",
         fmt(g(fk, "laptop", "25", "clone_create_call"), sec), fmt(g(fk, "inregion", "25", "clone_create_call"), sec), "25 + 25"),
        ("已停止的沙箱收到 HTTP 请求：到响应" if zh else "HTTP request to a stopped sandbox → response",
         fmt(g(wk, "laptop", "wake_request_to_headers"), sec), "未测" if zh else "not measured", "10 + 0"),
    ]
    out = head + "".join(f"| {a} | {b_} | {c} | {d} |\n" for a, b_, c, d in rows)
    bt = s["burst"].get("1000", {})
    if bt:
        out += ("\n| 一次突发（区域内客户端，XS 规格） | 突发规模：10 个 | 突发规模：100 个 | 突发规模：1,000 个 |\n|---|---|---|---|\n" if zh else
                "\n| Burst (client in East Asia, tier XS) | Burst size: 10 | Burst size: 100 | Burst size: 1,000 |\n|---|---|---|---|\n")
        def col(key, f):
            return " | ".join(f(s["burst"].get(n, {}).get(key)) for n in ("10", "100", "1000"))
        out += (f"| {'全部 Running 用时' if zh else 'All Running after'} | {col('all_running_s', lambda v: f'{v:.2f} {sec}' if v is not None else '-')} |\n"
                f"| {'每个创建调用（中位数）' if zh else 'Create call per sandbox (median)'} | {col('create_call', lambda v: f'{v["median_ms"] / 1000:.2f} {sec}' if v else '-')} |\n"
                f"| {'1 秒内返回' if zh else 'Returned within 1 s'} | {col('create_call_under_1s', lambda v: v or '-')} |\n"
                f"| {'发出全部创建请求用时' if zh else 'All create requests sent within'} | {col('requests_sent_over_s', lambda v: f'{v:.1f} {sec}' if v is not None else '-')} |\n"
                f"| {'失败 / HTTP 429 重试' if zh else 'Failed / HTTP 429 retries'} | "
                + " | ".join(f"{s['burst'].get(n, {}).get('failed', '-')} / {s['burst'].get(n, {}).get('retries_429', '-')}" for n in ("10", "100", "1000")) + " |\n"
                f"| {'全部删除用时' if zh else 'Delete all took'} | {col('delete_all_s', lambda v: f'{v:.1f} {sec}' if v is not None else '-')} |\n")
    if zh:  # Chinese text uses full-width brackets around the range
        out = re.sub(r" \((\d[\d.]*–\d[\d.]*)\)", r"（\1）", out)
    return out


def _dig(d, keys):
    for k in keys:
        if not isinstance(d, dict) or k not in d:
            return None
        d = d[k]
    return d


def cmd_build() -> int:
    s = summarize()
    (REPO / "results" / "summary.json").write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    for lang in ("en", "zh"):
        (REPO / "results" / f"tables_{lang}.md").write_text(tables(s, lang), encoding="utf-8", newline="\n")
    made = []
    if "--no-charts" not in sys.argv:
        for lang in ("en", "zh"):
            made += draw_charts(lang, s)
    print("summary.json, tables_en.md, tables_zh.md" + (", " + ", ".join(p.name for p in made) if made else ""))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", nargs="?", default="build", choices=["build", "import"])
    ap.add_argument("--raw", type=Path, help="run folder for import")
    ap.add_argument("--no-charts", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "import":
        if not a.raw:
            ap.error("import needs --raw")
        return cmd_import(a.raw)
    return cmd_build()


if __name__ == "__main__":
    sys.exit(main())
