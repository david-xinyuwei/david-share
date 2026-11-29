"""Turn request and alert rows into summary.json: every number that the README and the docs pages quote.

    python scripts/build_results.py                                     # results/rows -> results/summary.json
    python scripts/build_results.py --check                             # exit 1 if results/summary.json is stale
    python scripts/build_results.py --rows out --out out/summary.json   # your own runs (README steps 5 to 7)

Published rows (results/rows): requests.jsonl and alerts.jsonl for runs 1, 2, 3 and 3b, and the files that only this
test has: appinsights_run1.jsonl, eventgrid_run1.json, cost_control.json, usage_vs_bill.json, bill_by_tags.json,
cache_metric_2026-11-24.json, thr979_get_prices.json and setup_check.json. With --rows out the script reads the
<label>_requests.jsonl and <label>_alerts.jsonl files of burn_budget.py and the usage_vs_bill_*.json files of
usage_vs_bill.py; sections whose files are missing are left out. An alert event belongs to the run whose requests
were being sent when it was raised; each run's budget is the `limit` of its alert events. The script stops when a run
has no block or no alert event. On the published rows it also renders the long tables of docs/RESULTS.md and
docs/RESULTS_CN.md between their <!-- table:NAME --> markers, and --check reports a stale summary or table.
"""
import argparse
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
THRESHOLD = 0.8


def t(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def jsonl(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def opt(rows, name):
    p = rows / name
    if not p.exists():
        return None
    return jsonl(p) if name.endswith(".jsonl") else json.loads(p.read_text(encoding="utf-8"))


def load_runs(rows):
    """Requests and alerts in the published row format, from either layout."""
    if (rows / "requests.jsonl").exists():
        return jsonl(rows / "requests.jsonl"), jsonl(rows / "alerts.jsonl")
    req, raw_alerts = [], []
    for p in sorted(rows.glob("*_requests.jsonl")):
        for r in jsonl(p):
            r = dict(r)
            r["run"] = r.pop("label", p.name[:-len("_requests.jsonl")])
            r.setdefault("sent_utc", (t(r["utc"]) - dt.timedelta(seconds=r["elapsed_s"])).replace(microsecond=0)
                         .isoformat(timespec="seconds"))
            req.append(r)
    for p in sorted(rows.glob("*_alerts.jsonl")):
        raw_alerts += jsonl(p)
    windows = {}
    for r in req:
        lo, hi = windows.get(r["run"], (r["sent_utc"], r["utc"]))
        windows[r["run"]] = (min(lo, r["sent_utc"]), max(hi, r["utc"]))
    alerts, seen = [], set()
    for e in raw_alerts:
        ev = e["event"]
        key = (ev.get("id"), ev.get("time"))
        if key in seen or not isinstance(ev.get("data"), dict) or ev.get("type") != "costControl.alert":
            continue
        seen.add(key)
        run = next((n for n, (lo, hi) in windows.items() if t(lo) <= t(ev["time"]) <= t(hi)), "earlier")
        enq = dt.datetime.strptime(e["enqueued_utc"], "%a, %d %b %Y %H:%M:%S %Z").replace(tzinfo=dt.timezone.utc)
        alerts.append({"run": run, "event_time": ev["time"], "enqueued_utc": enq.isoformat(timespec="seconds"),
                       "received_utc": e["received_utc"], "type": ev["type"], "subject": ev.get("subject"),
                       "data": ev["data"]})
    return req, sorted(alerts, key=lambda a: a["event_time"])


def run_summary(name, req, alerts):
    rs = [r for r in req if r["run"] == name]
    covered = [r for r in rs if r["phase"] != "C"]
    block = next((r for r in covered if r["budget"].get("cause") == "budget_exceeded" and r["phase"] == "B"), None)
    al = [a for a in alerts if a["run"] == name]
    if not block or not al:
        raise SystemExit(f"{name}: {'no block in phase B' if not block else 'no alert event'}")
    budget = max(a["data"]["limit"] for a in al)
    before = [r for r in covered if r["n"] < block["n"]]
    admitted = [r for r in before if r["status"] == 200]
    burn = [r for r in admitted if r["phase"] == "B"]
    after = [r for r in covered if r["n"] > block["n"]]
    final = max(a["data"]["totalConsumed"] for a in al)
    first_pre = float(admitted[0]["budget"]["pre_call_budget"])
    used, over = budget - first_pre, 0  # usage counted before this run, then each admitted request's cost
    for r in admitted:
        used += r["est_cost_usd"]
        over += used >= budget * THRESHOLD - 1e-9
    pre = [float(r["budget"]["pre_call_budget"]) for r in burn]
    return {
        "budget_usd": budget, "requests": len(rs), "requests_covered": len(covered),
        "first_request_sent_utc": rs[0]["sent_utc"], "first_pre_call_budget_usd": first_pre,
        "admitted_before_block": len(admitted), "block_request": block["n"], "block_sent_utc": block["sent_utc"],
        "block_status": block["status"], "block_error_code": block["error_code"], "block_error": block.get("error"),
        "block_retry_after_s": int(block["budget"].get("retry_after", 0)),
        "block_window_reset": block["budget"].get("window_reset"), "block_state": block["budget"].get("state"),
        "last_two_admitted_pre_call_budget_usd": pre[-2:],
        "repeated_pre_call_values": sum(a == b for a, b in zip(pre, pre[1:])),
        "states_while_admitted": sorted({r["budget"].get("state") for r in admitted}),
        "after_block_statuses": [r["status"] for r in after],
        "after_block_causes": sorted({r["budget"].get("cause") for r in after}),
        "after_block_elapsed_s": [r["elapsed_s"] for r in after],
        "uncovered": [{"deployment": r["deployment"], "status": r["status"], "has_budget_headers": bool(r["budget"])}
                      for r in rs if r["phase"] == "C"],
        "burn_request_tokens": {"input": burn[0]["prompt_tokens"], "output_max": max(r["completion_tokens"] for r in burn)},
        "final_consumed_usd": final, "overshoot_usd": round(final - budget, 7),
        "overshoot_pct": round((final / budget - 1) * 100, 2),
        "alerts": len(al), "admitted_at_or_over_threshold": over,
        "first_alert_consumed_usd": min(a["data"]["totalConsumed"] for a in al),
        "first_alert_consumed_pct": round(min(a["data"]["totalConsumed"] for a in al) / budget * 100, 1),
        "alert_threshold_usd": round(budget * THRESHOLD, 6),
        "alert_types": sorted({a["type"] for a in al}), "alert_subjects": sorted({a["subject"] for a in al}),
        "alert_cost_basis": sorted({a["data"].get("costBasis") for a in al}),
        "alert_fields": sorted({k for a in al for k in a["data"]}),
        "alert_queue_delay_s_max": round(max((t(a["enqueued_utc"]) - t(a["event_time"])).total_seconds() for a in al), 1),
        "est_model_spend_usd": round(sum(r["est_cost_usd"] for r in rs), 6),
    }


def bill_entry(u):
    m = {x["kind"]: x for x in u["bill_meters"]}
    inp = u["metrics"].get("InputTokens", 0)
    e = {"requests": u["metrics"].get("ModelRequests"), "input_tokens": inp, "output_tokens": u["metrics"].get("OutputTokens"),
         "bill_usd": u["bill_usd"], "thr979_estimate_usd": u["thr979_estimate_usd"],
         "estimate_over_bill_pct": u["estimate_over_bill_pct"],
         "bill_input_tokens": m.get("input", {}).get("tokens", 0), "bill_cached_tokens": m.get("cached input", {}).get("tokens", 0),
         "bill_output_tokens": m.get("output", {}).get("tokens", 0),
         "retail_usd": {k: v["price"]["retail_usd"] for k, v in m.items() if v.get("price")},
         "retail_unit": sorted({v["price"]["unit"] for v in m.values() if v.get("price")})}
    e["cached_share_pct"] = round(e["bill_cached_tokens"] / inp * 100, 1) if inp else 0
    if "input" in e["retail_usd"] and "cached input" in e["retail_usd"]:
        e["cached_price_ratio"] = round(e["retail_usd"]["cached input"] / e["retail_usd"]["input"], 3)
    return e


HEAD = {
    "last": {"en": "| Run | Request | Sent (UTC) | HTTP | Pre-call budget left | Budget state |",
             "zh": "| 轮次 | 请求 | 发出时间（UTC） | HTTP | 调用前剩余预算 | 预算状态 |"},
    "alerts": {"en": "| Run | Raised (UTC) | In the queue (UTC) | Usage counted | Budget | Left | This request |",
               "zh": "| 轮次 | 产生时间（UTC） | 进入队列（UTC） | 已计用量 | 预算 | 剩余 | 本请求费用 |"},
    "meters": {"en": "| Deployment, UTC day | Meter | Kind | Tokens | Bill | Retail price |",
               "zh": "| 部署，UTC 日期 | 计费项（meter） | 类别 | token 数 | 账单 | 零售价 |"},
}
KIND = {"input": "未缓存输入", "cached input": "缓存输入", "output": "输出", "other": "其他"}


def tables(lang, req, alerts, ub):
    """The long tables of docs/RESULTS(_CN).md, rendered from the rows."""
    sep = lambda h: "|" + "---|" * (h.count("|") - 1)
    out = {}
    lines = [HEAD["last"][lang], sep(HEAD["last"][lang])]
    for run in sorted({r["run"] for r in req}, key=lambda n: min(r["sent_utc"] for r in req if r["run"] == n)):
        rs = [r for r in req if r["run"] == run and r["phase"] in ("A", "B")]
        block = next(i for i, r in enumerate(rs) if r["budget"].get("cause") == "budget_exceeded" and r["phase"] == "B")
        for r in rs[max(0, block - 3):block + 1]:
            b = r["budget"]
            left = b.get("pre_call_budget", "")
            lines.append(f"| {run} | #{r['n']} | {r['sent_utc'][11:19]} | {r['status']} | "
                         f"{'$' + left if left else ''} | `{b.get('state', '')}`" + (" + `budget_exceeded`" if b.get("cause") else "") + " |")
    out["last"] = lines
    lines = [HEAD["alerts"][lang], sep(HEAD["alerts"][lang])]
    for x in alerts:
        d = x["data"]
        lines.append(f"| {x['run']} | {x['event_time'][:19].replace('T', ' ')} | {x['enqueued_utc'][:19].replace('T', ' ')} | "
                     f"${d['totalConsumed']} | ${d['limit']} | ${d['remaining']} | ${d['callCost']} |")
    out["alerts"] = lines
    lines = [HEAD["meters"][lang], sep(HEAD["meters"][lang])]
    for u in ub:
        for m in u["bill_meters"]:
            p = m["price"] or {}
            kind = m["kind"] if lang == "en" else KIND[m["kind"]]
            lines.append(f"| `{u['deployment']}`, {u['day']} | `{m['meter']}` | {kind} | {m['tokens']:,} | ${m['bill_usd']} | "
                         f"${p.get('retail_usd')} / {p.get('unit')} |")
    out["meters"] = lines
    return out


def fill(text, tabs):
    """Replace the text between <!-- table:NAME --> and <!-- /table:NAME --> with the rendered table."""
    for name, lines in tabs.items():
        start, end = f"<!-- table:{name} -->", f"<!-- /table:{name} -->"
        if start not in text:
            continue
        head, rest = text.split(start, 1)
        _, tail = rest.split(end, 1)
        text = head + start + "\n" + "\n".join(lines) + "\n" + end + tail
    return text


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rows", default=str(ROOT / "results" / "rows"))
    ap.add_argument("--out", default=str(ROOT / "results" / "summary.json"))
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    rows = Path(a.rows)
    req, alerts = load_runs(rows)
    order = sorted({r["run"] for r in req}, key=lambda n: min(r["sent_utc"] for r in req if r["run"] == n))
    runs = {n: run_summary(n, req, alerts) for n in order}
    summary = {"runs": runs, "totals": {"requests": len(req), "alert_events": len(alerts), "runs": order}}

    ub = opt(rows, "usage_vs_bill.json") or [json.loads(p.read_text(encoding="utf-8"))
                                              for p in sorted(rows.glob("usage_vs_bill_*.json"))]
    bill = {}
    for u in ub:
        bill.setdefault(u["day"], {})[u["deployment"]] = bill_entry(u)
    if bill:
        summary["bill"] = bill

    ai, eg, cc = opt(rows, "appinsights_run1.jsonl"), opt(rows, "eventgrid_run1.json"), opt(rows, "cost_control.json")
    if ai:
        block_ai = [e for e in ai if e["name"] == "costControl.block"]
        runs["run1"]["appinsights"] = {"audit_events": sum(e["name"] == "costControl.audit" for e in ai),
                                       "block_events": len(block_ai), "block_utc": block_ai[0]["timestamp"],
                                       "block_total_consumed_usd": block_ai[0]["totalConsumed"],
                                       "cost_basis": sorted({e["cost_basis"] for e in ai})}
    if cc:
        p0 = cc["created_in_portal"]["properties"]
        summary["environment"] = {
            "region": "swedencentral", "model": "gpt-4.1-mini", "model_version": "2025-04-14",
            "deployment_type": "GlobalStandard", "covered_deployment": p0["filter"]["additionalInfo"]["values"][0],
            "uncovered_deployment": next(u["deployment"] for u in runs["run1"]["uncovered"]),
            "cost_control": cc["created_in_portal"]["name"], "cost_control_api_version": "2026-11-15-preview",
            "category": p0["category"], "time_grain": p0["timeGrain"], "start_date": p0["timePeriod"]["startDate"],
            "end_date": p0["timePeriod"]["endDate"], "alert_threshold_pct": 80, "block_threshold_pct": 100,
            "per_request_cost_usd": max(a["data"]["callCost"] for a in alerts), **(opt(rows, "environment.json") or {})}
        created = cc["created_in_portal"]["systemData"]["createdAt"]
        portal_edit = cc["after_portal_edit"]["systemData"]["lastModifiedAt"]
        rest_edit = cc["after_rest_patch"]["systemData"]["lastModifiedAt"]
        r1, r2, r3b = ([r for r in req if r["run"] == n] for n in ("run1", "run2", "run3b"))
        admitted_3b = next(r for r in r3b if r["status"] == 200)
        summary["timing"] = {
            "created_utc": created, "first_request_sent_utc": r1[0]["sent_utc"],
            "first_request_has_headers": "state" in r1[0]["budget"],
            "seconds_from_create_to_first_request": round((t(r1[0]["sent_utc"]) - t(created)).total_seconds()),
            "create_to_first_request_min_s": list(divmod(round((t(r1[0]["sent_utc"]) - t(created)).total_seconds()), 60)),
            "portal_edit": {"modified_utc": portal_edit, "from": p0["amount"],
                            "to": cc["after_portal_edit"]["properties"]["amount"],
                            "first_request_sent_utc": r2[0]["sent_utc"], "first_request_status": r2[0]["status"],
                            "first_request_pre_call_budget_usd": float(r2[0]["budget"]["pre_call_budget"]),
                            "seconds_to_first_admitted": round((t(r2[0]["sent_utc"]) - t(portal_edit)).total_seconds())},
            "rest_patch": {"modified_utc": rest_edit, "from": cc["after_portal_edit"]["properties"]["amount"],
                           "to": cc["after_rest_patch"]["properties"]["amount"],
                           "seconds_to_last_blocked": [round((t(r["sent_utc"]) - t(rest_edit)).total_seconds())
                                                       for r in r3b if r["phase"] == "A" and r["status"] == 429],
                           "seconds_to_first_admitted": round((t(admitted_3b["sent_utc"]) - t(rest_edit)).total_seconds()),
                           "first_admitted_pre_call_budget_usd": float(admitted_3b["budget"]["pre_call_budget"])},
            "end_date": cc["after_rest_patch"]["properties"]["timePeriod"]["endDate"],
            "window_reset_header_run3": runs["run3"]["block_window_reset"],
            "learn_says_window_reset": "when the budget resets, or when the cost control ends if that comes first"}
        summary["totals"].update({"cost_control_count_usd_2026_11_28": runs["run2"]["final_consumed_usd"],
                                  "cost_control_count_usd_2026_11_29": runs["run3b"]["final_consumed_usd"],
                                  "model_spend_usd": round(runs["run2"]["final_consumed_usd"] +
                                                           runs["run3b"]["final_consumed_usd"], 7)})
        if "2026-11-28" in bill:
            day = bill["2026-11-28"]["finops-cc-test"]
            day["cost_control_count_usd"] = runs["run2"]["final_consumed_usd"]
            day["requests_sent_runs_1_2"] = runs["run1"]["requests_covered"] + runs["run2"]["requests_covered"]
    if eg:
        late = [x for x in alerts if x["run"] == "run1"]
        fix_at, metrics = eg["fix"]["subscription_with_identity_utc"], eg["topic_metrics_utc_per_minute"]
        first_enq, first_raised = min(x["enqueued_utc"] for x in late), min(x["event_time"] for x in late)
        waits = [(t(x["enqueued_utc"]) - t(x["event_time"])).total_seconds() / 60 for x in late]
        summary["alert_delivery"] = {
            "run1_matched_events": sum(v for _, v in metrics["MatchedEventCount"]),
            "run1_failed_delivery_attempts": sum(v for _, v in metrics["DeliveryAttemptFailCount"]),
            "run1_failure_dimensions": eg["delivery_failure_dimensions"],
            "run1_events_in_queue_after_run": eg["run1_queue_read_events"], "fix_completed_utc": fix_at,
            "namespace_disableLocalAuth": eg["namespace_disableLocalAuth"], "run1_late_events": len(late),
            "run1_raised_utc": [first_raised[:19] + "Z", max(x["event_time"] for x in late)[:19] + "Z"],
            "run1_enqueued_utc": [first_enq, max(x["enqueued_utc"] for x in late)],
            "run1_minutes_raised_to_enqueued": round((t(first_enq) - t(first_raised)).total_seconds() / 60, 1),
            "run1_minutes_raised_to_enqueued_per_event": [round(min(waits), 1), round(max(waits), 1)],
            "run1_minutes_fix_to_enqueued": round((t(first_enq) - t(fix_at)).total_seconds() / 60, 1)}
    portal = opt(rows, "portal_observations.json")
    if portal:
        block_at = {n: s["block_sent_utc"] for n, s in runs.items()}
        if ai:
            block_at["run1"] = runs["run1"]["appinsights"]["block_utc"]
        co = portal["cost_overview"]
        parts = round(co["agent_cost_usd"] + co["direct_model_cost_usd"], 2)
        summary["portal"] = {"cost_overview": co, "agent_plus_direct_usd": parts,
                             "total_minus_parts_usd": round(co["estimated_cost_last_7_days_usd"] - parts, 2),
                             "first_create": portal["first_create"],
                             "seconds_first_to_second_create": round((t(cc["created_in_portal"]["systemData"]["createdAt"]) -
                                                                      t(portal["first_create"]["captured_utc"])).total_seconds())
                             if cc else None,
                             "after_block": [{**x, "minutes_after_block": round((t(x["captured_utc"]) - t(block_at[x["after_run"]]))
                                                                                .total_seconds() / 60, 1)}
                                             for x in portal["after_block"]]}
        reload = next(x for x in summary["portal"]["after_block"] if "probe_after" in x)
        reload["probe_seconds_after_load"] = round((t(reload["probe_after"]["utc"]) - t(reload["captured_utc"])).total_seconds())
    tags = opt(rows, "bill_by_tags.json")
    if tags:
        project = {str(r[2]): r[0] for r in tags["project"]["rows"]}
        summary["bill_by_tags_2026_11_20_to_27"] = {"project": project, "project_total_usd": round(sum(project.values()), 3),
                                                    "agent": {str(r[2]): r[0] for r in tags["agent.name"]["rows"]}}
    cache = opt(rows, "cache_metric_2026-11-24.json")
    if cache:
        summary["cache_metric_2026_11_24"] = {k: v["cacheReadInputTokens"] for k, v in cache["per_deployment"].items()}
    thr = opt(rows, "thr979_get_prices.json")
    if thr:
        summary["thr979_get_prices"] = thr
    setup = opt(rows, "setup_check.json")
    if setup:
        summary["setup_check"] = {"result": setup["check"]["result"],
                                  "seconds_to_queue": round((t(setup["check"]["received_utc"]) -
                                                             t(setup["check"]["published_utc"])).total_seconds()),
                                  "namespace_disableLocalAuth": setup["namespace_after_setup"]["disableLocalAuth"],
                                  "event_subscription_state": setup["event_subscription_state"]}

    text = json.dumps(summary, ensure_ascii=False, indent=1) + "\n"
    out = Path(a.out)
    pages = {}
    if Path(a.rows).resolve() == (ROOT / "results" / "rows").resolve():
        for lang, page in (("en", "RESULTS.md"), ("zh", "RESULTS_CN.md")):
            p = ROOT / "docs" / page
            if p.exists():
                pages[p] = fill(p.read_text(encoding="utf-8"), tables(lang, req, alerts, ub))
    if a.check:
        stale = [str(out)] if not (out.exists() and out.read_text(encoding="utf-8") == text) else []
        stale += [str(p) for p, new in pages.items() if p.read_text(encoding="utf-8") != new]
        print(f"BUILD_RESULTS={'DIFFERS ' + ', '.join(stale) if stale else 'SAME'}")
        return 1 if stale else 0
    for p, new in pages.items():
        p.write_text(new, encoding="utf-8", newline="\n")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8", newline="\n")
    for n, s in runs.items():
        print(f"{n}: budget ${s['budget_usd']}, admitted {s['admitted_before_block']}, blocked at request "
              f"#{s['block_request']}, usage ${s['final_consumed_usd']} ({s['overshoot_pct']:+.2f}%), alerts {s['alerts']}")
    print(f"BUILD_RESULTS=WRITTEN {out} ({len(text):,} chars)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
