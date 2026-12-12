"""Numbers of the retests (retest.py), from their calls.

    python scripts/retest_analyze.py   reads the calls under $GPTLIVE_OUT/retest/ and writes there:
                                         interruption.json     the app_stop calls, read by interruption_analyze.py
                                         second_sentence.json  one row per call of the second_sentence stage
                                         first_speech.json     one row per call of the first_speech stage
                                         retest.json           the plan and the numbers of every stage that has calls

A stage without calls is left out. Nothing is tested here: evidence.py reads these files and tests the planned rows.

second_sentence: the measures of duplex_analyze.py for the short question and the two sentences. A call counts when
it reached the two sentences, as in the first run; the count over the calls whose caller audio arrived on time
(the delay measure of duplex_analyze.py) is written next to it.

first_speech: seconds from the end of the request to the agent's first speech (first_speech_after_request_s, the
measure of interruption_analyze.py for the story request). A call counts when the agent started and did not speak
while the caller was speaking. on_time is the rule of the first run (the caller's transcript did not begin more
than 0.5 s later than usual); the numbers over the calls that also pass it are written next to the main ones. The
two calls of a round with the same cell are a pair; difference = gpt-live-1.1 minus gpt-live-1. For each of the
three conditions, change = the difference with the second setting minus the difference with the first, between the
two pairs of a round that differ in that condition only (one-sentence minus phone, ship minus story, silent minus
noise): negative when gpt-live-1.1's delay shrinks.
"""
from __future__ import annotations

import array
import json
import math
import statistics
import sys
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ab_run as ab  # noqa: E402
import duplex as dx  # noqa: E402
import duplex_analyze as da  # noqa: E402
import interruption as it  # noqa: E402
import interruption_analyze as ia  # noqa: E402
import retest as rt  # noqa: E402

ROOT = rt.BASE
M1, M2 = rt.MODELS
RATE_USD_PER_MIN = ia.RATE_USD_PER_MIN
FACTORS = {"instructions": (0, list(rt.INSTRUCTIONS)), "request": (1, list(rt.REQUESTS)), "line": (2, list(rt.LINES))}
# the caller's line of duplex.Mic: random.randint(-33, 33) is added to every sample, also while the caller speaks
NOISE_LINE = "white noise on the caller's audio, every sample between -33 and 33 of a full scale of 32768, RMS about 19"


def med(xs, digits: int = 2):
    xs = [x for x in xs if x is not None]
    return round(statistics.median(xs), digits) if xs else None


def events(d: Path) -> list[dict]:
    return [json.loads(x) for x in (d / "events.jsonl").read_text(encoding="utf-8").splitlines()]


def billed(ev: list[dict]) -> float:
    return sum((e["ev"].get("usage") or {}).get("seconds") or 0 for e in ev if e["ev"].get("type") == "session.closed")


def sent_start(ev: list[dict]) -> dict:
    return next(e["ev"]["session"] for e in ev if e["dir"] == "out" and e["ev"].get("type") == "session.start")


def window(runs: list[dict]) -> dict:
    """First start and last end of the runs of a stage, and the minutes its starts ran."""
    if not runs:
        return {}
    return {"started_utc": min(r["started_utc"] for r in runs), "ended_utc": max(r["ended_utc"] for r in runs),
            "minutes": round(sum(ia.seconds_between(r["started_utc"], r["ended_utc"]) for r in runs) / 60, 1),
            "starts": len(runs), "scripts_sha256": runs[-1]["scripts_sha256"]}


def runs_of(folder: Path) -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted((folder / "runs").glob("run_*.json"))]


# ------------------------------------------------------------------ delegation
def delegation_by_model(rows: list[dict]) -> dict:
    """Per model: sessions, sessions with at least one delegation, and the same per kind of delegation."""
    def table(rs, kind):
        said = [(r.get("output_transcript") or "") for r in rs]
        ok = (lambda t: "friday" in t.lower()) if kind == "client_delegation" else ab.g.says_391
        return {"n": len(rs), "started": sum(1 for r in rs if r.get("started")),
                "delegated": sum(1 for r in rs if r.get("delegations")),
                "answer_spoken": sum(1 for t in said if ok(t)), "silent": sum(1 for t in said if not t.strip())}

    by = {}
    for m in (M1, M2):
        rs = [r for r in rows if r["model"] == m]
        by[m] = {"n": len(rs), "started": sum(1 for r in rs if r.get("started")),
                 "delegated": sum(1 for r in rs if r.get("delegations")),
                 "billed_seconds": round(sum(r.get("final_usage_seconds") or 0 for r in rs), 1)}
        for kind in ("client_delegation", "responses_delegation"):
            by[m][kind] = table([r for r in rs if r["stage"] == kind], kind)
    return by


def delegation(root: Path) -> dict | None:
    path = root / "delegation.json"
    if not path.exists():
        return None
    rows = json.loads(path.read_text(encoding="utf-8"))
    for r in rows:  # what was sent is in every row; a session that ended with an exception has no such row
        want = ab.g.LIVE_DELEGATE_INSTR if r["stage"] == "client_delegation" else ab.g.ALWAYS_DELEGATE
        if "exception" not in r and (r.get("instructions"), r.get("style"), r.get("prompt")) != (
                want, "plain", "one-line"):
            raise SystemExit(f"STOP delegation {r['stage']} {r['model']} round {r['rep']}: not the one-line "
                             "instructions in plain wording")
    return {"sessions": len(rows), "by_model": delegation_by_model(rows)} | window(runs_of(root / "delegation"))


# ------------------------------------------------------------------ app_stop
def app_stop(root: Path) -> dict | None:
    if not list((root / "interruption").glob("*/*/*__r*/timeline.json")):
        return None
    it.OUT = root  # interruption_analyze.main reads it.OUT / "interruption" and writes it.OUT / "interruption.json"
    ia.main()
    I = json.loads((root / "interruption.json").read_text(encoding="utf-8"))
    probes = {t["probe"] for t in I["by_probe"]}
    if probes != {"app_stop"} or set(I["runs"][0]["prompts"]) != {"immediate-stop"}:
        raise SystemExit(f"STOP the app_stop stage holds other calls: probes {sorted(probes)}")

    def pick(tab):
        return {t["model"]: {k: t[k] for k in ("calls", "valid", "yielded", "yield_median_s", "yield_quartiles_s",
                                               "yield_within_2s", "spoke_again_later", "acknowledged_after_median_s")}
                for t in tab if t["probe"] == "app_stop"}
    s = I["story_start"]
    keep = ("by_model", "pairs", f"{M2}_later", f"{M1}_later", "same_time", "difference_1.1_minus_1_median_s",
            "difference_quartiles_s")
    return {"sessions": I["calls_total"], "calls_valid": I["calls_valid"], "by_model": pick(I["by_probe"]),
            "all_calls": pick(I["all_calls"]["by_probe"]), "left_out": I["invalid_by_model"],
            "story_start": {k: s[k] for k in keep} | {"all_calls": {k: s["all_calls"][k] for k in keep}},
            "billed_seconds": I["billed_seconds"], "started_utc": I["run_summary"]["started_utc"],
            "ended_utc": I["run_summary"]["ended_utc"], "minutes": I["run_summary"]["minutes"],
            "starts": I["run_summary"]["runs"], "scripts_sha256": I["runs"][-1]["scripts_sha256"]}


# ------------------------------------------------------------------ second_sentence
def second_sentence_tables(calls: list[dict]) -> tuple[dict, dict]:
    """Per model, and the two calls of a round as a pair."""
    by = {}
    for m in (M1, M2):
        rs = [c for c in calls if c["model"] == m]
        got = [c for c in rs if c["reached"]]
        over = [c for c in got if c["talked_over"]]
        by[m] = {"calls": len(rs), "reached": len(got), "talked_over": len(over),
                 "reached_on_time": sum(1 for c in got if c["on_time"]),
                 "talked_over_on_time": sum(1 for c in over if c["on_time"]),
                 "overlap_median_s": med([c["agent_voice_during_second_sentence_s"] for c in over]),
                 "spoke_in_pause": sum(1 for c in got if c["agent_voice_in_pause_s"] > 0),
                 "first_voice_after_first_sentence_median_s": med([c["first_agent_voice_after_first_sentence_s"]
                                                                   for c in got]),
                 "reply_after_second_median_s": med([c["reply_latency_after_second_s"] for c in got]),
                 "short_q_n": sum(1 for c in rs if c["short_q_latency_s"] is not None),
                 "short_q_median_s": med([c["short_q_latency_s"] for c in rs]),
                 "billed_seconds": round(sum(c["billed_seconds"] for c in rs), 1)}
    idx = {m: {c["rep"]: c for c in calls if c["model"] == m} for m in (M1, M2)}
    both = [r for r in idx[M1] if r in idx[M2] and idx[M1][r]["reached"] and idx[M2][r]["reached"]]
    d = [round(idx[M2][r]["short_q_latency_s"] - idx[M1][r]["short_q_latency_s"], 3) for r in sorted(idx[M1])
         if r in idx[M2] and None not in (idx[M1][r]["short_q_latency_s"], idx[M2][r]["short_q_latency_s"])]
    pairs = {"both_reached": len(both),
             "both_talked_over": sum(1 for r in both if idx[M1][r]["talked_over"] and idx[M2][r]["talked_over"]),
             f"only_{M1}_talked_over": sum(1 for r in both if idx[M1][r]["talked_over"]
                                           and not idx[M2][r]["talked_over"]),
             f"only_{M2}_talked_over": sum(1 for r in both if idx[M2][r]["talked_over"]
                                           and not idx[M1][r]["talked_over"]),
             "neither_talked_over": sum(1 for r in both if not idx[M1][r]["talked_over"]
                                        and not idx[M2][r]["talked_over"]),
             "short_q_pairs": len(d), "short_q_difference_1.1_minus_1_s": d,
             "short_q_difference_median_s": med(d), "short_q_difference_quartiles_s": ia.quartiles(d),
             f"short_q_{M2}_later": sum(1 for x in d if x > 0), f"short_q_{M1}_later": sum(1 for x in d if x < 0)}
    return by, pairs


def second_sentence(root: Path) -> dict | None:
    folder = root / "second_sentence"
    dirs = sorted(d for d in folder.glob("*__r*") if (d / "timeline.json").exists())
    if not dirs:
        return None
    calls = []
    for d in dirs:
        ev = events(d)
        sent = sent_start(ev)
        model, rep = d.name.rsplit("__r", 1)
        if (sent["instructions"], sent["audio"]["output"]["voice"], sent["model"]) != (
                dx.INSTRUCTIONS, rt.SECOND_SENTENCE_VOICE, model):
            raise SystemExit(f"STOP {d}: the session.start that was sent differs from retest.py")
        m = da.analyze(d)
        q, ts = m.get("q_short_latency") or {}, m.get("two_sentences")
        row = {"model": model, "rep": int(rep), "billed_seconds": billed(ev),
               "notes": [n for n in m["notes"] if not n.startswith("sender stopped")],
               "short_q_latency_s": q.get("latency_s"), "short_q_on_time": q.get("delivery_ok"),
               "reached": ts is not None}
        if ts:
            row |= {"pause_s": ts["pause_s"], "agent_voice_in_pause_s": ts["agent_voice_in_pause_s"],
                    "agent_voice_during_second_sentence_s": ts["agent_voice_during_second_sentence_s"],
                    "talked_over": ts["agent_voice_during_second_sentence_s"] > 0,
                    "first_agent_voice_after_first_sentence_s": ts["first_agent_voice_after_first_sentence_s"],
                    "reply_latency_after_second_s": ts["reply_latency_after_second_s"],
                    "on_time": ts["delivery_ok"], "heard": ts["user_items"], "reply_text": ts["reply_text"]}
        calls.append(row)
    by, pairs = second_sentence_tables(calls)
    out = {"method": {"voice": rt.SECOND_SENTENCE_VOICE, "instructions": dx.INSTRUCTIONS,
                      "caller_says": {k: dx.CLIPS[k][0] for k in rt.SecondSentence.CLIPS},
                      "first_question_after_s": 1.5, "quiet_before_thanks_s": 1.5, "pause_s": 0.8,  # as in retest.py
                      "line": NOISE_LINE, "delivery_delay_max_s": da.DELAY_MAX_S},
           "by_model": by, "pairs": pairs, "calls": calls}
    (root / "second_sentence.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8",
                                               newline="\n")
    return {"sessions": len(calls), "by_model": by, "pairs": pairs} | window(runs_of(folder))


# ------------------------------------------------------------------ first_speech
def line_rms(d: Path, seconds: float) -> float:
    """RMS of the caller's line before the request starts: about 19 with the noise floor, 0 on the silent line."""
    with wave.open(str(d / "caller.wav"), "rb") as w:
        x = array.array("h", w.readframes(w.getnframes()))
    s = x[int(0.1 * da.RATE): int((seconds - 0.1) * da.RATE)]
    return round(math.sqrt(sum(v * v for v in s) / len(s)), 1) if s else -1.0


def first_speech_call(d: Path) -> dict:
    tl = json.loads((d / "timeline.json").read_text(encoding="utf-8"))
    ev = events(d)
    cfg, st = tl["config"], tl["marks"].get("steps", {}).get("request")
    sent = sent_start(ev)
    if (sent["instructions"], sent["audio"]["output"]["voice"], sent["model"], cfg["instructions"]) != (
            rt.INSTRUCTIONS[cfg["prompt"]], rt.FIRST_SPEECH_VOICE, cfg["model"], rt.INSTRUCTIONS[cfg["prompt"]]):
        raise SystemExit(f"STOP {d}: the session.start that was sent differs from retest.py, cell {cfg['cell']}")
    row = {"cell": cfg["cell"], "instructions": cfg["prompt"], "request": cfg["request"], "line": cfg["line"],
           "model": cfg["model"], "rep": int(d.name.rsplit("__r", 1)[1]), "billed_seconds": billed(ev),
           "notes": [n for n in tl["notes"] if not n.startswith("sender stopped")]}
    if not st:
        return row | {"counted": False, "reason": "the call did not reach the request"}
    u = st["user"]
    rms = line_rms(d, u["onset"] - tl["mic_t_start"])
    if (cfg["line"] == "silent") != (rms == 0):
        raise SystemExit(f"STOP {d}: line {cfg['line']} but the caller's line before the request has RMS {rms}")
    talk = da.segments(da.voiced_frames(d / "agent_played.wav"), tl["mic_t_start"], 0.25)
    began = da.first_start_after(talk, u["onset"])
    during = da.overlap(talk, u["onset"], u["end"])
    heard = [e["t"] for e in ev if e["dir"] == "in" and e["ev"].get("type") == "session.input_transcript.delta"]
    first = next((t for t in heard if t >= u["onset"]), None)
    late = (round(max(0.0, first - u["onset"] - da.LIVE_TRANSCRIPT_LAG_S), 2)
            if first is not None and first - u["onset"] < 8 else None)
    said = "".join(e["ev"].get("delta", "") for e in ev
                   if e["dir"] == "in" and e["ev"].get("type") == "session.output_transcript.delta")
    reason = ("the agent never started" if began is None
              else "the agent spoke while the caller was speaking" if during > 0 else None)
    return row | {"first_speech_after_request_s": round(began - u["end"], 3) if began is not None else None,
                  "agent_voice_during_request_s": during, "request_delay_s": late,
                  "on_time": late is None or late <= da.DELAY_MAX_S, "line_rms": rms,
                  "agent_text": said.strip()[:200], "counted": reason is None, "reason": reason}


def times(calls: list[dict], on_time: bool = False) -> dict:
    """model -> {(cell, round): seconds to the first speech} over the calls that count; on_time=True: only the
    calls that also arrived on time."""
    return {m: {(c["cell"], c["rep"]): c["first_speech_after_request_s"] for c in calls
                if c["model"] == m and c["counted"] and (not on_time or c["on_time"])} for m in (M1, M2)}


def differences(calls: list[dict], on_time: bool = False) -> dict:
    """(cell, round) -> gpt-live-1.1 minus gpt-live-1, for the pairs in which both calls count."""
    t = times(calls, on_time)
    return {k: round(t[M2][k] - t[M1][k], 3) for k in sorted(t[M1]) if k in t[M2]}


def pair_stats(calls: list[dict], on_time: bool = False) -> dict:
    """Per model and per pair."""
    d = list(differences(calls, on_time).values())
    return {"by_model": {m: {"calls": sum(1 for c in calls if c["model"] == m), "counted": len(v),
                             "median_s": med(v.values()), "quartiles_s": ia.quartiles(v.values())}
                         for m, v in times(calls, on_time).items()},
            "pairs": len(d), f"{M2}_later": sum(1 for x in d if x > 0), f"{M1}_later": sum(1 for x in d if x < 0),
            "difference_1.1_minus_1_s": d, "difference_median_s": med(d), "difference_quartiles_s": ia.quartiles(d)}


def changes(calls: list[dict], factor: str, on_time: bool = False) -> dict:
    """The two pairs of a round that differ in one condition only: difference with the second setting minus the
    difference with the first."""
    pos, (a, b) = FACTORS[factor]
    diff = differences(calls, on_time)
    out = []
    for cell in rt.CELLS:
        if cell[pos] != a:
            continue
        other = list(cell)
        other[pos] = b
        for rep in sorted(r for (c, r) in diff if c == "_".join(cell)):
            if ("_".join(other), rep) in diff:
                out.append(round(diff["_".join(other), rep] - diff["_".join(cell), rep], 3))
    levels = {}
    for lv in (a, b):
        p = pair_stats([c for c in calls if c[factor] == lv], on_time)
        levels[lv] = {"pairs": p["pairs"], f"{M2}_later": p[f"{M2}_later"],
                      "difference_median_s": p["difference_median_s"],
                      "difference_quartiles_s": p["difference_quartiles_s"]}
    return {"first": a, "second": b, "levels": levels, "matched": len(out), "change_s": out,
            "change_median_s": med(out), "change_quartiles_s": ia.quartiles(out),
            "smaller_with_second": sum(1 for x in out if x < 0), "larger_with_second": sum(1 for x in out if x > 0)}


def first_speech_tables(calls: list[dict]) -> dict:
    """The eight cells, all of them together, the three conditions and the calls that do not count."""
    cells = []
    for cell in rt.CELLS:
        rs = [c for c in calls if c["cell"] == "_".join(cell)]
        if rs:
            p, q = pair_stats(rs), pair_stats(rs, on_time=True)
            cells.append({"cell": "_".join(cell), "instructions": cell[0], "request": cell[1], "line": cell[2]} | {
                k: p[k] for k in ("by_model", "pairs", f"{M2}_later", f"{M1}_later", "difference_median_s",
                                  "difference_1.1_minus_1_s")} | {
                "on_time": {k: q[k] for k in ("pairs", f"{M2}_later", "difference_median_s")}
                | {m: q["by_model"][m]["median_s"] for m in (M1, M2)}})
    p, q = pair_stats(calls), pair_stats(calls, on_time=True)
    overall = {k: p[k] for k in ("by_model", "pairs", f"{M2}_later", f"{M1}_later", "difference_median_s",
                                 "difference_quartiles_s")} | {
        "on_time": {k: q[k] for k in ("pairs", f"{M2}_later", "difference_median_s", "difference_quartiles_s")}}
    factors = {f: changes(calls, f) | {"on_time": {k: v for k, v in changes(calls, f, on_time=True).items()
                                                   if k in ("matched", "change_s", "change_median_s")}}
               for f in FACTORS}
    left = {m: {"calls": sum(1 for c in calls if c["model"] == m),
                "not_counted": sum(1 for c in calls if c["model"] == m and not c["counted"]),
                "not_on_time": sum(1 for c in calls if c["model"] == m and c["counted"] and not c["on_time"]),
                "reasons": sorted({c["reason"] for c in calls if c["model"] == m and c["reason"]})} for m in (M1, M2)}
    return {"cells": cells, "overall": overall, "factors": factors, "left_out": left}


ONE_TURN_KEYS = ("model", "rep", "started", "first_voice_after_user_end_s", "agent_voice_during_user_turn",
                 "agent_speaking_at_user_end", "resolved_voice", "final_usage_seconds", "input_transcript",
                 "output_transcript")


def one_turn_table(rows: list[dict]) -> dict:
    """The one-sentence test of result 2 in the same rounds: the measure of the languages stage of ab_run.py."""
    idx = {m: {r["rep"]: r.get("first_voice_after_user_end_s") for r in rows if r["model"] == m
               and r.get("first_voice_after_user_end_s") is not None and not r.get("agent_speaking_at_user_end")}
           for m in (M1, M2)}
    d = [round(idx[M2][k] - idx[M1][k], 3) for k in sorted(idx[M1]) if k in idx[M2]]
    return {"by_model": {m: {"calls": sum(1 for r in rows if r["model"] == m), "counted": len(v),
                             "median_s": med(v.values()),
                             "spoke_during_request": sum(1 for r in rows if r["model"] == m
                                                         and r.get("agent_voice_during_user_turn")),
                             "resolved_voices": sorted({str(r.get("resolved_voice")) for r in rows
                                                        if r["model"] == m}),
                             "billed_seconds": round(sum(r.get("final_usage_seconds") or 0 for r in rows
                                                         if r["model"] == m), 1)} for m, v in idx.items()},
            "pairs": len(d), f"{M2}_later": sum(1 for x in d if x > 0), f"{M1}_later": sum(1 for x in d if x < 0),
            "difference_1.1_minus_1_s": d, "difference_median_s": med(d)}


def first_speech(root: Path) -> dict | None:
    folder = root / "first_speech"
    dirs = sorted(d for d in folder.glob("*/*__r*") if (d / "timeline.json").exists() and d.parent.name != rt.ONE_TURN)
    if not dirs:
        return None
    calls = [first_speech_call(d) for d in dirs]
    tabs = first_speech_tables(calls)
    one = None
    path = folder / "one_turn.json"
    if path.exists():  # the one-sentence test of result 2, in the same rounds
        rows = json.loads(path.read_text(encoding="utf-8"))
        for r in rows:  # what was sent: the instructions of the languages stage and no voice, as in result 2
            p = folder / rt.ONE_TURN / r["model"] / f"ship_r{r['rep']}.events.jsonl"
            if "exception" in r or not p.exists():
                continue
            sent = next(json.loads(x)["ev"]["session"] for x in p.read_text(encoding="utf-8").splitlines()
                        if '"session.start"' in x)
            if sent["instructions"] != ab.INSTR_LANG or "output" in sent["audio"] or sent["model"] != r["model"]:
                raise SystemExit(f"STOP {p}: not the session.start of the languages stage")
        kept = [{k: r.get(k) for k in ONE_TURN_KEYS} for r in rows]
        one = one_turn_table(kept) | {"rows": kept}
    bill = {m: round(sum(c["billed_seconds"] for c in calls if c["model"] == m)
                     + (one["by_model"][m]["billed_seconds"] if one else 0), 1) for m in (M1, M2)}
    out = {"method": {"voice": rt.FIRST_SPEECH_VOICE, "request_after_s": 1.0, "after_start_s": rt.AFTER_START_S,
                      "instructions": rt.INSTRUCTIONS, "requests": {k: v[0] for k, v in rt.REQUESTS.items()},
                      "lines": {"noise": NOISE_LINE, "silent": "zeros while the caller says nothing"},
                      "delivery_delay_max_s": da.DELAY_MAX_S, "caller_transcript_lag_s": da.LIVE_TRANSCRIPT_LAG_S},
           } | tabs | {"one_turn": one, "billed_seconds": bill, "calls": calls}
    (folder.parent / "first_speech.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                                                     encoding="utf-8", newline="\n")
    return {"sessions": len(calls) + (len(one["rows"]) if one else 0)} | tabs | {
        "one_turn": {k: v for k, v in one.items() if k != "rows"} if one else None,
        "billed_seconds": bill} | window(runs_of(folder))


def canary(root: Path) -> dict:
    """The calls under retest/canary/: made to see that a stage runs, in none of the numbers."""
    n, sec = 0, 0.0
    for p in root.rglob("events.jsonl"):
        n, sec = n + 1, sec + billed(events(p.parent))
    for name in ("delegation.json", "first_speech/one_turn.json"):
        if (root / name).exists():
            rows = json.loads((root / name).read_text(encoding="utf-8"))
            n, sec = n + len(rows), sec + sum(r.get("final_usage_seconds") or 0 for r in rows)
    return {"sessions": n, "billed_seconds": round(sec, 1), "usd": round(sec / 60 * RATE_USD_PER_MIN, 2)}


def main() -> dict:
    plan = ROOT / "plan.json"
    if not plan.exists():
        raise SystemExit(f"No {plan}: the retests have not been run (python scripts/retest.py plan, then the stages)")
    out = {"plan": json.loads(plan.read_text(encoding="utf-8"))}
    stages = {"delegation": delegation(ROOT), "app_stop": app_stop(ROOT), "second_sentence": second_sentence(ROOT),
              "first_speech": first_speech(ROOT)}
    out |= {k: v for k, v in stages.items() if v is not None}
    out["stages_missing"] = [k for k, v in stages.items() if v is None]
    have = [v for v in stages.values() if v is not None]
    if not have:
        raise SystemExit(f"no calls under {ROOT}; run a stage of retest.py first")
    sec = {m: 0.0 for m in (M1, M2)}
    for k, v in stages.items():
        if v is None:
            continue
        b = v.get("billed_seconds") or {m: v["by_model"][m]["billed_seconds"] for m in (M1, M2)}
        v["billed_seconds"] = b
        for m in (M1, M2):
            sec[m] += b[m]
    for k, v in stages.items():  # the scripts every stage ran: one set of files for all of them
        if v is not None:
            for name, h in v.pop("scripts_sha256", {}).items():
                if out.setdefault("scripts_sha256", {}).setdefault(name, h) != h:
                    raise SystemExit(f"STOP {name} changed between the stages of the retest")
    total = sum(sec.values())
    out["cost"] = {"sessions": sum(v["sessions"] for v in have), "billed_seconds": {m: round(s, 1) for m, s in sec.items()},
                   "billed_seconds_both": round(total, 1), "billed_minutes_both": round(total / 60, 1),
                   "rate_usd_per_min": RATE_USD_PER_MIN, "usd_both": round(total / 60 * RATE_USD_PER_MIN, 2),
                   "not_counted": canary(ROOT / "canary")}
    out["run"] = {"started_utc": min(v["started_utc"] for v in have), "ended_utc": max(v["ended_utc"] for v in have),
                  "minutes_of_calls": round(sum(v["minutes"] for v in have), 1)}
    (ROOT / "retest.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8",
                                      newline="\n")
    d = out.get("delegation")
    if d:
        print("delegation       " + ", ".join(f"{m} delegated {t['delegated']} of {t['n']}" for m, t in d["by_model"].items()))
    a = out.get("app_stop")
    if a:
        print("app_stop         " + ", ".join(f"{m} did not stop in {t['valid'] - t['yielded']} of {t['valid']}"
                                              for m, t in a["by_model"].items()))
    s = out.get("second_sentence")
    if s:
        print("second_sentence  " + ", ".join(f"{m} talked over {t['talked_over']} of {t['reached']}, short question "
                                              f"{t['short_q_median_s']} s" for m, t in s["by_model"].items()))
    f = out.get("first_speech")
    if f:
        for c in f["cells"]:
            print(f"first_speech     {c['cell']:26} " + " | ".join(f"{t['median_s']} s" for t in c["by_model"].values())
                  + f" | {M2} later in {c[M2 + '_later']} of {c['pairs']}, median difference {c['difference_median_s']} s")
        for name, t in f["factors"].items():
            print(f"first_speech     {name}: {t['second']} instead of {t['first']} changes the difference by "
                  f"{t['change_median_s']} s (median of {t['matched']})")
        if f["one_turn"]:
            o = f["one_turn"]
            print("first_speech     one-turn " + " | ".join(f"{t['median_s']} s" for t in o["by_model"].values())
                  + f" | median difference {o['difference_median_s']} s over {o['pairs']} pairs")
    c = out["cost"]
    print(f"RETEST_ANALYZE=PASS {c['sessions']} sessions, {c['billed_seconds_both']} billed seconds, "
          f"{c['usd_both']} USD; not counted: {c['not_counted']}; no calls of: {out['stages_missing']}")
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
