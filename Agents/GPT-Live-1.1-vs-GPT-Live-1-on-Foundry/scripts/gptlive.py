"""GPT-Live client for ab_run.py: a Microsoft Entra token from the Azure CLI, Azure Speech text to speech for the
caller's clips, and one WebSocket session that streams 24 kHz PCM16 audio in real time and records every server event.

Configuration comes from environment variables (README, step 2):
  GPTLIVE_ACCOUNT     name of the Foundry resource that holds the GPT-Live deployments (required)
  GPTLIVE_REGION      its region, used only by the regional text-to-speech fallback (default canadacentral)
  GPTLIVE_ACCOUNT_ID  its resource ID, needed only for that fallback (optional)
  AZURE_CONFIG_DIR    Azure CLI profile to take the token from (optional)
"""
from __future__ import annotations

import asyncio
import base64
import json
import os
import shutil
import subprocess
import time
import urllib.request
import wave
from pathlib import Path

import aiohttp

RESOURCE = os.environ.get("GPTLIVE_ACCOUNT", "")
REGION = os.environ.get("GPTLIVE_REGION", "canadacentral")
RESOURCE_ID = os.environ.get("GPTLIVE_ACCOUNT_ID", "")
WS_URL = f"wss://{RESOURCE}.openai.azure.com/openai/v1/live/sessions"
AZ_CONFIG = os.environ.get("AZURE_CONFIG_DIR", "")

RATE = 24000
CHUNK = RATE * 2 // 10  # 100 ms of PCM16 mono
_token_cache: dict[str, tuple[float, str]] = {}


def token(resource: str = "https://cognitiveservices.azure.com") -> str:
    hit = _token_cache.get(resource)
    if hit and hit[0] > time.time() + 300:
        return hit[1]
    env = dict(os.environ, AZURE_CONFIG_DIR=AZ_CONFIG) if AZ_CONFIG else dict(os.environ)
    out = subprocess.run([shutil.which("az"), "account", "get-access-token", "--resource", resource,
                          "--query", "[accessToken,expires_on]", "-o", "tsv"],
                         capture_output=True, text=True, env=env, check=True).stdout.split()
    _token_cache[resource] = (float(out[1]), out[0])
    return out[0]


def tts(text: str, lang: str, voice: str) -> bytes:
    ssml = (f"<speak version='1.0' xml:lang='{lang}'><voice name='{voice}'>"
            f"{text}</voice></speak>").encode("utf-8")
    attempts = [
        (f"https://{RESOURCE}.cognitiveservices.azure.com/tts/cognitiveservices/v1", f"Bearer {token()}"),
        (f"https://{REGION}.tts.speech.microsoft.com/cognitiveservices/v1", f"Bearer aad#{RESOURCE_ID}#{token()}"),
    ][: 2 if RESOURCE_ID else 1]  # the regional form needs the resource ID
    last = None
    for url, auth in attempts:
        req = urllib.request.Request(url, data=ssml, method="POST", headers={
            "Authorization": auth, "Content-Type": "application/ssml+xml",
            "X-Microsoft-OutputFormat": "raw-24khz-16bit-mono-pcm", "User-Agent": "gpt-live-probe"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read()
        except Exception as e:  # try next endpoint form
            last = e
    raise RuntimeError(f"TTS failed: {last}")


def write_wav(path: Path, pcm: bytes) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm)


class Ctx:
    def __init__(self, ws, t0):
        self.ws, self.t0 = ws, t0
        self.events: list[dict] = []
        self.started = asyncio.Event()
        self.closed = asyncio.Event()
        self.start_error: dict | None = None
        self.errors: list[dict] = []
        self.out_audio = bytearray()
        self.in_tx: list[tuple[float, str]] = []
        self.out_tx: list[tuple[float, str]] = []
        self.delegations: list[dict] = []
        self.nested_types: dict[str, int] = {}
        self.items: list[dict] = []
        self.usage_seconds = None
        self.final_usage = None
        self.close_reason = None
        self.session = None
        self.marks: dict[str, float] = {}
        self.done = asyncio.Event()

    def now(self) -> float:
        return round(time.monotonic() - self.t0, 3)

    async def send(self, ev: dict) -> None:
        self.events.append({"t": self.now(), "dir": "out", "ev": ev})
        await self.ws.send_str(json.dumps(ev))

    def out_text(self, after: float = 0.0) -> str:
        return "".join(d for t, d in self.out_tx if t >= after)


def _strip(ev: dict) -> dict:
    ev = json.loads(json.dumps(ev))
    if ev.get("type") == "session.output_audio.delta":
        ev["delta"] = f"<{len(ev.get('delta', ''))} b64 chars>"
    return ev


async def run_session(name: str, cfg: dict, out: Path, audio: bytes | None = None, lead: float = 1.0,
                      tail: float = 8.0, on_event=None, max_seconds: float = 60.0,
                      until=None) -> Ctx:
    """Start a session, stream lead silence + audio + trailing silence in real time, close."""
    out.mkdir(parents=True, exist_ok=True)
    async with aiohttp.ClientSession() as http:
        async with http.ws_connect(WS_URL, headers={"Authorization": f"Bearer {token()}"},
                                   max_msg_size=0, heartbeat=20) as ws:
            ctx = Ctx(ws, time.monotonic())

            async def reader():
                async for msg in ws:
                    if msg.type != aiohttp.WSMsgType.TEXT:
                        continue
                    ev = json.loads(msg.data)
                    t = ctx.now()
                    typ = ev.get("type")
                    ctx.events.append({"t": t, "dir": "in", "ev": _strip(ev)})
                    if typ == "session.started":
                        ctx.session = ev.get("session")
                        ctx.started.set()
                    elif typ == "error":
                        ctx.errors.append({"t": t, **ev.get("error", {})})
                        if not ctx.started.is_set():
                            ctx.start_error = ev.get("error")
                            ctx.started.set()
                    elif typ == "session.output_audio.delta":
                        ctx.out_audio += base64.b64decode(ev["delta"])
                    elif typ == "session.input_transcript.delta":
                        ctx.in_tx.append((t, ev["delta"]))
                    elif typ == "session.output_transcript.delta":
                        ctx.out_tx.append((t, ev["delta"]))
                    elif typ == "session.delegation.created":
                        ctx.delegations.append({"t": t, **ev["delegation"]})
                    elif typ == "response.event":
                        inner = ev.get("event", {})
                        it = inner.get("type", "?")
                        ctx.nested_types[it] = ctx.nested_types.get(it, 0) + 1
                        if it == "response.output_item.done":
                            item = inner.get("item", {})
                            ctx.items.append({"t": t, "type": item.get("type"), "name": item.get("name"),
                                              "status": item.get("status"),
                                              "server_label": item.get("server_label"),
                                              "error": item.get("error"),
                                              "call_id": item.get("call_id"),
                                              "arguments": item.get("arguments")})
                    elif typ == "session.usage.updated":
                        ctx.usage_seconds = ev["usage"]["seconds"]
                    elif typ == "session.closed":
                        ctx.final_usage = ev.get("usage", {}).get("seconds")
                        ctx.close_reason = ev.get("reason")
                        ctx.closed.set()
                    if on_event:
                        await on_event(ctx, ev)
                ctx.closed.set()

            rtask = asyncio.create_task(reader())
            await ctx.send({"type": "session.start", "event_id": "start", "session": cfg})
            try:
                await asyncio.wait_for(ctx.started.wait(), 20)
            except asyncio.TimeoutError:
                ctx.start_error = {"code": "timeout", "message": "no session.started within 20 s"}

            if ctx.start_error is None:
                silence = bytes(CHUNK)
                frames = [silence] * int(lead * 10)
                if audio:
                    frames += [audio[i:i + CHUNK] for i in range(0, len(audio), CHUNK)]
                ctx.marks["audio_end"] = ctx.t0  # placeholder
                deadline = time.monotonic() + max_seconds
                sent_audio_end = False
                i = 0
                tail_until = None
                while time.monotonic() < deadline and not ctx.closed.is_set():
                    frame = frames[i] if i < len(frames) else silence
                    if i == len(frames) and not sent_audio_end:
                        ctx.marks["audio_end"] = ctx.now()
                        sent_audio_end = True
                        tail_until = time.monotonic() + tail
                    await ws.send_str(json.dumps(
                        {"type": "session.input_audio.append", "audio": base64.b64encode(frame).decode()}))
                    i += 1
                    await asyncio.sleep(0.1)
                    if until is not None and until(ctx):
                        break
                    if ctx.done.is_set():
                        break
                    if tail_until and time.monotonic() > tail_until and until is None:
                        break
                ctx.marks["close_sent"] = ctx.now()
                try:
                    await ctx.send({"type": "session.close", "event_id": "close"})
                    await asyncio.wait_for(ctx.closed.wait(), 20)
                except Exception as e:  # record, do not hide
                    ctx.errors.append({"code": "close_wait", "message": repr(e)})
            else:
                await ws.close()
            ctx.marks["wall_seconds"] = ctx.now()
            rtask.cancel()

    # evidence
    with open(out / f"{name}.events.jsonl", "w", encoding="utf-8") as f:
        for e in ctx.events:
            if e["dir"] == "out" and e["ev"].get("type") == "session.input_audio.append":
                continue
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    if ctx.out_audio:
        write_wav(out / f"{name}.output.wav", bytes(ctx.out_audio))
    if audio:
        write_wav(out / f"{name}.input.wav", audio)
    return ctx


def summary(ctx: Ctx) -> dict:
    return {
        "started": ctx.start_error is None,
        "start_error": ctx.start_error,
        "errors": ctx.errors,
        "input_transcript": "".join(d for _, d in ctx.in_tx),
        "output_transcript": ctx.out_text(),
        "output_audio_seconds": round(len(ctx.out_audio) / (RATE * 2), 2),
        "delegations": ctx.delegations,
        "nested_response_event_types": ctx.nested_types,
        "backend_items": ctx.items,
        "final_usage_seconds": ctx.final_usage,
        "close_reason": ctx.close_reason,
        "marks": {k: v for k, v in ctx.marks.items() if k != "audio_end" or v != ctx.t0},
        "resolved_session": ctx.session,
    }


EN_VOICE = ("en-US", "en-US-JennyNeural")
BUILTIN = ["alloy", "ash", "ballad", "beacon", "bossa", "brise", "cedar", "cinder", "coral", "delta",
           "echo", "flitz", "gleam", "harema", "juni", "marin", "meridian", "nira", "noeul", "nuri",
           "quartz", "ripple", "sage", "shida", "shimmer", "sillage", "stone", "tempo", "verse",
           "vesper", "willow"]
LANGS = [
    ("en-US", "en-US-JennyNeural", "What is the capital of France? Answer in one short sentence.", ["paris"]),
    ("zh-CN", "zh-CN-XiaoxiaoNeural", "法国的首都是哪里？请用一句话回答。", ["巴黎"]),
    ("ja-JP", "ja-JP-NanamiNeural", "フランスの首都はどこですか？一文で答えてください。", ["パリ"]),
    ("ko-KR", "ko-KR-SunHiNeural", "프랑스의 수도는 어디입니까? 한 문장으로 대답해 주세요.", ["파리"]),
    ("de-DE", "de-DE-KatjaNeural", "Was ist die Hauptstadt von Frankreich? Antworte in einem Satz.", ["paris"]),
    ("fr-FR", "fr-FR-DeniseNeural", "Quelle est la capitale de la France ? Réponds en une phrase.", ["paris"]),
    ("es-ES", "es-ES-ElviraNeural", "¿Cuál es la capital de Francia? Responde en una frase.", ["parís", "paris"]),
    ("pt-BR", "pt-BR-FranciscaNeural", "Qual é a capital da França? Responda em uma frase.", ["paris"]),
    ("it-IT", "it-IT-ElsaNeural", "Qual è la capitale della Francia? Rispondi con una frase.", ["parigi"]),
    ("hi-IN", "hi-IN-SwaraNeural", "फ्रांस की राजधानी क्या है? एक वाक्य में जवाब दीजिए।", ["पेरिस", "paris"]),
]
ORDER_Q = "Hi, can you check the status of my order? The order number is A one two three four."
LIVE_DELEGATE_INSTR = ("You are a customer support voice assistant. You cannot see order data yourself. "
                       "Whenever the user asks about an order, delegate the task to your backend immediately, "
                       "then tell the user exactly what the backend reports. Keep replies short.")
MATH_Q = "Please ask your backend: what is seventeen times twenty three?"
ALWAYS_DELEGATE = ("You are a voice front end with no knowledge of your own. For every user request, "
                   "delegate to your backend immediately and then tell the user the backend's answer "
                   "in one short sentence.")


def says_391(text: str) -> bool:
    t = text.lower().replace(",", "")
    return "391" in t or "ninety-one" in t or "ninety one" in t


TOOL_CASES = [
    ("web_search", [{"type": "web_search"}],
     "Please search the web and tell me one headline from today's technology news.",
     "Use the web_search tool for any question about current events."),
    ("code_interpreter", [{"type": "code_interpreter", "container": {"type": "auto"}}],
     "Please use code to calculate the sum of the first one hundred prime numbers.",
     "Always run Python in the code interpreter to compute numeric answers."),
    ("mcp_mslearn", [{"type": "mcp", "server_label": "mslearn", "server_url": "https://learn.microsoft.com/api/mcp",
                      "require_approval": "never"}],
     "Please search Microsoft Learn and tell me in one sentence what Azure Voice Live is.",
     "Use the mslearn MCP tools to search Microsoft documentation before answering."),
    ("function", [{"type": "function", "name": "get_order_status",
                   "description": "Look up the shipping status of an order by order number.",
                   "parameters": {"type": "object", "properties": {"order_id": {"type": "string"}},
                                  "required": ["order_id"], "additionalProperties": False}}],
     ORDER_Q, "Use get_order_status for any order question."),
    ("file_search_no_store", [{"type": "file_search", "vector_store_ids": ["vs_probe_does_not_exist"]}],
     "Please search my files for the warranty policy.", "Use file_search."),
    ("image_generation", [{"type": "image_generation"}],
     "Please generate a small picture of a red apple and tell me when it is done.", "Use image generation."),
    ("shell_container", [{"type": "shell", "environment": {"type": "container_auto"}}],
     "Please run the shell command echo hello and tell me the output.", "Use the shell tool."),
    ("web_search_weather", [{"type": "web_search"}],
     "Please search the web: what is the weather forecast for Seattle tomorrow?",
     "Use the web_search tool for any question about current information."),
    ("web_search_azure", [{"type": "web_search"}],
     "Please search the web and tell me what Microsoft Foundry is, in one sentence.",
     "Use the web_search tool for any question about current information."),
    ("function_order_first", [{"type": "function", "name": "get_order_status",
                               "description": "Look up the shipping status of an order by order number.",
                               "parameters": {"type": "object", "properties": {"order_id": {"type": "string"}},
                                              "required": ["order_id"], "additionalProperties": False}}],
     "My order number is A one two three four. Can you check its shipping status?",
     "Use get_order_status for any order question. Order numbers look like A1234."),
]
