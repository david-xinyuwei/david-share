"""Offline. Tables of plans A, B and C from run/results.json and run/requests.jsonl, next to the 4 Dec 10:27 run.

  py -3.13 analyze2.py <run dir> <morning run dir>      -> <run dir>/analysis.txt and analysis.json
"""
import collections
import datetime as dt
import json
import sys
from pathlib import Path

run, morning = Path(sys.argv[1]), Path(sys.argv[2])
R = json.loads((run / "results.json").read_text(encoding="utf-8"))
M = json.loads((morning / "results.json").read_text(encoding="utf-8"))
REQ = [json.loads(line) for line in (run / "requests.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
units = {u["id"]: u for u in R["units"]}
munits = {u["id"]: u for u in M["units"]}
L, J = [], {}


def say(s=""):
    L.append(s)


def t(s):
    return dt.datetime.fromisoformat(s) if s else None


def fmt(v, nd=1):
    return "-" if v is None else (f"{v:,.{nd}f}" if isinstance(v, (int, float)) else str(v))


def windows(obj, out=None):
    """Every window summary (a dict with 'streams' and 'perRequestTokensPerSecondMedian') inside obj."""
    out = [] if out is None else out
    if isinstance(obj, dict):
        if "streams" in obj and "perRequestTokensPerSecondMedian" in obj:
            out.append(obj)
        for v in obj.values():
            windows(v, out)
    elif isinstance(obj, list):
        for v in obj:
            windows(v, out)
    return out


# ---------------------------------------------------------------- cost and timing
say(f"run {R['started']} -> {R['finished']}; left deployments: {R['left']['deployments'] or 'none'}")
say("\n== deployments: stage, minutes create->Succeeded, measured minutes, list-price USD (Succeeded->delete request | accepted->gone)")
tot_a = tot_b = 0.0
for u in R["units"]:
    acc, suc, dreq, gone = t(u.get("createAccepted")), t(u.get("succeededAt")), t(u.get("deleteRequested")), t(u.get("goneAt"))
    a = (dreq - suc).total_seconds() / 3600 * u["usdPerHour"] if suc and dreq else 0.0
    bb = (gone - acc).total_seconds() / 3600 * u["usdPerHour"] if acc and gone else None
    tot_a += a
    tot_b += bb or 0.0
    meas = (t(u.get("measuredAt")) - t(u.get("measuringFrom"))).total_seconds() / 60 if u.get("measuredAt") and u.get("measuringFrom") else None
    say(f"  {u['deployment']}: {u.get('stage')} | {u.get('minutesToSucceeded')} min | first 200 {u.get('first200')} | measured "
        f"{fmt(meas)} min | {a:.2f} | {fmt(bb, 2)} | deleted {u.get('deleted')} {u.get('cause') or ''}")
say(f"  total list price: {tot_a:.2f} USD Succeeded->delete request; {tot_b:.2f} USD accepted->gone")
J["costUsd"] = {"succeededToDelete": round(tot_a, 2), "acceptedToGone": round(tot_b, 2)}

# ---------------------------------------------------------------- A: sampling
say("\n== A. sampling settings (Qwen3.8-27B v7; 600 tokens; tokens per second exclude the time to first token)")
say("   template | setting | one at a time: tok/s median (min-max) | 8 at once: tok/s per request median | first token s median "
    "| completion tokens median | finish reasons (single)")
J["sampling"] = {}
for uid, label in (("a-a100", "A100 + MTP 1"), ("a-h100", "H100, no MTP"), ("a-h200", "H200 + MTP 2")):
    res = (units.get(uid) or {}).get("results") or {}
    if not res:
        say(f"   {label}: no results ({(units.get(uid) or {}).get('stage')})")
        continue
    say(f"   {label}: parameters {res.get('params')}")
    base = None
    for name, s in (res.get("settings") or {}).items():
        one, eight = s["single"], s["eight"]
        base = base or one["tokensPerSecondMedian"]
        ratio = one["tokensPerSecondMedian"] / base if base and one["tokensPerSecondMedian"] else None
        say(f"   {label} | {name} | {fmt(one['tokensPerSecondMedian'])} ({fmt(one['tokensPerSecondMin'])}-{fmt(one['tokensPerSecondMax'])}) "
            f"[{one['answered']}/9] = {fmt(ratio, 2)}x greedy | {fmt(eight['tokensPerSecondMedian'])} [{eight['answered']}/16] | "
            f"{fmt(one['firstTokenSecondsMedian'], 2)} | {fmt(one['completionTokensMedian'], 0)} | {one['finishReasons']}")
        J["sampling"].setdefault(uid, {})[name] = {"single": one["tokensPerSecondMedian"], "eight": eight["tokensPerSecondMedian"],
                                                   "ratioToGreedy": round(ratio, 3) if ratio else None}
h100 = J["sampling"].get("a-h100", {})
for uid in ("a-a100", "a-h200"):
    s = J["sampling"].get(uid, {})
    for name in ("thinking", "nonthinking"):
        if s.get(name) and h100.get(name) and s[name]["ratioToGreedy"] and h100[name]["ratioToGreedy"]:
            say(f"   {uid} {name}: change from greedy {s[name]['ratioToGreedy']:.2f}x vs H100 (no MTP) {h100[name]['ratioToGreedy']:.2f}x "
                f"-> MTP-specific factor {s[name]['ratioToGreedy'] / h100[name]['ratioToGreedy']:.2f}")

# ---------------------------------------------------------------- arrival, over 90 s, JSON and tools
for uid, label in (("a-h100", "1 x H100"), ("b-tp2", "2 x H100 TP2")):
    a = ((units.get(uid) or {}).get("results") or {}).get("arrival")
    if not a:
        continue
    g = a["gapSeconds"]
    say(f"\n== long prompt arriving while 16 streams generate, {label}")
    say(f"   long prompts: {a['longPrompts']}")
    say(f"   gaps between chunks, outside a prefill: n {g['outside']['n']}, p50 {g['outside']['p50']}, p90 {g['outside']['p90']}, "
        f"p99 {g['outside']['p99']}, max {g['outside']['max']} s")
    say(f"   gaps between chunks, during a prefill:  n {g['during']['n']}, p50 {g['during']['p50']}, p90 {g['during']['p90']}, "
        f"p99 {g['during']['p99']}, max {g['during']['max']} s")
    say(f"   longest gap per request (median): {a['maxGapPerRequestMedian']}; requests overlapping a prefill "
        f"{a['requestsOverlappingPrefill']} of {a['backgroundRequests']}; tok/s median {a['tokensPerSecondMedian']}")
    J.setdefault("arrival", {})[uid] = a
o = ((units.get("a-h100") or {}).get("results") or {}).get("over90s")
if o:
    say("\n== an output past 90 s (1 x H100, reasoning off, counting to 3000)")
    say(f"   streamed (max_tokens 8000): {o['streamed']}")
    say(f"   not streamed (max_tokens 6000): {o['notStreamed']}")
    J["over90s"] = o
jt = ((units.get("a-h100") or {}).get("results") or {}).get("jsonTools")
if jt:
    say("\n== JSON schema and tool calls (1 x H100, reasoning off, 5 requests each)")
    for k, v in jt["summary"].items():
        say(f"   {k}: {v}")
    for r in jt["records"]["jsonSchema"][:2] + jt["records"]["tools"][:2]:
        say(f"   sample {r['tag']}: HTTP {r['http']} {r.get('text') or r.get('args')} {r.get('error') or ''}"[:300])
    J["jsonTools"] = jt["summary"]

# ---------------------------------------------------------------- B and C: load ladders
def ladder(res):
    return {w["streams"]: w for w in (res or {}).get("load") or []}


rows = [("morning 1 x H100 (10:27)", ladder(munits.get("t1-h100", {}).get("results"))),
        ("2 x H100 TP2", ladder((units.get("b-tp2") or {}).get("results"))),
        ("Qwen3.6-27B BF16, H200", ladder((units.get("c-bf16") or {}).get("results"))),
        ("Qwen3.6-27B-FP8, H200", ladder((units.get("c-fp8") or {}).get("results")))]
say("\n== B and C. closed-loop load, 60 s per level: per-request tok/s | all streams tok/s | first token median / p90 s | USD per million")
for label, lad in rows:
    cells = [f"{n}: {fmt(w['perRequestTokensPerSecondMedian'])} | {fmt(w['outputTokensPerSecondAllStreams'], 0)} | "
             f"{fmt(w['firstTokenSecondsMedian'], 2)}/{fmt(w['firstTokenSecondsP90'], 2)} | {fmt(w['usdPerMillionOutputTokens'], 2)} "
             f"[{w['answered']}/{w['requests']}{' ' + str(w['notAnswered']) if w['notAnswered'] else ''}]" for n, w in sorted(lad.items())]
    say(f"   {label}:")
    for c in cells:
        say(f"      {c}")
    J.setdefault("ladders", {})[label] = {n: {k: w[k] for k in ("perRequestTokensPerSecondMedian", "outputTokensPerSecondAllStreams",
                                                                 "firstTokenSecondsMedian", "firstTokenSecondsP90",
                                                                 "usdPerMillionOutputTokens", "answered", "requests")} for n, w in lad.items()}
t2 = [w for w in windows(munits.get("t2", {}).get("results")) if w.get("streams") == 32]
if t2:
    w = t2[0]
    say(f"   morning 1 x H100 x 2 instances, 32 streams: {fmt(w['perRequestTokensPerSecondMedian'])} per request, "
        f"{fmt(w['outputTokensPerSecondAllStreams'], 0)} all streams, {w['answered']}/{w['requests']} answered")
for uid, label in (("t1-h100", "morning 1 x H100"), ("b-tp2", "2 x H100 TP2"), ("c-bf16", "Qwen3.6 BF16"), ("c-fp8", "Qwen3.6 FP8")):
    res = (munits.get(uid) if uid == "t1-h100" else units.get(uid) or {}).get("results") or {}
    if not res:
        continue
    say(f"   {label}: prefix {[(p['promptTokens'], p['coldFirstTokenSeconds'], p['warmFirstTokenSecondsMedian']) for p in res.get('prefix') or []]}"
        f" | long input {[(x['promptTokens'], x['firstTokenSeconds'], x['http']) for x in res.get('longInput') or []]}")
    ro = res.get("reasoningOff") or []
    if ro:
        say(f"      reasoning off tok/s {[r.get('tokensPerSecond') for r in ro]}")

# ---------------------------------------------------------------- C: quality
gq = {uid: ((units.get(uid) or {}).get("results") or {}).get("gsm8k") for uid in ("c-bf16", "c-fp8")}
if any(gq.values()):
    say("\n== C. GSM8K, 50 questions, temperature 0, reasoning off, max_tokens 800")
    for uid, s in gq.items():
        say(f"   {uid}: {s}")
    by = collections.defaultdict(dict)
    for r in REQ:
        if r.get("unit") in ("c-bf16", "c-fp8") and str(r.get("tag", "")).startswith("gsm8k-"):
            by[r["tag"]][r["unit"]] = r
    both = [v for v in by.values() if len(v) == 2]
    same = sum(1 for v in both if v["c-bf16"]["answerSha256"] == v["c-fp8"]["answerSha256"])
    agree = sum(1 for v in both if v["c-bf16"]["correct"] == v["c-fp8"]["correct"])
    say(f"   identical answer text {same} of {len(both)}; same right/wrong verdict {agree} of {len(both)}")
    J["gsm8k"] = {"bf16": gq["c-bf16"], "fp8": gq["c-fp8"], "identicalAnswers": same, "sameVerdict": agree, "pairs": len(both)}

(run / "analysis.txt").write_text("\n".join(L) + "\n", encoding="utf-8")
(run / "analysis.json").write_text(json.dumps(J, ensure_ascii=False, indent=1), encoding="utf-8")
print("\n".join(L))
print("ANALYSIS=WRITTEN", run / "analysis.txt")
