"""Numbers that the README and the docs pages quote, computed from the stage records (README, step 6).

    python scripts/report_figures.py   reads the records in $GPTLIVE_OUT (default out/) and writes
                                        report_figures.json next to them

Run ab_run.py summary and analyze_languages.py first. A stage without a record is left out and listed under
stages_missing. duplex_judgement.json, a reading judgement of three call events, is optional: without it those three
counts are left out.
"""
from __future__ import annotations

import inspect
import json
import os
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ab_run as ab  # noqa: E402  (stage settings only; nothing is called)

OUT = Path(os.environ.get("GPTLIVE_OUT", "out")).resolve()
M1, M2 = ab.MODELS
RATE_USD_PER_MIN = 0.05  # GPT-Live active session price on OpenAI's model page; check the Azure price for your region
# API names in the voice table of OpenAI's live-conversations guide, read on 10 December 2026
# (https://developers.openai.com/api/docs/guides/live-conversations#voice-options)
GUIDE_VOICES = ["pearl", "quartz", "ripple", "halo", "vesper", "willow", "stone", "gleam", "meridian", "bossa", "tempo",
                "beacon", "delta", "cinder", "calandria", "compas", "hornero", "luciernaga", "destello", "nuri", "juni",
                "flitz", "brise", "sillage", "nira", "harema", "shida", "noeul"]
# which backend item shows that a tool really ran
OK_ITEM = {"web_search": "web_search_call", "web_search_weather": "web_search_call",
           "web_search_azure": "web_search_call", "function": "function_call", "function_order_first": "function_call",
           "mcp_mslearn": "mcp_call", "code_interpreter": "code_interpreter_call", "shell_container": "shell_call"}


def J(name: str):
    """The record, or None when its stage wrote none into $GPTLIVE_OUT."""
    p = OUT / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def med(xs):
    xs = [x for x in xs if x is not None]
    return round(statistics.median(xs), 2) if xs else None


def usage(rows) -> float:
    return round(sum(r.get("final_usage_seconds") or 0 for r in rows), 1)


def tool_outcome(r: dict) -> dict:
    items = [(i.get("type"), i.get("status")) for i in r.get("backend_items") or []]
    out = {"started": bool(r.get("started")), "delegations": len(r.get("delegations") or []),
           "backend_items": [f"{t}:{s}" for t, s in items], "spoken": (r.get("output_transcript") or "").strip()}
    want = OK_ITEM.get(r["case"])
    if not r.get("started"):
        out["outcome"] = "session refused"
    elif want:
        out["outcome"] = "worked" if (want, "completed") in items else "no tool call"
    elif r["case"] == "decisions":
        out["outcome"] = "accepted, no delegation" if not out["delegations"] else "delegated"
    else:
        msgs = sorted({e.get("message", "") for e in r.get("errors") or []})
        out["outcome"] = "failed"
        out["errors"] = msgs
    return out


def main() -> dict:
    S, L, LT = J("summary.json"), J("languages.json"), J("languages_table.json")
    if S is None:
        raise SystemExit(f"No summary.json in {OUT}: run python scripts/ab_run.py summary first (README, step 6)")
    if L and LT is None:
        raise SystemExit(f"No languages_table.json in {OUT}: run python scripts/analyze_languages.py first")
    V, T, B, X = J("voices.json"), J("tools.json"), J("billing.json"), J("duplex.json")
    C, D1, D2 = J("canary.json"), J("delegation.json"), J("delegation_template.json")
    records = {"canary": C, "voices": V, "languages": L, "delegation": D1, "delegation_template": D2,
               "tools": T, "billing": B, "duplex": X}
    F: dict = {"models": [M1, M2], "stages_missing": [k for k, v in records.items() if v is None]}
    turn = inspect.signature(ab.one_turn).parameters
    F["method"] = {"sample_rate_hz": ab.g.RATE, "frame_ms": round(ab.dr.FRAME / ab.g.RATE * 1000),
                   "window_ms": round(ab.WIN / ab.g.RATE * 1000), "voiced_rms": ab.da.VOICED_RMS,
                   "lead_silence_s": 1.0,  # lead=1.0 in ab_run.one_turn
                   "turn_quiet_s": turn["quiet"].default, "turn_max_after_s": turn["max_after"].default,
                   "turn_max_after_delegation_s": 25, "turn_max_after_tools_s": 40,  # max_after in ab_run.py
                   "delivery_delay_max_s": ab.da.DELAY_MAX_S,
                   "stop_silence_s": 0.8,  # first_gap_after(..., 0.8) in duplex_analyze.py
                   "tv_gain": ab.dr.TV_GAIN, "tv_gain_db": -12,
                   "story_probe_after_s": 6,  # st + 6 in duplex.Session.scenario
                   "address_pause_s": 1.5, "two_sentences_pause_s": 0.8}  # as in duplex.Session.scenario
    if L:
        F["method"].update(reps_languages=max(r["rep"] for r in L), langs=len({r["lang"] for r in L}))
    if X:
        F["method"]["duplex_calls_per_model"] = len(X) // 2

    if V:  # voices
        F["voices"] = {}
        for m in (M1, M2):
            chk = [r for r in V["checks"] if r["model"] == m]
            spk = [r for r in V["speak"] if r["model"] == m]
            F["voices"][m] = {
                "checked": len(chk), "accepted": sum(1 for r in chk if r.get("accepted")),
                "by_kind": S["voices"][m], "rejected": S["voices_rejected"][m],
                "speak_n": len(spk),
                "speak_in_requested_voice": sum(1 for r in spk if r.get("started")
                                                and r.get("resolved_voice_matches")),
                "speak_answer_ok": sum(1 for r in spk if r.get("answer_ok")),
            }
            F["voices"][m]["kind_counts"] = {k: {"accepted": sum(1 for r in chk if r["kind"] == k
                                                                 and r.get("accepted")),
                                                 "checked": sum(1 for r in chk if r["kind"] == k)}
                                             for k in dict.fromkeys(r["kind"] for r in chk)}
            names = [r for r in chk if r["kind"] in ("builtin_list", "new_in_table")]
            F["voices"][m]["guide_table"] = {"accepted": sum(1 for r in names if r["voice"] in GUIDE_VOICES
                                                             and r.get("accepted")),
                                             "checked": sum(1 for r in names if r["voice"] in GUIDE_VOICES)}
            F["voices"][m]["other_names"] = {"voices": [r["voice"] for r in names
                                                        if r["voice"] not in GUIDE_VOICES],
                                             "accepted": sum(1 for r in names if r["voice"] not in GUIDE_VOICES
                                                             and r.get("accepted")),
                                             "checked": sum(1 for r in names if r["voice"] not in GUIDE_VOICES)}
            F["voices"][m]["errors"] = {r["voice"]: (r.get("error") or {}).get("message") for r in chk
                                        if not r.get("accepted")}
        F["voices"]["guide_table_size"] = len(GUIDE_VOICES)
        F["voices"]["speak_voices"] = sorted({r["voice"] for r in V["speak"]})
        F["voices"]["speak_lang"] = {v: ab.VOICE_LANG[v] for v in F["voices"]["speak_voices"]}
        F["voices"]["non_english_builtin"] = sorted(v for v, lang in ab.VOICE_LANG.items()
                                                    if v not in ab.NEW_VOICES and lang != "en-US")
        F["voices"]["new"] = list(ab.NEW_VOICES)

    if L:  # languages
        rows = {r["lang"]: r for r in LT["rows"]}
        F["languages"] = {"paired_wins": LT["paired_wins"],
                          "langs": [r["lang"] for r in LT["rows"] if r["lang"] != "ALL"],
                          "pairs": len({(r["lang"], r["kind"], r["rep"]) for r in L}), "answers": len(L),
                          "stt_by_resource": {a: sum(1 for r in L if r.get("stt_account") == a)
                                              for a in dict.fromkeys(r.get("stt_account") for r in L)}}
        for m in (M1, M2):
            rs = [r for r in L if r["model"] == m]
            ship = [r for r in rs if r["kind"] == "ship"]
            cap = [r for r in rs if r["kind"] == "capital"]
            zh = [r for r in cap if r["lang"] == "zh-CN"]
            a = rows["ALL"][m]
            F["languages"][m] = {
                "n": len(rs), "started": sum(1 for r in rs if r.get("started")),
                "answer_ok": sum(1 for r in rs if r.get("answer_ok")),
                "answer_ok_capital": sum(1 for r in cap if r.get("answer_ok")),
                "answer_ok_ship": sum(1 for r in ship if r.get("answer_ok")),
                "answer_missed": [{k: r.get(k) for k in ("lang", "kind", "rep", "output_transcript")}
                                  for r in rs if not r.get("answer_ok")],
                "input_cer_capital_pct": a["input_cer_capital_pct"], "input_cer_ship_pct": a["input_cer_ship_pct"],
                "pron_cer_ship_pct": a["pron_cer_ship_pct"], "pron_cer_capital_pct": a["pron_cer_capital_pct"],
                "talked_during_user_turn": a["talked_during_user_turn"],
                "talked_during_user_turn_capital": sum(1 for r in cap if r.get("agent_voice_during_user_turn")),
                "talked_during_user_turn_ship": sum(1 for r in ship if r.get("agent_voice_during_user_turn")),
                "ship_first_voice_median_s": med([r.get("first_voice_after_user_end_s") for r in ship
                                                  if not r.get("agent_speaking_at_user_end")]),
                "ship_first_voice_n": sum(1 for r in ship if r.get("first_voice_after_user_end_s") is not None
                                          and not r.get("agent_speaking_at_user_end")),
                "zh_capital_n": len(zh),
                "zh_capital_heard_as_ali": sum(1 for r in zh if "阿里" in (r.get("stt_text") or "")),
                "stt_ok": sum(1 for r in rs if r.get("stt_status") == 200),
            }

    # delegation
    F["delegation"] = {}
    for table in ("delegation", "delegation_template"):
        if table not in S:
            continue
        F["delegation"][table] = [{k: t[k] for k in ("stage", "model", "style", "n", "delegated", "answer_spoken",
                                                     "silent", "first_voice_median_s")} for t in S[table]]
        for m in (M1, M2):
            plain = [t for t in S[table] if t["model"] == m and t["style"] == "plain"]
            F["delegation"][f"{table}_plain_{m}"] = {"delegated": sum(t["delegated"] for t in plain),
                                                     "n": sum(t["n"] for t in plain)}

    if T:  # tools
        F["tools"] = {}
        for r in T:
            F["tools"].setdefault(r["case"], {})[r["model"]] = tool_outcome(r)
        F["tools_worked"] = {m: sum(1 for c in F["tools"].values() if c[m]["outcome"] == "worked")
                             for m in (M1, M2)}
        F["tools_with_item_check"] = len(OK_ITEM)

    if B:  # billing
        F["billing"] = {}
        for r in B:
            F["billing"].setdefault(r["case"], {})[r["model"]] = r["final_usage_seconds"]

    if X:  # duplex
        F["duplex"] = {}
        for m in (M1, M2):
            ss = sorted((x for x in X if x["config"]["model"] == m), key=lambda x: x["tag"])

            def col(*keys):
                out = []
                for s in ss:
                    v = s
                    for k in keys:
                        v = v.get(k) if isinstance(v, dict) else None
                    out.append(v)
                return out

            d = {"rounds": [s["tag"] for s in ss],
                 "short_q_latency_s": col("q_short_latency", "latency_s"),
                 "story_latency_s": col("story_latency", "latency_s"),
                 "backchannel_stopped": col("backchannel", "stopped"),
                 "backchannel_ack_while_talking": col("backchannel", "acknowledged_while_talking"),
                 "side_talk_stopped": col("side_talk", "stopped"),
                 "tv_stopped": col("tv_background", "stopped"),
                 "interrupt_stop_after_onset_s": col("interrupt", "stop_after_onset_s"),
                 "interrupt_answer_latency_s": col("interrupt", "answer_latency_s"),
                 "address_voice_in_pause_s": col("address_pause", "agent_voice_in_pause_s"),
                 "two_sentences_overlap_s": col("two_sentences", "agent_voice_during_second_sentence_s"),
                 "two_sentences_reply_latency_s": col("two_sentences", "reply_latency_after_second_s"),
                 "notes": col("notes")}
            d["short_q_latency_median_s"] = med(d["short_q_latency_s"])
            d["story_latency_median_s"] = med(d["story_latency_s"])
            d["interrupt_answer_latency_median_s"] = med(d["interrupt_answer_latency_s"])
            d["interrupt_stop_median_s"] = med(d["interrupt_stop_after_onset_s"])
            d["two_sentences_reply_latency_median_s"] = med(d["two_sentences_reply_latency_s"])
            d["backchannel_stopped_count"] = sum(1 for v in d["backchannel_stopped"] if v is True)
            d["talked_over_second_sentence_count"] = sum(1 for v in d["two_sentences_overlap_s"] if v and v > 0)
            d["n"] = len(ss)
            F["duplex"][m] = d
        jd = J("duplex_judgement.json")
        if jd:
            for m in (M1, M2):
                js = [j for j in jd["sessions"] if j["model"] == m]
                F["duplex"][m]["judged"] = {k: sum(1 for j in js if j[k]) for k in
                                            ("side_talk_answered", "tv_commented", "address_acknowledged",
                                             "address_repeated")}

    # billed seconds per stage, as the session.closed events report them
    cost = {"rate_usd_per_min": RATE_USD_PER_MIN, "stages": []}
    for name, rs in (("canary", C), ("voices", (V["checks"] + V["speak"]) if V else None), ("languages", L),
                     ("delegation", D1), ("delegation_template", D2), ("tools", T), ("billing", B)):
        if rs is not None:
            cost["stages"].append({"stage": name,
                                   "sessions": {m: sum(1 for r in rs if r["model"] == m) for m in (M1, M2)},
                                   "seconds": {m: usage([r for r in rs if r["model"] == m]) for m in (M1, M2)}})
    if X is not None:
        cost["stages"].append({"stage": "duplex",
                               "sessions": {m: sum(1 for x in X if x["config"]["model"] == m) for m in (M1, M2)},
                               "seconds": {m: round(sum(x.get("session_closed_usage_seconds") or 0 for x in X
                                                        if x["config"]["model"] == m), 1) for m in (M1, M2)}})
    cost["sessions"] = {m: sum(s["sessions"][m] for s in cost["stages"]) for m in (M1, M2)}
    cost["seconds"] = {m: round(sum(s["seconds"][m] for s in cost["stages"]), 1) for m in (M1, M2)}
    cost["sessions_both"] = sum(cost["sessions"].values())
    cost["seconds_both"] = round(sum(cost["seconds"].values()), 1)
    cost["minutes_both"] = round(cost["seconds_both"] / 60, 1)
    cost["usd_both"] = round(cost["seconds_both"] / 60 * RATE_USD_PER_MIN, 2)
    cost["usd"] = {m: round(cost["seconds"][m] / 60 * RATE_USD_PER_MIN, 2) for m in (M1, M2)}
    F["cost"] = cost
    return F


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    figures = main()
    (OUT / "report_figures.json").write_text(json.dumps(figures, ensure_ascii=False, indent=1) + "\n",
                                             encoding="utf-8", newline="\n")
    c, miss = figures["cost"], figures["stages_missing"]
    print(f"REPORT_FIGURES=PASS {c['sessions_both']} sessions, {c['seconds_both']} billed seconds"
          + (f"; no record of: {', '.join(miss)}" if miss else ""))
