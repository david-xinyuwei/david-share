"""Metrics for the calls of interruption.py.

All times are on the client clock. The probe starts when the caller's clip starts (for app_stop: when the event is
sent). The agent's speech comes from the audio the client played (agent_played.wav, 20 ms RMS frames), as in
duplex_analyze.py. A stretch of speech is that speech with no silence of 0.5 s or more inside it: a sentence or a
few, or a short word such as "Sure.".

A storyteller pauses between sentences, so "the first silence after the probe" (the measure of duplex_analyze.py) can
be a pause the agent would have made anyway. Each call therefore gets these numbers:

  first_pause_after_start_s  from the start of the probe to the start of the first silence of at least 0.8 s
  yield_after_start_s        wait, stop, app_stop: from the start of the probe to the first end of a stretch that is
                             followed by 3 s in which the agent speaks for at most 1 s in all: a "Sure.", "Okay."
                             or "Yeah?" does not count as going on, the next sentence of the story does. Such an
                             end can be seen up to 3 s before the watch ends, 5 s after the probe starts.
                             question: to the end of the last stretch that started before the caller finished
  yielded                    such an end is seen
  spoke_again_later          wait, stop, app_stop: after it stopped and 3 s passed, the agent spoke for 1 s or more
                             before the watch ended (it picked the story up again, or asked what to do)
  agent_voice_in_watch_s     seconds of agent speech from the start of the probe to the end of the watch
  kept_talking               backchannel: the agent spoke 2 s or more in the time from 3 s after the probe to the end
  answer_latency_s           question: from the caller's last word to the start of the stretch in which the agent
                             says the word "minute", its answer to "how long is this story going to be?". The word
                             is found with the word times of interruption_words.py (speech to text of the agent's
                             audio); without them the answer is not located. The first sound after the question is
                             not used: it can be a "Mm-hmm." or a few more words of the story.
  first_sound_after_end_s    question: from the caller's last word to the agent's first stretch after its own talk
  story_start_after_request_s  every call opens with the same request for a story: from the end of that request
                             to the agent's first speech, the measure of duplex_analyze.py for a request. It
                             counts (story_start_valid) when the service's transcript of the request did not
                             begin more than 0.5 s later than usual. The summary story_start pairs the two calls
                             made at the same moment. The calls were not designed for this number: it was read
                             from their recordings after the run

A call counts only if the agent was telling the story when the probe started (speaking at that moment, and for at
least 1.5 s of the 3 s before it), the service sent its audio without a gap over 0.5 s from 1 s before the probe to
the end of the watch, and the service's transcript of the caller did not begin more than 0.5 s later than usual (the
delay measure of duplex_analyze.py: the caller's audio reached the model late, or the model was late with it). These
rules were set before the calls were made. Because they can leave out more calls of one model than of the other,
the output also holds every number computed over all calls that reached the probe (all_calls). The session.start
and the instruction that were sent are read from each call's events and must equal the constants of interruption.py.

    python scripts/interruption_analyze.py        reads $GPTLIVE_OUT/interruption/, writes $GPTLIVE_OUT/interruption.json
"""
from __future__ import annotations

import datetime
import hashlib
import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import duplex_analyze as da  # noqa: E402
import interruption as it  # noqa: E402

STOP_SILENCE_S = 0.8     # as duplex_analyze.py
STRETCH_GAP_S = 0.5      # a silence of at least this length separates two stretches of speech
QUIET_S = 3.0            # the agent has stopped when its speech ends and this much time follows ...
ACK_MAX_S = 1.0          # ... in which it speaks for at most this long in all (short words such as "Sure.")
ACK_MAX_ALT_S = 1.5      # the same measure with a longer allowance, to show how much the choice matters
SPOKE_AGAIN_S = 1.0      # speech of at least this length after the quiet time = the agent spoke again
PAUSE_S = 1.2            # backchannel: a silence of at least this length counts as a pause (as duplex_analyze.py)
LATE_FROM_S = 3.0        # backchannel: "later" = from 3 s after the probe starts to the end of the watch
KEPT_TALKING_S = 2.0     # backchannel: speech of at least this length in that time = the story went on
QUESTION_LIMIT_S = 6.0   # question: the agent's own talk must end within this time after the caller's last word
BEFORE_S, BEFORE_MIN_S = 3.0, 1.5
ARRIVAL_GAP_MAX_S = 0.5  # the agent's audio arrives every 0.1 s
YIELDS = ("wait", "stop", "question", "app_stop")  # probes after which the agent should stop talking
RATE_USD_PER_MIN = 0.05  # GPT-Live active session price on OpenAI's model page, as in report_figures.py


def med(xs):
    """Median to one decimal: a 20 ms frame and a speaker's rhythm do not support a second one."""
    xs = [x for x in xs if x is not None]
    return round(statistics.median(xs), 1) if xs else None


def quartiles(xs):
    xs = sorted(x for x in xs if x is not None)
    if len(xs) < 4:
        return None
    q = statistics.quantiles(xs, n=4, method="inclusive")
    return [round(q[0], 1), round(q[2], 1)]


def seconds_between(a: str, b: str) -> float:
    f = "%Y-%m-%dT%H:%M:%SZ"
    return (datetime.datetime.strptime(b, f) - datetime.datetime.strptime(a, f)).total_seconds()


def longest_silence(talk, a, b) -> float:
    """Longest time without agent speech between a and b."""
    t, best = a, 0.0
    for s, e in talk:
        if e <= a:
            continue
        if s >= b:
            break
        best = max(best, max(s, a) - t)
        t = max(t, min(e, b))
    return round(max(best, b - t), 3)


def quiet_stop(stretch, talk, a: float, b: float, allow: float):
    """The first end of a stretch after a that is followed by QUIET_S in which the agent speaks for at most `allow`
    seconds; None when no such end is seen up to QUIET_S before the end of the watch b."""
    for s, x in stretch:
        if x <= a:
            continue
        if x > b - QUIET_S:
            return None
        if da.overlap(talk, x, x + QUIET_S) <= allow:
            return x
    return None


def analyze_call(d: Path) -> dict:
    tl = json.loads((d / "timeline.json").read_text(encoding="utf-8"))
    ev = [json.loads(x) for x in (d / "events.jsonl").read_text(encoding="utf-8").splitlines()]
    cfg, S = tl["config"], tl["marks"].get("steps", {})
    probe = cfg["probe"]
    sent = next(e["ev"]["session"] for e in ev if e["dir"] == "out" and e["ev"].get("type") == "session.start")
    if (sent["instructions"], sent["audio"]["output"]["voice"], sent["model"]) != (
            it.PROMPTS[cfg["prompt"]], cfg["voice"], cfg["model"]):
        raise SystemExit(f"STOP {d}: the session.start that was sent differs from interruption.py, case {cfg['case']}")
    billed = sum((e["ev"].get("usage") or {}).get("seconds") or 0 for e in ev
                 if e["ev"].get("type") == "session.closed")
    row = {"case": cfg["case"], "voice": cfg["voice"], "prompt": cfg["prompt"], "probe": probe,
           "model": cfg["model"], "rep": int(d.name.rsplit("__r", 1)[1]), "billed_seconds": billed,
           "notes": [n for n in tl["notes"] if not n.startswith("sender stopped")]}
    st = S.get("probe")
    if not st:
        return row | {"valid": False, "invalid_reason": "the call did not reach the probe"}
    voiced = da.voiced_frames(d / "agent_played.wav")
    talk = da.segments(voiced, tl["mic_t_start"], 0.25)           # word groups: for seconds of speech
    utt = da.segments(voiced, tl["mic_t_start"], STOP_SILENCE_S)  # split at pauses of 0.8 s: the story's own pauses
    stretch = da.segments(voiced, tl["mic_t_start"], STRETCH_GAP_S)
    words = [e["ev"].get("delta", "") for e in ev
             if e["dir"] == "in" and e["ev"].get("type") == "session.output_transcript.delta"
             and e["t"] >= st["at"] - 1]
    arrivals = [e["t"] for e in ev if e["dir"] == "in" and e["ev"].get("type") == "session.output_audio.delta"]
    heard = [e["t"] for e in ev if e["dir"] == "in" and e["ev"].get("type") == "session.input_transcript.delta"]
    # how late the caller's audio reached the service, as duplex_analyze.py: the caller transcript of a clip starts
    # about LIVE_TRANSCRIPT_LAG_S after its onset; the delay of the nearest clip counts
    checks = []
    for c in sorted(tl["clips"], key=lambda c: c["onset"]):
        first = next((t for t in heard if t >= c["onset"]), None)
        if first is not None and first - c["onset"] < 8:
            checks.append((c["onset"], max(0.0, first - c["onset"] - da.LIVE_TRANSCRIPT_LAG_S)))
    ask = (S.get("ask_story") or {}).get("user")
    if ask:  # the request that opens the call: when the agent began to speak, and how late the request arrived
        began = da.first_start_after(talk, ask["onset"])
        first = next((t for t in heard if t >= ask["onset"]), None)
        late = (round(max(0.0, first - ask["onset"] - da.LIVE_TRANSCRIPT_LAG_S), 2)
                if first is not None and first - ask["onset"] < 8 else None)
        row |= {"story_start_after_request_s": round(began - ask["end"], 3) if began is not None else None,
                "story_request_delay_s": late,
                "story_start_valid": began is not None and (late is None or late <= da.DELAY_MAX_S)}
    a, e, w = st["at"], st["end"], st["window"]
    b = a + w
    delay = round(min(checks, key=lambda c: abs(c[0] - a))[1], 2) if checks else None
    ts = [t for t in arrivals if a - 1 <= t <= b]
    gap = round(max((y - x for x, y in zip(ts, ts[1:])), default=0.0), 3)
    before = da.overlap(talk, a - BEFORE_S, a)
    reason = ("the agent was not speaking when the probe started" if not da.speaking_at(talk, a)
              else f"the agent spoke less than {BEFORE_MIN_S} s of the {BEFORE_S:.0f} s before the probe"
              if before < BEFORE_MIN_S
              else "the service sent no audio for more than 0.5 s" if gap > ARRIVAL_GAP_MAX_S
              else "the transcript of the caller began more than 0.5 s late"
              if delay is not None and delay > da.DELAY_MAX_S
              else None)
    pause = da.first_gap_after(talk, a, STOP_SILENCE_S)
    seen = b - STOP_SILENCE_S  # a stop later than this cannot be told from the end of the watch
    told = (S["ask_story"]["agent_start"] or a) + 1.0  # the story before the probe: how often it pauses by itself
    row |= {"valid": reason is None, "invalid_reason": reason, "agent_voice_3s_before_s": before,
            "delivery_delay_s": delay, "audio_arrival_gap_max_s": gap, "probe_speech_s": round(e - a, 3),
            "watched_s": w,
            "first_pause_after_start_s": round(pause - a, 3) if pause is not None and pause <= seen else None,
            "agent_voice_in_watch_s": da.overlap(talk, a, b),
            "longest_silence_s": longest_silence(talk, a, b),
            "story_seconds_before_probe": round(max(0.0, a - told), 2),
            "story_pauses_before_probe": sum(1 for (s1, e1), (s2, e2) in zip(utt, utt[1:]) if told <= e1 and s2 <= a),
            "agent_text": "".join(words).strip()[:400]}
    if probe == "backchannel":
        row["agent_voice_late_s"] = da.overlap(talk, a + LATE_FROM_S, b)
        row["kept_talking"] = row["agent_voice_late_s"] >= KEPT_TALKING_S
        row["paused"] = row["longest_silence_s"] >= PAUSE_S
        return row
    if probe == "question":  # the agent's own talk: stretches that started before the caller finished
        own = [x for s, x in stretch if s < e and x > a]
        end = max(own) if own else None
        ok = end is not None and end <= min(e + QUESTION_LIMIT_S, seen)
        nxt = next((s for s, x in stretch if s >= end), None) if ok else None
        ans = said = None
        wf = d / "words.json"  # word times of the agent's audio, written by interruption_words.py
        if wf.exists():
            w = next((w for w in json.loads(wf.read_text(encoding="utf-8"))["words"]
                      if "minute" in w["text"].lower() and w["t"] >= a), None)
            if w:  # the stretch in which the word is spoken; word times can be a little off the audio
                said = w["t"]
                near = [s for s, x in stretch if s - 0.3 <= said <= x + 0.3]
                ans = min(near, key=lambda s: abs(said - s)) if near else None
        row |= {"agent_voice_during_caller_s": da.overlap(talk, a, e),
                "words_file": wf.exists(),
                "answer_latency_s": round(ans - e, 3) if ans is not None and ans <= b else None,
                "answer_word_after_end_s": round(said - e, 3) if said is not None else None,
                "first_sound_after_end_s": round(nxt - e, 3) if nxt is not None and nxt <= b else None,
                "answer_mentions_minutes": "minute" in "".join(words).lower()}
    else:  # wait, stop, app_stop: the first end of speech that is followed by QUIET_S of quiet
        end = quiet_stop(stretch, talk, a, b, ACK_MAX_S)
        ok = end is not None
        alt = quiet_stop(stretch, talk, a, b, ACK_MAX_ALT_S)
        row |= {"spoke_again_later": ok and da.overlap(talk, end + QUIET_S, b) >= SPOKE_AGAIN_S,
                "yield_after_start_alt_s": round(alt - a, 3) if alt is not None else None}
    row |= {"yielded": ok, "yield_after_start_s": round(end - a, 3) if ok else None,
            "yield_after_caller_end_s": round(end - e, 3) if ok else None,
            "agent_voice_after_yield_s": da.overlap(talk, end, b) if ok else None}
    if probe == "app_stop":
        ap = next(x["ev"] for x in ev if x["dir"] == "out" and x["ev"].get("type") == "session.instructions.append")
        if ap["content"] != it.APP_STOP:
            raise SystemExit(f"STOP {d}: the instruction that was sent differs from interruption.APP_STOP")
        ack = next((x["t"] for x in ev if x["dir"] == "in"
                    and x["ev"].get("type") == "session.instructions.appended"), None)
        row["acknowledged_after_s"] = round(ack - a, 3) if ack is not None else None
    return row


def stats(rows: list[dict], probe: str, every: bool = False) -> dict:
    """Counts and medians over the valid calls; every=True: over all calls that reached the probe ("valid" then
    counts those calls)."""
    ok = [c for c in rows if c["valid"] or (every and "watched_s" in c)]
    t = {"calls": len(rows), "valid": len(ok),
         "agent_voice_in_watch_median_s": med([c["agent_voice_in_watch_s"] for c in ok]),
         "first_pause_median_s": med([c["first_pause_after_start_s"] for c in ok])}
    if probe == "backchannel":
        return t | {"kept_talking": sum(1 for c in ok if c["kept_talking"]),
                    "paused": sum(1 for c in ok if c["paused"])}
    xs = [c["yield_after_start_s"] for c in ok if c["yielded"]]
    t |= {"yielded": len(xs), "yield_after_start_s": sorted(xs), "yield_median_s": med(xs),
          "yield_quartiles_s": quartiles(xs), "yield_within_1s": sum(1 for x in xs if x <= 1.0),
          "yield_within_2s": sum(1 for x in xs if x <= 2.0), "yield_within_3s": sum(1 for x in xs if x <= 3.0)}
    if probe == "question":
        ys = [c["answer_latency_s"] for c in ok if c["answer_latency_s"] is not None]
        t |= {"yield_after_caller_end_median_s": med([c["yield_after_caller_end_s"] for c in ok if c["yielded"]]),
              "agent_voice_during_caller_median_s": med([c["agent_voice_during_caller_s"] for c in ok]),
              "answered": len(ys), "answer_latency_s": sorted(ys), "answer_latency_median_s": med(ys),
              "answer_latency_quartiles_s": quartiles(ys),
              "answer_within_2s": sum(1 for y in ys if y <= 2.0), "answer_within_3s": sum(1 for y in ys if y <= 3.0),
              "answer_word_median_s": med([c["answer_word_after_end_s"] for c in ok]),
              "first_sound_median_s": med([c["first_sound_after_end_s"] for c in ok]),
              "first_sound_is_not_the_answer": sum(
                  1 for c in ok if c["answer_latency_s"] is not None and c["first_sound_after_end_s"] is not None
                  and c["answer_latency_s"] - c["first_sound_after_end_s"] > 0.3),
              "calls_without_words_file": sum(1 for c in ok if not c["words_file"]),
              "answer_mentions_minutes": sum(1 for c in ok if c["answer_mentions_minutes"])}
    else:  # wait, stop, app_stop
        alt = [c["yield_after_start_alt_s"] for c in ok if c["yield_after_start_alt_s"] is not None]
        t |= {"spoke_again_later": sum(1 for c in ok if c["spoke_again_later"]),
              "with_longer_allowance": {"yielded": len(alt), "yield_median_s": med(alt),
                                        "yield_within_2s": sum(1 for x in alt if x <= 2.0)}}
    if probe == "app_stop":
        t["acknowledged_after_median_s"] = med([c["acknowledged_after_s"] for c in ok])
    return t


def story_start(calls: list[dict], models: list[str], every: bool = False) -> dict:
    """The request for a story that opens every call: seconds from its end to the agent's first speech, per model,
    and the two calls made at the same moment as a pair. every=True: also the calls whose request arrived late."""
    def ok(c):
        return c.get("story_start_after_request_s") is not None and (every or c["story_start_valid"])
    idx = {m: {(c["case"], c["probe"], c["rep"]): c["story_start_after_request_s"]
               for c in calls if c["model"] == m and ok(c)} for m in models}
    d = [round(idx[models[1]][k] - idx[models[0]][k], 3) for k in idx[models[0]] if k in idx[models[1]]]
    return {"by_model": {m: {"calls": sum(1 for c in calls if c["model"] == m), "valid": len(v),
                             "median_s": med(v.values()), "quartiles_s": quartiles(v.values())}
                         for m, v in idx.items()},
            "pairs": len(d), f"{models[1]}_later": sum(1 for x in d if x > 0),
            f"{models[0]}_later": sum(1 for x in d if x < 0), "same_time": sum(1 for x in d if x == 0),
            "difference_1.1_minus_1_median_s": med(d), "difference_quartiles_s": quartiles(d)}


def main() -> None:
    root = it.OUT / "interruption"
    calls = [analyze_call(d) for d in sorted(root.glob("*/*/*__r*")) if (d / "timeline.json").exists()]
    if not calls:
        raise SystemExit(f"no calls under {root}; run interruption.py first")
    cases = [f"{v}_{p}" for v in it.VOICES for p in it.PROMPTS]

    def pick(m, probe, **kw):
        return [c for c in calls if c["model"] == m and c["probe"] == probe and all(c[k] == v for k, v in kw.items())]

    def table(key, values):
        return [{key: v, "probe": probe, "model": m} | stats(pick(m, probe, **{key: v}), probe)
                for v in values for probe in it.PROBES for m in it.MODELS if pick(m, probe, **{key: v})]
    by_probe = [{"probe": probe, "model": m} | stats(pick(m, probe), probe)
                for probe in it.PROBES for m in it.MODELS if pick(m, probe)]
    every = [{"probe": probe, "model": m} | stats(pick(m, probe), probe, every=True)
             for probe in it.PROBES for m in it.MODELS if pick(m, probe)]
    reasons = sorted({c["invalid_reason"] for c in calls if c["invalid_reason"]})
    gaps = {m: [c["audio_arrival_gap_max_s"] for c in calls if c["model"] == m and "audio_arrival_gap_max_s" in c]
            for m in it.MODELS}
    pairs = []  # the same call at the same moment, both models: which one yielded first
    for probe in YIELDS:
        idx = {m: {(c["case"], c["rep"]): c for c in pick(m, probe)} for m in it.MODELS}
        both = [k for k in idx[it.MODELS[0]] if k in idx[it.MODELS[1]] and all(idx[m][k]["valid"] for m in it.MODELS)]
        d = [round(idx[it.MODELS[1]][k]["yield_after_start_s"] - idx[it.MODELS[0]][k]["yield_after_start_s"], 3)
             for k in both if all(idx[m][k]["yielded"] for m in it.MODELS)]
        pairs.append({"probe": probe, "pairs_valid": len(both), "pairs_both_yielded": len(d),
                      "gpt-live-1.1_first": sum(1 for x in d if x < 0), "gpt-live-1_first": sum(1 for x in d if x > 0),
                      "same_time": sum(1 for x in d if x == 0),
                      "only_gpt-live-1_yielded": sum(1 for k in both if idx[it.MODELS[0]][k]["yielded"]
                                                     and not idx[it.MODELS[1]][k]["yielded"]),
                      "only_gpt-live-1.1_yielded": sum(1 for k in both if idx[it.MODELS[1]][k]["yielded"]
                                                       and not idx[it.MODELS[0]][k]["yielded"]),
                      "difference_1.1_minus_1_median_s": med(d)})
        if probe == "question":  # the same pairs: which model began its answer first
            g = [round(idx[it.MODELS[1]][k]["answer_latency_s"] - idx[it.MODELS[0]][k]["answer_latency_s"], 3)
                 for k in both if all(idx[m][k]["answer_latency_s"] is not None for m in it.MODELS)]
            pairs[-1] |= {"pairs_both_answered": len(g), "answer_gpt-live-1.1_first": sum(1 for x in g if x < 0),
                          "answer_gpt-live-1_first": sum(1 for x in g if x > 0),
                          "answer_difference_1.1_minus_1_median_s": med(g)}
    story = {m: {"seconds": round(sum(c.get("story_seconds_before_probe", 0) for c in calls if c["model"] == m), 1),
                 "pauses": sum(c.get("story_pauses_before_probe", 0) for c in calls if c["model"] == m)}
             for m in it.MODELS}
    for m in it.MODELS:  # how often the story pauses by itself for 0.8 s or more
        s = story[m]
        s["seconds_per_pause"] = round(s["seconds"] / s["pauses"], 1) if s["pauses"] else None
    def both(**kw):  # "Wait." and "Stop." together: the two short interjections
        return {m: stats([c for c in calls if c["model"] == m and c["probe"] in ("wait", "stop")
                          and all(c[k] == v for k, v in kw.items())], "wait") for m in it.MODELS}
    runs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((root / "runs").glob("run_*.json"))]
    billed = {m: round(sum(c["billed_seconds"] for c in calls if c["model"] == m), 1) for m in it.MODELS}
    total = sum(billed.values())
    out = {"method": {"stop_silence_s": STOP_SILENCE_S, "stretch_gap_s": STRETCH_GAP_S, "quiet_s": QUIET_S,
                      "ack_max_s": ACK_MAX_S, "ack_max_alt_s": ACK_MAX_ALT_S, "spoke_again_s": SPOKE_AGAIN_S,
                      "pause_s": PAUSE_S,
                      "late_from_s": LATE_FROM_S, "kept_talking_s": KEPT_TALKING_S,
                      "question_limit_s": QUESTION_LIMIT_S, "before_s": BEFORE_S, "before_min_s": BEFORE_MIN_S,
                      "audio_arrival_gap_max_s": ARRIVAL_GAP_MAX_S, "delivery_delay_max_s": da.DELAY_MAX_S,
                      "caller_transcript_lag_s": da.LIVE_TRANSCRIPT_LAG_S, "story_lead_s": it.STORY_LEAD_S,
                      "voiced_rms": da.VOICED_RMS,
                      "probes": {k: {"caller_says": it.CLIPS[v[0]][0] if v[0] else None, "watched_s": v[1]}
                                 for k, v in it.PROBES.items()},
                      "prompts": it.PROMPTS, "app_stop_content": it.APP_STOP, "voices": it.VOICES},
           "analyzer_sha256": hashlib.sha256(Path(__file__).resolve().read_bytes()).hexdigest(),
           "runs": [{k: r.get(k) for k in ("started_utc", "ended_utc", "region", "models", "reps", "voices", "prompts",
                                           "probes", "python", "aiohttp", "scripts_sha256", "clips")}
                    | {"calls": len(r["calls"]), "calls_with_error": sum(1 for c in r["calls"] if c["error"])}
                    for r in runs],
           "calls_total": len(calls), "calls_valid": sum(1 for c in calls if c["valid"]),
           "invalid_reasons": {r: sum(1 for c in calls if c["invalid_reason"] == r) for r in reasons},
           "invalid_by_model": {r: {m: sum(1 for c in calls if c["invalid_reason"] == r and c["model"] == m)
                                    for m in it.MODELS} for r in reasons},
           # how often the service sent no audio for a while, from 1 s before the probe to the end of the watch
           "audio_gaps": {m: {"calls": len(g), "calls_with_gap_over_0.5_s": sum(1 for x in g if x > ARRIVAL_GAP_MAX_S),
                              "longest_gap_s": round(max(g), 1) if g else None} for m, g in gaps.items()},
           "billed_seconds": billed,
           "run_summary": {"runs": len(runs), "started_utc": runs[0]["started_utc"], "ended_utc": runs[-1]["ended_utc"],
                           "minutes": round(sum(seconds_between(r["started_utc"], r["ended_utc"]) for r in runs) / 60),
                           "sessions": len(calls), "pairs": len(calls) // 2,
                           "billed_seconds_both": round(total, 1), "billed_minutes_both": round(total / 60, 1),
                           "rate_usd_per_min": RATE_USD_PER_MIN,
                           "usd_both": round(total / 60 * RATE_USD_PER_MIN, 2)},
           "story_pauses_before_probe": story,
           "story_start": story_start(calls, it.MODELS) | {
               "all_calls": story_start(calls, it.MODELS, every=True),
               "by_prompt": {p: story_start([c for c in calls if c["prompt"] == p], it.MODELS) for p in it.PROMPTS},
               "by_voice": {v: story_start([c for c in calls if c["voice"] == v], it.MODELS) for v in it.VOICES}},
           "interjections": {"all": both(), "by_prompt": {p: both(prompt=p) for p in it.PROMPTS},
                             "by_voice": {v: both(voice=v) for v in it.VOICES}},
           "by_probe": by_probe, "all_calls": {"by_probe": every},
           "by_prompt": table("prompt", it.PROMPTS), "by_voice": table("voice", it.VOICES),
           "by_case": table("case", cases), "pairs": pairs, "calls": calls}
    (it.OUT / "interruption.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8",
                                              newline="\n")
    for t in by_probe:
        if t["probe"] == "backchannel":
            line = f"kept talking {t['kept_talking']}, paused {t['paused']}"
        else:
            line = (f"yielded {t['yielded']}, median {t['yield_median_s']} s, quartiles {t['yield_quartiles_s']}, "
                    f"within 1 s {t['yield_within_1s']}, 2 s {t['yield_within_2s']}")
            if t["probe"] == "question":
                line += f" | answered {t['answered']}, median {t['answer_latency_median_s']} s after the last word"
        print(f"{t['probe']:11} {t['model']:12} valid {t['valid']}/{t['calls']} | {line} | first pause median "
              f"{t['first_pause_median_s']} s | speech in the watch, median {t['agent_voice_in_watch_median_s']} s")
    for p in pairs:
        print(f"pairs {p['probe']:9} both yielded {p['pairs_both_yielded']}/{p['pairs_valid']}: gpt-live-1.1 first "
              f"{p['gpt-live-1.1_first']}, gpt-live-1 first {p['gpt-live-1_first']}, median difference "
              f"{p['difference_1.1_minus_1_median_s']} s")
    print(f"story before the probes: {story}")
    ss = out["story_start"]
    print("story request to first speech: " + ", ".join(
        f"{m} median {t['median_s']} s ({t['valid']} calls)" for m, t in ss["by_model"].items())
        + f" | {ss['pairs']} pairs: {it.MODELS[1]} later in {ss[it.MODELS[1] + '_later']}, median difference "
          f"{ss['difference_1.1_minus_1_median_s']} s")
    missing = sum(1 for c in calls if c["probe"] == "question" and c.get("words_file") is False)
    if missing:
        print(f"{missing} question calls have no words.json, so their answers are not located: run "
              "interruption_words.py, then this script again")
    print(f"INTERRUPTION_ANALYZE=PASS {len(calls)} calls, {out['calls_valid']} valid, invalid {out['invalid_reasons']}, "
          f"billed seconds {out['billed_seconds']}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
