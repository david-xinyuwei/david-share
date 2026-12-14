"""Plans A, B and C of 4 Dec 2026, approved before the run (private harness: deploys, measures, deletes).

A  Qwen3.8-27B v7 on the single-GPU templates A100 (MTP 1), H100 and H200 (MTP 2): three sampling settings, each
   9 requests one at a time and 2 rounds of 8 at once: temperature 0; the model card's thinking mode (temperature 1.0,
   top_p 0.95, top_k 20, min_p 0, presence_penalty 0); its non-thinking mode (temperature 0.7, top_p 0.8, top_k 20,
   min_p 0, presence_penalty 1.5, reasoning off). On the H100 also: a 100K-token prompt arriving while 16 streams
   generate; an output that runs past 90 s, streamed and not streamed; JSON-schema output and tool calls.
B  Qwen3.8-27B v7 on the 2 x H100 template (tensor parallel 2): bench.py's load measurement (1/8/32/64/128 streams,
   shared prefix, long input, reasoning off) and the long-prompt arrival test.
C  Qwen3.6-27B (BF16) and Qwen3.6-27B-FP8 on one H200 each: the same load measurement and 50 GSM8K questions.

Deletion (decided on 4 Dec 2026: delete only after every test is complete): a deployment is not deleted when its own measurement ends.
Every sub-test is checked (problems()); a missing or invalid one is rerun on the same deployment (RETRIES). Then the
deployment is held for a review window (REVIEW_MINUTES from the moment its own sub-tests are complete) so that the
results can be read and follow-up tests run on it; `hold` extends the window for every held deployment, `release`
ends it, the run cap ends it in any case. A deployment never waits for another one that is still being created.

  py -3.13 bench2.py selftest <run dir>    offline checks of the parsers and summaries
  py -3.13 bench2.py preflight <run dir>   no cost -> plan.json
  py -3.13 bench2.py run <run dir>         billed: creates, measures, holds, then deletes every deployment named abc-*
  py -3.13 bench2.py hold <run dir> <minutes>   keep held deployments at least that long from now
  py -3.13 bench2.py release <run dir>          delete held deployments now
  py -3.13 bench2.py status|stop <run dir>
"""
from __future__ import annotations

import collections
import concurrent.futures as cf
import hashlib
import json
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "run1"))
import bench as b  # noqa: E402  ../run1/bench.py, as it ran at 10:27; it puts infra/ on sys.path

ct, f, down = b.ct, b.f, b.down
b.PREFIX = "abc-"
b.RUN_CAP_MINUTES = 90
GSM8K = Path(__file__).resolve().parent / "data" / "gsm8k_chat_validation.jsonl"
Q38 = ("qwen--qwen3.8-27b", "7")
UNITS = [  # created in this order, 20 s apart; the H100 of plan A has the longest measurement
    {"id": "a-h100", "deployment": "abc-a-h100", "model": Q38, "template": "qwen--qwen3-8-27b--256k-nvidia-h100",
     "accelerator": "H100_80GB", "gpusPerInstance": 1, "instances": 1, "test": "sampling", "extras": True},
    {"id": "b-tp2", "deployment": "abc-b-h100tp2", "model": Q38, "template": "qwen--qwen3-8-27b--256k-nvidia-2xh100",
     "accelerator": "H100_80GB", "gpusPerInstance": 2, "instances": 1, "test": "tp2"},
    {"id": "c-bf16", "deployment": "abc-c-q36-bf16", "model": ("qwen--qwen3.6-27b", "6"),
     "template": "qwen--qwen3-6-27b--256k-nvidia-h200", "accelerator": "H200_141GB", "gpusPerInstance": 1, "instances": 1,
     "test": "quant"},
    {"id": "c-fp8", "deployment": "abc-c-q36-fp8", "model": ("qwen--qwen3.6-27b-fp8", "12"),
     "template": "qwen--qwen3-6-27b-fp8--256k-nvidia-h200", "accelerator": "H200_141GB", "gpusPerInstance": 1,
     "instances": 1, "test": "quant"},
    {"id": "a-a100", "deployment": "abc-a-a100", "model": Q38, "template": "qwen--qwen3-8-27b--256k-nvidia-a100",
     "accelerator": "A100_80GB", "gpusPerInstance": 1, "instances": 1, "test": "sampling"},
    {"id": "a-h200", "deployment": "abc-a-h200", "model": Q38, "template": "qwen--qwen3-8-27b--256k-nvidia-h200",
     "accelerator": "H200_141GB", "gpusPerInstance": 1, "instances": 1, "test": "sampling"},
]
SAMPLING = {  # Qwen3.8-27B model card (registry record, read 4 Dec 14:52)
    "greedy": {"temperature": 0},
    "thinking": {"temperature": 1.0, "top_p": 0.95, "top_k": 20, "min_p": 0.0, "presence_penalty": 0.0},
    "nonthinking": {"temperature": 0.7, "top_p": 0.8, "top_k": 20, "min_p": 0.0, "presence_penalty": 1.5,
                    "reasoning_effort": "none"},
}
OPTIONAL = ("top_k", "min_p")  # not OpenAI fields; dropped if the endpoint rejects them
ARRIVAL_STREAMS, ARRIVAL_TOKENS, ARRIVAL_BASELINE_S, ARRIVAL_GAP_S, ARRIVAL_LONGS = 16, 100000, 30, 20, 2
# reasoning on: 267.7 s / 12,000 tokens on an A100 on 4 Dec; counting to 3000 with reasoning off stopped after 103 tokens
OVER90_QUESTION = ("How many positive integers n <= 1,000,000 have the property that n and n+1 both have exactly four "
                   "positive divisors? Work it out carefully and give the exact count.")
RETRIES, REVIEW_MINUTES = 2, 10
COUNTRIES = ("France", "Japan", "Brazil", "Kenya", "Canada")
SCHEMA = {"type": "object", "additionalProperties": False,
          "required": ["country", "capital", "population_millions", "continent"],
          "properties": {"country": {"type": "string"}, "capital": {"type": "string"},
                         "population_millions": {"type": "number"},
                         "continent": {"type": "string", "enum": ["Africa", "Asia", "Europe", "North America",
                                                                  "South America", "Oceania"]}}}
TOOLS = [{"type": "function", "function": {
    "name": "get_weather", "description": "Current weather for a city",
    "parameters": {"type": "object", "required": ["city", "unit"],
                   "properties": {"city": {"type": "string"}, "unit": {"type": "string", "enum": ["celsius", "fahrenheit"]}}}}}]
TOOL_PROMPTS = ("What is the weather in Paris right now, in celsius?", "Is it cold in Toronto today? Answer in fahrenheit.",
                "Tell me the current temperature in Tokyo in celsius.", "How warm is it in Nairobi now, in celsius?",
                "I am flying to Chicago tonight. What is the weather there in fahrenheit?")
log = b.log


# ---------------------------------------------------------------- offline helpers (selftest covers them)

def numbers(text: str) -> list[float]:
    out = []
    for m in re.finditer(r"-?\d[\d,]*(?:\.\d+)?", text or ""):
        try:
            out.append(float(m.group(0).replace(",", "")))
        except ValueError:
            pass
    return out


def gold_of(answer: str) -> float | None:
    found = numbers(answer.split("####")[-1])
    return found[0] if found else None


def pred_of(text: str) -> float | None:
    found = numbers(text)
    return found[-1] if found else None


def schema_ok(obj) -> bool:
    if not isinstance(obj, dict) or set(obj) != set(SCHEMA["required"]):
        return False
    p = SCHEMA["properties"]
    return (isinstance(obj["country"], str) and isinstance(obj["capital"], str)
            and isinstance(obj["population_millions"], (int, float)) and obj["continent"] in p["continent"]["enum"])


def parse_json(text: str):
    t = (text or "").strip()
    if t.startswith("```"):
        t = t.strip("`").split("\n", 1)[-1] if "\n" in t else t
        t = t.rsplit("```", 1)[0] if "```" in t else t
    try:
        return json.loads(t)
    except ValueError:
        m = re.search(r"\{.*\}", t, re.S)
        try:
            return json.loads(m.group(0)) if m else None
        except ValueError:
            return None


def summary(recs: list[dict]) -> dict:
    ok = [r for r in recs if r.get("http") == 200 and r.get("completionTokens")]
    return {"requests": len(recs), "answered": len(ok),
            "notAnswered": dict(collections.Counter(str(r.get("http")) for r in recs if r not in ok)),
            "tokensPerSecondMedian": b.median(r.get("tokensPerSecond") for r in ok),
            "tokensPerSecondP10": b.quantile([r.get("tokensPerSecond") for r in ok], 0.1),
            "tokensPerSecondMin": min((r["tokensPerSecond"] for r in ok if r.get("tokensPerSecond")), default=None),
            "tokensPerSecondMax": max((r["tokensPerSecond"] for r in ok if r.get("tokensPerSecond")), default=None),
            "firstTokenSecondsMedian": b.median(r.get("firstTokenSeconds") for r in ok),
            "firstTokenSecondsMax": max((r["firstTokenSeconds"] for r in ok if r.get("firstTokenSeconds") is not None), default=None),
            "completionTokensMedian": b.median(r.get("completionTokens") for r in ok),
            "finishReasons": dict(collections.Counter(str(r.get("finishReason")) for r in ok)),
            "answerChars0": sum(1 for r in ok if not r.get("answerChars"))}


def arrival_summary(background: list[dict], longs: list[dict]) -> dict:
    """Gaps between streamed chunks of the background requests, split by whether the gap overlaps the time a long
    prompt was waiting for its first token (its prefill)."""
    spans = [(r["t0"], r.get("tFirst") or r.get("tEnd")) for r in longs if r.get("t0")]
    inside = lambda a, c: any(a < e and c > s for s, e in spans)  # noqa: E731
    gaps = {"during": [], "outside": []}
    max_gap_req = {"during": [], "outside": []}
    rate = {"during": [], "outside": []}
    for r in background:
        offs = r.get("chunkOffsets") or []
        if r.get("http") != 200 or len(offs) < 2:
            continue
        times = [r["t0"] + o for o in offs]
        worst = {"during": 0.0, "outside": 0.0}
        for a, c in zip(times, times[1:]):
            k = "during" if inside(a, c) else "outside"
            gaps[k].append(c - a)
            worst[k] = max(worst[k], c - a)
        touched = inside(times[0], times[-1])
        rate["during" if touched else "outside"].append(r.get("tokensPerSecond"))
        if touched:
            max_gap_req["during"].append(worst["during"])
        else:
            max_gap_req["outside"].append(worst["outside"])
    q = lambda v, p: b.quantile(v, p)  # noqa: E731
    return {"longPrompts": [{"promptTokens": r.get("promptTokens"), "http": r.get("http"),
                             "firstTokenSeconds": r.get("firstTokenSeconds"), "error": r.get("error")} for r in longs],
            "backgroundRequests": len(background),
            "gapSeconds": {k: {"n": len(v), "p50": q(v, 0.5), "p90": q(v, 0.9), "p99": q(v, 0.99),
                               "max": round(max(v), 2) if v else None} for k, v in gaps.items()},
            "maxGapPerRequestMedian": {k: b.median(v) for k, v in max_gap_req.items()},
            "requestsOverlappingPrefill": len(rate["during"]),
            "tokensPerSecondMedian": {k: b.median(v) for k, v in rate.items()}}


# ---------------------------------------------------------------- requests

def send_timed(sol, model: str, messages: list[dict], max_tokens: int, tag: str, extra: dict | None = None,
               timeout: int = 420) -> dict:
    """bench.send plus the arrival offset (s from t0) of every streamed chunk that carried text."""
    body = {"model": model, "messages": messages, "temperature": 0, "max_tokens": max_tokens, "stream": True,
            "stream_options": {"include_usage": True}, **(extra or {})}
    req = urllib.request.Request(sol.chat_url, data=json.dumps(body).encode("utf-8"), method="POST", headers={
        "Authorization": "Bearer " + b.ai_token(), "Content-Type": "application/json"})
    rec = {"model": model, "tag": tag, "sent": f.now(), "http": None}
    t0, first, usage, offs = time.time(), None, None, []
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            rec["http"] = resp.status
            for raw in resp:
                line = raw.decode("utf-8", "replace").strip()
                if not line.startswith("data:") or line == "data: [DONE]":
                    continue
                event = json.loads(line[5:])
                for choice in event.get("choices") or []:
                    delta = choice.get("delta") or {}
                    if delta.get("content") or delta.get("reasoning") or delta.get("reasoning_content"):
                        now = time.time()
                        first = first or now
                        offs.append(round(now - t0, 3))
                    if choice.get("finish_reason"):
                        rec["finishReason"] = choice["finish_reason"]
                usage = event.get("usage") or usage
    except urllib.error.HTTPError as e:
        rec["http"], rec["error"] = e.code, e.read().decode("utf-8", "replace")[:400]
    except (OSError, ValueError) as e:
        rec["http"], rec["error"] = rec["http"] or 0, f"{type(e).__name__}: {e}"
    t1 = time.time()
    tokens = (usage or {}).get("completion_tokens")
    rec.update({"t0": round(t0, 3), "tFirst": round(first, 3) if first else None, "tEnd": round(t1, 3),
                "firstTokenSeconds": round(first - t0, 3) if first else None, "totalSeconds": round(t1 - t0, 3),
                "completionTokens": tokens, "chunks": len(offs), "chunkOffsets": offs,
                "tokensPerSecond": round((tokens - 1) / (t1 - first), 2) if tokens and first and t1 > first else None})
    return rec


def post(sol, body: dict, timeout: int = 300) -> tuple[int, object, float]:
    t0 = time.time()
    code, _, reply = f.http("POST", sol.chat_url, body, audience=f.AI_AUDIENCE, timeout=timeout)
    return code, reply, round(time.time() - t0, 2)


def message_of(reply) -> dict:
    try:
        return reply["choices"][0]
    except (TypeError, KeyError, IndexError):
        return {}


# ---------------------------------------------------------------- measurements

def probe_params(sol, write, unit: str, dep: str) -> dict:
    full = {"temperature": 1.0, "top_p": 0.95, "top_k": 20, "min_p": 0.0, "presence_penalty": 0.0, **b.REASONING_OFF}
    r = write(unit, b.send(sol, dep, [{"role": "user", "content": "Reply with the single word: ready"}], 8, "params-full", full))
    if r.get("http") == 200:
        return {"accepted": "all", "dropped": []}
    lean = {k: v for k, v in full.items() if k not in OPTIONAL}
    r2 = write(unit, b.send(sol, dep, [{"role": "user", "content": "Reply with the single word: ready"}], 8, "params-lean", lean))
    return {"accepted": "without top_k/min_p" if r2.get("http") == 200 else "none", "dropped": list(OPTIONAL),
            "fullError": f"HTTP {r.get('http')} {str(r.get('error'))[:300]}", "leanHttp": r2.get("http")}


def sampling_setting(sol, write, u: dict, name: str, dropped: list) -> dict:
    dep, unit = u["deployment"], u["id"]
    extra = {k: v for k, v in SAMPLING[name].items() if k not in dropped}
    singles = [write(unit, b.send(sol, dep, b.unique_prompt(f"{dep}-{name}-s", 0, s), b.MAX_TOKENS, f"{name}-single-{s}", extra))
               for s in range(1, 10)]
    rounds = []
    for rnd in (1, 2):
        with cf.ThreadPoolExecutor(8) as pool:
            rounds += list(pool.map(lambda i, rnd=rnd: write(unit, b.send(
                sol, dep, b.unique_prompt(f"{dep}-{name}-r{rnd}", i, rnd), b.MAX_TOKENS, f"{name}-eight-r{rnd}-{i}", extra)), range(8)))
    s = {"extra": extra, "single": summary(singles), "eight": summary(rounds)}
    log(f"{dep}: {name}: one at a time {s['single']['tokensPerSecondMedian']} tokens per second "
        f"({s['single']['answered']}/9), eight at once {s['eight']['tokensPerSecondMedian']} per request "
        f"({s['eight']['answered']}/16), completion tokens {s['single']['completionTokensMedian']}")
    return s


def sampling(sol, write, u: dict, deadline: float) -> dict:
    dep, unit = u["deployment"], u["id"]
    w = write(unit, b.send(sol, dep, [{"role": "user", "content": ct.PROMPTS["zh_explain"]}], b.MAX_TOKENS, "warmup"))
    log(f"{dep}: warm-up HTTP {w['http']}, {w['tokensPerSecond']} tokens per second")
    out = {"params": probe_params(sol, write, unit, dep), "settings": {}}
    log(f"{dep}: sampling parameters accepted: {out['params']['accepted']}")
    for name in SAMPLING:
        if time.time() > deadline:
            out["stoppedAt"] = name
            break
        out["settings"][name] = sampling_setting(sol, write, u, name, out["params"]["dropped"])
    return out


def arrival(sol, write, unit: str, dep: str, deadline: float) -> dict:
    stop, background = threading.Event(), []

    def worker(i: int) -> None:
        seq = 0
        while not stop.is_set():
            seq += 1
            r = write(unit, send_timed(sol, dep, b.unique_prompt(f"{dep}-arrival", i, seq), b.MAX_TOKENS, f"arrival-bg-w{i}-{seq}"))
            background.append(r)
            if r.get("http") != 200:
                time.sleep(2)

    pool = cf.ThreadPoolExecutor(ARRIVAL_STREAMS)
    for i in range(ARRIVAL_STREAMS):
        pool.submit(worker, i)
    longs = []
    try:
        time.sleep(ARRIVAL_BASELINE_S)
        for k in range(ARRIVAL_LONGS):
            if time.time() > deadline:
                break
            doc = b.document(f"{dep}-arrival-long-{k}-{time.time():.0f}", ARRIVAL_TOKENS)
            r = write(unit, b.send(sol, dep, [{"role": "system", "content": doc},
                                              {"role": "user", "content": "Question 1: reply with one word."}],
                                   16, f"arrival-long-{k}", b.REASONING_OFF))
            longs.append(r)
            log(f"{dep}: long prompt {k + 1} of {r.get('promptTokens')} tokens under 16 streams: first token after "
                f"{r.get('firstTokenSeconds')} s (HTTP {r.get('http')})")
            time.sleep(ARRIVAL_GAP_S)
    finally:
        stop.set()
        pool.shutdown(wait=True)
    s = arrival_summary(background, longs)
    log(f"{dep}: gaps between chunks of the 16 streams: outside a long prefill p99 {s['gapSeconds']['outside']['p99']} s, "
        f"during p99 {s['gapSeconds']['during']['p99']} s, max {s['gapSeconds']['during']['max']} s; "
        f"{s['requestsOverlappingPrefill']} requests overlapped a prefill")
    return s


def over_90s(sol, write, unit: str, dep: str) -> dict:
    msgs = [{"role": "user", "content": OVER90_QUESTION}]

    def streamed() -> dict:
        r = write(unit, b.send(sol, dep, msgs, 12000, "over90-streamed", timeout=600))
        return {k: r.get(k) for k in ("http", "totalSeconds", "firstTokenSeconds", "completionTokens", "tokensPerSecond",
                                      "finishReason", "error")}

    def unstreamed() -> dict:
        code, reply, sec = post(sol, {"model": dep, "messages": msgs, "max_tokens": 8000, "temperature": 0}, 600)
        ch = message_of(reply)
        rec = {"tag": "over90-unstreamed", "http": code, "totalSeconds": sec, "finishReason": ch.get("finish_reason"),
               "completionTokens": ((reply or {}).get("usage") or {}).get("completion_tokens") if isinstance(reply, dict) else None,
               "error": None if code == 200 else f.brief(reply, 400)}
        write(unit, rec)
        return rec

    with cf.ThreadPoolExecutor(2) as pool:
        a, c = pool.submit(streamed), pool.submit(unstreamed)
        out = {"streamed": a.result(), "notStreamed": c.result()}
    log(f"{dep}: over 90 s: streamed HTTP {out['streamed']['http']} after {out['streamed']['totalSeconds']} s, "
        f"{out['streamed']['completionTokens']} tokens, finish {out['streamed']['finishReason']}; not streamed HTTP "
        f"{out['notStreamed']['http']} after {out['notStreamed']['totalSeconds']} s, finish {out['notStreamed']['finishReason']}")
    return out


def json_tools(sol, write, unit: str, dep: str) -> dict:
    out = {"jsonSchema": [], "plainJson": [], "tools": []}
    for c in COUNTRIES:
        msgs = [{"role": "user", "content": f"Give the country, capital, population in millions and continent of {c} as one JSON object "
                                            "with the keys country, capital, population_millions and continent."}]
        for label, extra in (("jsonSchema", {"response_format": {"type": "json_schema", "json_schema": {
                "name": "country_facts", "schema": SCHEMA, "strict": True}}}), ("plainJson", {})):
            code, reply, sec = post(sol, {"model": dep, "messages": msgs, "max_tokens": 300, "temperature": 0,
                                          **b.REASONING_OFF, **extra}, 180)
            ch = message_of(reply)
            text = (ch.get("message") or {}).get("content") or ""
            obj = parse_json(text)
            rec = {"tag": f"{label}-{c}", "http": code, "seconds": sec, "finishReason": ch.get("finish_reason"),
                   "parsed": obj is not None, "schemaOk": schema_ok(obj), "text": text[:300],
                   "error": None if code == 200 else f.brief(reply, 300)}
            out[label].append(write(unit, rec))
    for p in TOOL_PROMPTS:
        code, reply, sec = post(sol, {"model": dep, "messages": [{"role": "user", "content": p}], "max_tokens": 300,
                                      "temperature": 0, "tools": TOOLS, "tool_choice": "auto", **b.REASONING_OFF}, 180)
        ch = message_of(reply)
        calls = (ch.get("message") or {}).get("tool_calls") or []
        args = [parse_json((c.get("function") or {}).get("arguments") or "") for c in calls]
        rec = {"tag": "tools", "prompt": p, "http": code, "seconds": sec, "finishReason": ch.get("finish_reason"),
               "toolCalls": len(calls), "names": [(c.get("function") or {}).get("name") for c in calls],
               "argsOk": bool(args) and all(isinstance(a, dict) and a.get("city") and a.get("unit") in ("celsius", "fahrenheit") for a in args),
               "args": args, "error": None if code == 200 else f.brief(reply, 300)}
        out["tools"].append(write(unit, rec))
    s = {k: {"requests": len(v), "http200": sum(1 for r in v if r["http"] == 200),
             "schemaOk": sum(1 for r in v if r.get("schemaOk")), "argsOk": sum(1 for r in v if r.get("argsOk")),
             "secondsMedian": b.median(r["seconds"] for r in v)} for k, v in out.items()}
    log(f"{dep}: JSON schema {s['jsonSchema']['schemaOk']}/5 valid ({s['jsonSchema']['secondsMedian']} s), plain JSON "
        f"{s['plainJson']['schemaOk']}/5 ({s['plainJson']['secondsMedian']} s), tool calls {s['tools']['argsOk']}/5 "
        f"({s['tools']['secondsMedian']} s)")
    return {"summary": s, "records": out}


def gsm8k(sol, write, u: dict) -> dict:
    rows = [json.loads(line) for line in GSM8K.read_text(encoding="utf-8").splitlines() if line.strip()]

    def one(k: int) -> dict:
        msgs = [m for m in rows[k]["messages"] if m["role"] != "assistant"]
        gold = gold_of(rows[k]["messages"][-1]["content"])
        code, reply, sec = post(sol, {"model": u["deployment"], "messages": msgs, "max_tokens": 800, "temperature": 0,
                                      **b.REASONING_OFF}, 300)
        ch = message_of(reply)
        text = (ch.get("message") or {}).get("content") or ""
        pred = pred_of(text)
        rec = {"tag": f"gsm8k-{k:02d}", "http": code, "seconds": sec, "gold": gold, "pred": pred,
               "correct": gold is not None and pred is not None and abs(gold - pred) < 1e-6,
               "finishReason": ch.get("finish_reason"),
               "completionTokens": ((reply or {}).get("usage") or {}).get("completion_tokens") if isinstance(reply, dict) else None,
               "answerSha256": hashlib.sha256(text.encode("utf-8")).hexdigest()[:16], "answerTail": text[-200:]}
        return write(u["id"], rec)

    with cf.ThreadPoolExecutor(8) as pool:
        recs = list(pool.map(one, range(len(rows))))
    s = {"questions": len(rows), "answered": sum(1 for r in recs if r["http"] == 200),
         "correct": sum(1 for r in recs if r["correct"]), "finishLength": sum(1 for r in recs if r["finishReason"] == "length"),
         "completionTokensMedian": b.median(r["completionTokens"] for r in recs)}
    log(f"{u['deployment']}: GSM8K {s['correct']}/{s['questions']} correct, {s['answered']} answered, "
        f"{s['finishLength']} cut by max_tokens")
    return s


# ---------------------------------------------------------------- complete before delete

def measure_all(sol, write, u: dict, deadline: float) -> None:
    """First pass over every sub-test of the unit; a sub-test that raises is recorded and left to problems() and redo()."""
    res, dep, uid = {}, u["deployment"], u["id"]
    u["results"] = res
    steps = [("sampling", lambda: res.update(sampling(sol, write, u, deadline)))] if u["test"] == "sampling" else \
        [("load", lambda: res.update(b.measure_load(sol, write, u, deadline)))]
    if u["test"] == "tp2" or u.get("extras"):
        steps.append(("arrival", lambda: res.__setitem__("arrival", arrival(sol, write, uid, dep, deadline))))
    if u.get("extras"):
        steps.append(("over90s", lambda: res.__setitem__("over90s", over_90s(sol, write, uid, dep))))
        steps.append(("jsonTools", lambda: res.__setitem__("jsonTools", json_tools(sol, write, uid, dep))))
    if u["test"] == "quant":
        steps.append(("gsm8k", lambda: res.__setitem__("gsm8k", gsm8k(sol, write, u))))
    for key, step in steps:
        try:
            step()
        except Exception as e:  # noqa: BLE001
            u.setdefault("errors", []).append(f"{key}: {type(e).__name__}: {e}")
            log(f"{dep}: {key} failed: {type(e).__name__}: {e}")


def ran_past_90(x: dict | None) -> bool:
    """The request ran 90 s or more, or was cut (an HTTP error or a broken stream): either way it answers the question."""
    return bool(x) and ((x.get("totalSeconds") or 0) >= 90 or x.get("http") != 200 or bool(x.get("error")))


def problems(u: dict) -> list[str]:
    """Sub-tests whose result is missing or does not show what the test is for."""
    r, out = u.get("results") or {}, []
    if u["test"] == "sampling":
        for name in SAMPLING:
            s = (r.get("settings") or {}).get(name)
            if not s or s["single"]["answered"] < 9 or s["eight"]["answered"] < 16:
                out.append(f"sampling:{name}")
    else:
        load = r.get("load") or []
        if len(load) < len(b.LEVELS) or r.get("stoppedAt") or any(w["answered"] < 0.95 * w["requests"] for w in load):
            out.append("load")
    if u["test"] == "tp2" or u.get("extras"):
        a = r.get("arrival")
        if not a or not a["requestsOverlappingPrefill"] or any(x.get("http") != 200 for x in a["longPrompts"]):
            out.append("arrival")
    if u.get("extras"):
        o = r.get("over90s") or {}
        if not (ran_past_90(o.get("streamed")) and ran_past_90(o.get("notStreamed"))):
            out.append("over90s")
        j = r.get("jsonTools")
        if not j or any(v["http200"] < v["requests"] for v in j["summary"].values()):
            out.append("jsonTools")
    if u["test"] == "quant":
        g = r.get("gsm8k")
        if not g or g["answered"] < g["questions"]:
            out.append("gsm8k")
    return out


def redo(sol, write, u: dict, key: str, deadline: float) -> None:
    res, dep, uid = u["results"], u["deployment"], u["id"]
    if key.startswith("sampling:"):
        res["params"] = res.get("params") or probe_params(sol, write, uid, dep)
        res.setdefault("settings", {})[key.split(":", 1)[1]] = sampling_setting(sol, write, u, key.split(":", 1)[1], res["params"]["dropped"])
        res.pop("stoppedAt", None)
    elif key == "load":
        for k in ("load", "prefix", "longInput", "reasoningOff", "stoppedAt"):
            res.pop(k, None)
        res.update(b.measure_load(sol, write, u, deadline))
    elif key == "arrival":
        res["arrival"] = arrival(sol, write, uid, dep, deadline)
    elif key == "over90s":
        res["over90s"] = over_90s(sol, write, uid, dep)
    elif key == "jsonTools":
        res["jsonTools"] = json_tools(sol, write, uid, dep)
    elif key == "gsm8k":
        res["gsm8k"] = gsm8k(sol, write, u)


def review_over(run_dir: Path, u: dict, now: float | None = None) -> bool:
    """A held deployment may go once its review window is over and no `hold` is in force."""
    now = now or time.time()
    hold = run_dir / "HOLD_UNTIL"
    if hold.exists() and now < float(hold.read_text(encoding="utf-8").strip() or 0):
        return False
    return now - u.get("heldEpoch", now) > REVIEW_MINUTES * 60


# ---------------------------------------------------------------- lifecycle (bench.run_unit with a model per unit)

def run_unit(sol, plan: dict, u: dict, write, cap_at: float, save, release: threading.Event, run_dir: Path) -> None:
    name, url, created = u["deployment"], sol.target_url(u["deployment"]), False
    try:
        request = {"sku": {"name": "GlobalManagedCompute", "capacity": u["instances"]},
                   "properties": {"model": plan["models"][u["id"]],
                                  "deploymentTemplate": f"azureml://registries/{ct.REGISTRY}/deploymenttemplates/{u['template']}/labels/latest",
                                  "acceleratorType": u["accelerator"], "versionUpgradeOption": "NoAutoUpgrade"}}
        u["createRequest"] = request
        code, body = b.put(url, request, name)
        if code not in (200, 201, 202):
            u.update(stage="CREATE_REJECTED", cause=f"HTTP {code} {f.brief(body, 600)}")
            log(f"{name}: create rejected: HTTP {code} {f.brief(body, 400)}")
            return
        created, t_create = True, time.time()
        u.update(stage="PROVISIONING", createAccepted=f.now())
        log(f"{name}: create accepted (HTTP {code}); {u['instances']} x {u['gpusPerInstance']} x {u['accelerator']}, "
            f"{u['usdPerHour']} USD per hour at list price")
        save()
        state = b.wait_state(url, b.PROVISION_MINUTES, cap_at, name)
        if state != "Succeeded":
            u.update(stage="PROVISION_" + state.replace(" ", "_").upper())
            return
        u.update(stage="WAITING_FIRST_200", succeededAt=f.now(), minutesToSucceeded=round((time.time() - t_create) / 60, 1))
        save()
        ok, detail = b.first_200(sol, name, b.READY_MINUTES, cap_at)
        u["first200"] = detail
        if not ok:
            u.update(stage="NOT_READY", cause=detail)
            log(f"{name}: {detail}; deleted without a measurement")
            return
        log(f"{name}: first HTTP 200 after {detail}")
        u.update(stage="MEASURING", measuringFrom=f.now())
        save()
        deadline = cap_at - 5 * 60
        measure_all(sol, write, u, deadline)
        for attempt in range(1, RETRIES + 1):
            u["problems"] = problems(u)
            if not u["problems"] or time.time() > deadline:
                break
            log(f"{name}: rerunning on the same deployment (attempt {attempt}): {', '.join(u['problems'])}")
            for key in u["problems"]:
                try:
                    redo(sol, write, u, key, deadline)
                except Exception as e:  # noqa: BLE001
                    u.setdefault("errors", []).append(f"redo {key}: {type(e).__name__}: {e}")
        u["problems"] = problems(u)
        u.update(stage="HELD", measuredAt=f.now(), heldEpoch=time.time())
        save()
        log(f"{name}: measured, {'every sub-test valid' if not u['problems'] else 'still invalid: ' + ', '.join(u['problems'])}; "
            f"kept {REVIEW_MINUTES} min for review (`hold` / `release`)")
        while not release.wait(15) and time.time() < cap_at and not review_over(run_dir, u):
            pass
        u.update(stage="MEASURED", releasedAt=f.now())
    except Exception as e:  # noqa: BLE001  a failed measurement must not keep a billed deployment alive
        u.update(stage="ERROR", cause=f"{type(e).__name__}: {e}")
        log(f"{name}: error {type(e).__name__}: {e}")
    finally:
        if created:
            u["deleteRequested"] = f.now()
            save()
            u["deleted"] = down.delete_and_wait(url, f"managed compute deployment {name}")
            u["goneAt"] = f.now() if u["deleted"] else None
        else:
            u["deleted"] = True
        save()


# ---------------------------------------------------------------- commands

def cmd_selftest(run_dir: Path) -> int:
    assert gold_of(" 21 days.\n#### 2!!!") == 2.0 and gold_of("x #### 1,250") == 1250.0
    assert pred_of("So the answer is $1,234.50.") == 1234.5 and pred_of("no digits") is None
    assert schema_ok({"country": "France", "capital": "Paris", "population_millions": 68.2, "continent": "Europe"})
    assert not schema_ok({"country": "France", "capital": "Paris", "population_millions": "68", "continent": "Europe"})
    assert parse_json('```json\n{"a": 1}\n```') == {"a": 1} and parse_json("x {\"a\": 2} y") == {"a": 2}
    bg = [{"http": 200, "t0": 100.0, "chunkOffsets": [1.0, 1.1, 1.2, 4.2, 4.3], "tokensPerSecond": 30.0},
          {"http": 200, "t0": 200.0, "chunkOffsets": [0.5, 0.6, 0.7], "tokensPerSecond": 50.0}]
    s = arrival_summary(bg, [{"t0": 101.5, "tFirst": 104.0, "promptTokens": 1000, "http": 200, "firstTokenSeconds": 2.5}])
    assert s["gapSeconds"]["during"]["max"] == 3.0 and s["requestsOverlappingPrefill"] == 1, s
    assert summary([])["answered"] == 0
    u = {"test": "sampling", "extras": True, "results": {
        "settings": {n: {"single": {"answered": 9}, "eight": {"answered": 16}} for n in SAMPLING},
        "arrival": {"requestsOverlappingPrefill": 3, "longPrompts": [{"http": 200}]},
        "over90s": {"streamed": {"http": 200, "totalSeconds": 2.9}, "notStreamed": {"http": 200, "totalSeconds": 170.0}},
        "jsonTools": {"summary": {"tools": {"requests": 5, "http200": 5}}}}}
    assert problems(u) == ["over90s"], problems(u)
    u["results"]["over90s"]["streamed"] = {"http": 200, "totalSeconds": 89.0, "error": "IncompleteRead"}
    assert problems(u) == []
    del u["results"]["settings"]["thinking"]
    assert problems(u) == ["sampling:thinking"]
    assert problems({"test": "quant", "results": {"load": [], "gsm8k": {"answered": 50, "questions": 50}}}) == ["load"]
    run_dir.mkdir(parents=True, exist_ok=True)
    now = time.time()
    assert not review_over(run_dir, {"heldEpoch": now - 60}, now)
    assert review_over(run_dir, {"heldEpoch": now - REVIEW_MINUTES * 60 - 1}, now)
    (run_dir / "HOLD_UNTIL").write_text(str(now + 300), encoding="utf-8")
    assert not review_over(run_dir, {"heldEpoch": now - REVIEW_MINUTES * 60 - 1}, now)
    (run_dir / "HOLD_UNTIL").unlink()
    assert len(UNITS) == 6 and all(u["deployment"].startswith(b.PREFIX) for u in UNITS)
    print("SELFTEST=PASS")
    return 0


def cmd_preflight(run_dir: Path) -> int:
    f._log_file = run_dir / "preflight.log"
    sol = b.solution()
    plan = {"read": f.now(), "account": sol.account, "project": sol.project, "location": sol.location, "endpoint": sol.endpoint,
            "approval": "approved before the run for plans A, B and C (estimates 7, 5 and 6 USD)"}
    models_url, assets_url = ct.registry()
    plan["models"], plan["templates"], problems = {}, {}, []
    for u in UNITS:
        name, version = u["model"]
        v, record = ct.model_record(models_url, name, version)
        plan["models"][u["id"]] = f"azureml://registries/{ct.REGISTRY}/models/{name}/versions/{v}"
        allowed = ct.template_names(record)
        rec = ct.template_record(assets_url, u["template"])
        plan["templates"][u["id"]] = {"template": u["template"], "allowed": u["template"] in allowed, "modified": rec.get("modifiedTime"),
                                      "version": rec.get("version"), "environmentId": rec.get("environmentId"),
                                      "env": rec.get("environmentVariables"), "requestSettings": rec.get("requestSettings")}
        if u["template"] not in allowed:
            problems.append(f"template not allowed for {name} v{v}: {u['template']}")
    need = collections.Counter()
    for u in UNITS:
        need[u["accelerator"]] += u["gpusPerInstance"] * u["instances"]
    plan["quota"], plan["prices"] = {}, {}
    for acc, n in need.items():
        q = f.quota(b.SUBSCRIPTION, sol.location, acc)
        plan["quota"][acc] = {"used": q[0] if q else None, "limit": q[1] if q else None, "needed": n, "fits": bool(q and q[1] - q[0] >= n)}
        plan["prices"][acc] = f.list_price(f"Mngd {acc} Gl")
        if not plan["quota"][acc]["fits"]:
            problems.append(f"quota {acc}: {plan['quota'][acc]}")
    for u in UNITS:
        u["usdPerHour"] = round(plan["prices"][u["accelerator"]] * u["gpusPerInstance"] * u["instances"], 2)
    plan["usdPerHourAll"] = round(sum(u["usdPerHour"] for u in UNITS), 2)
    plan["namesTaken"] = {}
    for u in UNITS:
        code, _, body = f.http("GET", sol.target_url(u["deployment"]))
        if code != 404:
            plan["namesTaken"][u["deployment"]] = f.state_of(body) or f"HTTP {code}"
            problems.append(f"name taken {u['deployment']}")
    code_d, deps = f.list_all(sol.target_url(collection=True))
    plan["accountDeployments"] = {"http": code_d, "managedCompute": [d["name"] for d in deps]}
    rows = [line for line in GSM8K.read_text(encoding="utf-8").splitlines() if line.strip()]
    plan["gsm8k"] = {"file": GSM8K.name, "rows": len(rows), "sha256": hashlib.sha256(GSM8K.read_bytes()).hexdigest(),
                     "goldParsed": sum(1 for line in rows if gold_of(json.loads(line)["messages"][-1]["content"]) is not None)}
    if plan["gsm8k"]["goldParsed"] != plan["gsm8k"]["rows"]:
        problems.append("GSM8K gold answers not all parsed")
    plan["documentChars"] = {n: len(b.document("calibration", n)) for n in (*b.PREFIX_TOKENS, *b.LONG_TOKENS, ARRIVAL_TOKENS)}
    f.token(f.AI_AUDIENCE)
    plan["units"], plan["problems"] = UNITS, problems
    plan["status"] = "PASS" if not problems else "FAIL"
    (run_dir / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"preflight {plan['status']}: {problems or 'no problems'}; {plan['usdPerHourAll']} USD per hour while all exist")
    for u in UNITS:
        log(f"  {u['deployment']}: {plan['models'][u['id']].split('/models/')[-1]} on {u['template']}, "
            f"{u['instances']} x {u['gpusPerInstance']} x {u['accelerator']}, {u['usdPerHour']} USD per hour")
    log(f"  quota: {plan['quota']}; account deployments now: {plan['accountDeployments']}; gsm8k {plan['gsm8k']}")
    return 0 if not problems else 1


def cmd_run(run_dir: Path) -> int:
    f._log_file = run_dir / "run.log"
    plan = json.loads((run_dir / "plan.json").read_text(encoding="utf-8"))
    if plan.get("status") != "PASS":
        raise f.Stop("plan.json is not PASS: run preflight first")
    sol = b.solution()
    a_left, d_left = b.ours(sol)
    if d_left:
        raise f.Stop(f"deployments of this harness already exist: {d_left}; run stop first")
    units = [dict(u) for u in plan["units"]]
    write = b.Writer(run_dir / "requests.jsonl")
    started = time.time()
    cap_at = started + b.RUN_CAP_MINUTES * 60
    state = {"started": f.now(), "capAt": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(cap_at)), "status": "RUNNING",
             "usdPerHourAll": plan["usdPerHourAll"]}

    def save() -> None:
        with b._lock:
            (run_dir / "state.json").write_text(json.dumps({**state, "updated": f.now(),
                                                            "units": [{k: v for k, v in u.items() if k != "results"} for u in units]},
                                                           ensure_ascii=False, indent=1), encoding="utf-8")

    save()
    log(f"run started: {len(units)} deployments, {plan['usdPerHourAll']} USD per hour while all exist; each is kept until its own "
        f"sub-tests are complete and valid, then {REVIEW_MINUTES} min for review; at {state['capAt']} everything left is deleted")
    release, threads = threading.Event(), []
    for u in units:
        t = threading.Thread(target=run_unit, args=(sol, plan, u, write, cap_at, save, release, run_dir), daemon=True)
        t.start()
        threads.append(t)
        time.sleep(20)
    measured = []
    try:
        while any(t.is_alive() for t in threads) and time.time() < cap_at + 30 * 60:
            if not release.is_set() and ((run_dir / "RELEASE").exists() or time.time() > cap_at):
                log(f"releasing every held deployment: {'release requested' if (run_dir / 'RELEASE').exists() else 'run cap reached'}")
                release.set()
            time.sleep(15)
    finally:
        release.set()
        for t in threads:
            t.join(timeout=45 * 60)
        a_left, d_left = b.ours(sol)
        for d in d_left:
            down.delete_and_wait(sol.target_url(d), f"managed compute deployment {d}")
        a_left, d_left = b.ours(sol)
        (run_dir / "completeness.json").write_text(json.dumps(
            {u["deployment"]: {"stage": u.get("stage"), "problems": u.get("problems"), "errors": u.get("errors")} for u in units},
            ensure_ascii=False, indent=1), encoding="utf-8")
        state.update(status="DONE", finished=f.now(), leftDeployments=d_left)
        results = {"about": "plans A, B and C of 4 Dec 2026 (bench2.py)",
                   "plan": {k: plan[k] for k in ("account", "project", "location", "models", "prices", "templates", "approval")},
                   "started": state["started"], "finished": state["finished"], "units": units, "left": {"deployments": d_left}}
        (run_dir / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
        save()
        measured = [u["deployment"] for u in units if u.get("stage") == "MEASURED"]
        log(f"run finished: measured {len(measured)} of {len(units)} ({', '.join(measured) or 'none'}); "
            f"left deployments: {d_left or 'none'}")
    return 0 if len(measured) == len(units) and not d_left else 1


def cmd_hold(run_dir: Path) -> int:
    minutes = float(sys.argv[3])
    (run_dir / "HOLD_UNTIL").write_text(str(time.time() + minutes * 60), encoding="utf-8")
    print(f"HOLD until {time.strftime('%H:%M:%S', time.localtime(time.time() + minutes * 60))} (run cap still applies)")
    return 0


def cmd_release(run_dir: Path) -> int:
    (run_dir / "RELEASE").write_text(f.now(), encoding="utf-8")
    print("RELEASE requested: held deployments are deleted within about 15 s")
    return 0


def main() -> int:
    command, run_dir = sys.argv[1], Path(sys.argv[2])
    run_dir.mkdir(parents=True, exist_ok=True)
    return {"selftest": cmd_selftest, "preflight": cmd_preflight, "run": cmd_run, "status": b.cmd_status,
            "stop": b.cmd_stop, "hold": cmd_hold, "release": cmd_release}[command](run_dir)


if __name__ == "__main__":
    f.main_guard(main)
