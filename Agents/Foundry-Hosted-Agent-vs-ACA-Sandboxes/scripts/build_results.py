"""Turn records into numbers and charts.

python scripts/build_results.py                    results/raw -> results/summary.json and the charts in images/
python scripts/build_results.py --check            exit 1 when results/summary.json does not match results/raw
python scripts/build_results.py --run runs/first   your own run -> runs/first/report.md, your medians beside the published ones
"""
import argparse
import json
import statistics
from datetime import datetime

from common import ROOT

RAW, SIDES = ROOT / "results" / "raw", ("hosted", "aca")


def jsonl(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def spread(values, unit="ms"):
    """Kept as precise as the records are; a number is rounded once, where it is shown."""
    return {f"median_{unit}": round(statistics.median(values), 2), f"min_{unit}": min(values), f"max_{unit}": max(values), "n": len(values)}


def speed(rows):
    """op -> side -> median, minimum, maximum and count. Round -1 only warms up; a failed action is left out and counted."""
    out = {}
    for op in dict.fromkeys(r["op"] for r in rows if "at once" not in r["op"]):
        for side in SIDES:
            mine = [r for r in rows if r["op"] == op and r["side"] == side and r["i"] >= 0]
            good = [r["ms"] for r in mine if r["ok"]]
            if good:
                out.setdefault(op, {})[side] = {**spread(good), "failed": len(mine) - len(good)}
    return out


def bursts(rows):
    """Rounds per number of new instances. The rounds without a second attempt are kept apart for the side that was refused; ACA never was."""
    out = {}
    for r in rows:
        if "at once" in r["op"]:
            key = r["op"].split()[0] + (", no second attempt" if r.get("retry") is False and r["side"] == "hosted" else "")
            s = out.setdefault(key, {}).setdefault(r["side"], {"rounds_ms": [], "failed_rounds": 0, "refused_429_per_round": [], "median_instance_per_round_ms": [], "slowest_instance_per_round_ms": []})
            if r["ok"]:
                s["rounds_ms"].append(r["ms"])
                s["refused_429_per_round"].append(r.get("refused_429", 0))
                s["median_instance_per_round_ms"].append(round(statistics.median(r["each"]), 2))
                s["slowest_instance_per_round_ms"].append(max(r["each"]))
            else:
                s["failed_rounds"] += 1
    for sides in out.values():
        for s in sides.values():
            if s["rounds_ms"]:
                s.update(spread(s["rounds_ms"]))
    return out


def singles(rows, side):
    """Every instance that was started together with others: a round lasts as long as its slowest one."""
    each = [ms for r in rows if "at once" in r["op"] and r["side"] == side for ms in r.get("each", [])]
    return {"instances": len(each), "over_5_s": sum(ms > 5000 for ms in each), "slowest_ms": max(each)}


def pairs(rows, op):
    """In how many of the rounds was the ACA sandbox faster than the hosted agent?"""
    ms = {side: {} for side in SIDES}
    for r in rows:
        if r["op"] == op and r["i"] >= 0 and r["ok"]:
            mine = ms[r["side"]]
            mine[r["i"], sum(k[0] == r["i"] for k in mine)] = r["ms"]  # delete happens twice per round
    both = [i for i in ms["hosted"] if i in ms["aca"]]
    return {"faster": sum(ms["aca"][i] < ms["hosted"][i] for i in both), "of": len(both)}


def kept(rows, side):
    """The request that wakes a stopped instance is its second step: 2 means the counter went on, 1 that it began again."""
    mine = [r for r in rows if r["op"] == "stopped, a request wakes it" and r["side"] == side and r["i"] >= 0]
    return {"memory": sum(r["memory"] == 2 for r in mine), "file": sum(r["file"] == 2 for r in mine), "of": len(mine)}


def compared(rows):
    return {"aca_faster_in_pairs": {op: pairs(rows, op) for op in dict.fromkeys(r["op"] for r in rows if "at once" not in r["op"])},
            "kept_after_a_stop": {side: kept(rows, side) for side in SIDES}}


def seconds_between(a, b):
    return round(datetime.fromisoformat(b).timestamp() - datetime.fromisoformat(a).timestamp())


def published():
    rows, inside = jsonl(RAW / "speed.jsonl"), jsonl(RAW / "inside.jsonl")
    job, idle = (json.loads((RAW / f).read_text(encoding="utf-8")) for f in ("job.json", "idle.json"))
    checked = [r["service"] for r in rows if r["op"].endswith("Entra token checked") and r["side"] == "hosted"]
    first, second = job["hosted"]["crash, first test"], job["hosted"]["crash, second test"]
    stopped = lambda side: [r["stopped_after_s"] for r in idle["idle"] + idle["status"] if r["side"] == side and r["idle_time"].startswith("120 s")]
    delay = lambda side: [r["api_said_so_after_s"] - r["stopped_after_s"] for r in idle["status"] if r["side"] == side]
    metrics = [k for k in inside[0] if k.endswith("_per_s")]
    again, short = jsonl(RAW / "second_run_speed.jsonl"), jsonl(RAW / "second_run_speed_short_form.jsonl")
    life = json.loads((RAW / "second_run_lifecycle.json").read_text(encoding="utf-8"))
    of = lambda group, side, **more: [r for r in life if r["case_group"] == group and r["side"] == side and all(r.get(k) == v for k, v in more.items())]
    back = next(a for a in job["aca"]["crash, restart policy and health check"]["answers"] if a["answer"] != "no answer")
    return {
        "speed": speed(rows),
        **compared(rows),
        "hosted_request_parts": {"platform_before_the_container": spread([s["platform-preprocessing-ms"] for s in checked]), "container": spread([s["container-response-ms"] for s in checked])},
        "at_once": {**bursts(rows), **bursts(jsonl(RAW / "burst50.jsonl"))},
        "started_together_in_all_runs": {side: singles(rows + jsonl(RAW / "burst50.jsonl") + again + short, side) for side in SIDES},
        "inside_one_instance": {f"{side}, {cpu}": {**{m: round(statistics.median(r[m] for r in rows_), 1) for m in metrics}, "instances": len({r["instance"] for r in rows_}), "passes": len(rows_)}
                                for side in SIDES for cpu in ("8573C", "8370C") if (rows_ := [r for r in inside if r["side"] == side and cpu in r["machine"]["cpu"]])},
        "job": {
            "hosted": {"new_process_after_s": [seconds_between(first["last_step_before_the_kill_at"], first["after"]["processes"][-1]["process_started"]),
                                               seconds_between(second["killed_at"], second["after"]["processes"][-1]["process_started"])],
                       "continued_from_step": [first["after"]["processes"][-1]["from_step"], second["after"]["processes"][-1]["from_step"]],
                       "after_a_stop_continued_from_step": job["hosted"]["stop"]["12_s_after_start"]["processes"][-1]["from_step"],
                       "idle_steps_done": job["hosted"]["idle"]["steps_done"], "idle_looked_after_s": job["hosted"]["idle"]["looked_after_s"],
                       "without_a_job": job["hosted"]["agent without a job, requests after the kill"]},
            "aca": {"watched_s": job["aca"]["crash"]["watched_s"], "application_back": job["aca"]["crash"]["application_back_after_s"] is not None,
                    "with_restart_policy_back_after_s": back["seconds_after_the_kill"], "hung_with_health_check_back_after_s": job["aca"]["application hangs, health check"][0]["back_after_s"],
                    "stop_pause_s": job["aca"]["stop"]["longest_pause_s"], "idle_last_step_before_the_pause": job["aca"]["idle"]["last_step_before_the_pause"],
                    "idle_first_step_after_it": job["aca"]["idle"]["first_step_after_it"]}},
        "idle_time_120_s": {side: spread(stopped(side), "s") for side in SIDES},
        "status_delay": {side: spread(delay(side), "s") for side in SIDES},
        "short_run": {"speed": speed(short), **compared(short), "at_once": bursts(short)},
        "second_run": {
            "speed": speed(again), **compared(again), "at_once": bursts(again),
            "hosted": {"new_process_after_s": sorted(r["new_process_after_s"] for r in of("crash", "hosted", case="resilient job")), "next_requests": of("crash", "hosted", case="next requests")[0]["asks"],
                       "after_a_stop_continued_from_step": of("stop", "hosted")[0]["continued_from_step"], "idle_steps_done": of("idle", "hosted")[0]["done"],
                       "idle_stopped_after_s": [r["stopped_after_s"] for r in of("status", "hosted")], "api_said_so_after_s": [r["api_said_so_after_s"] for r in of("status", "hosted")]},
            "aca": {"answers_after_80_s": of("crash", "aca", case="default")[0]["answers_after_80_s"], "with_restart_policy_back_after_s": of("crash", "aca", case="restart policy and health check")[0]["killed"]["back_after_s"],
                    "hung_with_health_check_back_after_s": of("crash", "aca", case="restart policy and health check")[0]["hung"]["back_after_s"], "stop_pause_s": of("stop", "aca")[0]["pause_s"],
                    "idle_last_step_before_the_pause": of("idle", "aca")[0]["step_before"], "idle_first_step_after_it": of("idle", "aca")[0]["step_after"],
                    "idle_stopped_after_s": [r["stopped_after_s"] for r in of("status", "aca")], "api_said_so_after_s": [r["api_said_so_after_s"] for r in of("status", "aca")]}}}


LABELS = {
    "en": {"title": ["Start, stop and wake: seconds", "Work on a running instance: milliseconds"], "sides": ["Foundry hosted agent", "ACA sandbox"], "note": "median (minimum to maximum) · 1 vCPU, 2 GiB · Sweden Central, 22-23 December 2026",
           "ops": ["new, until the first answer", "new from a memory snapshot", "stopped, a request wakes it", "stop", "delete", "run a command (echo)", "request, Entra token checked", "upload 45 MB", "download 45 MB"],
           "round": "{side}, {run} run, round {n}", "runs": ["first", "second"],
           "burst": ["50 new instances at the same moment: when each one answered", "seconds from the start of its own request until its whole answer", "one line per round, one dot per instance, the number is the slowest one · Sweden Central, 22-23 December 2026"]},
    "zh": {"title": ["新建、停止和唤醒：秒", "操作运行中的实例：毫秒"], "sides": ["Foundry hosted agent", "ACA Sandbox"], "note": "中位数（最小–最大） · 1 vCPU、2 GiB · Sweden Central，2026 年 12 月 22–23 日",
           "ops": ["新建，到第一次应答", "从内存快照新建", "停止后，由一个请求唤醒", "停止", "删除", "执行一条命令（echo）", "发一个请求，校验 Entra 令牌", "上传 45 MB", "下载 45 MB"],
           "round": "{side}，{run}，第 {n} 轮", "runs": ["第一次", "第二次"],
           "burst": ["同一时刻新建 50 个实例：每个实例什么时候应答", "从自己的请求发出到收完应答的秒数", "一行是一轮，一个点是一个实例，数字是最慢的那个 · Sweden Central，2026 年 12 月 22–23 日"]}}
OPS = [["new instance to first answer", "new instance to first answer, memory snapshot", "stopped, a request wakes it", "stop", "delete"],
       ["run a command (echo)", "request to the application, Entra token checked", "upload 45 MB", "download 45 MB"]]


def chart(summary, lang):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.family"] = ["Segoe UI"] if lang == "en" else ["Microsoft YaHei"]
    text = LABELS[lang]
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.4), dpi=150)
    names = iter(text["ops"])
    for k, (ax, ops) in enumerate(zip(axes, OPS)):
        scale = 1000 if k == 0 else 1
        for side, color, shift in (("hosted", "#8661C5", -0.19), ("aca", "#0078D4", 0.19)):
            s = [summary["speed"][op][side] for op in ops]
            y = [n + shift for n in range(len(ops))]
            v, low, high = ([x[m] / scale for x in s] for m in ("median_ms", "min_ms", "max_ms"))
            ax.barh(y, v, height=0.34, color=color, label=text["sides"][side == "aca"], zorder=2)
            show = (lambda x: f"{x:.2f}") if k == 0 else (lambda x: f"{x:,.0f}")
            for a, b, c, d in zip(y, v, low, high):
                ax.annotate(f"{show(b)}  ({show(c)}–{show(d)})", (b, a), xytext=(5, 0), textcoords="offset points", va="center", fontsize=10.5, color="#201F1E")
        ax.set_yticks(range(len(ops)), [next(names) for _ in ops], fontsize=11)
        ax.invert_yaxis()
        ax.set_title(text["title"][k], loc="left", fontsize=13, fontweight="bold")
        ax.grid(axis="x", color="#E1DFDD", zorder=0)
        ax.set_xlim(0, ax.get_xlim()[1] * 1.45)
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)
        ax.tick_params(axis="y", length=0)
    axes[1].legend(loc="upper right", frameon=False, fontsize=11)
    fig.text(0.01, 0.015, text["note"], fontsize=9.5, color="#605E5C")
    fig.tight_layout(rect=(0, 0.045, 1, 1))
    file = ROOT / "images" / f"speed-{lang}.png"
    fig.savefig(file, metadata={"Software": None})
    plt.close(fig)
    return file


def burst_chart(lang):
    """Every instance of the rounds with 50 as one dot: a round lasts as long as the dot on the far right."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.family"] = ["Segoe UI"] if lang == "en" else ["Microsoft YaHei"]
    text = LABELS[lang]
    rows = [{**r, "run": k} for k, file in enumerate(("burst50.jsonl", "second_run_speed.jsonl")) for r in jsonl(RAW / file) if r["op"].startswith("50 ") and r["ok"]]
    fig, ax = plt.subplots(figsize=(13, 5.6), dpi=150)
    y, ticks = 0, []
    for side, color in (("hosted", "#8661C5"), ("aca", "#0078D4")):
        rounds = [0, 0]
        for r in (r for r in rows if r["side"] == side):
            rounds[r["run"]] += 1
            each = sorted(ms / 1000 for ms in r["each"])
            ax.scatter(each, [y] * len(each), s=26, color=color, alpha=0.45, linewidths=0, zorder=2)
            ax.annotate(f"{each[-1]:.2f}", (each[-1], y), xytext=(7, 0), textcoords="offset points", va="center", fontsize=10, color="#201F1E")
            ticks.append((y, text["round"].format(side=text["sides"][side == "aca"].replace("Foundry h", "H"), run=text["runs"][r["run"]], n=rounds[r["run"]])))
            y += 1
        y += 0.6
    ax.set_yticks([t[0] for t in ticks], [t[1] for t in ticks], fontsize=10.5)
    ax.invert_yaxis()
    ax.set_xlim(0, 12.6)
    ax.set_xlabel(text["burst"][1], fontsize=11)
    ax.set_title(text["burst"][0], loc="left", fontsize=13, fontweight="bold")
    ax.grid(axis="x", color="#E1DFDD", zorder=0)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.tick_params(axis="y", length=0)
    fig.text(0.01, 0.015, text["burst"][2], fontsize=9.5, color="#605E5C")
    fig.tight_layout(rect=(0, 0.045, 1, 1))
    file = ROOT / "images" / f"burst-{lang}.png"
    fig.savefig(file, metadata={"Software": None})
    plt.close(fig)
    return file


def report(folder):
    """Your run beside the published one."""
    old = json.loads((ROOT / "results" / "summary.json").read_text(encoding="utf-8"))
    out = ["# Your run beside the published one", ""]
    perf, life = folder / "perf.jsonl", folder / "lifecycle.json"
    if not perf.exists() and not life.exists():
        raise SystemExit(f"{folder} holds neither perf.jsonl nor lifecycle.json: run step 4 or step 5 first")
    if perf.exists():
        rows = jsonl(perf)
        out += ["Milliseconds, median (minimum to maximum) and number of runs.", "", "| Action | Hosted agent, yours | Hosted agent, published | ACA sandbox, yours | ACA sandbox, published |", "|---|---|---|---|---|"]
        ms = lambda x: f"{x:,.0f}" if x >= 100 else f"{x:.1f}"
        cell = lambda s: f"{ms(s['median_ms'])} ({ms(s['min_ms'])}–{ms(s['max_ms'])}), n={s['n']}" + (f", {s['failed']} failed" if s.get("failed") else "") if s else "not measured"
        for op, mine in speed(rows).items():
            theirs = old["speed"].get(op, {})
            out.append("| " + " | ".join([op, cell(mine.get("hosted")), cell(theirs.get("hosted")), cell(mine.get("aca")), cell(theirs.get("aca"))]) + " |")
        for size, mine in bursts(rows).items():
            theirs = old["at_once"].get(size, {})
            row = lambda s: (cell(s) if s.get("rounds_ms") else "every round failed") + f"; refused with 429 per round: {s['refused_429_per_round']}" if s else "not measured"
            out.append("| " + " | ".join([f"{size} new instances at once", row(mine.get("hosted")), row(theirs.get("hosted")), row(mine.get("aca")), row(theirs.get("aca"))]) + " |")
    if life.exists():
        out += ["", "## A job and its interruptions", ""]
        for r in json.loads(life.read_text(encoding="utf-8")):
            out.append(f"- {r['case_group']}: " + ", ".join(f"{k} = {v}" for k, v in r.items() if k != "case_group"))
    file = folder / "report.md"
    file.write_text("\n".join(out) + "\n", encoding="utf-8")
    return file


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--check", action="store_true")
    p.add_argument("--run", help="folder of your own run, for example runs/first")
    a = p.parse_args()
    if a.run:
        print(report(ROOT / a.run))
        raise SystemExit
    text = json.dumps(published(), indent=1, ensure_ascii=False) + "\n"
    target = ROOT / "results" / "summary.json"
    if a.check:
        same = target.read_text(encoding="utf-8") == text
        print("results/summary.json matches results/raw" if same else "results/summary.json is different from results/raw")
        raise SystemExit(0 if same else 1)
    target.write_bytes(text.encode("utf-8"))
    print(target, *(draw for lang in ("en", "zh") for draw in (chart(json.loads(text), lang), burst_chart(lang))), sep="\n")
