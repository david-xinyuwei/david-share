#!/usr/bin/env python3
"""Turn the measurement records into the numbers, tables and charts of this repository.

  python scripts/build_results.py
      rebuild results/summary.json, results/tables_*.md and images/*.png from the published records in results/raw
  python scripts/build_results.py import --raw runs/perf1
      check one run's records and copy them, IDs shortened, into runs/perf1/records
  python scripts/build_results.py build --records runs/perf1/records --out runs/perf1/report
      the same summary, tables and charts for that run in its own folder; results/ and images/ stay as they are

A run folder holds raw/ (client on your PC) and, if you ran it, raw_inregion/ (client inside the region), as written
by aca_sbx_perf.py and inregion.py. Import and build reject a folder that does not hold exactly one finished run:
a second warm-up line in a file, two run tags, a line of another test or client, or a test without its summary file.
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


def check_records(folder: Path) -> str:
    """Return the run tag when the folder holds the records of exactly one finished run; otherwise stop."""
    tags, problems = set(), []
    for p in sorted(folder.glob("*.jsonl")):
        m = re.fullmatch(r"([a-z]+)_([a-z]+)\.jsonl", p.name)
        if not m or m.group(1) not in TESTS or m.group(2) not in CLIENTS:
            continue  # cleanup_<client>.jsonl and other files are not measurements
        rows = [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]
        warm = sum(1 for r in rows if r.get("step") == "warm_up")
        if warm > 1:
            problems.append(f"{p.name}: {warm} warm-up lines, that is {warm} runs in one file; give each run its own --out folder")
        other = sum(1 for r in rows if (r.get("test"), r.get("client")) != (m.group(1), m.group(2)))
        if other:
            problems.append(f"{p.name}: {other} lines of another test or client")
        summary = folder / f"{m.group(1)}_{m.group(2)}_summary.json"
        if summary.exists():
            tags.add(str(json.loads(summary.read_text(encoding="utf-8")).get("run_tag")))
        else:
            problems.append(f"{p.name}: no {summary.name}, so the test did not finish")
    if len(tags) > 1:
        problems.append(f"run tags {', '.join(sorted(tags))} in one folder")
    if not tags and not problems:
        problems.append(f"no measurement records in {folder}")
    if problems:
        raise SystemExit("records rejected:\n  " + "\n  ".join(problems))
    return tags.pop()


def cmd_import(run: Path, dest: Path | None = None) -> int:
    dest = dest or run / "records"
    if dest.exists() and any(dest.glob("*.json*")):
        raise SystemExit(f"{dest} already holds records; import each run into an empty folder")
    sources = [(run / sub, client) for sub, client in (("raw", "laptop"), ("raw_inregion", "inregion")) if (run / sub).is_dir()]
    if not sources:
        raise SystemExit(f"{run} has neither raw/ nor raw_inregion/")
    tags = {check_records(folder) for folder, _ in sources}
    if len(tags) > 1:
        raise SystemExit(f"records rejected: raw/ and raw_inregion/ come from different runs ({', '.join(sorted(tags))})")
    files = [f for folder, client in sources for test in TESTS
             for pattern in (f"{test}_{client}.jsonl", f"{test}_{client}_summary.json", f"{test}*_{client}_per_sandbox.json")
             for f in sorted(folder.glob(pattern))]
    dest.mkdir(parents=True, exist_ok=True)
    for f in files:
        (dest / f.name).write_text(shorten(f.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
    images = run / "raw" / "public_disk_images.json"
    if images.exists():
        (dest / images.name).write_text(images.read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
        files.append(images)
    print(f"imported {len(files)} files of run {tags.pop()} into {dest}")
    return 0


# --------------------------------------------------------------------------- numbers
def jl(name: str, raw: Path | None = None) -> list[dict]:
    p = (raw or RAW) / name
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


def summarize(raw: Path | None = None) -> dict:
    raw = raw or RAW
    J = lambda name: jl(name, raw)  # noqa: E731
    s = {"run_tag": check_records(raw),
         "units": "keys ending in _ms are milliseconds, _s seconds, _mb megabytes; 'a/b' strings count a of b runs",
         "boot": {}, "suspend": {}, "fork": {}, "burst": {}, "wake": {}}
    for c in CLIENTS:
        rows = [r for r in J(f"boot_{c}.jsonl") if r["step"] == "sample"]
        warm = [r for r in J(f"boot_{c}.jsonl") if r["step"] == "warm_up"]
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
        cyc = [r for r in J(f"suspend_{c}.jsonl") if r["step"] == "cycle"]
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
        fk = J(f"fork_{c}.jsonl")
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
        w = J(f"wake_{c}.jsonl")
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
        p = raw / f"burst{n}_inregion_per_sandbox.json"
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
    for r in J("burst_inregion.jsonl"):
        n = re.match(r"burst(\d+)_(result|deleted)$", r["step"])
        if n and n.group(1) in s["burst"]:
            if n.group(2) == "result":
                s["burst"][n.group(1)]["list_shows_all_running_s"] = round(r["all_running_ms"] / 1000, 2)
            else:
                s["burst"][n.group(1)]["delete_all_s"] = r["seconds"]
        elif r["step"] == "hold_for_portal":
            s["burst"]["settings"] = {"held_for_portal_s": r["seconds"]}
    bsum = raw / "burst_inregion_summary.json"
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
        "x": "seconds", "line": "1 s (Ignite 2026: \"under a second\")", "median": "median",
        "burst_title": "1,000 XS sandboxes created at once in one sandbox group ({where})",
        "sent": "create requests sent ({rate} per second)", "running": "sandboxes Running (create call returned)",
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
        "x": "秒", "line": "1 秒（Ignite 2026：「1 秒以内」）", "median": "中位数",
        "burst_title": "同一个 sandbox group 一次创建 1,000 个 XS 沙箱（{where}）",
        "sent": "已发出的创建请求（每秒 {rate} 个）", "running": "已 Running 的沙箱（创建调用已返回）",
        "bx": "从第一个创建请求起的秒数", "by": "沙箱数",
        "all": "{s} 秒时 1,000 个全部 Running", "hist": "每个沙箱的创建调用", "hx": "秒", "hy": "沙箱数",
        "hmed": "中位数 {m} 秒",
    },
}
# Where the two clients ran. The published run names its places; a new run built with --out gets neutral names.
PLACES = {
    "published": {
        "en": {"laptop": "Client in Beijing (laptop)", "inregion": "Client in East Asia (a sandbox)",
               "runs": "Runs (laptop + East Asia)", "burst": "Burst (client in East Asia, tier XS)",
               "legend_laptop": "client in Beijing (laptop{rtt})", "rtt_laptop": "; one list call {v} ms",
               "legend_inregion": "client in East Asia (a sandbox{rtt})", "rtt_inregion": "; one list call {v} ms",
               "where": "client in East Asia"},
        "zh": {"laptop": "北京的笔记本客户端", "inregion": "东亚区域内客户端",
               "runs": "次数（笔记本 + 区域内）", "burst": "一次突发（区域内客户端，XS 规格）",
               "legend_laptop": "北京的笔记本客户端{rtt}", "rtt_laptop": "（一次 list 调用 {v} 毫秒）",
               "legend_inregion": "东亚区域内的客户端（一个沙箱{rtt}）", "rtt_inregion": "；一次 list 调用 {v} 毫秒",
               "where": "区域内客户端"},
    },
    "new": {
        "en": {"laptop": "Client on your PC", "inregion": "Client in the region (a sandbox)",
               "runs": "Runs (PC + region)", "burst": "Burst (client in the region, tier XS)",
               "legend_laptop": "client on your PC{rtt}", "rtt_laptop": " (one list call {v} ms)",
               "legend_inregion": "client in the region (a sandbox{rtt})", "rtt_inregion": "; one list call {v} ms",
               "where": "client in the region"},
        "zh": {"laptop": "你电脑上的客户端", "inregion": "区域内客户端",
               "runs": "次数（电脑 + 区域内）", "burst": "一次突发（区域内客户端，XS 规格）",
               "legend_laptop": "你电脑上的客户端{rtt}", "rtt_laptop": "（一次 list 调用 {v} 毫秒）",
               "legend_inregion": "区域内的客户端（一个沙箱{rtt}）", "rtt_inregion": "；一次 list 调用 {v} 毫秒",
               "where": "区域内客户端"},
    },
}
BLUE, ORANGE, GREY = "#0078D4", "#D86613", "#605E5C"


def chart_rows(raw: Path) -> list[list[tuple[str, list[float]]]]:
    def boot(c, key):
        return [r[key] / 1000 for r in jl(f"boot_{c}.jsonl", raw) if r["step"] == "sample"]

    def sus(c, mode, key):
        return [r[key] / 1000 for r in jl(f"suspend_{c}.jsonl", raw) if r["step"] == "cycle" and r["mode"] == mode]

    def fork(c, k):
        res = next((x for x in jl(f"fork_{c}.jsonl", raw) if x["step"] == f"fork{k}_result"), None)
        return [(x["accept_ms"] - x["submit_ms"]) / 1000 for x in res["rows"] if x.get("sandbox_id")] if res else []

    def burst(c):
        p = raw / "burst1000_inregion_per_sandbox.json"
        return [(r["accept_ms"] - r["submit_ms"]) / 1000 for r in json.loads(p.read_text(encoding="utf-8"))
                if r.get("sandbox_id")] if c == "inregion" and p.exists() else []

    def wake(c):
        return [r["wake_headers_ms"] / 1000 for r in jl(f"wake_{c}.jsonl", raw) if r["step"] == "cycle" and r["wake_status"] == 200]

    getters = [lambda c: boot(c, "create_call_ms"), lambda c: boot(c, "first_exec_done_ms"),
               lambda c: sus(c, "Memory", "running_seen_ms"), lambda c: sus(c, "Memory", "first_exec_done_ms"),
               lambda c: sus(c, "Disk", "running_seen_ms"), lambda c: fork(c, "10"), lambda c: fork(c, "25"),
               burst, wake]
    return [[(c, g(c)) for c in CLIENTS] for g in getters]


def draw_charts(lang: str, s: dict, raw: Path | None = None, img_dir: Path | None = None,
                kind: str = "published") -> list[Path]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    raw, img_dir = raw or RAW, img_dir or REPO / "images"
    L, P = dict(LANG[lang]), PLACES[kind][lang]
    for c in CLIENTS:  # the legend quotes one list call only when that client measured it
        rtt = _dig(s, ("boot", c, "list_round_trip", "median_ms"))
        L[c] = P[f"legend_{c}"].format(rtt=P[f"rtt_{c}"].format(v=f"{rtt:.0f}") if rtt is not None else "")
    if L["font"]:
        plt.rcParams["font.family"] = [L["font"], "DejaVu Sans"]
    plt.rcParams["axes.spines.top"] = False
    plt.rcParams["axes.spines.right"] = False
    out = []
    rng = np.random.default_rng(7)
    rows = chart_rows(raw)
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
    top = max((v for row in rows for _, vals in row for v in vals), default=0.0)
    ax.set_xlim(0, max(4.0, float(np.ceil(top))))  # 4 s for the published run; wider when a value is larger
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
    p = img_dir / f"time-to-ready-{lang}.png"
    p.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(p)
    plt.close(fig)
    out.append(p)

    bfile = raw / "burst1000_inregion_per_sandbox.json"
    if not bfile.exists():  # the burst chart needs the burst of 1,000
        return out
    rate = _dig(s, ("burst", "settings", "create_rate_per_s"))
    L["sent"] = L["sent"].format(rate=f"{rate:g}" if rate is not None else "?")
    L["burst_title"] = L["burst_title"].format(where=P["where"])
    rows = [r for r in json.loads(bfile.read_text(encoding="utf-8")) if r.get("sandbox_id")]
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
    p = img_dir / f"burst-1000-{lang}.png"
    fig.savefig(p)
    plt.close(fig)
    out.append(p)
    return out


# --------------------------------------------------------------------------- tables
def fmt(d: dict | None, unit: str = "s", div: float = 1000.0, missing: str = "not measured") -> str:
    if not d or not d.get("n"):
        return missing
    f = lambda x: f"{x / div:.2f}"
    return f"{f(d['median_ms'])} {unit} ({f(d['min_ms'])}–{f(d['max_ms'])})"


def tables(s: dict, lang: str, kind: str = "published") -> str:
    zh = lang == "zh"
    sec = "秒" if zh else "s"
    P = PLACES[kind][lang]
    miss = "未测" if zh else "not measured"
    head = (f"| {'测量（中位数，括号内最小–最大）' if zh else 'Measurement (median, min–max in brackets)'} | "
            f"{P['laptop']} | {P['inregion']} | {P['runs']} |\n|---|---|---|---|\n")

    def row(label_zh: str, label_en: str, *path: str) -> tuple:
        """One measurement for both clients; the last column counts the values each client has."""
        d = [_dig(s, (path[0], c) + path[1:]) for c in CLIENTS]
        return (label_zh if zh else label_en, *(fmt(x, sec, missing=miss) for x in d),
                " + ".join(str((x or {}).get("n", 0)) for x in d))

    rows = [
        row("新建：创建调用返回（此时已 Running）", "New: create call returns (sandbox already Running)", "boot", "create_call"),
        row("新建：到第一条命令完成", "New: create → first command done", "boot", "first_command_done"),
        row("内存模式恢复：到 Running", "Resume, Memory mode → Running", "suspend", "Memory", "resume_to_running"),
        row("内存模式恢复：到第一条命令完成", "Resume, Memory mode → first command", "suspend", "Memory", "resume_to_first_command"),
        row("内存模式停止（做内存+磁盘快照）", "Stop, Memory mode (memory + disk snapshot)", "suspend", "Memory", "stop"),
        row("磁盘模式恢复：到 Running（重新开机）", "Resume, Disk mode → Running (guest reboots)", "suspend", "Disk", "resume_to_running"),
        row("从快照同时复制 10 个（快照后第一次恢复）：每个创建调用",
            "Fork 10 from one snapshot (first restore after the snapshot): create call each", "fork", "10", "clone_create_call"),
        row("从同一快照再同时复制 25 个：每个创建调用", "Fork 25 from the same snapshot: create call each", "fork", "25", "clone_create_call"),
        row("已停止的沙箱收到 HTTP 请求：到响应", "HTTP request to a stopped sandbox → response", "wake", "wake_request_to_headers"),
    ]
    out = head + "".join(f"| {a} | {b} | {c} | {d} |\n" for a, b, c, d in rows)
    if any(n in s["burst"] for n in ("10", "100", "1000")):
        out += (f"\n| {P['burst']} | 突发规模：10 个 | 突发规模：100 个 | 突发规模：1,000 个 |\n|---|---|---|---|\n" if zh else
                f"\n| {P['burst']} | Burst size: 10 | Burst size: 100 | Burst size: 1,000 |\n|---|---|---|---|\n")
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


def cmd_build(records: Path | None = None, out: Path | None = None, charts: bool = True) -> int:
    """No arguments: the published records into results/ and images/. With records and out: one run's own report."""
    raw = records or RAW
    if not raw.is_dir():
        raise SystemExit(f"no records folder {raw}")
    kind = "published" if out is None else "new"
    res_dir, img_dir = (REPO / "results", REPO / "images") if out is None else (out, out)
    res_dir.mkdir(parents=True, exist_ok=True)
    s = summarize(raw)
    (res_dir / "summary.json").write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    for lang in ("en", "zh"):
        (res_dir / f"tables_{lang}.md").write_text(tables(s, lang, kind), encoding="utf-8", newline="\n")
    made = [p for lang in ("en", "zh") for p in draw_charts(lang, s, raw, img_dir, kind)] if charts else []
    print("summary.json, tables_en.md, tables_zh.md" + (", " + ", ".join(p.name for p in made) if made else "")
          + (f" -> {out}" if out else ""))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", nargs="?", default="build", choices=["build", "import"])
    ap.add_argument("--raw", type=Path, help="import: the run folder that holds raw/ and raw_inregion/")
    ap.add_argument("--to", type=Path, help="import: an empty target folder (default: <run folder>/records)")
    ap.add_argument("--records", type=Path, help="build: one run's imported records; needs --out")
    ap.add_argument("--out", type=Path, help="build: the folder for that run's summary.json, tables and charts")
    ap.add_argument("--no-charts", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "import":
        if not a.raw:
            ap.error("import needs --raw")
        return cmd_import(a.raw, a.to)
    if (a.records is None) != (a.out is None):
        ap.error("--records and --out go together, so that a new run never replaces the published numbers")
    return cmd_build(a.records, a.out, not a.no_charts)


if __name__ == "__main__":
    sys.exit(main())
