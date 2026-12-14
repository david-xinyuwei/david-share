"""Tables from results.json, requests.jsonl and t2_key.jsonl of one bench.py run. Usage: py -3.13 analyze.py <run dir>"""
import collections
import datetime as dt
import json
import statistics
import sys
from pathlib import Path

import bench as b

run_dir = Path(sys.argv[1])
res = json.loads((run_dir / "results.json").read_text(encoding="utf-8"))
units = {u["id"]: u for u in res["units"]}
reqs = [json.loads(x) for x in (run_dir / "requests.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
key = [json.loads(x) for x in (run_dir / "t2_key.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()] \
    if (run_dir / "t2_key.jsonl").is_file() else []
lines, summary = [], {}


def ts(s):
    return dt.datetime.fromisoformat(s).timestamp() if s else None


def out(s=""):
    lines.append(s)


# ---- lifecycle and list-price cost
out("== deployments: minutes to Succeeded, first 200, billed interval (Succeeded -> delete request) and list-price cost")
total_billed, total_upper = 0.0, 0.0
for u in res["units"]:
    a, s, d, g = ts(u.get("createAccepted")), ts(u.get("succeededAt")), ts(u.get("deleteRequested")), ts(u.get("goneAt"))
    billed = (d - s) / 3600 * u["usdPerHour"] if s and d else 0.0
    upper = (g - a) / 3600 * u["usdPerHour"] if a and g else 0.0
    total_billed, total_upper = total_billed + billed, total_upper + upper
    out(f"{u['deployment']}: stage {u.get('stage')}; Succeeded after {u.get('minutesToSucceeded')} min; first 200 after {u.get('first200')}; "
        f"Succeeded -> delete request {round((d - s) / 60, 1) if s and d else None} min = {round(billed, 2)} USD; "
        f"accepted -> gone {round((g - a) / 60, 1) if a and g else None} min = {round(upper, 2)} USD; deleted {u.get('deleted')} "
        f"{u.get('adaptersDeleted') or ''} {u.get('cause') or ''}")
out(f"TOTAL list price: {round(total_billed, 2)} USD (Succeeded -> delete request), at most {round(total_upper, 2)} USD (accepted -> gone)")
out(f"left after the run: {res.get('left')}")
summary["cost"] = {"billedInterval": round(total_billed, 2), "upper": round(total_upper, 2)}

# ---- T1 load
t1 = [k for k in ("t1-a100", "t1-h100", "t1-h200") if k in units and units[k].get("results")]
out("\n== T1 load: streams | template | per-request tokens/s (median, p10) | all streams tokens/s | first token s (median, p90, max) | USD per million | answered of requests | not answered")
summary["load"] = {}
for k in t1:
    for s in units[k]["results"].get("load", []):
        out(f"{s['streams']:>4} | {k} | {s['perRequestTokensPerSecondMedian']}, {s['perRequestTokensPerSecondP10']} | {s['outputTokensPerSecondAllStreams']} | "
            f"{s['firstTokenSecondsMedian']}, {s['firstTokenSecondsP90']}, {s['firstTokenSecondsMax']} | {s['usdPerMillionOutputTokens']} | "
            f"{s['answered']} of {s['requests']} | {s['notAnswered'] or '-'}")
        summary["load"].setdefault(k, {})[s["streams"]] = s
out("\n== T1 prefix cache: template | target | prompt tokens | first token cold / warm median / control median (s) | cached warm | cached control")
for k in t1:
    for s in units[k]["results"].get("prefix", []):
        out(f"{k} | {s['targetTokens']} | {s['promptTokens']} | {s['coldFirstTokenSeconds']} / {s['warmFirstTokenSecondsMedian']} / "
            f"{s['controlFirstTokenSecondsMedian']} | {s['warmCachedTokens']} | {s['controlCachedTokens']} (cold request cached {s['coldCachedTokens']})")
out("\n== T1 long input: template | prompt tokens | HTTP | first token s")
for k in t1:
    for s in units[k]["results"].get("longInput", []):
        out(f"{k} | {s['promptTokens']} | {s['http']} | {s['firstTokenSeconds']} {s.get('error') or ''}")
out("\n== T1 reasoning off: template | prompt | tokens | tokens/s | answer chars | reasoning chars | finish | answer sha")
shas = collections.defaultdict(dict)
for k in t1:
    for s in units[k]["results"].get("reasoningOff", []):
        out(f"{k} | {s['tag']} | {s['completionTokens']} | {s['tokensPerSecond']} | {s['answerChars']} | {s['reasoningChars']} | {s['finishReason']} | {s['answerSha256']}")
        shas[s["tag"]][k] = s["answerSha256"]
for tag, by in shas.items():
    out(f"   {tag}: identical answer text on {len(set(by.values())) == 1 and len(by) > 1} ({len(set(by.values()))} distinct of {len(by)})")

# ---- T2 routing
if "t2" in units and units["t2"].get("results"):
    r2 = units["t2"]["results"]
    out("\n== T2 routing (2 instances x 1 H100): deployment record " + json.dumps(r2.get("deploymentRecord")))
    out("quota rows: " + json.dumps(r2.get("quotaRows")))
    for phase in ("idle", "loaded", "sessions"):
        for rnd, s in (r2.get(phase) or {}).items():
            out(f"{phase} {rnd}: {s['hits']} of {s['withCacheInfo']} reused a cached prefix (requests {s['requests']}); first token hit {s['firstTokenSecondsHit']} s, "
                f"miss {s['firstTokenSecondsMiss']} s; cached tokens (hit, median) {s['cachedTokensMedianHit']} of prompt {s['promptTokensMedian']}")
    if key:
        for n in range(1, b.ROUTING_ROUNDS + 1):
            s = b.hit_summary([r for r in key if r["round"] == n])
            out(f"loaded + prompt_cache_key round{n}: {s['hits']} of {s['withCacheInfo']} reused (requests {s['requests']}); first token hit "
                f"{s['firstTokenSecondsHit']} s, miss {s['firstTokenSecondsMiss']} s; HTTP {sorted({str(r['http']) for r in key if r['round'] == n})}")
        errs = [r.get("error") for r in key if r.get("http") != 200][:2]
        if errs:
            out(f"   prompt_cache_key errors: {errs}")
    out(f"header candidates: {json.dumps(r2.get('headerCandidates'))[:900]}")
    l32 = r2.get("load32")
    if l32:
        h = summary["load"].get("t1-h100", {}).get(32)
        out(f"32 streams on 2 instances: all streams {l32['outputTokensPerSecondAllStreams']} tokens/s, per request {l32['perRequestTokensPerSecondMedian']}, "
            f"first token {l32['firstTokenSecondsMedian']} s, {l32['usdPerMillionOutputTokens']} USD per million; one instance (T1 H100) at 32: "
            f"{h and h['outputTokensPerSecondAllStreams']} tokens/s, {h and h['usdPerMillionOutputTokens']} USD per million")
    bg = [r for r in reqs if r.get("unit") == "t2" and str(r.get("tag", "")).startswith("bg-loaded")]
    out(f"background load during the loaded phase: {len(bg)} requests, {sum(1 for r in bg if r.get('http') == 200)} answered, "
        f"per request {b.median(r.get('tokensPerSecond') for r in bg if r.get('http') == 200)} tokens/s")

# ---- T3 LoRA
if "t3" in units and units["t3"].get("results"):
    r3 = units["t3"]["results"]
    out("\n== T3 multi-LoRA (LoRA template, 2 x H100): one user")
    for m, s in (r3.get("single") or {}).items():
        out(f"{m}: {s['tokensPerSecondMedian']} tokens/s, first token {s['firstTokenSecondsMedian']} s, answered {s['answered']} of 3, served {s['servedModels']}")
    out("streams | mix | per-request tokens/s (median, p10) | all streams tokens/s | first token s (median, p90) | USD per million | answered | by model")
    for s in r3.get("load") or []:
        out(f"{s['streams']} | {s['mix']} | {s['perRequestTokensPerSecondMedian']}, {s['perRequestTokensPerSecondP10']} | {s['outputTokensPerSecondAllStreams']} | "
            f"{s['firstTokenSecondsMedian']}, {s['firstTokenSecondsP90']} | {s['usdPerMillionOutputTokens']} | {s['answered']} of {s['requests']} {s['notAnswered'] or ''} | "
            f"{s['perModelTokensPerSecondMedian']}")

errors = collections.Counter((r.get("unit"), r.get("http"), (r.get("error") or "")[:80]) for r in reqs if r.get("http") != 200)
out("\n== requests not answered (unit, HTTP, error start): " + json.dumps([[*k, v] for k, v in errors.most_common(12)], ensure_ascii=False))
out(f"requests recorded: {len(reqs)} (+ {len(key)} prompt_cache_key probes)")
(run_dir / "analysis.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
(run_dir / "analysis.json").write_text(json.dumps(summary, indent=1, default=str), encoding="utf-8")
print("\n".join(lines))
