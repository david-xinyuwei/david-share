"""Retests: more calls for the rows of evidence.json that the first runs left as a hint or could not explain.

The plan (PLAN below) is written before the calls: `retest.py plan` saves it with the time and the hashes of the
scripts, and no stage starts without it. The stages:

  delegation       result 3   the one-line instructions in plain wording: client and Responses delegation, 15 times
                              each per model (client_deleg and responses_deleg of ab_run.py, as they are)
  app_stop         result 7   the calls of interruption.py with the "Immediate stop" instructions and the
                              instruction from the application only: 15 rounds with both voices
  second_sentence  result 6   a short call: one question and its answer, then "Okay, thanks.", 0.8 s and a second
                              question (steps 1 and 4 of duplex.Session.scenario), 30 calls per model
  first_speech     results 2, 6 and 7   why gpt-live-1.1 starts later in a call than after one sentence. One request
                              per call; the two instructions, the two requests and the two lines (with and without
                              the noise floor of duplex.py) in all 8 combinations, and the one-sentence test of
                              result 2 itself (ab_run.one_turn), 6 rounds

    python scripts/retest.py plan
    python scripts/retest.py <stage> [--reps N] [--canary]

Everything is written under $GPTLIVE_OUT/retest/, next to the records of the first runs and never over them. A
stage can be started again: finished pairs are skipped. --canary runs one round under retest/canary/, to see that a
stage works; those calls are not counted. retest_analyze.py turns the calls into retest/retest.json.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import random
import sys
from pathlib import Path

import aiohttp

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ab_run as ab  # noqa: E402
import duplex as dx  # noqa: E402
import gptlive as gl  # noqa: E402
import interruption as it  # noqa: E402

MODELS = ab.MODELS
BASE = ab.OUT / "retest"  # the plan and the counted calls
ROOT = BASE               # where this start writes: BASE, or BASE/canary with --canary
SCRIPTS = ("gptlive.py", "duplex.py", "duplex_analyze.py", "ab_run.py", "interruption.py", "retest.py")

AFTER_START_S = 2.0  # first_speech: the call is closed this long after the agent starts to answer
FIRST_SPEECH_VOICE = "marin"   # the voice the sessions of result 2 resolved to
SECOND_SENTENCE_VOICE = "cedar"  # the voice of the duplex stage of ab_run.py
INSTRUCTIONS = {"phone": dx.INSTRUCTIONS,      # the calls of duplex.py and interruption.py
                "one-sentence": ab.INSTR_LANG}  # the languages stage of ab_run.py (result 2)
REQUESTS = {"story": dx.CLIPS["ask_story"],  # opens every call of interruption.py
            "ship": dx.CLIPS["ship"]}        # the English shipping request of the languages stage
LINES = ("noise", "silent")  # noise: the floor of duplex.Mic, about -60 dBFS; silent: zeros, as ab_run.one_turn sends
CELLS = [(i, r, n) for i in INSTRUCTIONS for r in REQUESTS for n in LINES]
ONE_TURN = "one-turn"  # the ninth condition of a round: ab_run.one_turn with the shipping request
ORDER_SEED = 20261212

PLAN = {
    "written": "before the first call of the retests",
    "why": "The first runs left these rows of evidence.json as a hint (p between 0.05 and 0.2), or solid without "
           "a cause. Each retest repeats one of them with more calls, or changes one condition at a time.",
    "rules": {
        "sample": "the numbers of calls below are fixed in advance; no stage is stopped or extended because of "
                  "what its calls show",
        "failed_calls": "a call that ends with an error stays in the record and is reported; its pair is not "
                        "made again",
        "canary": "calls under retest/canary/ only show that a stage runs; they are not counted",
        "counted": "every row counts its calls by the rule the first run used for that row; the count over all "
                   "calls is written next to it",
        "tests": "two-sided, the tests of evidence.py; the eight planned rows are corrected together (Holm)",
        "first_runs": "the records of the first runs are not changed and their calls are not added to the retest",
    },
    "stages": {
        "delegation": {"reps": 15, "per_model": 30, "arms": "plain wording only, both models"},
        "app_stop": {"reps": 15, "per_model": 30, "prompts": ["immediate-stop"], "probes": ["app_stop"],
                     "voices": it.VOICES},
        "second_sentence": {"reps": 30, "per_model": 30, "voice": SECOND_SENTENCE_VOICE},
        "first_speech": {"reps": 6, "per_model": 54, "voice": FIRST_SPEECH_VOICE,
                         "cells": ["_".join(c) for c in CELLS] + [ONE_TURN], "after_start_s": AFTER_START_S,
                         "order_seed": ORDER_SEED},
    },
    "rows": [
        {"key": "retest_delegation_one_line", "retests": "delegation_one_line", "stage": "delegation",
         "test": "fisher", "measure": "sessions with at least one delegation, of all sessions of the model"},
        {"key": "retest_app_stop_not_stopped", "retests": "app_stop_not_stopped", "stage": "app_stop",
         "test": "fisher", "measure": "calls in which the model did not stop (yielded is false), of the calls that "
                                      "count by the rules of interruption_analyze.py"},
        {"key": "retest_story_start", "retests": "story_start", "stage": "app_stop", "test": "wilcoxon",
         "measure": "seconds from the end of the story request to the first speech, pairs in which both calls "
                    "count (story_start_valid)"},
        {"key": "retest_call_talk_over", "retests": "call_talk_over", "stage": "second_sentence", "test": "fisher",
         "measure": "calls in which the model spoke during the caller's second sentence, of the calls that "
                    "reached it"},
        {"key": "retest_call_short_question", "retests": "call_short_question", "stage": "second_sentence",
         "test": "wilcoxon", "measure": "seconds from the end of the short question to the first speech, pairs"},
        {"key": "first_speech_instructions", "retests": None, "stage": "first_speech", "test": "wilcoxon",
         "measure": "how much later gpt-live-1.1 starts than gpt-live-1 in a pair: the change of that difference "
                    "between the two instructions, in cells of the same round with the same request and line"},
        {"key": "first_speech_request", "retests": None, "stage": "first_speech", "test": "wilcoxon",
         "measure": "the same change between the two requests, same round, instructions and line"},
        {"key": "first_speech_line", "retests": None, "stage": "first_speech", "test": "wilcoxon",
         "measure": "the same change between the line with the noise floor and the silent line, same round, "
                    "instructions and request"},
    ],
    "first_speech_counted": "a call counts when the agent started and did not speak while the caller was speaking. "
                            "The rule of the first run (the caller's transcript began more than 0.5 s later than "
                            "usual) was set for one request on a line with the noise floor, so here it is "
                            "reported next to the main numbers and does not decide them.",
    "not_tested": "the numbers of each cell, the one-turn condition, delegation by kind and the calls left out are "
                  "reported without a test",
}


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def ensure_clips(folder: Path, names: dict) -> dict:
    """The caller's clips as trimmed samples; a clip that is not in the folder yet is made with text to speech."""
    folder.mkdir(parents=True, exist_ok=True)
    meta, out = {}, {}
    for name, (text, voice) in names.items():
        p = folder / f"{name}.wav"
        if not p.exists():
            gl.write_wav(p, gl.tts(text, voice[:5], voice))
        out[name] = dx.trim(dx.read_wav(p))
        meta[name] = {"text": text, "voice": voice, "seconds_trimmed": round(len(out[name]) / dx.RATE, 3),
                      "sha256": sha256(p)}
    (folder / "clips.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def record(stage: str, a, **more) -> dict:
    here = Path(__file__).resolve().parent
    return {"stage": stage, "started_utc": it.utc(), "region": gl.REGION, "models": MODELS, "reps": a.reps,
            "canary": a.canary, "python": sys.version.split()[0], "aiohttp": aiohttp.__version__,
            "scripts_sha256": {n: sha256(here / n) for n in SCRIPTS}} | more | {"calls": []}


def write_log(out: Path, rec: dict) -> None:
    runs = out / "runs"
    runs.mkdir(parents=True, exist_ok=True)
    rec["ended_utc"] = it.utc()
    name = "run_" + rec["started_utc"].replace(":", "").replace("-", "") + ".json"
    (runs / name).write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")


class Stop:
    """Three pairs in a row with a failed call stop the stage, as in interruption.py."""

    def __init__(self):
        self.bad = 0

    def after(self, failed: bool) -> None:
        self.bad = self.bad + 1 if failed else 0
        if self.bad >= 3:
            raise SystemExit("STOP three pairs in a row had a call that failed; see the notes above")


async def pair(http, folder: Path, rep: int, make, complete, rec: dict, where: dict):
    """Both models get the same call at the same moment. Returns None when the pair was finished before, else
    whether a call failed. make(tag, model) -> a duplex.Session; complete(steps) -> the call got to its end."""
    tags = [f"{m}__r{rep}" for m in MODELS]
    if all((folder / t / "timeline.json").exists() for t in tags):
        return None
    if any((folder / t).exists() for t in tags):
        raise SystemExit(f"refusing to overwrite a half-written pair: {folder} {tags}")
    calls = [make(t, m) for t, m in zip(tags, MODELS)]
    res = await asyncio.gather(*(c.run(http) for c in calls), return_exceptions=True)
    failed = False
    for c, e in zip(calls, res):
        if isinstance(e, Exception):
            c.notes.append(f"exception {type(e).__name__}: {e}")
            try:
                c.save()
            except Exception:
                pass
        failed |= bool(c.error) or isinstance(e, Exception) or not complete(c.marks.get("steps", {}))
        row = where | {"tag": c.tag, "ended_utc": it.utc(), "error": c.error,
                       "notes": [n for n in c.notes if not n.startswith("sender stopped")]}
        rec["calls"].append(row)
        print(json.dumps(row, ensure_ascii=False), flush=True)
    return failed


# ------------------------------------------------------------------ delegation (result 3)
async def st_delegation(a) -> None:
    ab.OUT = ROOT  # client_deleg and responses_deleg write under ab.OUT / "delegation"
    path = ROOT / "delegation.json"
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    done = {(r["stage"], r["model"], r["rep"]) for r in rows}
    ab.clip("order_en", gl.ORDER_Q, *gl.EN_VOICE)
    ab.clip("math_en", gl.MATH_Q, *gl.EN_VOICE)
    rec = record("delegation", a, backend=ab.BACKEND,
                 clips=json.loads((ROOT / "inputs" / "clips.json").read_text(encoding="utf-8")))
    for rep in range(1, a.reps + 1):  # one client pair, one Responses pair, so both kinds are spread over the run
        for fn, tag in ((ab.client_deleg, "client_delegation"), (ab.responses_deleg, "responses_delegation")):
            have = [m for m in MODELS if (tag, m, rep) in done]
            if len(have) == len(MODELS):
                continue
            if have:
                raise SystemExit(f"refusing to add to a half-written pair: {tag} round {rep} has {have}")
            res = await asyncio.gather(*(ab.guarded(fn(m, "plain", rep, "one-line"),
                                                    {"stage": tag, "prompt": "one-line", "model": m,
                                                     "style": "plain", "rep": rep}) for m in MODELS))
            rows += res
            path.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
            for r in res:
                rec["calls"].append({"kind": tag, "rep": rep, "tag": r["model"], "ended_utc": it.utc(),
                                     "error": r.get("start_error") or r.get("exception")})
                print(ab.short(r), "| delegations", len(r.get("delegations") or []), flush=True)
            write_log(ROOT / "delegation", rec)


# ------------------------------------------------------------------ app_stop (result 7)
async def st_app_stop(a) -> None:
    it.OUT = ROOT  # interruption.run writes under it.OUT / "interruption"
    s = PLAN["stages"]["app_stop"]
    await it.run(argparse.Namespace(reps=a.reps, voices=s["voices"], prompts=s["prompts"], probes=s["probes"]))


# ------------------------------------------------------------------ second_sentence (result 6)
class SecondSentence(dx.Session):
    """One question and its answer, then two sentences 0.8 s apart: steps 1 and 4 of duplex.Session.scenario, with
    the same waits, so that duplex_analyze.analyze reads the call."""

    CLIPS = ("q_puppy", "ok_thanks", "fun_fact")

    async def scenario(self):
        S = self.marks.setdefault("steps", {})
        await asyncio.sleep(1.5)
        r = await self.say("q_puppy")
        S["q_puppy"] = {"user": r, "agent_start": await self.wait_start(r["onset"], 20)}
        await self.wait_quiet(1.5, 40)
        c = await self.say("ok_thanks")
        await asyncio.sleep(0.8)
        d = await self.say("fun_fact")
        S["two_sentences"] = {"first": c, "second": d, "pause_s": 0.8,
                              "agent_start_after_first": await self.wait_start(c["end"], 20)}
        await self.wait_quiet(2.0, 45)


async def st_second_sentence(a) -> None:
    out = ROOT / "second_sentence"
    clips = ensure_clips(out / "clips", {k: dx.CLIPS[k] for k in SecondSentence.CLIPS})
    rec = record("second_sentence", a, voice=SECOND_SENTENCE_VOICE,
                 clips=json.loads((out / "clips" / "clips.json").read_text(encoding="utf-8")))
    stop = Stop()
    async with aiohttp.ClientSession() as http:
        for rep in range(1, a.reps + 1):
            failed = await pair(http, out, rep, lambda t, m: SecondSentence(
                t, {"kind": "live", "voice": SECOND_SENTENCE_VOICE, "model": m}, clips, out),
                lambda steps: "two_sentences" in steps, rec, {"rep": rep})
            if failed is not None:
                write_log(out, rec)
                stop.after(failed)


# ------------------------------------------------------------------ first_speech (results 2, 6 and 7)
class Silent:
    """In place of the random generator of duplex.Mic: a line with zeros between the caller's clips."""

    def randint(self, a, b):
        return 0


class FirstSpeech(dx.Session):
    """One request with the instructions and the line of its cell; closed AFTER_START_S after the agent starts."""

    def __init__(self, tag, cfg, clips, out):
        super().__init__(tag, cfg, clips, out)
        if cfg["line"] == "silent":
            self.mic.rng = Silent()

    async def send(self, ev: dict):
        if ev.get("type") == "session.start":  # duplex.Session starts every call with duplex.INSTRUCTIONS
            ev["session"]["instructions"] = self.cfg["instructions"]
        await super().send(ev)

    async def scenario(self):
        S = self.marks.setdefault("steps", {})
        await asyncio.sleep(1.0)
        r = await self.say(self.cfg["request"])
        st = await self.wait_start(r["end"] - 0.3, 25)
        S["request"] = {"user": r, "agent_start": st}
        if st is None:
            self.notes.append("the agent never started")
        else:
            await asyncio.sleep(AFTER_START_S)


async def one_turn_pair(out: Path, rep: int, pcm: bytes, rec: dict):
    """The one-sentence test of result 2: ab_run.one_turn with the instructions and the request of the languages
    stage. Returns None when the pair was finished before, else whether a call failed."""
    path = out / "one_turn.json"
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    have = [r["model"] for r in rows if r["rep"] == rep]
    if len(have) == len(MODELS):
        return None
    if have:
        raise SystemExit(f"refusing to add to a half-written pair: one-turn round {rep} has {have}")
    metas = [{"stage": "first_speech", "cell": ONE_TURN, "model": m, "rep": rep} for m in MODELS]
    res = await asyncio.gather(*(ab.guarded(ab.one_turn(x["model"], f"ship_r{rep}", out / ONE_TURN / x["model"], pcm,
                                                        ab.INSTR_LANG, x), x) for x in metas))
    rows += res
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    for r in res:
        row = {"cell": ONE_TURN, "rep": rep, "tag": f"{r['model']}__r{rep}", "ended_utc": it.utc(),
               "error": r.get("start_error") or r.get("exception"), "notes": []}
        rec["calls"].append(row)
        print(json.dumps(row, ensure_ascii=False), flush=True)
    return any(not r.get("started") or r.get("first_voice_after_user_end_s") is None for r in res)


async def st_first_speech(a) -> None:
    out = ROOT / "first_speech"
    clips = ensure_clips(out / "clips", REQUESTS)
    order = {rep: random.Random(ORDER_SEED + rep).sample(["_".join(c) for c in CELLS] + [ONE_TURN], len(CELLS) + 1)
             for rep in range(1, a.reps + 1)}
    rec = record("first_speech", a, voice=FIRST_SPEECH_VOICE, after_start_s=AFTER_START_S, order=order,
                 clips=json.loads((out / "clips" / "clips.json").read_text(encoding="utf-8")))
    cells = {"_".join(c): c for c in CELLS}
    stop = Stop()
    async with aiohttp.ClientSession() as http:
        for rep in range(1, a.reps + 1):  # every condition once per round, in an order drawn for the round
            for name in order[rep]:
                if name == ONE_TURN:
                    failed = await one_turn_pair(out, rep, clips["ship"].tobytes(), rec)
                else:
                    i, r, n = cells[name]
                    failed = await pair(http, out / name, rep, lambda t, m: FirstSpeech(
                        t, {"kind": "live", "voice": FIRST_SPEECH_VOICE, "model": m, "cell": name, "prompt": i,
                            "request": r, "line": n, "instructions": INSTRUCTIONS[i]}, clips, out / name),
                        lambda steps: (steps.get("request") or {}).get("agent_start") is not None, rec,
                        {"cell": name, "rep": rep})
                if failed is not None:
                    write_log(out, rec)
                    stop.after(failed)


STAGES = {"delegation": st_delegation, "app_stop": st_app_stop, "second_sentence": st_second_sentence,
          "first_speech": st_first_speech}


def st_plan() -> None:
    p = BASE / "plan.json"
    if p.exists():
        raise SystemExit(f"{p} exists: the plan is written once, before the calls")
    here = Path(__file__).resolve().parent
    BASE.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(PLAN | {"written_utc": it.utc(), "scripts_sha256": {n: sha256(here / n) for n in SCRIPTS}},
                            ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"RETEST_PLAN=WRITTEN {p}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["plan", *STAGES])
    ap.add_argument("--reps", type=int)
    ap.add_argument("--canary", action="store_true")
    a = ap.parse_args()
    if a.stage == "plan":
        st_plan()
        raise SystemExit(0)
    if not (BASE / "plan.json").exists():
        raise SystemExit("No retest/plan.json: run python scripts/retest.py plan first, before any call")
    if a.canary:
        ROOT = BASE / "canary"
    a.reps = 1 if a.canary else a.reps or PLAN["stages"][a.stage]["reps"]
    ROOT.mkdir(parents=True, exist_ok=True)
    if not gl.RESOURCE:
        raise SystemExit("Set GPTLIVE_ACCOUNT to the name of your Foundry resource (README, step 2)")
    gl.token()
    it.keep_awake(True)
    try:
        asyncio.run(STAGES[a.stage](a))
    finally:
        it.keep_awake(False)
    print(f"RETEST_STAGE=DONE {a.stage} reps {a.reps}" + (" canary" if a.canary else ""))
