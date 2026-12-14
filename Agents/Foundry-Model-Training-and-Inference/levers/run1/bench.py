"""Inference follow-up tests on Managed compute, 4 Dec 2026 (private harness; deploys, measures and deletes).

T1  the three single-GPU Qwen3.8-27B templates of the template comparison (A100 + MTP 1, H100, H200 + MTP 2):
    load (1/8/32/64/128 streams, closed loop, 60 s windows, unique prompts), prefix cache (8K and 32K token shared
    system prompt: cold, warm, always-cold control), long input (64K and 128K tokens), reasoning off.
T2  the H100 template with 2 instances: does a follow-up request with the same prefix reach the instance that cached it
    (idle and under load), multi-turn sessions, throughput with 32 streams.
T3  the LoRA template (2 x H100) with 2 adapters: one user per model, then 8/32 streams for base, one adapter and a mix.

  py -3.13 bench.py preflight <run dir>   no cost: sign-in, account, templates, quota, prices, names, adapters -> plan.json
  py -3.13 bench.py run <run dir>         billed: creates, measures, deletes every deployment of this harness
  py -3.13 bench.py status <run dir>
  py -3.13 bench.py stop <run dir>        deletes every adapter and deployment whose name starts with "inf-"
"""
from __future__ import annotations

import collections
import concurrent.futures as cf
import hashlib
import json
import os
import random
import statistics
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "infra"))  # the runs used byte-identical copies in lib/
import compare_templates as ct  # noqa: E402
import down  # noqa: E402
import foundry as f  # noqa: E402

SUBSCRIPTION = os.environ.get("LEVERS_SUBSCRIPTION", "")
RESOURCE_GROUP = os.environ.get("LEVERS_RESOURCE_GROUP", "")
ACCOUNT = os.environ.get("LEVERS_ACCOUNT", "")
MODEL = "qwen--qwen3.8-27b"
MODEL_VERSION = "7"  # the version both template comparisons ran
PREFIX = "inf-"
UNITS = [  # created in this order; the LoRA target first because it takes longest
    {"id": "t3", "deployment": "inf-t3-lora", "template": "qwen--qwen3-8-27b--lora-256k-nvidia-2xh100",
     "accelerator": "H100_80GB", "gpusPerInstance": 2, "instances": 1, "test": "lora"},
    {"id": "t2", "deployment": "inf-t2-h100x2", "template": "qwen--qwen3-8-27b--256k-nvidia-h100",
     "accelerator": "H100_80GB", "gpusPerInstance": 1, "instances": 2, "test": "routing"},
    {"id": "t1-a100", "deployment": "inf-t1-a100", "template": "qwen--qwen3-8-27b--256k-nvidia-a100",
     "accelerator": "A100_80GB", "gpusPerInstance": 1, "instances": 1, "test": "load"},
    {"id": "t1-h100", "deployment": "inf-t1-h100", "template": "qwen--qwen3-8-27b--256k-nvidia-h100",
     "accelerator": "H100_80GB", "gpusPerInstance": 1, "instances": 1, "test": "load"},
    {"id": "t1-h200", "deployment": "inf-t1-h200", "template": "qwen--qwen3-8-27b--256k-nvidia-h200",
     "accelerator": "H200_141GB", "gpusPerInstance": 1, "instances": 1, "test": "load"},
]
ADAPTER_NAMES = ("inf-t3-gsm8k", "inf-t3-bug")
MAX_TOKENS = 600
LEVELS = (1, 8, 32, 64, 128)
LORA_LEVELS = ((8, "base"), (8, "adapter"), (8, "mixed"), (32, "base"), (32, "adapter"), (32, "mixed"), (64, "mixed"))
WINDOW_SECONDS = 60
PREFIX_TOKENS = (8000, 32000)
LONG_TOKENS = (64000, 128000)
ROUTING_PREFIXES, ROUTING_ROUNDS, ROUTING_TOKENS, BACKGROUND_STREAMS = 25, 3, 6000, 16
SESSIONS, TURNS = 8, 4
PROVISION_MINUTES, READY_MINUTES, READY_MINUTES_LORA, ADAPTER_MINUTES = 40, 12, 25, 15
RUN_CAP_MINUTES = 105  # nothing is measured after this; whatever is left is deleted
REASONING_OFF = {"reasoning_effort": "none"}
WORDS = ("account address agent answer apple area argument bank basket battery bridge budget cable camera capacity "
         "carbon castle center chapter cluster coast column comfort contract copper cotton county credit crystal "
         "current cycle damage dealer degree design device diamond dinner doctor dragon driver eagle editor effect "
         "energy engine evening factor family farmer feature figure finance flight forest format fortune frame "
         "garden gateway glacier harbor harvest heater height history holiday island journal kernel kitchen ladder "
         "language laser layer leader letter library limit liquid lizard machine magnet manager market meadow memory "
         "method metric minute mirror model motor mountain museum network number ocean office orbit orchard output "
         "packet paper parade pattern pencil pepper planet pocket policy portal powder prairie printer profile "
         "project pulse puzzle quarter rabbit radio record region report river rocket router saddle salmon sample "
         "school screen season sensor server shadow signal silver socket soldier spirit spring station stream summer "
         "sunset switch system tablet teacher temple thunder ticket timber token tower tractor trail tunnel turtle "
         "valley vector velvet village violin volume wagon wallet window winter wizard yellow zebra").split()

_lock = threading.Lock()
_token_lock = threading.Lock()


def log(message: str) -> None:
    with _lock:
        f.log(message)


def ai_token() -> str:
    with _token_lock:  # one `az account get-access-token` at a time, not one per streaming thread
        return f.token(f.AI_AUDIENCE)


def document(seed: str, tokens: int) -> str:
    """Deterministic filler text of about `tokens` tokens; the seed comes first, so two seeds share no cached block."""
    rnd = random.Random(seed)
    parts, count, section = [f"Reference document {seed}."], 0, 0
    while count < tokens:
        section += 1
        words = [rnd.choice(WORDS) for _ in range(150)]
        parts.append(f"Section {section}. " + " ".join(words) + ".")
        count += 154
    return "\n".join(parts)


def unique_prompt(tag: str, i: int, seq: int) -> list[dict]:
    """One of the three comparison prompts behind a unique first line, so that no request reuses a cached prefix."""
    key = list(ct.PROMPTS)[(i + seq) % len(ct.PROMPTS)]
    nonce = hashlib.sha256(f"{tag}-{i}-{seq}-{time.time()}".encode()).hexdigest()[:12]
    return [{"role": "user", "content": f"[{nonce}] " + ct.PROMPTS[key]}]


# ---------------------------------------------------------------- one streamed request

def send(sol, model: str, messages: list[dict], max_tokens: int, tag: str, extra: dict | None = None,
         timeout: int = 420, keep_headers: bool = False) -> dict:
    body = {"model": model, "messages": messages, "temperature": 0, "max_tokens": max_tokens, "stream": True,
            "stream_options": {"include_usage": True}, **(extra or {})}
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(sol.chat_url, data=data, method="POST", headers={
        "Authorization": "Bearer " + ai_token(), "Content-Type": "application/json"})
    rec = {"model": model, "tag": tag, "sent": f.now(), "http": None, "requestBytes": len(data)}
    t0, first, usage, answer, reasoning, headers, served = time.time(), None, None, [], 0, {}, None
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            rec["http"], headers = resp.status, dict(resp.headers)
            for raw in resp:
                line = raw.decode("utf-8", "replace").strip()
                if not line.startswith("data:") or line == "data: [DONE]":
                    continue
                event = json.loads(line[5:])
                served = served or event.get("model")
                for choice in event.get("choices") or []:
                    delta = choice.get("delta") or {}
                    thought = delta.get("reasoning") or delta.get("reasoning_content")
                    if delta.get("content") or thought:
                        first = first or time.time()
                        answer.append(delta.get("content") or "")
                        reasoning += len(thought or "")
                    if choice.get("finish_reason"):
                        rec["finishReason"] = choice["finish_reason"]
                usage = event.get("usage") or usage
    except urllib.error.HTTPError as e:
        rec["http"], rec["error"], headers = e.code, e.read().decode("utf-8", "replace")[:600], dict(e.headers)
    except (OSError, ValueError) as e:
        rec["http"], rec["error"] = rec["http"] or 0, f"{type(e).__name__}: {e}"
    t1 = time.time()
    u = usage or {}
    tokens = u.get("completion_tokens")
    text = "".join(answer)
    rec.update({"t0": round(t0, 3), "tFirst": round(first, 3) if first else None, "tEnd": round(t1, 3),
                "firstTokenSeconds": round(first - t0, 3) if first else None, "totalSeconds": round(t1 - t0, 3),
                "promptTokens": u.get("prompt_tokens"), "cachedTokens": (u.get("prompt_tokens_details") or {}).get("cached_tokens"),
                "completionTokens": tokens,
                "tokensPerSecond": round((tokens - 1) / (t1 - first), 2) if tokens and first and t1 > first else None,
                "answerChars": len(text), "reasoningChars": reasoning, "servedModel": served,
                "answerSha256": hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]})
    if keep_headers:
        rec["headers"] = {k: str(v)[:200] for k, v in headers.items() if "cookie" not in k.lower()}
    return rec


class Writer:
    def __init__(self, path: Path):
        self.path = path

    def __call__(self, unit: str, rec: dict) -> dict:
        with _lock:
            with self.path.open("a", encoding="utf-8") as out:
                out.write(json.dumps({"unit": unit, **rec}, ensure_ascii=False) + "\n")
        return rec


# ---------------------------------------------------------------- summaries (offline-testable)

def median(values):
    values = [v for v in values if v is not None]
    return round(statistics.median(values), 2) if values else None


def quantile(values, q: float):
    values = sorted(v for v in values if v is not None)
    return round(values[min(len(values) - 1, int(q * len(values)))], 2) if values else None


def tokens_in_window(r: dict, start: float, end: float) -> float:
    """Output tokens of one request that arrived inside [start, end], assuming an even rate from first to last token."""
    a, b, n = r.get("tFirst"), r.get("tEnd"), r.get("completionTokens") or 0
    if not a or not b or not n:
        return 0.0
    if b <= a:
        return float(n) if start <= a <= end else 0.0
    return n * max(0.0, min(b, end) - max(a, start)) / (b - a)


def window_summary(recs: list[dict], start: float, end: float, streams: int, usd_per_hour: float | None) -> dict:
    ok = [r for r in recs if r.get("http") == 200 and r.get("completionTokens")]
    bad = collections.Counter(str(r.get("http")) for r in recs if r not in ok)
    total = sum(tokens_in_window(r, start, end) for r in ok)
    rate = total / (end - start) if end > start else 0.0
    return {"streams": streams, "requests": len(recs), "answered": len(ok), "notAnswered": dict(bad),
            "perRequestTokensPerSecondMedian": median(r.get("tokensPerSecond") for r in ok),
            "perRequestTokensPerSecondP10": quantile([r.get("tokensPerSecond") for r in ok], 0.1),
            "firstTokenSecondsMedian": median(r.get("firstTokenSeconds") for r in ok),
            "firstTokenSecondsP90": quantile([r.get("firstTokenSeconds") for r in ok], 0.9),
            "firstTokenSecondsMax": max((r["firstTokenSeconds"] for r in ok if r.get("firstTokenSeconds") is not None), default=None),
            "outputTokensPerSecondAllStreams": round(rate, 1),
            # list price per hour / output tokens per hour of all streams together
            "usdPerMillionOutputTokens": round(usd_per_hour / (rate * 3600) * 1e6, 2) if usd_per_hour and rate else None}


def hit(r: dict) -> bool | None:
    """A request reused a cached prefix when at least half of its prompt tokens were cached."""
    if r.get("http") != 200 or not r.get("promptTokens") or r.get("cachedTokens") is None:
        return None
    return r["cachedTokens"] >= 0.5 * r["promptTokens"]


def hit_summary(recs: list[dict]) -> dict:
    flags = [hit(r) for r in recs]
    known = [x for x in flags if x is not None]
    hits = [r for r, x in zip(recs, flags) if x]
    misses = [r for r, x in zip(recs, flags) if x is False]
    return {"requests": len(recs), "withCacheInfo": len(known), "hits": sum(known),
            "firstTokenSecondsHit": median(r.get("firstTokenSeconds") for r in hits),
            "firstTokenSecondsMiss": median(r.get("firstTokenSeconds") for r in misses),
            "cachedTokensMedianHit": median(r.get("cachedTokens") for r in hits),
            "promptTokensMedian": median(r.get("promptTokens") for r in recs)}


def header_candidates(recs: list[dict]) -> dict:
    """Response headers whose value takes only a few distinct values across many requests: candidates for an instance id."""
    values = collections.defaultdict(collections.Counter)
    for r in recs:
        for k, v in (r.get("headers") or {}).items():
            values[k.lower()][v] += 1
    n = len(recs)
    return {k: dict(c.most_common(6)) for k, c in values.items() if 1 < len(c) <= 8 and sum(c.values()) >= 0.8 * n}


# ---------------------------------------------------------------- load patterns

def window(sol, write, unit: str, model_for, streams: int, seconds: int, tag: str, prompt_for=unique_prompt,
           max_tokens: int = MAX_TOKENS, extra: dict | None = None, stop: threading.Event | None = None):
    """`streams` workers send back to back for `seconds` (or until `stop` is set); the last requests finish afterwards."""
    start = time.time()
    end = start + seconds

    def worker(i: int) -> list[dict]:
        out, seq = [], 0
        while time.time() < end and not (stop and stop.is_set()):
            seq += 1
            r = write(unit, send(sol, model_for(i), prompt_for(tag, i, seq), max_tokens, f"{tag}-w{i}-{seq}", extra))
            out.append(r)
            if r.get("http") != 200:
                time.sleep(2)
        return out

    with cf.ThreadPoolExecutor(streams) as pool:
        recs = [r for part in pool.map(worker, range(streams)) for r in part]
    return recs, start, (stop and stop.is_set() and time.time()) or end


def measure_load(sol, write, u: dict, deadline: float) -> dict:
    dep, out = u["deployment"], {}
    w = write(u["id"], send(sol, dep, [{"role": "user", "content": ct.PROMPTS["zh_explain"]}], MAX_TOKENS, "warmup"))
    log(f"{dep}: warm-up HTTP {w['http']}, {w['tokensPerSecond']} tokens per second")
    out["load"] = []
    for n in LEVELS:
        if time.time() > deadline:
            out["stoppedAt"] = f"load {n}"
            return out
        recs, a, b = window(sol, write, u["id"], lambda i: dep, n, WINDOW_SECONDS, f"load{n}")
        s = window_summary(recs, a, b, n, u["usdPerHour"])
        out["load"].append(s)
        log(f"{dep}: {n} streams: {s['answered']} of {s['requests']} answered, {s['perRequestTokensPerSecondMedian']} tokens per second "
            f"per request, {s['outputTokensPerSecondAllStreams']} all streams, first token {s['firstTokenSecondsMedian']} s "
            f"(p90 {s['firstTokenSecondsP90']}), {s['usdPerMillionOutputTokens']} USD per million")
    out["prefix"] = []
    for size in PREFIX_TOKENS:
        if time.time() > deadline:
            out["stoppedAt"] = f"prefix {size}"
            return out
        seed = f"{dep}-{size}-{time.time():.0f}"
        shared = document(seed, size)
        recs = []
        for k in range(1, 5):  # request 1 is cold, 2-4 reuse the same system prompt
            recs.append(write(u["id"], send(sol, dep, [{"role": "system", "content": shared},
                                                       {"role": "user", "content": f"Question {k}: reply with one word."}],
                                            16, f"prefix{size}-shared-{k}", REASONING_OFF)))
        for k in range(1, 3):  # a fresh system prompt every time: always cold
            recs.append(write(u["id"], send(sol, dep, [{"role": "system", "content": document(f"{seed}-control-{k}", size)},
                                                       {"role": "user", "content": "Question 1: reply with one word."}],
                                            16, f"prefix{size}-control-{k}", REASONING_OFF)))
        cold, warm, control = recs[0], recs[1:4], recs[4:]
        s = {"targetTokens": size, "promptTokens": cold.get("promptTokens"),
             "coldFirstTokenSeconds": cold.get("firstTokenSeconds"), "coldCachedTokens": cold.get("cachedTokens"),
             "warmFirstTokenSecondsMedian": median(r.get("firstTokenSeconds") for r in warm),
             "warmCachedTokens": [r.get("cachedTokens") for r in warm],
             "controlFirstTokenSecondsMedian": median(r.get("firstTokenSeconds") for r in control),
             "controlCachedTokens": [r.get("cachedTokens") for r in control],
             "answered": sum(1 for r in recs if r.get("http") == 200)}
        out["prefix"].append(s)
        log(f"{dep}: shared prompt of {s['promptTokens']} tokens: first token cold {s['coldFirstTokenSeconds']} s, warm "
            f"{s['warmFirstTokenSecondsMedian']} s (cached {s['warmCachedTokens']}), control {s['controlFirstTokenSecondsMedian']} s")
    out["longInput"] = []
    for size in LONG_TOKENS:
        if time.time() > deadline:
            out["stoppedAt"] = f"long {size}"
            return out
        r = write(u["id"], send(sol, dep, [{"role": "system", "content": document(f"{dep}-long-{size}-{time.time():.0f}", size)},
                                           {"role": "user", "content": "Question 1: reply with one word."}],
                                16, f"long{size}", REASONING_OFF))
        out["longInput"].append({"targetTokens": size, "promptTokens": r.get("promptTokens"), "http": r.get("http"),
                                 "firstTokenSeconds": r.get("firstTokenSeconds"), "error": r.get("error")})
        log(f"{dep}: input of {r.get('promptTokens')} tokens: HTTP {r.get('http')}, first token after {r.get('firstTokenSeconds')} s")
    out["reasoningOff"] = []
    for key, text in ct.PROMPTS.items():
        if time.time() > deadline:
            out["stoppedAt"] = "reasoning off"
            return out
        r = write(u["id"], send(sol, dep, [{"role": "user", "content": text}], MAX_TOKENS, f"reasoningoff-{key}", REASONING_OFF))
        out["reasoningOff"].append({k: r.get(k) for k in ("tag", "http", "firstTokenSeconds", "completionTokens", "tokensPerSecond",
                                                          "answerChars", "reasoningChars", "finishReason", "answerSha256")})
        log(f"{dep}: reasoning off, {key}: {r.get('completionTokens')} tokens, {r.get('tokensPerSecond')} tokens per second, "
            f"reasoning characters {r.get('reasoningChars')}")
    return out


def probe_rounds(sol, write, unit: str, dep: str, tag: str, seed: str) -> list[dict]:
    """ROUTING_PREFIXES system prompts, each sent ROUTING_ROUNDS times; every round in a new random order, one at a time."""
    docs = [document(f"{seed}-{k}", ROUTING_TOKENS) for k in range(ROUTING_PREFIXES)]
    order, recs = list(range(ROUTING_PREFIXES)), []
    rnd = random.Random(seed)
    for rnd_no in range(1, ROUTING_ROUNDS + 1):
        rnd.shuffle(order)
        for k in order:
            r = send(sol, dep, [{"role": "system", "content": docs[k]}, {"role": "user", "content": f"Question {rnd_no}: reply with one word."}],
                     16, f"{tag}-p{k}-r{rnd_no}", REASONING_OFF, keep_headers=True)
            r.update({"prefix": k, "round": rnd_no})
            recs.append(write(unit, r))
    return recs


def background(sol, write, unit: str, dep: str, stop: threading.Event, tag: str) -> threading.Thread:
    t = threading.Thread(target=window, args=(sol, write, unit, lambda i: dep, BACKGROUND_STREAMS, 3600, tag),
                         kwargs={"stop": stop}, daemon=True)
    t.start()
    time.sleep(10)
    return t


def sessions(sol, write, unit: str, dep: str, seed: str) -> list[dict]:
    def one(c: int) -> list[dict]:
        msgs, out = [{"role": "system", "content": document(f"{seed}-s{c}", 3000)}], []
        for turn in range(1, TURNS + 1):
            msgs.append({"role": "user", "content": f"Turn {turn}: name one word from section {turn}."})
            r = send(sol, dep, msgs, 32, f"session{c}-t{turn}", REASONING_OFF, keep_headers=True)
            r.update({"session": c, "turn": turn})
            out.append(write(unit, r))
            msgs.append({"role": "assistant", "content": "word" if r.get("http") != 200 else (f"turn {turn} answer")})
        return out

    with cf.ThreadPoolExecutor(SESSIONS) as pool:
        return [r for part in pool.map(one, range(SESSIONS)) for r in part]


def measure_routing(sol, write, u: dict, deadline: float) -> dict:
    dep, out, seed = u["deployment"], {}, f"{u['deployment']}-{time.time():.0f}"
    for i in range(2):
        w = write(u["id"], send(sol, dep, [{"role": "user", "content": ct.PROMPTS["zh_explain"]}], MAX_TOKENS, f"warmup-{i}"))
        log(f"{dep}: warm-up {i + 1} HTTP {w['http']}")
    code, _, body = f.http("GET", sol.target_url(dep))
    out["deploymentRecord"] = {"http": code, "sku": (body or {}).get("sku") if isinstance(body, dict) else None,
                               "properties": {k: v for k, v in ((body or {}).get("properties") or {}).items()
                                              if k in ("totalAccelerators", "provisioningState", "acceleratorType", "instanceCount")}
                               if isinstance(body, dict) else None}
    code, rows = f.list_all(f"/subscriptions/{SUBSCRIPTION}/providers/Microsoft.CognitiveServices/locations/{sol.location}"
                            f"/managedComputeUsages?api-version={f.API_MANAGED_COMPUTE}")
    out["quotaRows"] = [{"name": (r.get("name") or {}).get("value"), "deployments": [d for d in r.get("deployments") or []
                                                                                    if dep in str(d.get("deploymentId"))]}
                        for r in rows if any(dep in str(d.get("deploymentId")) for d in r.get("deployments") or [])]
    log(f"{dep}: deployment record {out['deploymentRecord']}; quota rows {out['quotaRows']}")
    if time.time() > deadline:
        return out
    idle = probe_rounds(sol, write, u["id"], dep, "idle", seed + "-idle")
    out["idle"] = {f"round{n}": hit_summary([r for r in idle if r["round"] == n]) for n in range(1, ROUTING_ROUNDS + 1)}
    log(f"{dep}: idle, prefix reuse by round: {[v['hits'] for v in out['idle'].values()]} of {ROUTING_PREFIXES}")
    if time.time() > deadline:
        return out
    stop = threading.Event()
    bg = background(sol, write, u["id"], dep, stop, "bg-loaded")
    loaded = probe_rounds(sol, write, u["id"], dep, "loaded", seed + "-loaded")
    sess = sessions(sol, write, u["id"], dep, seed)
    stop.set()
    bg.join(timeout=400)
    out["loaded"] = {f"round{n}": hit_summary([r for r in loaded if r["round"] == n]) for n in range(1, ROUTING_ROUNDS + 1)}
    out["sessions"] = {f"turn{t}": hit_summary([r for r in sess if r["turn"] == t]) for t in range(1, TURNS + 1)}
    log(f"{dep}: under load ({BACKGROUND_STREAMS} streams), prefix reuse by round: {[v['hits'] for v in out['loaded'].values()]} "
        f"of {ROUTING_PREFIXES}; sessions, reuse by turn: {[v['hits'] for v in out['sessions'].values()]} of {SESSIONS}")
    out["headerCandidates"] = header_candidates(idle + loaded + sess)
    log(f"{dep}: headers with few distinct values: {list(out['headerCandidates'])}")
    if time.time() > deadline:
        return out
    recs, a, b = window(sol, write, u["id"], lambda i: dep, 32, WINDOW_SECONDS, "load32")
    out["load32"] = window_summary(recs, a, b, 32, u["usdPerHour"])
    log(f"{dep}: 32 streams on 2 instances: {out['load32']['outputTokensPerSecondAllStreams']} tokens per second all streams, "
        f"{out['load32']['perRequestTokensPerSecondMedian']} per request")
    return out


def measure_lora(sol, write, u: dict, adapters: list[str], deadline: float) -> dict:
    dep, out = u["deployment"], {}
    names = [dep, *adapters]
    for m in names:
        w = write(u["id"], send(sol, m, [{"role": "user", "content": ct.PROMPTS["zh_explain"]}], MAX_TOKENS, f"warmup-{m}"))
        log(f"{m}: warm-up HTTP {w['http']}, served model {w.get('servedModel')}")
    single = []
    for m in names:
        for key, text in ct.PROMPTS.items():
            single.append(write(u["id"], send(sol, m, [{"role": "user", "content": text}], MAX_TOKENS, f"single-{m}-{key}")))
    out["single"] = {m: {"tokensPerSecondMedian": median(r.get("tokensPerSecond") for r in single if r["model"] == m),
                         "firstTokenSecondsMedian": median(r.get("firstTokenSeconds") for r in single if r["model"] == m),
                         "answered": sum(1 for r in single if r["model"] == m and r.get("http") == 200),
                         "servedModels": sorted({str(r.get("servedModel")) for r in single if r["model"] == m})} for m in names}
    log(f"{dep}: one user: " + "; ".join(f"{m} {v['tokensPerSecondMedian']} tokens per second" for m, v in out["single"].items()))
    out["load"] = []
    for n, mix in LORA_LEVELS:
        if time.time() > deadline:
            out["stoppedAt"] = f"{n} {mix}"
            break
        model_for = {"base": lambda i: dep, "adapter": lambda i: adapters[0], "mixed": lambda i: names[i % len(names)]}[mix]
        recs, a, b = window(sol, write, u["id"], model_for, n, WINDOW_SECONDS, f"lora{n}-{mix}")
        s = {"mix": mix, **window_summary(recs, a, b, n, u["usdPerHour"]),
             "perModelTokensPerSecondMedian": {m: median(r.get("tokensPerSecond") for r in recs if r["model"] == m and r.get("http") == 200)
                                               for m in names if any(r["model"] == m for r in recs)}}
        out["load"].append(s)
        log(f"{dep}: {n} streams, {mix}: {s['answered']} of {s['requests']} answered, {s['perRequestTokensPerSecondMedian']} per request, "
            f"{s['outputTokensPerSecondAllStreams']} all streams, by model {s['perModelTokensPerSecondMedian']}")
    return out


# ---------------------------------------------------------------- deployments

def wait_state(url: str, minutes: float, cap_at: float, label: str) -> str:
    started, last = time.time(), None
    while True:
        code, _, body = f.http("GET", url)
        current = f.state_of(body) or f"HTTP {code}"
        if current != last:
            log(f"{label}: {current} ({(time.time() - started) / 60:.1f} min)")
            last = current
        if current in ("Succeeded", "Failed", "Canceled"):
            return current
        if time.time() - started > minutes * 60 or time.time() > cap_at:
            return "TIMEOUT " + current
        time.sleep(20)


def put(url: str, request: dict, label: str) -> tuple[int, object]:
    for _ in range(20):  # the account accepts one write at a time
        code, _, body = f.http("PUT", url, request)
        if code != 409:
            return code, body
        log(f"{label}: the account is busy with another operation (HTTP 409); retrying in 30 s")
        time.sleep(30)
    return code, body


def first_200(sol, model: str, minutes: float, cap_at: float) -> tuple[bool, str]:
    started = time.time()
    while True:
        code, reply, _ = f.chat(sol, model, [{"role": "user", "content": "Reply with the single word: ready"}], max_tokens=8, timeout=120)
        if code == 200:
            return True, f"{time.time() - started:.0f} s"
        if time.time() - started > minutes * 60 or time.time() > cap_at:
            return False, f"no HTTP 200 within {(time.time() - started) / 60:.1f} min; last HTTP {code} {f.brief(reply, 200)}"
        time.sleep(15)


def run_unit(sol, plan: dict, u: dict, write, cap_at: float, save) -> None:
    name, url, created, adapters_made = u["deployment"], sol.target_url(u["deployment"]), False, []
    try:
        model = plan["loraBaseModel"] if u["test"] == "lora" else plan["model"]
        request = {"sku": {"name": "GlobalManagedCompute", "capacity": u["instances"]},
                   "properties": {"model": model,
                                  "deploymentTemplate": f"azureml://registries/{ct.REGISTRY}/deploymenttemplates/{u['template']}/labels/latest",
                                  "acceleratorType": u["accelerator"], "versionUpgradeOption": "NoAutoUpgrade"}}
        u["createRequest"] = request
        code, body = put(url, request, name)
        if code not in (200, 201, 202):
            u.update(stage="CREATE_REJECTED", cause=f"HTTP {code} {f.brief(body, 600)}")
            log(f"{name}: create rejected: HTTP {code} {f.brief(body, 400)}")
            return
        created, t_create = True, time.time()
        u.update(stage="PROVISIONING", createAccepted=f.now())
        log(f"{name}: create accepted (HTTP {code}); {u['instances']} instance(s) x {u['gpusPerInstance']} x {u['accelerator']}, "
            f"{u['usdPerHour']} USD per hour at list price")
        save()
        state = wait_state(url, PROVISION_MINUTES, cap_at, name)
        if state != "Succeeded":
            u.update(stage="PROVISION_" + state.replace(" ", "_").upper())
            return
        u.update(stage="WAITING_FIRST_200", succeededAt=f.now(), minutesToSucceeded=round((time.time() - t_create) / 60, 1))
        save()
        ok, detail = first_200(sol, name, READY_MINUTES_LORA if u["test"] == "lora" else READY_MINUTES, cap_at)
        u["first200"] = detail
        if not ok:
            u.update(stage="NOT_READY", cause=detail)
            log(f"{name}: {detail}; deleted without a measurement")
            return
        log(f"{name}: first HTTP 200 after {detail}")
        adapters = []
        if u["test"] == "lora":
            for a_name, model_id in zip(ADAPTER_NAMES, plan["adapterModels"]):
                code, body = put(sol.adapter_url(a_name), {"properties": {"sourceModelId": model_id, "targetDeploymentName": name}}, a_name)
                if code not in (200, 201, 202):
                    u.update(stage="ADAPTER_REJECTED", cause=f"{a_name}: HTTP {code} {f.brief(body, 400)}")
                    return
                adapters_made.append(a_name)
                state = wait_state(sol.adapter_url(a_name), ADAPTER_MINUTES, cap_at, a_name)
                if state != "Succeeded":
                    u.update(stage="ADAPTER_" + state.replace(" ", "_").upper())
                    return
                ok, detail = first_200(sol, a_name, 10, cap_at)
                if not ok:
                    u.update(stage="ADAPTER_NOT_READY", cause=f"{a_name}: {detail}")
                    return
                adapters.append(a_name)
                log(f"{a_name}: Succeeded, first HTTP 200 after {detail}")
        u.update(stage="MEASURING", measuringFrom=f.now())
        save()
        deadline = cap_at - 5 * 60
        if u["test"] == "load":
            u["results"] = measure_load(sol, write, u, deadline)
        elif u["test"] == "routing":
            u["results"] = measure_routing(sol, write, u, deadline)
        else:
            u["results"] = measure_lora(sol, write, u, adapters, deadline)
        u.update(stage="MEASURED", measuredAt=f.now())
        log(f"{name}: measured")
    except Exception as e:  # noqa: BLE001  a failed measurement must not keep a billed deployment alive
        u.update(stage="ERROR", cause=f"{type(e).__name__}: {e}")
        log(f"{name}: error {type(e).__name__}: {e}")
    finally:
        for a_name in reversed(adapters_made):
            u.setdefault("adaptersDeleted", {})[a_name] = down.delete_and_wait(sol.adapter_url(a_name), f"adapter deployment {a_name}")
        if created:
            u["deleteRequested"] = f.now()
            save()
            u["deleted"] = down.delete_and_wait(url, f"managed compute deployment {name}")
            u["goneAt"] = f.now() if u["deleted"] else None
        else:
            u["deleted"] = True
        save()


# ---------------------------------------------------------------- commands

def solution():
    if not (SUBSCRIPTION and RESOURCE_GROUP and ACCOUNT):
        raise f.Stop("set LEVERS_SUBSCRIPTION, LEVERS_RESOURCE_GROUP and LEVERS_ACCOUNT to your Foundry account")
    f.use_subscription(SUBSCRIPTION)
    return ct.account_of(SUBSCRIPTION, RESOURCE_GROUP, ACCOUNT)


def ours(sol) -> tuple[list[str], list[str]]:
    code_a, adapters = f.list_all(sol.adapter_url())
    code_d, deps = f.list_all(sol.target_url(collection=True))
    return ([a["name"] for a in adapters if a["name"].startswith(PREFIX)] if code_a == 200 else ["<list failed>"],
            [d["name"] for d in deps if d["name"].startswith(PREFIX)] if code_d == 200 else ["<list failed>"])


def cmd_preflight(run_dir: Path) -> int:
    f._log_file = run_dir / "preflight.log"
    sol = solution()
    plan = {"read": f.now(), "account": sol.account, "project": sol.project, "location": sol.location, "endpoint": sol.endpoint}
    models_url, assets_url = ct.registry()
    version, record = ct.model_record(models_url, MODEL, MODEL_VERSION)
    allowed = ct.template_names(record)
    plan["model"] = f"azureml://registries/{ct.REGISTRY}/models/{MODEL}/versions/{version}"
    plan["templates"] = {}
    for u in UNITS:
        rec = ct.template_record(assets_url, u["template"])
        plan["templates"][u["template"]] = {"modified": rec.get("modifiedTime"), "version": rec.get("version"),
                                            "allowedForVersion7": u["template"] in allowed,
                                            "env": rec.get("environmentVariables"), "requestSettings": rec.get("requestSettings"),
                                            "facts": ct.template_facts(rec)}
    need = collections.Counter()
    for u in UNITS:
        need[u["accelerator"]] += u["gpusPerInstance"] * u["instances"]
    plan["quota"], plan["prices"] = {}, {}
    for acc, n in need.items():
        q = f.quota(SUBSCRIPTION, sol.location, acc)
        plan["quota"][acc] = {"used": q[0] if q else None, "limit": q[1] if q else None, "needed": n,
                              "fits": bool(q and q[1] - q[0] >= n)}
        plan["prices"][acc] = f.list_price(f"Mngd {acc} Gl")
    for u in UNITS:
        u["usdPerHour"] = round(plan["prices"][u["accelerator"]] * u["gpusPerInstance"] * u["instances"], 2)
    plan["usdPerHourAll"] = round(sum(u["usdPerHour"] for u in UNITS), 2)
    plan["namesTaken"] = {}
    for n in [u["deployment"] for u in UNITS]:
        code, _, body = f.http("GET", sol.target_url(n))
        if code != 404:
            plan["namesTaken"][n] = f.state_of(body) or f"HTTP {code}"
    for n in ADAPTER_NAMES:
        code, _, body = f.http("GET", sol.adapter_url(n))
        if code != 404:
            plan["namesTaken"][n] = f.state_of(body) or f"HTTP {code}"
    code_d, deps = f.list_all(sol.target_url(collection=True))
    code_a, ads = f.list_all(sol.adapter_url())
    plan["accountDeployments"] = {"managedCompute": [d["name"] for d in deps], "adapters": [a["name"] for a in ads],
                                  "http": [code_d, code_a]}
    models = f.project_models(sol)
    jobs = f.list_jobs(sol)
    code, _, files = f.http("GET", sol.openai + "/files?purpose=fine-tune&limit=1000", audience=f.AI_AUDIENCE)
    filenames = {x["id"]: x.get("filename") for x in (files or {}).get("data", [])} if code == 200 else {}
    by_id = {m.get("id"): m for m in models if m.get("weightType") == "LoRA"}
    candidates = []
    for job in jobs:
        src = f.source_model_id(job)
        m = by_id.get(src)
        if job.get("status") == "succeeded" and m:
            candidates.append({"job": job["id"], "name": job.get("display_name") or job.get("suffix"), "created": job.get("created_at"),
                               "trainingFile": filenames.get(job.get("training_file"), job.get("training_file")),
                               "model": src, "baseModel": (m.get("derivedModelInformation") or {}).get("baseModel")})
    plan["adapterCandidates"] = sorted(candidates, key=lambda c: c["created"] or 0, reverse=True)
    pick = []
    for word in ("gsm8k", "bug"):
        c = next((c for c in plan["adapterCandidates"] if word in str(c["trainingFile"]).lower()), None)
        if c:
            pick.append(c)
    bases = {c["baseModel"] for c in pick}
    plan["adapterModels"] = [c["model"] for c in pick]
    plan["adapterPick"] = pick
    plan["loraBaseModel"] = bases.pop() if len(bases) == 1 else None
    plan["documentChars"] = {n: len(document("calibration", n)) for n in (*PREFIX_TOKENS, *LONG_TOKENS, ROUTING_TOKENS)}
    f.token(f.AI_AUDIENCE)
    problems = [f"quota {a}" for a, q in plan["quota"].items() if not q["fits"]]
    problems += [f"name taken {n}" for n in plan["namesTaken"]]
    problems += [f"template not allowed {t}" for t, v in plan["templates"].items() if not v["allowedForVersion7"] and "lora" not in t]
    if len(plan["adapterModels"]) != 2 or not plan["loraBaseModel"]:
        problems.append("two adapters with one base model not found")
    plan["units"] = UNITS
    plan["problems"] = problems
    plan["status"] = "PASS" if not problems else "FAIL"
    (run_dir / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"preflight {plan['status']}: {problems or 'no problems'}; {plan['usdPerHourAll']} USD per hour while all exist")
    for u in UNITS:
        log(f"  {u['deployment']}: {u['template']}, {u['instances']} x {u['gpusPerInstance']} x {u['accelerator']}, {u['usdPerHour']} USD per hour")
    for c in pick:
        log(f"  adapter: {c['name']} <- {c['model'].split('/models/')[-1]} (training file {c['trainingFile']}, base {c['baseModel']})")
    log(f"  quota: {plan['quota']}; account deployments now: {plan['accountDeployments']}")
    return 0 if not problems else 1


def cmd_run(run_dir: Path) -> int:
    f._log_file = run_dir / "run.log"
    plan = json.loads((run_dir / "plan.json").read_text(encoding="utf-8"))
    if plan.get("status") != "PASS":
        raise f.Stop("plan.json is not PASS: run preflight first")
    sol = solution()
    a_left, d_left = ours(sol)
    if a_left or d_left:
        raise f.Stop(f"deployments of this harness already exist: {a_left + d_left}; run stop first")
    units = [dict(u) for u in plan["units"]]
    write = Writer(run_dir / "requests.jsonl")
    started = time.time()
    cap_at = started + RUN_CAP_MINUTES * 60
    state = {"started": f.now(), "capAt": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(cap_at)), "status": "RUNNING",
             "usdPerHourAll": plan["usdPerHourAll"]}

    def save() -> None:
        with _lock:
            (run_dir / "state.json").write_text(json.dumps({**state, "updated": f.now(),
                                                            "units": [{k: v for k, v in u.items() if k != "results"} for u in units]},
                                                           ensure_ascii=False, indent=1), encoding="utf-8")

    save()
    log(f"run started: {len(units)} deployments, {plan['usdPerHourAll']} USD per hour while all exist; each is deleted after its own "
        f"measurement; at {state['capAt']} everything left is deleted")
    threads = []
    for u in units:
        t = threading.Thread(target=run_unit, args=(sol, plan, u, write, cap_at, save), daemon=True)
        t.start()
        threads.append(t)
        time.sleep(20)
    try:
        while any(t.is_alive() for t in threads) and time.time() < cap_at + 30 * 60:
            time.sleep(15)
    finally:
        for u in units:
            if u.get("deleted") is not True:
                log(f"{u['deployment']}: still present at the end; deleting")
        a_left, d_left = ours(sol)
        for a in a_left:
            down.delete_and_wait(sol.adapter_url(a), f"adapter deployment {a}")
        for d in d_left:
            down.delete_and_wait(sol.target_url(d), f"managed compute deployment {d}")
        a_left, d_left = ours(sol)
        state.update(status="DONE", finished=f.now(), leftAdapters=a_left, leftDeployments=d_left)
        results = {"about": "inference follow-up tests on Managed compute (bench.py)", "plan": {k: plan[k] for k in (
            "account", "project", "location", "model", "loraBaseModel", "adapterModels", "prices")},
                   "started": state["started"], "finished": state["finished"], "units": units,
                   "left": {"adapters": a_left, "deployments": d_left}}
        (run_dir / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
        save()
        measured = [u["deployment"] for u in units if u.get("stage") == "MEASURED"]
        log(f"run finished: measured {len(measured)} of {len(units)} ({', '.join(measured) or 'none'}); "
            f"left: adapters {a_left or 'none'}, deployments {d_left or 'none'}")
    return 0 if len(measured) == len(units) and not a_left and not d_left else 1


def cmd_status(run_dir: Path) -> int:
    s = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
    print(f"status {s['status']}, started {s['started']}, cap {s['capAt']}, updated {s['updated']}")
    for u in s["units"]:
        print(f"  {u['deployment']}: {u.get('stage')} succeeded {u.get('succeededAt')} measuring {u.get('measuringFrom')} "
              f"delete {u.get('deleteRequested')} gone {u.get('goneAt')} {u.get('cause') or ''}")
    return 0


def cmd_stop(run_dir: Path) -> int:
    f._log_file = run_dir / "stop.log"
    sol = solution()
    a_left, d_left = ours(sol)
    log(f"stop: adapters {a_left or 'none'}, deployments {d_left or 'none'}")
    for a in a_left:
        down.delete_and_wait(sol.adapter_url(a), f"adapter deployment {a}")
    for d in d_left:
        down.delete_and_wait(sol.target_url(d), f"managed compute deployment {d}")
    a_left, d_left = ours(sol)
    receipt = {"time": f.now(), "leftAdapters": a_left, "leftDeployments": d_left,
               "status": "PASS" if not a_left and not d_left else "FAIL"}
    (run_dir / "stop-receipt.json").write_text(json.dumps(receipt, indent=1), encoding="utf-8")
    log(f"stop {receipt['status']}: left adapters {a_left or 'none'}, deployments {d_left or 'none'}")
    return 0 if receipt["status"] == "PASS" else 1


def main() -> int:
    command, run_dir = sys.argv[1], Path(sys.argv[2])
    run_dir.mkdir(parents=True, exist_ok=True)
    return {"preflight": cmd_preflight, "run": cmd_run, "status": cmd_status, "stop": cmd_stop}[command](run_dir)


if __name__ == "__main__":
    f.main_guard(main)
