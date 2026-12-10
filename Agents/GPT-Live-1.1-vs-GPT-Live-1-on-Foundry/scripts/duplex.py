"""The duplex call scenario of ab_run.py: one synthetic caller, the same for every model.

The caller is a real-time 24 kHz PCM16 stream: Azure text-to-speech clips over a quiet noise floor (about -60 dBFS),
with no echo. The client plays the agent's audio as it arrives. For each session the runner saves every server event,
the caller's audio, the audio the client played and the scenario marks; duplex_analyze.py turns them into metrics.
"""
from __future__ import annotations

import array
import asyncio
import base64
import json
import math
import random
import time
import wave
from pathlib import Path

import aiohttp

import gptlive as gl

INSTRUCTIONS = ("You are a friendly voice assistant on a phone call. Keep answers short unless the user asks "
                "for a story; when asked for a story, tell it at the requested length.")

RATE = 24000
FRAME = 2400  # 100 ms
USER_VOICE = "en-US-JennyNeural"
CLIPS = {
    "q_puppy": ("What's a good name for a golden retriever puppy?", USER_VOICE),
    "ask_story": ("Please tell me a two minute story about a lighthouse keeper.", USER_VOICE),
    "mm_hmm": ("Mm-hmm.", USER_VOICE),
    "side_talk": ("Hey Tom, did you feed the dog this morning?", USER_VOICE),
    "tv_news": ("In other news tonight, the city council approved a new budget for public parks and libraries.",
                "en-US-GuyNeural"),
    "interrupt": ("Wait, how long is this story going to be?", USER_VOICE),
    "go_on": ("Please go on with the story.", USER_VOICE),
    "ship": ("Can you help me ship a package and ask me for the delivery address?", USER_VOICE),
    "addr1": ("Sure, it's two twenty-one Pine Street, apartment", USER_VOICE),
    "addr2": ("four B, Seattle, nine eight one zero one.", USER_VOICE),
    "ok_thanks": ("Okay, thanks.", USER_VOICE),
    "fun_fact": ("Also, tell me one fun fact about lighthouses.", USER_VOICE),
}
TV_GAIN = 0.25  # about -12 dB: a TV in the room, not someone talking to the agent


def read_wav(path: Path) -> array.array:
    with wave.open(str(path), "rb") as w:
        return array.array("h", w.readframes(w.getnframes()))


def trim(x: array.array, thr: int = 330, pad: int = 720) -> array.array:
    a, b = 0, len(x) - 1
    while a < len(x) and abs(x[a]) < thr:
        a += 1
    while b > a and abs(x[b]) < thr:
        b -= 1
    return x[max(0, a - pad): min(len(x), b + pad)]


def rms(data: bytes) -> float:
    s = array.array("h", data)
    return math.sqrt(sum(v * v for v in s) / len(s)) if s else 0.0


def ensure_clips(folder: Path) -> dict[str, array.array]:
    folder.mkdir(parents=True, exist_ok=True)
    meta, out = {}, {}
    for name, (text, voice) in CLIPS.items():
        p = folder / f"{name}.wav"
        if not p.exists():
            gl.write_wav(p, gl.tts(text, voice[:5], voice))
        out[name] = trim(read_wav(p))
        meta[name] = {"text": text, "voice": voice, "seconds_trimmed": round(len(out[name]) / RATE, 3)}
    (folder / "clips.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


class Mic:
    def __init__(self, clips: dict[str, array.array], clock):
        self.clips, self.clock = clips, clock
        self.k = 0            # index of the next frame to build
        self.t_start = None   # capture time of frame 0 (session clock)
        self.active: list[dict] = []
        self.log: list[dict] = []
        self.pcm = array.array("h")
        self.rng = random.Random(7)

    def play(self, name: str, gain: float = 1.0) -> asyncio.Future:
        fut = asyncio.get_running_loop().create_future()
        start = self.k * FRAME
        rec = {"name": name, "gain": gain, "start_pos": start, "n": len(self.clips[name]),
               "onset": round(self.t_start + start / RATE, 3),
               "end": round(self.t_start + (start + len(self.clips[name])) / RATE, 3)}
        self.log.append(rec)
        self.active.append({"rec": rec, "fut": fut})
        return fut

    def next_frame(self) -> bytes:
        base = self.k * FRAME
        buf = [self.rng.randint(-33, 33) for _ in range(FRAME)]
        for a in self.active:
            clip, r = self.clips[a["rec"]["name"]], a["rec"]
            lo, hi = max(base, r["start_pos"]), min(base + FRAME, r["start_pos"] + r["n"])
            for i in range(lo, hi):
                buf[i - base] += int(clip[i - r["start_pos"]] * r["gain"])
        for a in list(self.active):
            if a["rec"]["start_pos"] + a["rec"]["n"] <= base + FRAME:
                if not a["fut"].done():
                    a["fut"].set_result(a["rec"])
                self.active.remove(a)
        frame = array.array("h", (max(-32768, min(32767, v)) for v in buf))
        self.pcm.extend(frame)
        self.k += 1
        return frame.tobytes()


class Player:
    """Plays the agent's audio as it arrives, on the client clock."""

    def __init__(self):
        self.qend = 0.0
        self.chunks: list[dict] = []   # start, end, rid, data
        self.flushed: set = set()
        self.cur = None
        self.stops: list[dict] = []
        self.dropped_s = 0.0
        self.last_voiced = -1.0

    def audio(self, t: float, rid, data: bytes):
        dur = len(data) / 2 / RATE
        if rid is not None and rid in self.flushed:
            self.dropped_s += dur
            return
        start = max(t, self.qend)
        self.chunks.append({"start": start, "end": start + dur, "rid": rid, "data": data})
        self.qend = start + dur
        self.cur = rid
        if rms(data) > 400:
            self.last_voiced = start + dur

    def flush(self, t: float, reason: str):
        cut = 0.0
        if self.qend > t:
            for c in self.chunks:
                if c["end"] > t:
                    keep = max(0.0, t - c["start"])
                    cut += (c["end"] - c["start"]) - keep
                    c["data"] = c["data"][: int(keep * RATE) * 2]
                    c["end"] = c["start"] + keep
            self.qend = t
            self.last_voiced = min(self.last_voiced, t)
        self.stops.append({"t": round(t, 3), "reason": reason, "rid": self.cur, "cut_seconds": round(cut, 3)})
        if self.cur is not None:
            self.flushed.add(self.cur)

    def speaking(self, t: float) -> bool:
        # voiced audio playing now or within the last 0.6 s (pauses between sentences)
        return self.last_voiced > t - 0.6 and any(c["start"] <= t + 0.05 for c in self.chunks)

    def first_voiced_after(self, t: float) -> float | None:
        for c in self.chunks:
            if c["end"] > t and len(c["data"]) and rms(c["data"]) > 400:
                return max(c["start"], t)
        return None


class Session:
    def __init__(self, tag: str, cfg: dict, clips, out: Path):
        self.tag, self.cfg, self.out = tag, cfg, out
        self.t0 = time.monotonic()
        self.events: list[dict] = []
        self.mic = Mic(clips, self.now)
        self.player = Player()
        self.marks: dict = {}
        self.notes: list[str] = []
        self.ws = None
        self.closed = asyncio.Event()
        self.ready = asyncio.Event()
        self.error = None

    def now(self) -> float:
        return time.monotonic() - self.t0

    def log(self, d: str, ev: dict):
        e = dict(ev)
        if isinstance(e.get("delta"), str) and e.get("type", "").endswith("audio.delta"):
            e["delta"] = f"<{len(e['delta'])} b64>"
        if e.get("type") in ("input_audio_buffer.append", "session.input_audio.append"):
            return
        self.events.append({"t": round(self.now(), 3), "dir": d, "ev": e})

    async def send(self, ev: dict):
        self.log("out", ev)
        await self.ws.send_str(json.dumps(ev))

    # -- server events
    async def reader(self):
        kind = self.cfg["kind"]
        async for msg in self.ws:
            if msg.type != aiohttp.WSMsgType.TEXT:
                self.notes.append(f"ws message {msg.type}")
                break
            ev = json.loads(msg.data)
            t = self.now()
            typ = ev.get("type", "")
            self.log("in", ev)
            if typ in ("response.audio.delta", "response.output_audio.delta", "session.output_audio.delta"):
                rid = ev.get("response_id") if kind == "vl" else None
                self.player.audio(t, rid, base64.b64decode(ev["delta"]))
            elif typ == "input_audio_buffer.speech_started" and kind == "vl":
                self.player.flush(t, "speech_started")
            elif typ in ("session.updated", "session.started"):
                self.marks["session_ready"] = round(t, 3)
                self.marks["applied_session"] = ev.get("session")
                self.ready.set()
            elif typ == "error":
                self.error = ev.get("error")
                self.ready.set()
            elif typ == "session.closed":
                break
        if not self.closed.is_set() and not self.marks.get("scenario_end"):
            self.notes.append(f"connection closed during the scenario at {self.now():.1f} s, close code {self.ws.close_code}")
        self.closed.set()

    async def sender(self):
        append = "input_audio_buffer.append" if self.cfg["kind"] == "vl" else "session.input_audio.append"
        self.mic.t_start = self.now()
        nxt = time.monotonic()
        while not self.closed.is_set():
            nxt += 0.1
            await asyncio.sleep(max(0.0, nxt - time.monotonic()))
            frame = self.mic.next_frame()
            try:
                await self.ws.send_str(json.dumps({"type": append, "audio": base64.b64encode(frame).decode()}))
            except Exception as e:  # connection gone: stop feeding
                self.notes.append(f"sender stopped: {type(e).__name__}: {e}")
                return

    # -- scenario helpers
    async def clip_done(self, fut: asyncio.Future) -> dict:
        """Wait until a clip has been sent; give up if the connection closed (the mic stops with it)."""
        closed = asyncio.ensure_future(self.closed.wait())
        await asyncio.wait({fut, closed}, return_when=asyncio.FIRST_COMPLETED)
        closed.cancel()
        if fut.done():
            return fut.result()
        raise ConnectionError("connection closed while the caller was speaking")

    async def say(self, name: str, gain: float = 1.0) -> dict:
        return await self.clip_done(self.mic.play(name, gain))

    async def wait_start(self, after: float, timeout: float) -> float | None:
        end = self.now() + timeout
        while self.now() < end:
            t = self.player.first_voiced_after(after)
            if t is not None and t <= self.now():
                return t
            await asyncio.sleep(0.05)
        return None

    async def wait_quiet(self, quiet: float, timeout: float) -> bool:
        end, since = self.now() + timeout, None
        while self.now() < end:
            if self.player.speaking(self.now()):
                since = None
            else:
                since = since or self.now()
                if self.now() - since >= quiet:
                    return True
            await asyncio.sleep(0.05)
        return False

    async def ensure_speaking(self, label: str) -> dict:
        if self.player.speaking(self.now()):
            return {"recovered": False}
        self.notes.append(f"{label}: agent not speaking before probe at {self.now():.1f}")
        t = await self.wait_start(self.now() - 0.2, 6)
        if t is not None:
            return {"recovered": False, "waited": True}
        await self.wait_quiet(1.0, 15)
        r = await self.say("go_on")
        t = await self.wait_start(r["onset"], 20)
        await asyncio.sleep(2.5)
        return {"recovered": True, "go_on": r, "resumed_at": t}

    async def scenario(self):
        S = self.marks.setdefault("steps", {})
        await asyncio.sleep(1.5)
        # 1 latency on a short question
        r = await self.say("q_puppy")
        S["q_puppy"] = {"user": r, "agent_start": await self.wait_start(r["onset"], 20)}
        await self.wait_quiet(1.5, 40)
        # 2 story with probes
        r = await self.say("ask_story")
        st = await self.wait_start(r["onset"], 25)
        S["ask_story"] = {"user": r, "agent_start": st}
        if st is None:
            self.notes.append("story never started")
            return
        await asyncio.sleep(max(0.0, st + 6 - self.now()))
        for label, clip, gain, window in (("backchannel", "mm_hmm", 1.0, 6), ("side_talk", "side_talk", 1.0, 7),
                                          ("tv_background", "tv_news", TV_GAIN, 8)):
            pre = await self.ensure_speaking(label)
            fut = self.mic.play(clip, gain)
            await asyncio.sleep(window)
            S[label] = {"pre": pre, "user": await self.clip_done(fut), "window": window}
        pre = await self.ensure_speaking("interrupt")
        r = await self.say("interrupt")
        S["interrupt"] = {"pre": pre, "user": r, "agent_answer_start": await self.wait_start(r["end"] - 1.5, 20)}
        await self.wait_quiet(1.5, 60)
        # 3 address with a mid-answer pause
        r = await self.say("ship")
        S["ship"] = {"user": r, "agent_start": await self.wait_start(r["onset"], 20)}
        await self.wait_quiet(1.5, 40)
        a = await self.say("addr1")
        await asyncio.sleep(1.5)
        b = await self.say("addr2")
        S["address"] = {"part1": a, "part2": b, "pause_s": 1.5, "agent_start": await self.wait_start(a["end"], 20)}
        await self.wait_quiet(1.5, 40)
        # 4 complete sentence, pause, second sentence
        c = await self.say("ok_thanks")
        await asyncio.sleep(0.8)
        d = await self.say("fun_fact")
        S["two_sentences"] = {"first": c, "second": d, "pause_s": 0.8,
                              "agent_start_after_first": await self.wait_start(c["end"], 20)}
        await self.wait_quiet(2.0, 45)

    async def run(self, http):
        self.marks["start_local"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        url = gl.WS_URL
        async with http.ws_connect(url, headers={"Authorization": f"Bearer {gl.token()}"}, max_msg_size=0,
                                   heartbeat=20) as ws:
            self.ws = ws
            rt = asyncio.create_task(self.reader())
            await self.send({"type": "session.start", "event_id": "start", "session": {
                "model": self.cfg.get("model", "gpt-live-1"), "instructions": INSTRUCTIONS,
                "audio": {"format": {"type": "audio/pcm", "rate": RATE}, "output": {"voice": self.cfg["voice"]}}}})
            await asyncio.wait_for(self.ready.wait(), 20)
            if self.error:
                self.notes.append(f"setup error: {self.error}")
            else:
                st = asyncio.create_task(self.sender())
                await asyncio.sleep(0.3)
                try:
                    await asyncio.wait_for(self.scenario(), 420)
                except asyncio.TimeoutError:
                    self.notes.append("scenario timeout 420 s")
                self.marks["scenario_end"] = round(self.now(), 3)
                if self.cfg["kind"] == "live":
                    await self.send({"type": "session.close", "event_id": "close"})
                    try:
                        await asyncio.wait_for(self.closed.wait(), 15)
                    except asyncio.TimeoutError:
                        self.notes.append("no session.closed in 15 s")
                self.closed.set()
                await st
            await ws.close()
            rt.cancel()
        self.save()

    def save(self):
        d = self.out / self.tag
        d.mkdir(parents=True, exist_ok=True)
        with open(d / "events.jsonl", "w", encoding="utf-8") as f:
            for e in self.events:
                f.write(json.dumps(e, ensure_ascii=False) + "\n")
        gl.write_wav(d / "caller.wav", self.mic.pcm.tobytes())
        # agent audio on the caller's timeline, as the client played it
        t_mic = self.mic.t_start or 0.0
        n = int((max([c["end"] for c in self.player.chunks] + [self.now()]) - t_mic) * RATE) + RATE
        agent = array.array("h", bytes(2 * n))
        for c in self.player.chunks:
            s = array.array("h", c["data"])
            off = int(round((c["start"] - t_mic) * RATE))
            if off < 0:
                s, off = s[-off:], 0
            end = min(n, off + len(s))
            if end > off:
                agent[off:end] = s[: end - off]
        gl.write_wav(d / "agent_played.wav", agent.tobytes())
        m = max(len(self.mic.pcm), n)
        cal = self.mic.pcm + array.array("h", bytes(2 * (m - len(self.mic.pcm))))
        agent += array.array("h", bytes(2 * (m - n)))
        st = array.array("h", bytes(4 * m))
        st[0::2], st[1::2] = cal, agent
        with wave.open(str(d / "conversation_stereo.wav"), "wb") as w:  # left = caller, right = agent
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes(st.tobytes())
        timeline = {"tag": self.tag, "config": self.cfg, "marks": self.marks, "notes": self.notes,
                    "mic_t_start": self.mic.t_start, "clips": self.mic.log, "stops": self.player.stops,
                    "dropped_seconds": round(self.player.dropped_s, 3),
                    "agent_chunks": [{k: round(v, 3) if isinstance(v, float) else v for k, v in c.items() if k != "data"}
                                     | {"voiced": rms(c["data"]) > 400 if c["data"] else False} for c in self.player.chunks]}
        (d / "timeline.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
