"""Offline. Tables of plans A, B and C of 4 Dec 2026 from the main run (bench2.py), the retry of the 90-second check
(over90.py) and the fallback run without H200 (bench2_fallback.py), next to the 4 Dec 10:27 run (bench.py).

  py -3.13 analyze3.py <base dir> <morning run dir>    base dir holds run/, run_over90/ and run_fallback/
  -> <base dir>/analysis.txt and analysis.json
"""
import collections
import datetime as dt
import json
import sys
from pathlib import Path

base, morning = Path(sys.argv[1]), Path(sys.argv[2])


def load(p):
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None


def lines(p):
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()] if p.is_file() else []


MAIN, FB, M = load(base / "run" / "results.json"), load(base / "run_fallback" / "results.json"), load(morning / "results.json")
O90 = load(base / "run_over90" / "state.json")
REQ = lines(base / "run" / "requests.jsonl") + lines(base / "run_fallback" / "requests.jsonl")
U = {u["id"]: u for r in (MAIN, FB) if r for u in r["units"]}
MU = {u["id"]: u for u in M["units"]}
L, J = [], {}
say = L.append


def t(s):
    return dt.datetime.fromisoformat(s) if s else None


def fmt(v, nd=1):
    return "-" if v is None else (f"{v:,.{nd}f}" if isinstance(v, (int, float)) else str(v))


def res(uid):
    return (U.get(uid) or {}).get("results") or {}


# ---------------------------------------------------------------- cost
say("== deployments: stage | min to Succeeded | measured min | list USD Succeeded->delete request | list USD accepted->gone")
tot_a = tot_b = 0.0
units = list(U.values()) + ([{"deployment": O90["deployment"], "usdPerHour": 3.95, **O90}] if O90 else [])
for u in units:
    acc, suc, dreq, gone = t(u.get("createAccepted")), t(u.get("succeededAt")), t(u.get("deleteRequested")), t(u.get("goneAt"))
    a = (dreq - suc).total_seconds() / 3600 * u["usdPerHour"] if suc and dreq else 0.0
    bb = (gone - acc).total_seconds() / 3600 * u["usdPerHour"] if acc and gone else None
    tot_a += a
    tot_b += bb or 0.0
    meas = ((t(u["measuredAt"]) - t(u["measuringFrom"])).total_seconds() / 60) if u.get("measuredAt") and u.get("measuringFrom") else None
    say(f"  {u['deployment']}: {u.get('stage')} | {u.get('minutesToSucceeded')} | {fmt(meas)} | {a:.2f} | {fmt(bb, 2)} | "
        f"deleted {u.get('deleted')} gone {u.get('goneAt')}")
say(f"  total list price {tot_a:.2f} USD (Succeeded->delete request), {tot_b:.2f} USD (accepted->gone, deployments that are gone)")
J["costUsd"] = {"succeededToDelete": round(tot_a, 2), "acceptedToGone": round(tot_b, 2)}

# ---------------------------------------------------------------- A sampling
say("\n== A. sampling (Qwen3.8-27B v7, 600 tokens, top_k/min_p rejected by the endpoint -> temperature, top_p, presence_penalty)")
say("   template | setting | 1 at a time tok/s median (min-max) | x greedy | 8 at once tok/s per request | x greedy | completion tokens")
J["sampling"] = {}
for uid, label in (("a-a100", "1xA100 MTP1"), ("a-h100", "1xH100 no MTP"), ("a-2xa100", "2xA100 TP2 MTP2"), ("a-h200", "1xH200 MTP2")):
    r = res(uid)
    if not r.get("settings"):
        say(f"   {label}: not measured ({(U.get(uid) or {}).get('stage')})")
        continue
    g1 = r["settings"]["greedy"]["single"]["tokensPerSecondMedian"]
    g8 = r["settings"]["greedy"]["eight"]["tokensPerSecondMedian"]
    for name, s in r["settings"].items():
        one, eight = s["single"], s["eight"]
        x1 = one["tokensPerSecondMedian"] / g1 if g1 and one["tokensPerSecondMedian"] else None
        x8 = eight["tokensPerSecondMedian"] / g8 if g8 and eight["tokensPerSecondMedian"] else None
        say(f"   {label} | {name} | {fmt(one['tokensPerSecondMedian'])} ({fmt(one['tokensPerSecondMin'])}-{fmt(one['tokensPerSecondMax'])}) "
            f"[{one['answered']}/9] | {fmt(x1, 3)} | {fmt(eight['tokensPerSecondMedian'])} [{eight['answered']}/16] | {fmt(x8, 3)} | "
            f"{fmt(one['completionTokensMedian'], 0)}")
        J["sampling"].setdefault(uid, {})[name] = {"single": one["tokensPerSecondMedian"], "eight": eight["tokensPerSecondMedian"],
                                                   "xGreedySingle": round(x1, 3) if x1 else None, "xGreedyEight": round(x8, 3) if x8 else None}
ctl = J["sampling"].get("a-h100", {})
for uid in ("a-a100", "a-2xa100", "a-h200"):
    s = J["sampling"].get(uid, {})
    for name in ("thinking", "nonthinking"):
        if s.get(name) and ctl.get(name):
            say(f"   MTP effect beyond the H100 control, {uid} {name}: one at a time {s[name]['xGreedySingle'] / ctl[name]['xGreedySingle']:.3f}, "
                f"eight at once {s[name]['xGreedyEight'] / ctl[name]['xGreedyEight']:.3f}")

# ---------------------------------------------------------------- arrival, 90 s, JSON/tools
for uid, label in (("a-h100", "1 x H100"), ("b-tp2", "2 x H100 TP2")):
    a = res(uid).get("arrival")
    if a:
        g = a["gapSeconds"]
        say(f"\n== long prompt (~105K tokens) arriving while 16 streams generate, {label}")
        say(f"   long prompts: {[(x['promptTokens'], x['firstTokenSeconds'], x['http']) for x in a['longPrompts']]}")
        for k in ("outside", "during"):
            say(f"   chunk gaps {k} a prefill: n {g[k]['n']}, p50 {g[k]['p50']}, p90 {g[k]['p90']}, p99 {g[k]['p99']}, max {g[k]['max']} s")
        say(f"   longest gap per request, median: {a['maxGapPerRequestMedian']}; requests overlapping a prefill {a['requestsOverlappingPrefill']} "
            f"of {a['backgroundRequests']}; tok/s median {a['tokensPerSecondMedian']}")
        J.setdefault("arrival", {})[uid] = a
say("\n== an output longer than 90 s (template requestTimeout PT1M30S)")
say(f"   attempt 1, 1 x H100, counting to 3000, reasoning off: {res('a-h100').get('over90s')}")
if O90:
    say(f"   attempt 2, 1 x A100, math question, reasoning on: {O90.get('results')}")
J["over90s"] = {"attempt1": res("a-h100").get("over90s"), "attempt2": (O90 or {}).get("results")}
jt = res("a-h100").get("jsonTools")
if jt:
    say("\n== JSON schema and tool calls (1 x H100, reasoning off)")
    for k, v in jt["summary"].items():
        say(f"   {k}: {v}")
    for r in jt["records"]["jsonSchema"][:1] + jt["records"]["plainJson"][:1] + jt["records"]["tools"][:1]:
        say(f"   sample {r['tag']}: {str(r.get('text') or r.get('args'))[:200]}")
    J["jsonTools"] = jt["summary"]


# ---------------------------------------------------------------- ladders
def ladder(r):
    return {w["streams"]: w for w in (r or {}).get("load") or []}


def windows(obj, out):
    if isinstance(obj, dict):
        if "streams" in obj and "perRequestTokensPerSecondMedian" in obj:
            out.append(obj)
        for v in obj.values():
            windows(v, out)
    elif isinstance(obj, list):
        for v in obj:
            windows(v, out)
    return out


say("\n== closed-loop load, 60 s per level: streams: tok/s per request | all streams | first token median/p90 s | USD per million [answered]")
rows = [("t1-h100", "Qwen3.8 1 x H100 (10:27)", MU.get("t1-h100", {}).get("results")), ("b-tp2", "Qwen3.8 2 x H100 TP2", res("b-tp2")),
        ("c-bf16-h100", "Qwen3.6 BF16 1 x H100", res("c-bf16-h100")), ("c-fp8-h100", "Qwen3.6 FP8 1 x H100", res("c-fp8-h100")),
        ("c-bf16-a100", "Qwen3.6 BF16 1 x A100", res("c-bf16-a100")), ("c-fp8-a100", "Qwen3.6 FP8 1 x A100", res("c-fp8-a100"))]
J["ladders"] = {}
for uid, label, r in rows:
    lad = ladder(r)
    if not lad:
        say(f"   {label}: not measured")
        continue
    say(f"   {label}:")
    for n, w in sorted(lad.items()):
        say(f"      {n}: {fmt(w['perRequestTokensPerSecondMedian'])} | {fmt(w['outputTokensPerSecondAllStreams'], 0)} | "
            f"{fmt(w['firstTokenSecondsMedian'], 2)}/{fmt(w['firstTokenSecondsP90'], 2)} | {fmt(w['usdPerMillionOutputTokens'], 2)} "
            f"[{w['answered']}/{w['requests']}{' ' + str(w['notAnswered']) if w['notAnswered'] else ''}]")
    J["ladders"][uid] = {n: {k: w[k] for k in ("perRequestTokensPerSecondMedian", "outputTokensPerSecondAllStreams", "firstTokenSecondsMedian",
                                              "firstTokenSecondsP90", "usdPerMillionOutputTokens", "answered", "requests")} for n, w in lad.items()}
    say(f"      prefix (prompt, cold, warm, control s): {[(p['promptTokens'], p['coldFirstTokenSeconds'], p['warmFirstTokenSecondsMedian'], p['controlFirstTokenSecondsMedian']) for p in (r or {}).get('prefix') or []]}")
    say(f"      long input (prompt, first token s, HTTP): {[(x['promptTokens'], x['firstTokenSeconds'], x['http']) for x in (r or {}).get('longInput') or []]}")
    say(f"      reasoning off tok/s: {[x.get('tokensPerSecond') for x in (r or {}).get('reasoningOff') or []]}")
t2 = windows(MU.get("t2", {}).get("results"), [])
for w in t2:
    if w.get("streams") == 32:
        say(f"   Qwen3.8 1 x H100 x 2 instances (10:27), 32 streams: {fmt(w['perRequestTokensPerSecondMedian'])} per request, "
            f"{fmt(w['outputTokensPerSecondAllStreams'], 0)} all streams [{w['answered']}/{w['requests']}]")
        J["ladders"]["t2-32"] = {k: w[k] for k in ("perRequestTokensPerSecondMedian", "outputTokensPerSecondAllStreams", "answered", "requests")}

# ---------------------------------------------------------------- GSM8K
say("\n== C. GSM8K, 50 questions, temperature 0, reasoning off, max_tokens 800")
J["gsm8k"] = {}
for gpu in ("h100", "a100"):
    a, c = f"c-bf16-{gpu}", f"c-fp8-{gpu}"
    sa, sc = res(a).get("gsm8k"), res(c).get("gsm8k")
    say(f"   {gpu}: BF16 {sa}; FP8 {sc}")
    by = collections.defaultdict(dict)
    for r in REQ:
        if r.get("unit") in (a, c) and str(r.get("tag", "")).startswith("gsm8k-"):
            by[r["tag"]][r["unit"]] = r
    both = [v for v in by.values() if len(v) == 2]
    same = sum(1 for v in both if v[a]["answerSha256"] == v[c]["answerSha256"])
    agree = sum(1 for v in both if v[a]["correct"] == v[c]["correct"])
    only = {a: sum(1 for v in both if v[a]["correct"] and not v[c]["correct"]), c: sum(1 for v in both if v[c]["correct"] and not v[a]["correct"])}
    say(f"   {gpu}: identical answer text {same} of {len(both)}; same verdict {agree}; right only with BF16 {only[a]}, only with FP8 {only[c]}")
    J["gsm8k"][gpu] = {"bf16": sa, "fp8": sc, "identical": same, "sameVerdict": agree, "pairs": len(both), "onlyBf16": only[a], "onlyFp8": only[c]}

(base / "analysis.txt").write_text("\n".join(L) + "\n", encoding="utf-8")
(base / "analysis.json").write_text(json.dumps(J, ensure_ascii=False, indent=1), encoding="utf-8")
print("\n".join(L))
print("ANALYSIS=WRITTEN", base / "analysis.txt")
