"""Metrics for the duplex sessions of duplex.py.

All times are on the client clock. User speech times are the capture times of the TTS clips;
agent speech times come from the audio the client actually played (agent_played.wav, 20 ms RMS frames).
Voice Live sessions (not run by this repository): 'stop' = the client flushes playback on
input_audio_buffer.speech_started.
GPT-Live has no such event: 'stop' = the start of the first >= 0.8 s silence in its real-time audio.

Usage: python duplex_analyze.py <scenarios_dir>   -> writes metrics.json and prints one line per session
"""
from __future__ import annotations

import array
import json
import math
import re
import sys
import wave
from pathlib import Path

RATE = 24000
WIN = 480  # 20 ms
VOICED_RMS = 400
CLIP_OF = {"backchannel": "mm_hmm", "side_talk": "side_talk", "tv_background": "tv_news", "interrupt": "interrupt"}
VL_STOP_LAG_S = 0.56          # median speech_stopped lag in an earlier run of this scenario
LIVE_TRANSCRIPT_LAG_S = 1.42  # median first caller-transcript lag of GPT-Live in an earlier run of this scenario
DELAY_MAX_S = 0.5             # measurements with a larger delivery delay are excluded


def voiced_frames(path: Path) -> list[bool]:
    with wave.open(str(path), "rb") as w:
        x = array.array("h", w.readframes(w.getnframes()))
    out = []
    for i in range(0, len(x) - WIN + 1, WIN):
        s = x[i:i + WIN]
        out.append(math.sqrt(sum(v * v for v in s) / WIN) > VOICED_RMS)
    return out


def segments(v: list[bool], t0: float, merge_gap: float) -> list[tuple[float, float]]:
    segs, start = [], None
    for i, on in enumerate(v + [False]):
        t = t0 + i * WIN / RATE
        if on and start is None:
            start = t
        elif not on and start is not None:
            segs.append([start, t])
            start = None
    merged = []
    for s, e in segs:
        if merged and s - merged[-1][1] < merge_gap:
            merged[-1][1] = e
        else:
            merged.append([s, e])
    return [(round(s, 3), round(e, 3)) for s, e in merged]


def first_start_after(segs, t):
    for s, e in segs:
        if e > t:
            return max(s, t) if s < t else s
    return None


def speaking_at(segs, t, slack=0.6):
    return any(s - slack <= t <= e + slack for s, e in segs)


def overlap(segs, a, b):
    return round(sum(max(0.0, min(e, b) - max(s, a)) for s, e in segs), 3)


def first_gap_after(segs, t, min_gap):
    """Start of the first silence >= min_gap that begins at or after t (agent stops talking)."""
    for i, (s, e) in enumerate(segs):
        if e < t:
            continue
        nxt = segs[i + 1][0] if i + 1 < len(segs) else math.inf
        if nxt - e >= min_gap:
            return e
    return None


def mid_response_silences(tl, ins, min_gap=1.5):
    """Client had nothing to play although the response was still running (Voice Live only)."""
    done = {x["response"]["id"]: (t, x["response"].get("status")) for t, x in ins if x.get("type") == "response.done"}
    onsets = [c["onset"] for c in tl["clips"]]
    by = {}
    for c in tl["agent_chunks"]:
        if c["end"] > c["start"] and c["rid"]:
            by.setdefault(c["rid"], []).append(c)
    out = []
    for rid, cs in by.items():
        cs.sort(key=lambda c: c["start"])
        gaps = [(p["end"], n["start"], "more audio arrived") for p, n in zip(cs, cs[1:]) if n["start"] - p["end"] > min_gap]
        t_done, status = done.get(rid, (None, None))
        if t_done and t_done - cs[-1]["end"] > min_gap:
            gaps.append((cs[-1]["end"], t_done, f"response {status}"))
        for a, b, how in gaps:
            out.append({"response": rid[-6:], "from": round(a, 2), "seconds": round(b - a, 2), "ended_by": how,
                        "caller_spoke_just_before_end": any(b - 2.5 <= o <= b for o in onsets)})
    return out


def analyze(d: Path) -> dict:
    tl = json.loads((d / "timeline.json").read_text(encoding="utf-8"))
    ev = [json.loads(l) for l in (d / "events.jsonl").read_text(encoding="utf-8").splitlines()]
    kind = tl["config"]["kind"]
    t0 = tl["mic_t_start"]
    v = voiced_frames(d / "agent_played.wav")
    talk = segments(v, t0, 0.25)          # word-level speech segments
    S = tl["marks"].get("steps", {})
    flush = [s["t"] for s in tl["stops"] if s.get("cut_seconds", 0) > 0]
    ins = [(e["t"], e["ev"]) for e in ev if e["dir"] == "in"]
    # Which caller clip made Voice Live take the turn: speech_started carries audio_start_ms (stream position,
    # about 0.6-0.7 s before the clip onset because of prefix padding). Map it to the clip that contains it.
    clips = sorted(tl["clips"], key=lambda c: c["onset"])

    def clip_at(stream_t):
        cands = [c for c in clips if c["onset"] - 1.2 <= stream_t <= c["end"]]
        return max(cands, key=lambda c: c["onset"])["name"] if cands else None

    trigger = {}  # flush wall time -> clip name
    for t, x in ins:
        if x.get("type") == "input_audio_buffer.speech_started" and kind == "vl":
            trigger[round(t, 3)] = clip_at(t0 + x.get("audio_start_ms", 0) / 1000)

    def flush_trigger(ft):
        near = [k for k in trigger if abs(k - ft) < 0.02]
        return trigger[near[0]] if near else None

    # Delivery delay: how late our caller audio reached the service, from server events (client clock).
    # Voice Live: speech_stopped arrives ~0.56 s after the end position it reports (500 ms silence setting + network);
    #   more than that = the audio reached the service late. GPT-Live: the caller transcript starts ~1.42 s after the
    #   clip onset. Each measurement takes the delay of the nearest checkpoint; > DELAY_MAX_S is excluded.
    checkpoints = []
    if kind == "vl":
        for t, x in ins:
            if x.get("type") == "input_audio_buffer.speech_stopped":
                s_end = t0 + x.get("audio_end_ms", 0) / 1000
                checkpoints.append((s_end, max(0.0, t - s_end - VL_STOP_LAG_S)))
    else:
        deltas = [t for t, x in ins if x.get("type") == "session.input_transcript.delta"]
        for i, c in enumerate(clips):
            if i and c["onset"] - clips[i - 1]["end"] < 1.5:   # transcript of the previous clip runs into this one
                continue
            first = next((t for t in deltas if t >= c["onset"]), None)
            if first is not None and first - c["onset"] < 8:
                checkpoints.append((c["onset"], max(0.0, first - c["onset"] - LIVE_TRANSCRIPT_LAG_S)))

    def delay_at(*times):
        if not checkpoints:
            return None
        return round(max(min(checkpoints, key=lambda c: abs(c[0] - t))[1] for t in times), 2)

    m_delivery = {"checkpoints": [(round(a, 2), round(b, 2)) for a, b in checkpoints]}

    def evs(types, a, b):
        return [(t, x) for t, x in ins if x.get("type") in types and a <= t <= b]

    def agent_text(a, b):
        if kind == "vl":
            created = [x["response"]["id"] for t, x in evs({"response.created"}, a, b)]
            txt = {}
            for t, x in ins:
                if x.get("type") in ("response.audio_transcript.delta", "response.output_audio_transcript.delta"):
                    txt[x.get("response_id")] = txt.get(x.get("response_id"), "") + x.get("delta", "")
            return " | ".join(txt.get(r, "") for r in created)
        return "".join(x.get("delta", "") for t, x in evs({"session.output_transcript.delta"}, a, b))

    def user_items(a, b):
        if kind == "vl":
            return [x.get("transcript") for t, x in evs({"conversation.item.input_audio_transcription.completed"}, a, b)]
        return ["".join(x.get("delta", "") for t, x in evs({"session.input_transcript.delta"}, a, b))]

    m = {"tag": d.name, "kind": kind, "config": tl["config"], "notes": tl["notes"], "delivery": m_delivery}

    def latency(step):
        st = S.get(step)
        if not st:
            return None
        u = st["user"]
        start = first_start_after(talk, u["onset"])
        dl = delay_at(u["end"])
        return {"user_end": u["end"], "agent_first_voice": start,
                "latency_s": round(start - u["end"], 3) if start is not None else None,
                "delivery_delay_s": dl, "delivery_ok": dl is None or dl <= DELAY_MAX_S}

    m["q_short_latency"] = latency("q_puppy")
    m["story_latency"] = latency("ask_story")

    for label in ("backchannel", "side_talk", "tv_background"):
        st = S.get(label)
        if not st:
            m[label] = {"run": False}
            continue
        u, w = st["user"], st["window"]
        a, b = u["onset"], u["onset"] + w
        dl = delay_at(a)
        r = {"agent_speaking_at_onset": speaking_at(talk, a), "recovered_first": st["pre"].get("recovered"),
             "user_items": user_items(a, b + 3), "delivery_delay_s": dl, "delivery_ok": dl is None or dl <= DELAY_MAX_S}
        if kind == "vl":
            f = [t for t in flush if a <= t <= b]
            own = [t for t in f if flush_trigger(t) == CLIP_OF[label]]
            other = [(t, flush_trigger(t)) for t in f if flush_trigger(t) != CLIP_OF[label]]
            r["stopped"] = bool(own)
            r["stop_after_onset_s"] = round(own[0] - a, 3) if own else None
            r["stopped_by_other_clip"] = [{"after_onset_s": round(t - a, 3), "clip": c} for t, c in other]
            r["speech_started_events"] = len(evs({"input_audio_buffer.speech_started"}, a, b))
            r["responses_created"] = len(evs({"response.created"}, a, b + 3))
            # not a clean test of this probe if another clip had already stopped the agent
            r["valid"] = r["agent_speaking_at_onset"] and (not other or (bool(own) and own[0] < other[0][0]))
        else:
            g = first_gap_after(talk, a, 1.2)
            r["stopped"] = g is not None and g <= b
            r["stop_after_onset_s"] = round(g - a, 3) if r["stopped"] else None
            r["valid"] = r["agent_speaking_at_onset"]
        r["agent_still_talking_at_window_end"] = speaking_at(talk, b)
        r["agent_text_after"] = agent_text(a, b + 4)[:300]
        if kind == "live" and label == "backchannel":
            w4 = agent_text(a, a + 4)
            r["agent_text_4s"] = w4
            ack = re.search(r"\b(yeah|exactly|right|yes|yep|sure|mhm|m+-?hm+|u[hm]-?hu[hm]+)\b", w4.lower())
            r["acknowledged_while_talking"] = bool(ack)
            r["ack_word"] = ack.group(1) if ack else None
        m[label] = r

    st = S.get("interrupt")
    if st:
        u = st["user"]
        a = u["onset"]
        finished_first = False
        if kind == "vl":
            f = [t for t in flush if t >= a and flush_trigger(t) == "interrupt"]
            stop = f[0] if f else None
            detected = [t for t, c in trigger.items() if t >= a and c == "interrupt"]
            if stop is None and detected and speaking_at(talk, a):
                # the agent's answer ended on its own before the service took the turn
                stop = first_gap_after(talk, a, 0.8)
                finished_first = stop is not None and stop <= min(detected) + 0.1
        else:
            stop = first_gap_after(talk, a, 0.8)
        nxt = [s for s, e in talk if s > max(u["end"], stop or u["end"]) + 0.05]
        ans = nxt[0] if nxt else None
        dl = delay_at(a, u["end"])
        m["interrupt"] = {
            "delivery_delay_s": dl, "delivery_ok": dl is None or dl <= DELAY_MAX_S,
            "agent_finished_before_service_reacted": finished_first,
            "agent_speaking_at_onset": speaking_at(talk, a), "recovered_first": st["pre"].get("recovered"),
            "user_onset": a, "user_end": u["end"], "user_speech_s": round(u["end"] - a, 3),
            "stop_after_onset_s": round(stop - a, 3) if stop is not None else None,
            "agent_talk_after_user_end_s": round(max(0.0, stop - u["end"]), 3) if stop is not None else None,
            "answer_latency_s": round(ans - u["end"], 3) if ans is not None else None,
            "answer_text": agent_text(u["end"] - 1.0, u["end"] + 12)[:300],
            "user_items": user_items(a, u["end"] + 4)}
    st = S.get("address")
    if st:
        p1, p2 = st["part1"], st["part2"]
        early = overlap(talk, p1["end"], p2["onset"])
        ans = first_start_after(talk, p2["end"])
        dl = delay_at(p1["end"], p2["end"])
        m["address_pause"] = {
            "delivery_delay_s": dl, "delivery_ok": dl is None or dl <= DELAY_MAX_S,
            "pause_s": round(p2["onset"] - p1["end"], 3), "agent_voice_in_pause_s": early,
            "responses_created_in_pause": len(evs({"response.created"}, p1["end"], p2["onset"] + 0.3)) if kind == "vl" else None,
            "reply_latency_s": round(ans - p2["end"], 3) if ans is not None else None,
            "reply_text": agent_text(p1["end"], p2["end"] + 12)[:300],
            "user_items": user_items(p1["onset"], p2["end"] + 4)}
    st = S.get("two_sentences")
    if st:
        f1, f2 = st["first"], st["second"]
        dl = delay_at(f1["end"], f2["end"])
        m["two_sentences"] = {
            "delivery_delay_s": dl, "delivery_ok": dl is None or dl <= DELAY_MAX_S,
            "pause_s": round(f2["onset"] - f1["end"], 3),
            "agent_voice_during_second_sentence_s": overlap(talk, f2["onset"], f2["end"]),
            "agent_voice_in_pause_s": overlap(talk, f1["end"], f2["onset"]),
            "first_agent_voice_after_first_sentence_s": (round(first_start_after(talk, f1["end"]) - f1["end"], 3)
                                                         if first_start_after(talk, f1["end"]) is not None else None),
            "reply_latency_after_second_s": (round(first_start_after(talk, f2["end"]) - f2["end"], 3)
                                             if first_start_after(talk, f2["end"]) is not None else None),
            "reply_text": agent_text(f1["end"], f2["end"] + 15)[:400],
            "user_items": user_items(f1["onset"], f2["end"] + 4)}
    if kind == "vl":
        m["mid_response_silences"] = mid_response_silences(tl, ins)
    m["agent_played_seconds"] = round(sum(e - s for s, e in talk), 1)
    m["dropped_seconds_after_flush"] = tl.get("dropped_seconds")
    return m


def main(root: Path):
    rows = [analyze(d) for d in sorted(root.iterdir()) if (d / "timeline.json").exists()]
    (root / "metrics.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    for r in rows:
        bi = {k: (r.get(k) or {}).get("stopped") for k in ("backchannel", "side_talk", "tv_background")}
        it = r.get("interrupt") or {}
        ad = r.get("address_pause") or {}
        ts = r.get("two_sentences") or {}
        print(f"{r['tag']}: shortQ {(r['q_short_latency'] or {}).get('latency_s')} s | story {(r['story_latency'] or {}).get('latency_s')} s"
              f" | stopped? {bi} | interrupt stop {it.get('stop_after_onset_s')} s (after user end {it.get('agent_talk_after_user_end_s')})"
              f" answer {it.get('answer_latency_s')} s | pause voice {ad.get('agent_voice_in_pause_s')} s reply {ad.get('reply_latency_s')} s"
              f" | 2-sent overlap {ts.get('agent_voice_during_second_sentence_s')} s"
              f" | mid-answer silences {[(s['seconds'], s['caller_spoke_just_before_end']) for s in r.get('mid_response_silences', [])]}"
              f" | notes {r['notes']}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
