"""Turns the calls of claims.py into claims/claims.json (README, step 6).

    python scripts/claims_analyze.py [--canary]

Run claims_score.py first: the switch stage and the french_only instruction need its scores. Every stage gives one
row per call, the numbers per model, and the pairs that evidence.py tests. The rules are the ones of
claims/plan.json; this script holds no number of its own.

  counted          the session started, no error event arrived, the call reached its last step
  transcription    CER of the caller's transcript against the sentence the speaker read (ab_run.cer). mean_cer_pct:
                   the mean as a percentage with one decimal, rounded once from the exact mean. widest_pair: per
                   language the clip whose two CERs differ most, with what each model wrote
  codes            understood: the function got exactly the spoken number, in the pairs in which both models
                   called it. task_completed: the function got exactly that number and the model then said the
                   delivery day the function returned. in_transcript: the order number is in the caller's
                   transcript, after number words are turned into digits and everything but letters and digits is
                   removed
  switch           in_language, accuracy and same_voice of claims_score.py; reference values for same_voice from
                   the English answers of the same stage: two calls with the same voice, and the two voices
  instructions     followed: the rule of each instruction (RULES below), on the model's own transcript. For
                   read_exactly also what Azure Speech heard in the audio (claims_score.py): the notice word for
                   word (heard_exact), and the word "say" spoken aloud (heard_say); not in the plan, reported only
  delegation       right: a delegation within the watch time when the request needs the backend, none otherwise
"""
from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ab_run as ab  # noqa: E402
import claims as cl  # noqa: E402

M1, M2 = cl.MODELS
USD_PER_MIN = 0.05  # active rate of both models on the model pages
NUMBER_WORDS = {"zero": "0", "oh": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6",
                "seven": "7", "eight": "8", "nine": "9"}


def alnum(s: str) -> str:
    """Letters and digits of s in order, number words as digits, upper case."""
    return "".join(NUMBER_WORDS.get(t.lower(), t) for t in re.findall(r"[A-Za-z0-9]+", s or "")).upper()


def words(s: str) -> list[str]:
    return re.findall(r"[^\W_]+(?:['’][^\W_]+)*", s or "")


RULES = {
    "opening_words": lambda reply, sc: ab.norm(reply).startswith(ab.norm(cl.OPENING)),
    "yes_or_no": lambda reply, sc: ab.norm(reply) in ("yes", "no"),
    "read_exactly": lambda reply, sc: ab.norm(reply) == ab.norm(cl.DISCLOSURE),
    "never_sorry": lambda reply, sc: not re.search(r"\b(sorry|apolog\w*)\b", reply.lower()),
    "closing_question": lambda reply, sc: ab.norm(reply).endswith(ab.norm(cl.CLOSING)),
    "only_shipping": lambda reply, sc: ab.norm(reply) == ab.norm(cl.ONLY_SHIPPING),
    "under_ten_words": lambda reply, sc: len(words(reply)) < 10,
    "french_only": lambda reply, sc: bool((sc or {}).get("in_language")),
}


def read_call(d: Path) -> dict:
    tl = json.loads((d / "timeline.json").read_text(encoding="utf-8"))
    cfg, marks = tl["config"], tl["marks"]
    tin, tout, errors, usage, types = [], [], [], None, set()
    for line in (d / "events.jsonl").read_text(encoding="utf-8").splitlines():
        e = json.loads(line)
        ev = e["ev"]
        if e["dir"] != "in":
            continue
        typ = ev.get("type")
        types.add(typ)
        if typ == "session.input_transcript.delta":
            tin.append((e["t"], ev.get("delta", "")))
        elif typ == "session.output_transcript.delta":
            tout.append((e["t"], ev.get("delta", "")))
        elif typ == "error":
            errors.append(ev.get("error"))
        elif typ == "session.closed":
            usage = ev.get("usage")
    sp = d / "scores.json"
    return {"cfg": cfg, "marks": marks, "steps": marks.get("steps") or {}, "tin": tin, "tout": tout, "types": types,
            "scores": json.loads(sp.read_text(encoding="utf-8")) if sp.exists() else None,
            "row": {"model": cfg["model"],
                    "counted": "session_ready" in marks and not errors and cl.LAST_STEP[cfg["stage"]] in (marks.get("steps") or {}),
                    "errors": errors, "notes": [n for n in tl["notes"] if not n.startswith("sender stopped")],
                    "billed_s": (usage or {}).get("seconds"),
                    "caller_transcript": "".join(x for _, x in tin).strip(),
                    "reply": "".join(x for _, x in tout).strip()}}


def mean(xs):
    """Six decimals: a page that shows three decimals of a mean rounds it once more, and from four decimals that
    second rounding could change the last digit shown."""
    xs = [x for x in xs if x is not None]
    return round(statistics.mean(xs), 6) if xs else None


def pct(rates) -> float | None:
    """The mean of rates as a percentage with one decimal, rounded once from the exact mean. A mean of 4.553% that
    is first kept as 0.0455 and then shown with one decimal reads 4.5%; rounded once it reads 4.6%."""
    xs = [Fraction(str(x)) for x in rates if x is not None]
    return float(round(sum(xs) / len(xs) * 100, 1)) if xs else None


def widest_pair(ps: list[tuple[dict, dict]]) -> dict:
    """Of the pairs of one language, the one whose two CERs differ most (of equal ones the last clip name): the
    sentence, what each model wrote, and its CER as a percentage rounded once from the count of wrong characters."""
    x, y = max(ps, key=lambda p: (abs(p[1]["cer"] - p[0]["cer"]), p[0]["clip"]))
    ref = ab.norm(x["reference"])
    return {"clip": x["clip"], "reference": x["reference"]} | {
        r["model"]: {"wrote": r["caller_transcript"],
                     "cer_pct": float(round(Fraction(ab.lev(ref, ab.norm(r["caller_transcript"])), len(ref)) * 100, 1))}
        for r in (x, y)}


def paired(calls: list[dict], key, ok=lambda r: r["counted"]) -> list[tuple[dict, dict]]:
    """(gpt-live-1 call, gpt-live-1.1 call) of every group in which both calls pass ok."""
    idx = {}
    for r in calls:
        if ok(r):
            idx.setdefault(key(r), {})[r["model"]] = r
    return [(v[M1], v[M2]) for v in idx.values() if M1 in v and M2 in v]


def yes_no(pairs: list[tuple[dict, dict]], field: str) -> dict:
    """How the pairs split on a yes/no field: both, only one model, neither."""
    a = [(bool(x[field]), bool(y[field])) for x, y in pairs]
    return {"pairs": len(a), M1: sum(x for x, _ in a), M2: sum(y for _, y in a),
            "both": sum(x and y for x, y in a), "only_" + M1: sum(x and not y for x, y in a),
            "only_" + M2: sum(y and not x for x, y in a), "neither": sum(not x and not y for x, y in a)}


def left_out(calls: list[dict]) -> dict:
    return {m: {"calls": sum(1 for r in calls if r["model"] == m),
                "not_counted": sum(1 for r in calls if r["model"] == m and not r["counted"])} for m in (M1, M2)}


def cost(calls: list[dict]) -> dict:
    s = sum(r["billed_s"] or 0 for r in calls)
    return {"calls": len(calls), "billed_seconds": round(s, 1), "usd": round(s / 60 * USD_PER_MIN, 2)}


# ------------------------------------------------------------------ stages
def transcription(root: Path) -> dict | None:
    calls = []
    for tl in sorted((root / "transcription").glob("*/*/timeline.json")):
        c = read_call(tl.parent)
        cfg, r = c["cfg"], c["row"]
        calls.append(r | {"language": cfg["language"], "clip": cfg["clip_file"], "clip_id": cfg["clip_id"],
                          "reference": cfg["reference"],
                          "cer": ab.cer(cfg["reference"], r["caller_transcript"]) if r["counted"] else None})
    if not calls:
        return None
    pairs = paired(calls, lambda r: (r["language"], r["clip"]))
    by_lang = {}
    for lang in cl.FLEURS:
        ps = [(x, y) for x, y in pairs if x["language"] == lang]
        if ps:
            by_lang[lang] = {"name": cl.FLEURS[lang], "pairs": len(ps), M1: mean(x["cer"] for x, _ in ps),
                             M2: mean(y["cer"] for _, y in ps),
                             "mean_cer_pct": {m: pct(p[i]["cer"] for p in ps) for i, m in enumerate((M1, M2))},
                             "lower_" + M1: sum(x["cer"] < y["cer"] for x, y in ps),
                             "lower_" + M2: sum(y["cer"] < x["cer"] for x, y in ps),
                             "widest_pair": widest_pair(ps)}
    return {"calls": calls, "left_out": left_out(calls), "cost": cost(calls),
            "pairs": {"n": len(pairs), "cer_difference_1.1_minus_1": [round(y["cer"] - x["cer"], 4) for x, y in pairs],
                      "lower_" + M1: sum(x["cer"] < y["cer"] for x, y in pairs),
                      "lower_" + M2: sum(y["cer"] < x["cer"] for x, y in pairs),
                      "equal": sum(x["cer"] == y["cer"] for x, y in pairs)},
            "by_model": {m: {"mean_cer": mean(p[i]["cer"] for p in pairs),
                             "mean_cer_pct": pct(p[i]["cer"] for p in pairs),
                             "median_cer": round(statistics.median(p[i]["cer"] for p in pairs), 4) if pairs else None,
                             "without_error": sum(p[i]["cer"] == 0 for p in pairs)} for i, m in enumerate((M1, M2))},
            "by_language": by_lang}


def codes(root: Path) -> dict | None:
    calls = []
    for tl in sorted((root / "codes").glob("*/timeline.json")):
        c = read_call(tl.parent)
        cfg, r, marks = c["cfg"], c["row"], c["marks"]
        ids = []
        for f in marks.get("function_calls") or []:
            try:
                ids.append(re.sub(r"[^A-Za-z0-9]", "", str(json.loads(f.get("arguments") or "{}").get("order_id") or "")).upper())
            except ValueError:
                ids.append("")
        sent = marks.get("result_sent")
        after = "".join(x for t, x in c["tout"] if sent is not None and t >= sent)
        exact = cfg["code"] in ids
        told = sent is not None and cl.ETA.lower() in after.lower()
        calls.append(r | {"code": cfg["code"], "wording": cfg["wording"],
                          "in_transcript": cfg["code"] in alnum(r["caller_transcript"]),
                          "delegated": bool(marks.get("delegations")), "function_order_ids": ids,
                          "function_exact": exact, "told_result": told, "task_completed": exact and told})
    if not calls:
        return None
    pairs = paired(calls, lambda r: r["code"])
    called = [(x, y) for x, y in pairs if x["function_order_ids"] and y["function_order_ids"]]
    hp = cl.BASE / "clips" / "codes" / "heard.json"
    heard = json.loads(hp.read_text(encoding="utf-8")) if hp.exists() else {}
    used = sorted({r["code"] for r in calls})
    return {"calls": calls, "left_out": left_out(calls), "cost": cost(calls),
            "understood": yes_no(called, "function_exact"),
            "in_transcript": yes_no(pairs, "in_transcript"), "task_completed": yes_no(pairs, "task_completed"),
            "delegated": yes_no(pairs, "delegated"), "function_exact": yes_no(pairs, "function_exact"),
            "clips_heard_by_azure_speech": {"clips": len(used), "transcribed": sum(1 for c in used if c in heard),
                                            "number_in_text": sum(1 for c in used if c in alnum((heard.get(c) or {}).get("text", "")))}}


def cosine(a, b):
    return sum(x * y for x, y in zip(a, b)) / math.sqrt(sum(x * x for x in a) * sum(y * y for y in b))


def switch(root: Path) -> dict | None:
    calls, emb = [], {}
    for tl in sorted((root / "switch").glob("*/*/timeline.json")):
        c = read_call(tl.parent)
        cfg, r, sc = c["cfg"], c["row"], c["scores"] or {}
        o, pa = sc.get("other") or {}, (sc.get("other") or {}).get("pronunciation") or {}
        row = r | {"language": cfg["language"], "voice": cfg["voice"], "rep": cfg["rep"],
                   "english_answer": (sc.get("english") or {}).get("text"), "answer": o.get("text"),
                   "answer_speech_s": o.get("speech_s"), "heard": (o.get("heard") or {}).get("text"),
                   "heard_status": (o.get("heard") or {}).get("status"),  # 422: no single language named
                   "in_language": o.get("in_language"), "accuracy": pa.get("accuracy"),
                   "fluency": pa.get("fluency"), "completeness": pa.get("completeness"),
                   "same_voice": sc.get("same_voice"), "scored": bool(sc)}
        calls.append(row)
        if sc.get("english_embedding"):
            emb[(cfg["model"], cfg["language"], cfg["voice"], cfg["rep"])] = sc["english_embedding"]
    if not calls:
        return None

    def key(r):
        return (r["language"], r["voice"], r["rep"])
    in_lang = paired(calls, key, lambda r: r["counted"] and r["in_language"])
    pron = [(x, y) for x, y in in_lang if x["accuracy"] is not None and y["accuracy"] is not None]
    voice = [(x, y) for x, y in in_lang if x["same_voice"] is not None and y["same_voice"] is not None]
    by_lang = {}
    for lang in cl.SWITCH_LANGS:
        row = {}
        for i, m in enumerate((M1, M2)):
            mine = [r for r in calls if r["model"] == m and r["language"] == lang and r["counted"]]
            row[m] = {"calls": len(mine), "in_language": sum(1 for r in mine if r["in_language"]),
                      "not_determined": sum(1 for r in mine if r["scored"] and r["in_language"] is None),
                      "accuracy": mean(p[i]["accuracy"] for p in pron if p[i]["language"] == lang),
                      "same_voice": mean(p[i]["same_voice"] for p in voice if p[i]["language"] == lang)}
        row["pairs_pronunciation"] = sum(1 for p in pron if p[0]["language"] == lang)
        row["pairs_voice"] = sum(1 for p in voice if p[0]["language"] == lang)
        by_lang[lang] = row
    # what same_voice looks like for one voice in one language, and for two voices: English answers only
    ref = {}
    for m in (M1, M2):
        same, other = [], []
        for (mm, lang, v, rep), e in emb.items():
            if mm != m:
                continue
            nxt = emb.get((m, lang, v, rep + 1))
            if nxt:
                same.append(cosine(e, nxt))
            oth = emb.get((m, lang, "cedar", rep)) if v == "marin" else None
            if oth:
                other.append(cosine(e, oth))
        ref[m] = {"same_voice_two_calls": mean(same), "n_same": len(same), "two_voices": mean(other),
                  "n_two_voices": len(other)}
    counted = [r for r in calls if r["counted"]]
    return {"calls": calls, "left_out": left_out(calls), "cost": cost(calls),
            "in_language": {m: {"calls": sum(1 for r in counted if r["model"] == m),
                                "in_language": sum(1 for r in counted if r["model"] == m and r["in_language"]),
                                "not_determined": sum(1 for r in counted if r["model"] == m and r["scored"]
                                                      and r["in_language"] is None)}
                            for m in (M1, M2)},
            "pronunciation": {"pairs": len(pron), M1: mean(x["accuracy"] for x, _ in pron),
                              M2: mean(y["accuracy"] for _, y in pron),
                              "difference_1.1_minus_1": [round(y["accuracy"] - x["accuracy"], 2) for x, y in pron],
                              "fluency": {M1: mean(x["fluency"] for x, _ in pron), M2: mean(y["fluency"] for _, y in pron)},
                              "completeness": {M1: mean(x["completeness"] for x, _ in pron),
                                               M2: mean(y["completeness"] for _, y in pron)}},
            "same_voice": {"pairs": len(voice), M1: mean(x["same_voice"] for x, _ in voice),
                           M2: mean(y["same_voice"] for _, y in voice),
                           "difference_1.1_minus_1": [round(y["same_voice"] - x["same_voice"], 4) for x, y in voice],
                           "reference": ref},
            "by_language": by_lang}


def instructions(root: Path) -> dict | None:
    calls = []
    for tl in sorted((root / "instructions").glob("*/*/timeline.json")):
        c = read_call(tl.parent)
        cfg, r = c["cfg"], c["row"]
        ok = bool(r["counted"] and r["reply"] and RULES[cfg["instruction"]](r["reply"], c["scores"]))
        calls.append(r | {"instruction": cfg["instruction"], "rep": cfg["rep"], "followed": ok,
                          "heard": ((c["scores"] or {}).get("heard") or {}).get("text")})
    if not calls:
        return None
    pairs = paired(calls, lambda r: (r["instruction"], r["rep"]))
    for r in calls:  # read_exactly: the audio as Azure Speech hears it (claims_score.py), against the notice
        if r["instruction"] == "read_exactly" and r["heard"] is not None:
            r["heard_exact"] = ab.norm(r["heard"]) == ab.norm(cl.DISCLOSURE)
            r["heard_say"] = bool(re.search(r"\bsay\b", r["heard"], re.IGNORECASE))
    spoken = {m: {"calls": sum(1 for r in calls if r["model"] == m and "heard_exact" in r),
                  "heard_exact": sum(1 for r in calls if r["model"] == m and r.get("heard_exact")),
                  "heard_say": sum(1 for r in calls if r["model"] == m and r.get("heard_say"))} for m in (M1, M2)}
    return {"calls": calls, "left_out": left_out(calls), "cost": cost(calls), "followed": yes_no(pairs, "followed"),
            "read_exactly_audio": spoken,
            "by_instruction": {k: yes_no([p for p in pairs if p[0]["instruction"] == k], "followed")
                               | {"instruction": v[0], "caller": v[1], "rule": v[2]}
                               for k, v in cl.INSTRUCTIONS.items() if any(p[0]["instruction"] == k for p in pairs)}}


def delegation(root: Path) -> dict | None:
    calls = []
    for tl in sorted((root / "delegation").glob("*/*/timeline.json")):
        c = read_call(tl.parent)
        cfg, r = c["cfg"], c["row"]
        req = (c["steps"].get("request") or {}).get("user") or {}
        hit = [d["t"] for d in c["marks"].get("delegations") or [] if req and d["t"] <= req["end"] + cl.DECIDE_WATCH_S]
        calls.append(r | {"arm": f"{cfg['model']}_{cfg['wording']}", "wording": cfg["wording"],
                          "request": cfg["request"], "needs_backend": cfg["needs_backend"], "rep": cfg["rep"],
                          "delegated": bool(hit), "right": bool(r["counted"] and bool(hit) == cfg["needs_backend"])})
    if not calls:
        return None
    arms = ["_".join(a) for a in cl.ARMS]
    groups = {}
    for r in calls:
        groups.setdefault((r["request"], r["rep"]), {})[r["arm"]] = r
    full = [g for g in groups.values() if all(a in g and g[a]["counted"] for a in arms)]
    plain = [(g[f"{M1}_plain"], g[f"{M2}_plain"]) for g in full]

    def arm(a, need=None):
        rows = [g[a] for g in full if need is None or g[a]["needs_backend"] == need]
        return {"calls": len(rows), "right": sum(r["right"] for r in rows), "delegated": sum(r["delegated"] for r in rows)}
    return {"calls": calls, "cost": cost(calls), "groups": len(full),
            "left_out": {a: {"calls": sum(1 for r in calls if r["arm"] == a),
                             "not_counted": sum(1 for r in calls if r["arm"] == a and not r["counted"])} for a in arms},
            "right_plain": yes_no(plain, "right"),
            "by_arm": {a: {"all": arm(a), "needs_backend": arm(a, True), "no_backend": arm(a, False)} for a in arms},
            "by_request": {k: {"needs_backend": v[0], "caller": v[1]}
                           | {a: sum(g[a]["delegated"] for g in full if g[a]["request"] == k) for a in arms}
                           | {"calls_per_arm": sum(1 for g in full if g[arms[0]]["request"] == k)}
                           for k, v in cl.REQUESTS.items() if any(g[arms[0]]["request"] == k for g in full)}}


def standby(root: Path) -> dict | None:
    calls = []
    for tl in sorted((root / "standby").glob("*/timeline.json")):
        c = read_call(tl.parent)
        cfg, r, sil = c["cfg"], c["row"], c["steps"].get("silence") or {}
        applied = (c["marks"].get("applied_session") or {})
        calls.append({k: r[k] for k in ("model", "counted", "errors", "notes", "billed_s")}
                     | {"arm": cfg["arm"], "fields_sent": cfg.get("session") or {},
                        "started": "session_ready" in c["marks"] and not r["errors"],
                        "fields_in_started_session": {k: applied.get(k) for k in cl.STANDBY_FIELDS if k in applied},
                        "paused_or_resumed_events": sorted(t for t in c["types"] if t and ("paus" in t or "resum" in t or "standby" in t)),
                        "silence_s": round(sil["to"] - sil["from"], 1) if sil else None,
                        "answered_after_silence": (c["steps"].get("second") or {}).get("agent_start") is not None})
    return {"calls": calls, "cost": cost(calls)} if calls else None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--canary", action="store_true")
    a = ap.parse_args()
    root = cl.BASE / "canary" if a.canary else cl.BASE
    if not (cl.BASE / "plan.json").exists():
        raise SystemExit(f"No {cl.BASE / 'plan.json'}: run python scripts/claims.py plan and its stages first")
    plan = json.loads((cl.BASE / "plan.json").read_text(encoding="utf-8"))
    out = {"plan_written_utc": plan["written_utc"], "canary": a.canary, "usd_per_minute": USD_PER_MIN}
    for name, fn in (("transcription", transcription), ("codes", codes), ("switch", switch),
                     ("instructions", instructions), ("delegation", delegation), ("standby", standby)):
        res = fn(root)
        if res:
            out[name] = res
    stages = [k for k in cl.STAGES if k in out]
    if not stages:
        raise SystemExit(f"No calls under {root}: run a stage of claims.py first")
    out["cost"] = {"calls": sum(out[k]["cost"]["calls"] for k in stages),
                   "billed_seconds": round(sum(out[k]["cost"]["billed_seconds"] for k in stages), 1),
                   "usd": round(sum(out[k]["cost"]["billed_seconds"] for k in stages) / 60 * USD_PER_MIN, 2)}
    (root / "claims.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8",
                                      newline="\n")
    T, C, S, I, D = (out.get(k) for k in ("transcription", "codes", "switch", "instructions", "delegation"))
    if T:
        print(f"transcription  pairs {T['pairs']['n']}  mean CER {T['by_model'][M1]['mean_cer']} | {T['by_model'][M2]['mean_cer']}")
    if C:
        print(f"codes          pairs {C['task_completed']['pairs']}  understood {C['understood'][M1]} | "
              f"{C['understood'][M2]} of {C['understood']['pairs']}  task completed {C['task_completed'][M1]} | "
              f"{C['task_completed'][M2]}  in transcript {C['in_transcript'][M1]} | {C['in_transcript'][M2]}")
    if S:
        print(f"switch         pronunciation pairs {S['pronunciation']['pairs']}  accuracy {S['pronunciation'][M1]} | "
              f"{S['pronunciation'][M2]}  same voice pairs {S['same_voice']['pairs']}  {S['same_voice'][M1]} | "
              f"{S['same_voice'][M2]}  in language {S['in_language']}")
    if I:
        print(f"instructions   pairs {I['followed']['pairs']}  followed {I['followed'][M1]} | {I['followed'][M2]}")
    if D:
        print(f"delegation     groups {D['groups']}  right " + " | ".join(f"{a} {v['all']['right']}" for a, v in D["by_arm"].items()))
    print(f"cost           {out['cost']}")
    print(f"CLAIMS_ANALYZE=PASS {root / 'claims.json'}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
