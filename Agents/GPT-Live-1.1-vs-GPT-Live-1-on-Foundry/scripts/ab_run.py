"""gpt-live-1 and gpt-live-1.1 side by side: the same input audio, sent to both models at the same moment.

Stages (README, steps 3 to 5), each writes <stage>.json and the raw events and audio of its sessions under
$GPTLIVE_OUT (default out/):
  canary               one English question to each model
  voices               every voice name and form, then a spoken answer in each non-English and new voice
  languages            two questions in 10 languages, --reps times
  stt                  transcribes the spoken answers of the languages stage (Azure Speech fast transcription)
  delegation           client and Responses delegation with one-line instructions
  delegation_template  the same with the recommended prompt structure of OpenAI's live-prompting guide
  tools                ten Responses backend tool cases and a Decisions question
  billing              3 s and 10 s of silence, then close
  duplex               the full-duplex call scenario of duplex.py, --reps times
  summary              rebuilds summary.json from the stage records

    python scripts/ab_run.py <stage> [--reps N]
"""
from __future__ import annotations

import argparse
import array
import asyncio
import base64
import ctypes
import hashlib
import json
import math
import os
import statistics
import sys
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import aiohttp
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gptlive as g  # noqa: E402
import duplex as dr  # noqa: E402
import duplex_analyze as da  # noqa: E402

OUT = Path(os.environ.get("GPTLIVE_OUT", "out")).resolve()  # every stage reads and writes here

sys.stdout.reconfigure(encoding="utf-8")
MODELS = ["gpt-live-1", "gpt-live-1.1"]
BACKEND = os.environ.get("GPTLIVE_BACKEND", "gpt-5.4")  # Responses deployment for delegated work and tools
# fast transcription: the GPT-Live resource first, then any Speech or Foundry resources in GPTLIVE_STT_ACCOUNTS
STT_ACCOUNTS = [g.RESOURCE] + [x for x in os.environ.get("GPTLIVE_STT_ACCOUNTS", "").split(",") if x]
INSTR_LANG = "Always reply in the same language the user speaks. Keep every reply to one short sentence."
SHIP = {  # duplex.CLIPS["ship"], translated
    "en-US": "Can you help me ship a package and ask me for the delivery address?",
    "zh-CN": "你能帮我寄一个包裹，并问我收件地址吗？",
    "ja-JP": "荷物を送るのを手伝って、配達先の住所を聞いてもらえますか？",
    "ko-KR": "택배 보내는 것을 도와주고 배송 주소를 물어봐 줄 수 있어요?",
    "de-DE": "Kannst du mir helfen, ein Paket zu verschicken, und mich nach der Lieferadresse fragen?",
    "fr-FR": "Peux-tu m'aider à envoyer un colis et me demander l'adresse de livraison ?",
    "es-ES": "¿Puedes ayudarme a enviar un paquete y preguntarme la dirección de entrega?",
    "pt-BR": "Você pode me ajudar a enviar um pacote e me perguntar o endereço de entrega?",
    "it-IT": "Puoi aiutarmi a spedire un pacco e chiedermi l'indirizzo di consegna?",
    "hi-IN": "क्या आप मुझे एक पार्सल भेजने में मदद कर सकते हैं और मुझसे डिलीवरी का पता पूछ सकते हैं?",
}
ADDR_KEYS = {"en-US": ["address"], "zh-CN": ["地址"], "ja-JP": ["住所"], "ko-KR": ["주소"], "de-DE": ["adresse"],
             "fr-FR": ["adresse"], "es-ES": ["dirección", "direccion"], "pt-BR": ["endereço", "endereco"],
             "it-IT": ["indirizzo"], "hi-IN": ["पता", "address"]}
NEW_VOICES = ["pearl", "halo", "calandria", "compas", "hornero", "luciernaga", "destello"]  # in the voice table of the live-conversations guide
VOICE_LANG = {"brise": "fr-FR", "sillage": "fr-FR", "flitz": "de-DE", "juni": "de-DE", "nuri": "de-DE",
              "nira": "hi-IN", "harema": "ja-JP", "shida": "ja-JP", "noeul": "ko-KR", "pearl": "en-US",
              "halo": "en-US", "calandria": "es-ES", "compas": "es-ES", "hornero": "es-ES", "luciernaga": "es-ES",
              "destello": "es-ES"}
AZURE_FULL = ["en-US-AndrewMultilingualNeural", "en-US-Ava:DragonHDLatestNeural"]
AZURE_SHORT = ["andrew", "ava"]


# ------------------------------------------------------------------ helpers
def save(name: str, data) -> Path:
    p = OUT / f"{name}.json"
    p.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return p


def load(name: str):
    p = OUT / f"{name}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def refuse_overwrite(name: str):
    if (OUT / f"{name}.json").exists():
        raise SystemExit(f"{name}.json exists; keep it and name a new stage output instead")


def clip(name: str, text: str, lang: str, voice: str) -> bytes:
    folder = OUT / "inputs"
    folder.mkdir(exist_ok=True)
    p = folder / f"{name}.wav"
    if not p.exists():
        g.write_wav(p, dr.trim(array.array("h", g.tts(text, lang, voice))).tobytes())
    pcm = dr.read_wav(p).tobytes()
    mp = folder / "clips.json"
    meta = json.loads(mp.read_text(encoding="utf-8")) if mp.exists() else {}
    if name not in meta:
        meta[name] = {"text": text, "lang": lang, "voice": voice, "seconds": round(len(pcm) / 2 / g.RATE, 3),
                      "sha256": hashlib.sha256(pcm).hexdigest()}
        mp.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    return pcm


def dig(d, *keys):
    for k in keys:
        if not isinstance(d, dict):
            return None
        d = d.get(k)
    return d


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s or "").lower()
    return "".join(c for c in s if not (c.isspace() or unicodedata.category(c)[0] in "PSZ"))


def lev(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def cer(ref: str, hyp: str):
    r, h = norm(ref), norm(hyp)
    return round(lev(r, h) / len(r), 4) if r else None


def ended(ctx) -> bool:
    ae = ctx.marks.get("audio_end")
    return ae is not None and ae != ctx.t0


WIN = 480  # 20 ms; GPT-Live streams audio (silence included) in real time, so speech = windows with RMS > 400,
# the threshold of duplex_analyze.py


def voiced_windows(pcm: bytes) -> list[bool]:
    x = array.array("h", pcm[: len(pcm) // 2 * 2])
    return [math.sqrt(sum(v * v for v in x[i:i + WIN]) / WIN) > 400 for i in range(0, len(x) - WIN + 1, WIN)]


def track_audio(ctx, ev):
    if ev.get("type") == "session.output_audio.delta" and any(voiced_windows(base64.b64decode(ev["delta"]))):
        t = ctx.now()
        ctx.marks.setdefault("voice_times", []).append(t)
        if ended(ctx):
            ctx.marks.setdefault("first_voice_after_end", t)
        ctx.marks["last_voice"] = t


def row(ctx, **meta) -> dict:
    s = g.summary(ctx)
    ae = ctx.marks.get("audio_end") if ended(ctx) else None
    vt = ctx.marks.get("voice_times", [])
    fa = ctx.marks.get("first_voice_after_end")
    ft = next((t for t, _ in ctx.out_tx if ae is not None and t >= ae), None)
    sess = ctx.session or {}
    return {**meta, "started": s["started"], "start_error": s["start_error"], "errors": s["errors"],
            "session_id": sess.get("id"), "resolved_model": sess.get("model"),
            "resolved_voice": dig(sess, "audio", "output", "voice"),
            "input_transcript": s["input_transcript"], "output_transcript": s["output_transcript"],
            "output_audio_seconds": s["output_audio_seconds"], "final_usage_seconds": s["final_usage_seconds"],
            "voiced_seconds": round(sum(voiced_windows(bytes(ctx.out_audio))) * 0.02, 2),
            "user_audio_end_s": ae,
            "first_voice_after_user_end_s": round(fa - ae, 3) if fa is not None and ae is not None else None,
            "first_text_after_user_end_s": round(ft - ae, 3) if ft is not None else None,
            "agent_voice_during_user_turn": bool(ae is not None and any(t < ae for t in vt)),
            "agent_speaking_at_user_end": bool(ae is not None and any(ae - 0.6 <= t < ae for t in vt)),
            "close_reason": s["close_reason"], "wall_seconds": ctx.marks.get("wall_seconds"),
            "delegations": s["delegations"], "backend_items": s["backend_items"]}


async def guarded(coro, meta: dict) -> dict:
    try:
        return await coro
    except Exception as e:  # keep the failure as a row
        return {**meta, "started": False, "exception": f"{type(e).__name__}: {e}"}


async def one_turn(model, name, out, pcm, instructions, meta, voice=None, quiet=3.0, max_after=15.0, extra=None,
                   on_event=None, until_extra=None):
    cfg = {"model": model, "instructions": instructions, "audio": {"format": {"type": "audio/pcm", "rate": g.RATE}}}
    if voice is not None:
        cfg["audio"]["output"] = {"voice": voice}
    if extra:
        cfg.update(extra)

    async def on_ev(ctx, ev):
        track_audio(ctx, ev)
        if on_event:
            await on_event(ctx, ev)

    def until(ctx):
        if not ended(ctx):
            return False
        if until_extra is not None:
            v = until_extra(ctx)
            if v is not None:
                return v
        ae, la, now = ctx.marks["audio_end"], ctx.marks.get("last_voice"), ctx.now()
        return (la is not None and la > ae and now - la > quiet) or now - ae > max_after

    ctx = await g.run_session(name, cfg, out, pcm, lead=1.0, tail=max_after, on_event=on_ev,
                              max_seconds=1.0 + len(pcm) / 2 / g.RATE + max_after + 5, until=until)
    return row(ctx, **meta)


def short(r: dict) -> str:
    keys = ("stage", "model", "style", "lang", "kind", "voice", "rep", "case", "started", "answer_ok", "input_cer",
            "first_voice_after_user_end_s", "agent_voice_during_user_turn", "output_transcript", "exception")
    return json.dumps({k: r.get(k) for k in keys if k in r}, ensure_ascii=False)[:400]


# ------------------------------------------------------------------ stages
async def st_canary(_):
    pcm = clip("baseline_en", "Hi! In one short sentence, tell me what you can help me with.", *g.EN_VOICE)
    rows = await asyncio.gather(*(guarded(one_turn(m, "baseline_en", OUT / "canary" / m, pcm,
                                                   "You are a friendly assistant. Keep replies short.",
                                                   {"stage": "canary", "model": m}, voice="marin"),
                                          {"stage": "canary", "model": m}) for m in MODELS))
    for r in rows:
        print(short(r))
    save("canary", rows)
    return all(r.get("started") and r.get("output_transcript") for r in rows)


async def voice_check(model, label, voice, kind, out):
    cfg = {"model": model, "audio": {"format": {"type": "audio/pcm", "rate": g.RATE}, "output": {"voice": voice}}}
    ctx = await g.run_session(f"voice_{label.replace(':', '_')}", cfg, out, None, lead=0.5, tail=0.5, max_seconds=2)
    return {"stage": "voices", "model": model, "kind": kind, "voice": label, "accepted": ctx.start_error is None,
            "resolved_voice": dig(ctx.session or {}, "audio", "output", "voice"), "error": ctx.start_error,
            "final_usage_seconds": ctx.final_usage}


async def st_voices(_):
    refuse_overwrite("voices")
    table = sorted(set(g.BUILTIN) | set(NEW_VOICES))
    cases = [("builtin_list" if v in g.BUILTIN else "new_in_table", v, v) for v in table]
    cases += [("azure_full_name", v, v) for v in AZURE_FULL] + [("azure_short_name", v, v) for v in AZURE_SHORT]
    cases += [("custom_voice_object", "custom:my-custom-voice", {"id": "my-custom-voice"})]

    async def per_model(m):
        res = []
        for kind, label, voice in cases:
            meta = {"stage": "voices", "model": m, "kind": kind, "voice": label}
            res.append(await guarded(voice_check(m, label, voice, kind, OUT / "voices" / m), meta))
        return res

    rows = [r for rs in await asyncio.gather(*(per_model(m) for m in MODELS)) for r in rs]
    for m in MODELS:
        acc = [r["voice"] for r in rows if r["model"] == m and r.get("accepted")]
        print(m, "accepted", len(acc), "/", len(cases), acc)
    # speak test for the non-English and new voices each model accepted
    langs = {lang: (voice, q, keys) for lang, voice, q, keys in g.LANGS}
    jobs = []
    for r in rows:
        v = r["voice"]
        if r.get("accepted") and v in VOICE_LANG:
            lang = VOICE_LANG[v]
            tvoice, q, keys = langs[lang]
            pcm = clip(f"{lang}_capital", q, lang, tvoice)
            meta = {"stage": "voice_speak", "model": r["model"], "voice": v, "lang": lang, "keys": keys}
            jobs.append((r["model"], one_turn(r["model"], f"speak_{v}", OUT / "voices" / r["model"] / "speak", pcm,
                                              INSTR_LANG, meta, voice=v), meta))
    speak = []
    for i in range(0, len(jobs), 6):
        batch = jobs[i:i + 6]
        speak += await asyncio.gather(*(guarded(c, meta) for _, c, meta in batch))
    for s in speak:
        s["answer_ok"] = any(k in (s.get("output_transcript") or "").lower() for k in s["keys"])
        s["resolved_voice_matches"] = s.get("resolved_voice") == s["voice"]
        print(short(s))
    save("voices", {"checks": rows, "speak": speak})


async def st_languages(a):
    refuse_overwrite("languages")
    rows = []
    for lang, voice, q, keys in g.LANGS:
        for kind, text, ks in (("capital", q, keys), ("ship", SHIP[lang], ADDR_KEYS[lang])):
            name = f"{lang}_{kind}"
            pcm = clip(name, text, lang, voice)
            jobs = []
            for r in range(1, a.reps + 1):
                for m in MODELS:
                    meta = {"stage": "languages", "model": m, "lang": lang, "kind": kind, "rep": r,
                            "reference": text, "keys": ks}
                    jobs.append(guarded(one_turn(m, f"{name}_r{r}", OUT / "languages" / m, pcm, INSTR_LANG, meta),
                                        meta))
            for res in await asyncio.gather(*jobs):
                res["answer_ok"] = any(k in (res.get("output_transcript") or "").lower() for k in res["keys"])
                res["input_cer"] = cer(res["reference"], res.get("input_transcript") or "")
                rows.append(res)
                print(short(res))
    save("languages", rows)


def fast_transcribe(wav: Path, locale: str) -> dict:
    tok, last = g.token(), None
    for acct in STT_ACCOUNTS:
        url = f"https://{acct}.cognitiveservices.azure.com/speechtotext/transcriptions:transcribe?api-version=2025-10-15"
        for attempt in range(3):
            r = requests.post(url, headers={"Authorization": f"Bearer {tok}"}, timeout=90,
                              files={"audio": (wav.name, wav.read_bytes(), "audio/wav"),
                                     "definition": (None, json.dumps({"locales": [locale]}), "application/json")})
            if r.status_code == 429 or r.status_code >= 500:
                time.sleep(3 * (attempt + 1))
                continue
            break
        if r.status_code == 200:
            j = r.json()
            return {"stt_account": acct, "stt_status": 200,
                    "stt_text": " ".join(p.get("text", "") for p in j.get("combinedPhrases", []))}
        last = {"stt_account": acct, "stt_status": r.status_code, "stt_body": r.text[:300]}
    return last


def st_stt(_):
    rows = load("languages")
    if rows is None:
        raise SystemExit("run the languages stage first")
    todo = [r for r in rows if r.get("voiced_seconds") and r.get("stt_status") != 200]  # rerun = only the misses

    def work(r):
        wav = OUT / "languages" / r["model"] / f"{r['lang']}_{r['kind']}_r{r['rep']}.output.wav"
        res = fast_transcribe(wav, r["lang"])
        res["pron_cer"] = (cer(r["output_transcript"], res["stt_text"])
                           if res.get("stt_status") == 200 and r.get("output_transcript") else None)
        return res

    with ThreadPoolExecutor(4) as ex:
        for r, res in zip(todo, ex.map(work, todo)):
            r.update(res)
            print(json.dumps({k: r.get(k) for k in ("model", "lang", "kind", "rep", "stt_status", "pron_cer",
                                                    "output_transcript", "stt_text")}, ensure_ascii=False)[:400])
    save("languages", rows)


STYLES = [("gpt-live-1", "plain"), ("gpt-live-1.1", "plain"), ("gpt-live-1", "token")]


def styled(base: str, phrase: str, style: str) -> str:
    if style == "plain":
        return base
    assert phrase in base
    return base.replace(phrase, "generate <|SpawnThinking|>")  # live-prompting guide, gpt-live-1 form


# "Recommended prompt structure" of the live-prompting guide (template for gpt-live-1.1), filled for each scenario
TEMPLATE = ("You are a calm, friendly voice assistant for {service}.\n"
            "Speak warmly and naturally, at an unhurried pace. Be clear and direct, not overly cheerful.\n"
            "If the user is frustrated, acknowledge it briefly and focus on the next helpful step.\n\n"
            "Backchannel policy: Use moderate backchannels. Acknowledge naturally without competing with the main "
            "response.\n\n"
            "Interruption policy: Stop speaking when the user interrupts. Listen to what they say.\n\n"
            "Delegation policy:\nBackend tools:\n{tools}\n\n"
            "Delegate to the backend when:\n{when}\n- A correction changes the work already requested.\n\n"
            "Do not delegate when:\n- You can answer from the conversation or a still-current result.\n"
            "- You need a brief clarification to understand the request.\n\n"
            "Delegate to the backend before giving an answer that depends on backend work.\n"
            "Do not guess the result while waiting.")
CLIENT_T = TEMPLATE.format(service="an online store's customer support",
                           tools="- Orders: look up the shipping status of an order by order number.",
                           when="- The user asks about the status of an order.")
RESP_T = TEMPLATE.format(service="a general assistant",
                         tools="- Assistant backend: answers questions and does exact calculations.",
                         when="- The user asks you to check with the backend, or the request needs a calculation or "
                              "careful reasoning.")
STYLES_T = [("gpt-live-1.1", "plain"), ("gpt-live-1", "token"), ("gpt-live-1", "plain")]


def templated(text: str, style: str) -> str:
    if style == "plain":
        return text
    out = text.replace("Delegate to the backend", "Generate <|SpawnThinking|>")
    return out.replace("Do not delegate", "Do not generate <|SpawnThinking|>")


async def client_deleg(model, style, rep, prompt="one-line"):
    pcm = clip("order_en", g.ORDER_Q, *g.EN_VOICE)
    result = "Order A1234 shipped today from the Chicago warehouse and will arrive on Friday."
    instr = (styled(g.LIVE_DELEGATE_INSTR, "delegate the task to your backend", style) if prompt == "one-line"
             else templated(CLIENT_T, style))
    meta = {"stage": "client_delegation", "prompt": prompt, "model": model, "style": style, "rep": rep,
            "instructions": instr}
    folder = OUT / ("delegation" if prompt == "one-line" else "delegation_template") / model

    async def send_later(ctx, did):
        await asyncio.sleep(1.5)  # our own backend doing work
        ctx.marks["result_sent"] = ctx.now()
        await ctx.send({"type": "session.commentary.append", "event_id": "order_result", "delegation_id": did,
                        "content": result})

    async def on_event(ctx, ev):
        if ev.get("type") == "session.delegation.created" and dig(ev, "delegation", "target") == "client":
            if "delegation_created" not in ctx.marks:
                ctx.marks["delegation_created"] = ctx.now()
                asyncio.create_task(send_later(ctx, ev["delegation"]["id"]))
        elif ev.get("type") == "session.commentary.appended":
            ctx.marks.setdefault("result_ack", ctx.now())
        elif ev.get("type") == "session.output_transcript.delta" and "result_sent" in ctx.marks:
            if "friday" in ctx.out_text(ctx.marks["result_sent"]).lower():
                ctx.marks.setdefault("friday_text", ctx.now())

    def until_extra(ctx):
        ft = ctx.marks.get("friday_text")
        if ft is not None:
            return ctx.now() - max(ft, ctx.marks.get("last_voice", ft)) > 3
        return ctx.now() - ctx.marks["audio_end"] > 25

    r = await one_turn(model, f"client_{style}_r{rep}", folder, pcm, instr, meta,
                       max_after=25, extra={"delegation": {"type": "client"}}, on_event=on_event,
                       until_extra=until_extra)
    return r


async def responses_deleg(model, style, rep, prompt="one-line"):
    pcm = clip("math_en", g.MATH_Q, *g.EN_VOICE)
    instr = (styled(g.ALWAYS_DELEGATE, "delegate to your backend", style) if prompt == "one-line"
             else templated(RESP_T, style))
    meta = {"stage": "responses_delegation", "prompt": prompt, "model": model, "style": style, "rep": rep,
            "instructions": instr, "backend": BACKEND}
    folder = OUT / ("delegation" if prompt == "one-line" else "delegation_template") / model

    async def on_event(ctx, ev):
        if ev.get("type") == "session.delegation.created":
            ctx.marks.setdefault("delegation_created", ctx.now())
        elif ev.get("type") == "session.output_transcript.delta" and g.says_391(ctx.out_text()):
            ctx.marks.setdefault("answer_text", ctx.now())

    def until_extra(ctx):
        at = ctx.marks.get("answer_text")
        if at is not None:
            return ctx.now() - max(at, ctx.marks.get("last_voice", at)) > 3
        return ctx.now() - ctx.marks["audio_end"] > 25

    extra = {"delegation": {"type": "responses", "responses": {"model": BACKEND,
                                                                "instructions": "Answer concisely in one sentence."}}}
    return await one_turn(model, f"responses_{style}_r{rep}", folder, pcm, instr, meta,
                          max_after=25, extra=extra, on_event=on_event, until_extra=until_extra)


async def run_delegation(a, name: str, styles, prompt: str):
    refuse_overwrite(name)
    clip("order_en", g.ORDER_Q, *g.EN_VOICE)
    clip("math_en", g.MATH_Q, *g.EN_VOICE)
    rows = []
    for fn, tag in ((client_deleg, "client_delegation"), (responses_deleg, "responses_delegation")):
        for rep in range(1, a.reps + 1):
            res = await asyncio.gather(*(guarded(fn(m, s, rep, prompt), {"stage": tag, "prompt": prompt, "model": m,
                                                                         "style": s, "rep": rep})
                                         for m, s in styles))
            rows += res
            for r in res:
                print(short(r), "| delegations", len(r.get("delegations") or []))
    save(name, rows)


async def st_delegation(a):
    await run_delegation(a, "delegation", STYLES, "one-line")


async def st_delegation_template(a):
    await run_delegation(a, "delegation_template", STYLES_T, "template")


async def tool_session(model, name, tools, q, binstr):
    pcm = clip(f"tool_{name}", q, *g.EN_VOICE)
    meta = {"stage": "tools", "model": model, "case": name, "backend": BACKEND}

    async def on_event(ctx, ev):  # function calls get a fixed result, MCP approvals are approved
        if ev.get("type") != "response.event":
            return
        inner = ev.get("event", {})
        if inner.get("type") == "response.output_item.done":
            item = inner.get("item", {})
            if item.get("type") == "function_call":
                await ctx.send({"type": "response.item.create", "event_id": f"fco_{item['call_id']}",
                                "item": {"type": "function_call_output", "call_id": item["call_id"],
                                         "output": json.dumps({"order_id": "A1234", "status": "shipped",
                                                               "eta": "Friday"})}})
                await ctx.send({"type": "response.create", "event_id": f"cont_{item['call_id']}"})
            elif item.get("type") == "mcp_approval_request":
                await ctx.send({"type": "response.item.create", "event_id": f"apr_{item['id']}",
                                "item": {"type": "mcp_approval_response", "approval_request_id": item["id"],
                                         "approve": True}})
                await ctx.send({"type": "response.create", "event_id": f"cont_{item['id']}"})
        elif inner.get("type") == "response.completed":
            ctx.marks.setdefault("backend_completed", ctx.now())

    def until_extra(ctx):
        bc = ctx.marks.get("backend_completed")
        if bc and ctx.out_tx and ctx.out_tx[-1][0] > bc:
            return ctx.now() - max(ctx.out_tx[-1][0], ctx.marks.get("last_voice", 0)) > 3
        return ctx.now() - ctx.marks["audio_end"] > 40

    resp = {"model": BACKEND, "instructions": binstr, "tools": tools, "tool_choice": "auto"}
    extra = {"delegation": {"type": "responses", "responses": resp}}
    return await one_turn(model, f"tool_{name}", OUT / "tools" / model, pcm, g.ALWAYS_DELEGATE, meta, max_after=40,
                          extra=extra, on_event=on_event, until_extra=until_extra)


async def decisions_session(model):
    pcm = clip("decision_en", "I am really frustrated. I want to talk to a human agent right now.", *g.EN_VOICE)
    meta = {"stage": "tools", "model": model, "case": "decisions", "backend": BACKEND}
    extra = {"delegation": {"type": "decisions", "decisions": {"model": BACKEND, "questions": [
        {"type": "predicate", "name": "wants_human", "instructions": "Does the user ask to speak with a human agent?"}]}}}
    return await one_turn(model, "decisions", OUT / "tools" / model, pcm, g.ALWAYS_DELEGATE, meta, max_after=12,
                          extra=extra)


async def st_tools(_):
    refuse_overwrite("tools")
    for name, _t, q, _b in g.TOOL_CASES:  # TTS is a blocking call: make every clip before any session streams
        clip(f"tool_{name}", q, *g.EN_VOICE)
    clip("decision_en", "I am really frustrated. I want to talk to a human agent right now.", *g.EN_VOICE)

    async def per_model(m):
        res = []
        for name, tools, q, binstr in g.TOOL_CASES:
            res.append(await guarded(tool_session(m, name, tools, q, binstr),
                                     {"stage": "tools", "model": m, "case": name}))
            print(short(res[-1]), "| items", [(i.get("type"), i.get("status")) for i in res[-1].get("backend_items") or []])
        res.append(await guarded(decisions_session(m), {"stage": "tools", "model": m, "case": "decisions"}))
        print(short(res[-1]))
        return res

    save("tools", [r for rs in await asyncio.gather(*(per_model(m) for m in MODELS)) for r in rs])


async def st_billing(_):
    refuse_overwrite("billing")

    async def per_model(m):
        res = []
        for secs in (3, 10):
            ctx = await g.run_session(f"silence_{secs}s", {"model": m, "audio": {"format": {"type": "audio/pcm",
                                                                                            "rate": g.RATE}}},
                                      OUT / "billing" / m, None, lead=secs, tail=0, max_seconds=secs + 1)
            res.append({"stage": "billing", "model": m, "case": f"{secs} s of silence then close",
                        "final_usage_seconds": ctx.final_usage, "close_reason": ctx.close_reason,
                        "wall_seconds": ctx.marks.get("wall_seconds"), "errors": ctx.errors})
            print(json.dumps(res[-1]))
        return res

    save("billing", [r for rs in await asyncio.gather(*(per_model(m) for m in MODELS)) for r in rs])


def keep_awake(on: bool) -> None:
    """Keep a Windows PC from sleeping during the calls; nothing to do elsewhere."""
    if sys.platform == "win32":
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000003 if on else 0x80000000)


def closed_usage(events: Path) -> float:
    """Billed seconds that the session.closed event of a session reports."""
    total = 0
    for line in events.read_text(encoding="utf-8").splitlines():
        e = json.loads(line)["ev"]
        if e.get("type") == "session.closed":
            total += dig(e, "usage", "seconds") or 0
    return total


async def st_duplex(a):
    out = OUT / "duplex"
    clips = dr.ensure_clips(out / "clips")
    keep_awake(True)
    async with aiohttp.ClientSession() as http:
        for r in range(1, a.reps + 1):
            tags = [f"{m}_cedar__r{r}" for m in MODELS]
            if any((out / t).exists() for t in tags):
                raise SystemExit(f"refusing to overwrite {tags}")
            sessions = [dr.Session(t, {"kind": "live", "voice": "cedar", "model": m}, clips, out)
                        for t, m in zip(tags, MODELS)]
            res = await asyncio.gather(*(s.run(http) for s in sessions), return_exceptions=True)
            for s, e in zip(sessions, res):
                if isinstance(e, Exception):
                    s.notes.append(f"exception {type(e).__name__}: {e}")
                    try:
                        s.save()
                    except Exception:
                        pass
                print(json.dumps({"tag": s.tag, "error": s.error, "notes": s.notes}, ensure_ascii=False))
    keep_awake(False)
    metrics = [da.analyze(d) for d in sorted(out.iterdir()) if (d / "timeline.json").exists()]
    for m in metrics:
        m["session_closed_usage_seconds"] = closed_usage(out / m["tag"] / "events.jsonl")
    save("duplex", metrics)


# ------------------------------------------------------------------ summary
def med(xs):
    xs = [x for x in xs if x is not None]
    return round(statistics.median(xs), 2) if xs else None


def mean(xs):
    xs = [x for x in xs if x is not None]
    return round(sum(xs) / len(xs), 4) if xs else None


def st_summary(_):
    S = {"run_folder": str(OUT), "account": g.RESOURCE, "region": g.REGION, "models": MODELS, "backend": BACKEND}
    usage = {m: 0.0 for m in MODELS}

    def add_usage(rows):
        for r in rows or []:
            if r.get("model") in usage and isinstance(r.get("final_usage_seconds"), (int, float)):
                usage[r["model"]] += r["final_usage_seconds"]

    v = load("voices")
    if v:
        add_usage(v["checks"])
        add_usage(v["speak"])
        S["voices"] = {m: {k: f"{sum(1 for r in v['checks'] if r['model'] == m and r['kind'] == k and r.get('accepted'))}"
                              f"/{sum(1 for r in v['checks'] if r['model'] == m and r['kind'] == k)}"
                           for k in dict.fromkeys(r["kind"] for r in v["checks"])} for m in MODELS}
        S["voices_rejected"] = {m: [r["voice"] for r in v["checks"] if r["model"] == m and not r.get("accepted")]
                                for m in MODELS}
        S["voice_speak"] = [{k: r.get(k) for k in ("model", "voice", "lang", "started", "resolved_voice",
                                                   "voiced_seconds", "answer_ok", "output_transcript")}
                            for r in v["speak"]]
    L = load("languages")
    if L:
        add_usage(L)
        tab = []
        for lang, *_ in g.LANGS:
            for kind in ("capital", "ship"):
                for m in MODELS:
                    rs = [r for r in L if r["lang"] == lang and r["kind"] == kind and r["model"] == m]
                    tab.append({"lang": lang, "kind": kind, "model": m, "n": len(rs),
                                "started": sum(1 for r in rs if r.get("started")),
                                "answer_ok": sum(1 for r in rs if r.get("answer_ok")),
                                "input_cer_mean": mean([r.get("input_cer") for r in rs]),
                                "pron_cer_mean": mean([r.get("pron_cer") for r in rs]),
                                "talked_during_user_turn": sum(1 for r in rs if r.get("agent_voice_during_user_turn")),
                                "first_voice_median_s": med([r.get("first_voice_after_user_end_s") for r in rs
                                                             if not r.get("agent_speaking_at_user_end")]),
                                "outputs": [r.get("output_transcript") for r in rs]})
        S["languages"] = tab
        S["languages_overall"] = {m: {"n": sum(1 for r in L if r["model"] == m),
                                      "answer_ok": sum(1 for r in L if r["model"] == m and r.get("answer_ok")),
                                      "input_cer_mean": mean([r.get("input_cer") for r in L if r["model"] == m]),
                                      "pron_cer_mean": mean([r.get("pron_cer") for r in L if r["model"] == m]),
                                      "talked_during_user_turn": sum(1 for r in L if r["model"] == m
                                                                     and r.get("agent_voice_during_user_turn")),
                                      "first_voice_median_s": med([r.get("first_voice_after_user_end_s") for r in L
                                                                   if r["model"] == m
                                                                   and not r.get("agent_speaking_at_user_end")])}
                                  for m in MODELS}
    for name, styles in (("delegation", STYLES), ("delegation_template", STYLES_T)):
        D = load(name)
        if not D:
            continue
        add_usage(D)
        tab = []
        for stage in ("client_delegation", "responses_delegation"):
            for m, s in styles:
                rs = [r for r in D if r["stage"] == stage and r["model"] == m and r["style"] == s]
                ok_key = "friday" if stage == "client_delegation" else None
                tab.append({"stage": stage, "model": m, "style": s, "n": len(rs),
                            "delegated": sum(1 for r in rs if r.get("delegations")),
                            "answer_spoken": sum(1 for r in rs if (ok_key and ok_key in (r.get("output_transcript") or "").lower())
                                                 or (not ok_key and g.says_391(r.get("output_transcript") or ""))),
                            "silent": sum(1 for r in rs if not (r.get("output_transcript") or "").strip()),
                            "first_voice_median_s": med([r.get("first_voice_after_user_end_s") for r in rs
                                                         if not r.get("agent_speaking_at_user_end")]),
                            "outputs": [r.get("output_transcript") for r in rs]})
        S[name] = tab
    T = load("tools")
    if T:
        add_usage(T)
        S["tools"] = [{k: r.get(k) for k in ("model", "case", "started", "start_error")}
                      | {"items": [(i.get("type"), i.get("status")) for i in r.get("backend_items") or []],
                         "output": (r.get("output_transcript") or "")[:160]} for r in T]
    B = load("billing")
    if B:
        add_usage(B)
        S["billing"] = B
    X = load("duplex")
    if X:
        S["duplex"] = [{"tag": m["tag"], "short_q_latency_s": dig(m, "q_short_latency", "latency_s"),
                        "story_latency_s": dig(m, "story_latency", "latency_s"),
                        "backchannel_stopped": dig(m, "backchannel", "stopped"),
                        "backchannel_ack": dig(m, "backchannel", "acknowledged_while_talking"),
                        "side_talk_stopped": dig(m, "side_talk", "stopped"),
                        "tv_stopped": dig(m, "tv_background", "stopped"),
                        "interrupt_stop_after_onset_s": dig(m, "interrupt", "stop_after_onset_s"),
                        "interrupt_answer_latency_s": dig(m, "interrupt", "answer_latency_s"),
                        "address_voice_in_pause_s": dig(m, "address_pause", "agent_voice_in_pause_s"),
                        "address_reply_latency_s": dig(m, "address_pause", "reply_latency_s"),
                        "two_sent_overlap_s": dig(m, "two_sentences", "agent_voice_during_second_sentence_s"),
                        "notes": m.get("notes")} for m in X]
        for m in X:
            mdl = m["config"].get("model")
            sess = OUT / "duplex" / m["tag"] / "events.jsonl"
            if mdl in usage:
                usage[mdl] += closed_usage(sess) if sess.exists() else (m.get("session_closed_usage_seconds") or 0)
    S["billed_session_seconds"] = {m: round(s, 1) for m, s in usage.items()}
    S["cost_usd_at_0.05_per_min"] = {m: round(s / 60 * 0.05, 2) for m, s in usage.items()}
    save("summary", S)
    print(json.dumps(S, ensure_ascii=False, indent=1)[:20000])


STAGES = {"canary": st_canary, "voices": st_voices, "languages": st_languages, "delegation": st_delegation,
          "delegation_template": st_delegation_template, "tools": st_tools, "billing": st_billing,
          "duplex": st_duplex}

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=[*STAGES, "stt", "summary"])
    ap.add_argument("--reps", type=int, default=3)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if a.stage == "summary":
        st_summary(a)
        raise SystemExit(0)
    if not g.RESOURCE:
        raise SystemExit("Set GPTLIVE_ACCOUNT to the name of your Foundry resource (README, step 2)")
    g.token()
    if a.stage == "stt":
        st_stt(a)
    else:
        res = asyncio.run(STAGES[a.stage](a))
        if a.stage == "canary" and not res:
            raise SystemExit(1)
