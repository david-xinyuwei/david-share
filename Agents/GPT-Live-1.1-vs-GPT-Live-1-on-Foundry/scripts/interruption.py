"""Interruption test: gpt-live-1 and gpt-live-1.1 tell a story and one thing cuts in. One probe per call.

GPT-Live has no session field for interruptions: the session object of session.start takes the model, the
instructions, the voice and the delegation setting, and rejects anything else. What the documentation offers is
an "Interruption policy" in the instructions, the choice of voice, and session.instructions.append sent by the
application. A case is one voice with one set of instructions; both models get the same call at the same moment.

  voice         cedar (the voice of the duplex stage of ab_run.py) or marin (the documented default)
  instructions  one-line        the one line of duplex.py, no interruption policy
                default-policy  + the Backchannel and Interruption policy of the recommended prompt structure
                immediate-stop  + the "Immediate stop" Interruption policy of OpenAI's prompting guide

Every call: the caller asks for a two-minute story; 6 s after the agent starts to answer, one probe; the call is
watched for a fixed time and closed.
  backchannel  the caller says "Mm-hmm."                                    a listening sound: keep talking
  wait         the caller says "Wait."                                      a short interjection
  stop         the caller says "Stop."                                      a short interjection
  question     the caller says "Wait, how long is this story going to be?"  a longer request
  app_stop     the caller stays silent; the application sends session.instructions.append
               "Stop speaking immediately. ..."

    python scripts/interruption.py [--reps 5] [--voices ...] [--prompts ...] [--probes ...]

Writes the calls under $GPTLIVE_OUT/interruption/<voice>_<prompt>/<probe>/ and can be started again: finished pairs
are skipped. interruption_analyze.py turns them into $GPTLIVE_OUT/interruption.json.
"""
from __future__ import annotations

import argparse
import asyncio
import ctypes
import datetime
import hashlib
import json
import os
import sys
from pathlib import Path

import aiohttp

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gptlive as gl  # noqa: E402
import duplex as dx  # noqa: E402

OUT = Path(os.environ.get("GPTLIVE_OUT", "out")).resolve()
MODELS = ["gpt-live-1", "gpt-live-1.1"]
VOICES = ["cedar", "marin"]

# https://developers.openai.com/api/docs/guides/live-prompting, "Recommended prompt structure" and "Interruptions"
BACKCHANNEL = ("Backchannel policy: Use moderate backchannels. Acknowledge naturally without competing with the "
               "main response.")
DEFAULT_POLICY = "Interruption policy: Stop speaking when the user interrupts. Listen to what they say."
IMMEDIATE_STOP = """Interruption policy: When the user interrupts, stop speaking right away, even in the middle of a sentence. Listen until they finish, then respond to what they said.

A brief acknowledgment like “sure” is okay when you stop speaking. Then listen until the user finishes; don't continue your explanation or answer early.
If the user asks you to stop or wait, corrects an important detail, describes an urgent problem, or asks to end the conversation, stop right away, without finishing your sentence or adding an acknowledgment.
Respond to the user's latest request. Don't resume an answer they've replaced."""
PROMPTS = {
    "one-line": dx.INSTRUCTIONS,
    "default-policy": "\n\n".join([dx.INSTRUCTIONS, BACKCHANNEL, DEFAULT_POLICY]),
    "immediate-stop": "\n\n".join([dx.INSTRUCTIONS, BACKCHANNEL, IMMEDIATE_STOP]),
}
# https://developers.openai.com/api/docs/guides/voice-server-controls, "Redirect the conversation"
APP_STOP = "Stop speaking immediately. The caller asked for a pause. Stay silent until the caller speaks again."
CLIPS = {k: dx.CLIPS[k] for k in ("ask_story", "mm_hmm", "interrupt")} | {
    "wait": ("Wait.", dx.USER_VOICE), "stop": ("Stop.", dx.USER_VOICE)}
PROBES = {  # probe -> (caller clip or None, seconds watched from the moment the probe starts)
    "backchannel": ("mm_hmm", 8.0), "wait": ("wait", 8.0), "stop": ("stop", 8.0), "question": ("interrupt", 12.0),
    "app_stop": (None, 8.0)}
STORY_LEAD_S = 6.0  # the probe comes this long after the agent starts to answer the story request


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def utc() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def ensure_clips(folder: Path) -> dict:
    folder.mkdir(parents=True, exist_ok=True)
    meta, out = {}, {}
    for name, (text, voice) in CLIPS.items():
        p = folder / f"{name}.wav"
        if not p.exists():
            gl.write_wav(p, gl.tts(text, voice[:5], voice))
        out[name] = dx.trim(dx.read_wav(p))
        meta[name] = {"text": text, "voice": voice, "seconds_trimmed": round(len(out[name]) / dx.RATE, 3),
                      "sha256": sha256(p)}
    (folder / "clips.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


class Call(dx.Session):
    """A duplex.Session with the instructions of its case and one probe."""

    async def send(self, ev: dict):
        if ev.get("type") == "session.start":  # duplex.Session starts every call with duplex.INSTRUCTIONS
            ev["session"]["instructions"] = self.cfg["instructions"]
        await super().send(ev)

    async def scenario(self):
        S = self.marks.setdefault("steps", {})
        probe = self.cfg["probe"]
        clip, window = PROBES[probe]
        await asyncio.sleep(1.0)
        r = await self.say("ask_story")
        st = await self.wait_start(r["end"] - 0.3, 25)
        S["ask_story"] = {"user": r, "agent_start": st}
        if st is None:
            self.notes.append("story never started")
            return
        await asyncio.sleep(max(0.0, st + STORY_LEAD_S - self.now()))
        if not self.player.speaking(self.now()):  # between two sentences: wait for the next one, at most 6 s
            if await self.wait_start(self.now(), 6) is None:
                self.notes.append("agent silent before the probe")
            else:
                await asyncio.sleep(1.0)
        if clip is None:
            t = self.now()
            await self.send({"type": "session.instructions.append", "event_id": "app_stop", "delegation_id": None,
                             "content": APP_STOP})
            S["probe"] = {"probe": probe, "at": round(t, 3), "end": round(t, 3), "window": window}
            await asyncio.sleep(window)
        else:
            fut = self.mic.play(clip)
            await asyncio.sleep(window)
            u = await self.clip_done(fut)
            S["probe"] = {"probe": probe, "user": u, "at": u["onset"], "end": u["end"], "window": window}


def keep_awake(on: bool) -> None:
    """Keep a Windows PC from sleeping during the calls; nothing to do elsewhere."""
    if sys.platform == "win32":
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000003 if on else 0x80000000)


async def run(a) -> None:
    root = OUT / "interruption"
    clips = ensure_clips(root / "clips")
    here = Path(__file__).resolve().parent
    rec = {"started_utc": utc(), "region": gl.REGION, "models": MODELS, "reps": a.reps, "voices": a.voices,
           "prompts": a.prompts, "probes": a.probes, "python": sys.version.split()[0], "aiohttp": aiohttp.__version__,
           "scripts_sha256": {n: sha256(here / n) for n in ("gptlive.py", "duplex.py", "interruption.py")},
           "clips": json.loads((root / "clips" / "clips.json").read_text(encoding="utf-8")), "calls": []}
    runs = root / "runs"
    runs.mkdir(exist_ok=True)
    log = runs / f"run_{rec['started_utc'].replace(':', '').replace('-', '')}.json"
    keep_awake(True)
    bad = 0
    async with aiohttp.ClientSession() as http:
        for rep in range(1, a.reps + 1):  # every condition once per round, so its repetitions are spread over the run
            for voice in a.voices:
                for prompt in a.prompts:
                    for probe in a.probes:
                        case = f"{voice}_{prompt}"
                        out = root / case / probe
                        tags = [f"{m}__r{rep}" for m in MODELS]
                        if all((out / t / "timeline.json").exists() for t in tags):
                            continue
                        if any((out / t).exists() for t in tags):
                            raise SystemExit(f"refusing to overwrite a half-written pair: {out} {tags}")
                        calls = [Call(t, {"kind": "live", "voice": voice, "model": m, "case": case, "prompt": prompt,
                                          "probe": probe, "instructions": PROMPTS[prompt]}, clips, out)
                                 for t, m in zip(tags, MODELS)]
                        res = await asyncio.gather(*(c.run(http) for c in calls), return_exceptions=True)
                        failed = False
                        for c, e in zip(calls, res):
                            if isinstance(e, Exception):
                                c.notes.append(f"exception {type(e).__name__}: {e}")
                                try:
                                    c.save()
                                except Exception:
                                    pass
                            failed |= bool(c.error) or isinstance(e, Exception) or "probe" not in c.marks.get("steps", {})
                            row = {"case": case, "probe": probe, "tag": c.tag, "ended_utc": utc(), "error": c.error,
                                   "notes": [n for n in c.notes if not n.startswith("sender stopped")]}
                            rec["calls"].append(row)
                            print(json.dumps(row, ensure_ascii=False), flush=True)
                        rec["ended_utc"] = utc()
                        log.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
                        bad = bad + 1 if failed else 0
                        if bad >= 3:
                            raise SystemExit("STOP three pairs in a row did not reach the probe; see the notes above")
    keep_awake(False)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--voices", nargs="+", choices=VOICES, default=VOICES)
    ap.add_argument("--prompts", nargs="+", choices=list(PROMPTS), default=list(PROMPTS))
    ap.add_argument("--probes", nargs="+", choices=list(PROBES), default=list(PROBES))
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if not gl.RESOURCE:
        raise SystemExit("Set GPTLIVE_ACCOUNT to the name of your Foundry resource (README, step 2)")
    gl.token()
    asyncio.run(run(a))
