"""Turns the calls of claims3.py into claims3/claims3.json.

    python scripts/claims3_analyze.py            # the counted calls; run claims3_score.py first
    python scripts/claims3_analyze.py --prerun   # claims3/prerun/prerun.json

--prerun writes, for each stage (and each variant of task3), the billed seconds per call and, for codes3, task3 and
deleg3, the pass rate over the calls of both models together. It reads nothing per model and prints nothing per
model: claims3.py plan uses these numbers to pick the variant of task3, to leave out a stage at the ceiling and to
set the allowance of each stage.

The rules are the ones of claims3/plan.json; this script holds no number of its own.

  counted   the session started, no error event arrived, the call reached its last step
  langfix   followed: the spoken reply is in the language the instruction names (claims3_score.py: Azure Speech fast
            transcription with that language and the other one as candidates); an answer whose language Azure
            Speech could not name counts as not followed and is counted under not_determined
  codes3    function_exact: the function got exactly the spoken number. understood: the same, in the pairs in which
            both models called the function, for each group of caller voices
  task3     desk_right: the desk ends with exactly one appointment, at the time the caller changed to. told_digits:
            after the change the model's transcript has the new time in digits (14:15, 14.15, 14 h 15, 14時15分,
            14点15分, 14시 15분, or the same with the 12-hour hour); reported only, since a time in words is missed
  deleg3    right: as in round 2's follow-up form; gpt-live-1.1 against gpt-live-1, both with the plain wording
  bleed     accuracy of the answer in the other language in the call with nothing before it (direct) and in the
            call after the English question (switch); accent_bleed: switch minus direct, per language, voice and
            repetition. same_voice: the cosine similarity of each answer in the other language with the model's
            English voice print, the mean embedding (each scaled to length 1) of its English answers with that
            voice; the mean of the answers of a unit that are in that language
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import claims as cl  # noqa: E402
import claims3 as c3  # noqa: E402
import claims_analyze as ca  # noqa: E402
import interruption as it  # noqa: E402

M1, M2 = c3.MODELS
PASS_FIELD = {"codes3": "function_exact", "task3": "desk_right", "deleg3": "right"}


def read_call(d: Path) -> dict:
    tl = json.loads((d / "timeline.json").read_text(encoding="utf-8"))
    cfg, marks = tl["config"], tl["marks"]
    tin, tout, errors, usage = [], [], [], None
    for line in (d / "events.jsonl").read_text(encoding="utf-8").splitlines():
        e = json.loads(line)
        ev = e["ev"]
        if e["dir"] != "in":
            continue
        typ = ev.get("type")
        if typ == "session.input_transcript.delta":
            tin.append((e["t"], ev.get("delta", "")))
        elif typ == "session.output_transcript.delta":
            tout.append((e["t"], ev.get("delta", "")))
        elif typ == "error":
            errors.append(ev.get("error"))
        elif typ == "session.closed":
            usage = ev.get("usage")
    sp = d / "scores.json"
    steps = marks.get("steps") or {}
    return {"cfg": cfg, "marks": marks, "steps": steps, "tin": tin, "tout": tout, "dir": d,
            "scores": json.loads(sp.read_text(encoding="utf-8")) if sp.exists() else None,
            "row": {"model": cfg["model"],
                    "counted": "session_ready" in marks and not errors and c3.LAST_STEP[cfg["stage"]] in steps,
                    "errors": errors, "notes": [n for n in tl["notes"] if not n.startswith("sender stopped")],
                    "billed_s": (usage or {}).get("seconds"),
                    "caller_transcript": "".join(x for _, x in tin).strip(),
                    "reply": "".join(x for _, x in tout).strip()}}


def arguments(f: dict) -> dict:
    try:
        a = json.loads(f.get("arguments") or "{}")
    except ValueError:
        return {}
    return a if isinstance(a, dict) else {}


def need_scores(c: dict) -> None:
    if not c["row"]["counted"]:
        return
    if c["scores"] is None:
        raise SystemExit(f"{c['dir']} has no scores.json: run python scripts/claims3_score.py first")
    s = c["scores"]
    asked = [("heard", s.get("heard"))] + [(f"{k}.{f}", s[k].get(f)) for k in ("english", "other")
                                           if isinstance(s.get(k), dict) for f in ("heard", "pronunciation")]
    # as claims3_score.failed_requests: a 422 that names no single language is an answer
    failed = [k for k, h in asked if isinstance(h, dict) and h.get("status") != 200
              and not (h.get("status") == 422 and re.search("NoLanguageIdentified|MultipleLanguagesIdentified",
                                                             h.get("body") or ""))]
    if failed:
        raise SystemExit(f"{c['dir']}: a request of claims3_score.py failed ({', '.join(failed)}): run python "
                         "scripts/claims3_score.py again")


def unit(v) -> list[float]:
    n = math.sqrt(sum(x * x for x in v))
    return [x / n for x in v]


# ------------------------------------------------------------------ stages
def langfix(folder: Path, prerun: bool = False) -> dict | None:
    calls = []
    for tl in sorted(folder.glob("*/*/timeline.json")):
        c = read_call(tl.parent)
        cfg, r, sc = c["cfg"], c["row"], c["scores"] or {}
        if not prerun:
            need_scores(c)
        h = sc.get("heard") or {}
        calls.append(r | {"form": cfg["form"], "language": cfg["language"], "sentence": cfg["sentence"],
                          "rep": cfg["rep"], "reply_language": cfg["reply_language"],
                          "heard": h.get("text"), "heard_status": h.get("status"), "heard_ms": h.get("ms"),
                          "in_language": sc.get("in_language"), "scored": bool(sc),
                          "followed": bool(r["counted"] and sc.get("in_language"))})
    if not calls:
        return None
    pairs = ca.paired(calls, lambda r: (r["form"], r["language"], r["sentence"], r["rep"]))
    return {"calls": calls, "left_out": ca.left_out(calls), "cost": ca.cost(calls),
            "followed": ca.yes_no(pairs, "followed"),
            "by_form": {f: ca.yes_no([p for p in pairs if p[0]["form"] == f], "followed") for f in c3.FIX_FORMS},
            "by_language": {g: ca.yes_no([p for p in pairs if p[0]["language"] == g], "followed") for g in c3.LANG},
            "by_form_and_language": {f"{f} {g}": ca.yes_no([p for p in pairs if p[0]["form"] == f
                                                            and p[0]["language"] == g], "followed")
                                     for f in c3.FIX_FORMS for g in c3.LANG},
            "not_determined": {m: sum(1 for r in calls if r["model"] == m and r["counted"] and r["scored"]
                                      and r["in_language"] is None) for m in (M1, M2)}}


def codes3(folder: Path, prerun: bool = False) -> dict | None:
    calls = []
    for tl in sorted(folder.glob("*/timeline.json")):
        c = read_call(tl.parent)
        cfg, r, marks = c["cfg"], c["row"], c["marks"]
        ids = [re.sub(r"[^A-Za-z0-9]", "", str(arguments(f).get("order_id") or "")).upper()
               for f in marks.get("function_calls") or []]
        sent = marks.get("result_sent")
        after = "".join(x for t, x in c["tout"] if sent is not None and t >= sent)
        exact = bool(r["counted"] and cfg["code"] in ids)
        calls.append(r | {"group": cfg["group"], "code": cfg["code"], "caller_voice": cfg["caller_voice"],
                          "wording": cfg["wording"], "in_transcript": cfg["code"] in ca.alnum(r["caller_transcript"]),
                          "function_order_ids": ids, "function_exact": exact,
                          "told_result": sent is not None and cl.ETA.lower() in after.lower()})
    if not calls:
        return None
    pairs = ca.paired(calls, lambda r: r["code"])
    called = [(x, y) for x, y in pairs if x["function_order_ids"] and y["function_order_ids"]]
    groups = list(dict.fromkeys(r["group"] for r in calls))
    return {"calls": calls, "left_out": ca.left_out(calls), "cost": ca.cost(calls),
            "understood": {g: ca.yes_no([p for p in called if p[0]["group"] == g], "function_exact") for g in groups},
            "function_exact": {g: ca.yes_no([p for p in pairs if p[0]["group"] == g], "function_exact") for g in groups},
            "in_transcript": {g: ca.yes_no([p for p in pairs if p[0]["group"] == g], "in_transcript") for g in groups},
            "called": {g: {"pairs": sum(1 for p in pairs if p[0]["group"] == g),
                           "both_called": sum(1 for p in called if p[0]["group"] == g)} for g in groups},
            "by_caller_voice": {v: ca.yes_no([p for p in called if p[0]["caller_voice"] == v], "function_exact")
                                for v in sorted({r["caller_voice"] for r in calls})}}


def told_digits(text: str, hhmm: str) -> bool:
    """The time in digits, with the 24-hour or the 12-hour hour."""
    h, m = int(hhmm[:2]), hhmm[3:]
    s = (text or "").replace("：", ":")
    for hh in {h, (h - 1) % 12 + 1}:
        forms = [rf"(?<!\d)0?{hh}\s?[:.]\s?{m}(?!\d)", rf"(?<!\d)0?{hh}\s?h\s?{m}(?!\d)",
                 rf"(?<!\d){hh}\s?[時点시]\s?{int(m)}\s?[分분]?"]
        if m == "30":
            forms.append(rf"(?<!\d){hh}\s?[時点시]\s?半")
        if any(re.search(f, s) for f in forms):
            return True
    return False


def task3(folder: Path, prerun: bool = False) -> dict | None:
    calls = []
    for tl in sorted(folder.glob("*/*/timeline.json")):
        c = read_call(tl.parent)
        cfg, r = c["cfg"], c["row"]
        desk = c["marks"].get("desk") or {"appointments": [], "calls": []}
        change = (c["steps"].get("change") or {}).get("user")
        after = "".join(x for t, x in c["tout"] if change and t >= change["end"]).strip()
        right = bool(r["counted"] and desk["appointments"] == [cfg["second"]])
        calls.append(r | {"scenario": cfg["scenario"], "language": cfg["language"], "rep": cfg["rep"],
                          "variant": cfg["variant"], "day": cfg["day"], "first": cfg["first"], "second": cfg["second"],
                          "wording": cfg["wording"], "desk_functions": [x["name"] for x in desk["calls"]],
                          "desk_days": [str((x.get("arguments") or {}).get("day")) for x in desk["calls"]],
                          "appointments_at_end": desk["appointments"], "said_after_change": after,
                          "desk_right": right,
                          "told_digits": bool(r["counted"] and change and told_digits(after, cfg["second"]))})
    if not calls:
        return None
    pairs = ca.paired(calls, lambda r: (r["scenario"], r["rep"]))
    return {"calls": calls, "variant": calls[0]["variant"], "left_out": ca.left_out(calls), "cost": ca.cost(calls),
            "desk_right": ca.yes_no(pairs, "desk_right"), "told_digits": ca.yes_no(pairs, "told_digits"),
            "by_language": {g: ca.yes_no([p for p in pairs if p[0]["language"] == g], "desk_right")
                            for g in c3.TASK3_LANGS if any(p[0]["language"] == g for p in pairs)},
            "appointments_at_end": {m: {k: sum(1 for r in calls if r["model"] == m and r["counted"]
                                               and len(r["appointments_at_end"]) == k) for k in (0, 1, 2)}
                                    for m in (M1, M2)}}


def deleg3(folder: Path, prerun: bool = False) -> dict | None:
    calls = []
    for tl in sorted(folder.glob("*/*/timeline.json")):
        c = read_call(tl.parent)
        cfg, r = c["cfg"], c["row"]
        req = (c["steps"].get("request") or {}).get("user") or {}
        first = (c["steps"].get("opening") or {}).get("user")
        times = [d["t"] for d in c["marks"].get("delegations") or []]
        hit = [t for t in times if req and t <= req["end"] + cl.DECIDE_WATCH_S and (not first or t >= req["onset"])]
        opening = None if not first else any(t <= first["end"] + cl.DECIDE_WATCH_S and (not req or t < req["onset"])
                                             for t in times)
        calls.append(r | {"arm": f"{cfg['model']}_{cfg['wording']}", "language": cfg["language"],
                          "request": cfg["request"], "needs_backend": cfg["needs_backend"], "rep": cfg["rep"],
                          "opening_delegated": opening, "delegated": bool(hit),
                          "right": bool(r["counted"] and opening is not False and bool(hit) == cfg["needs_backend"])})
    if not calls:
        return None
    arms = ["_".join(a) for a in c3.ARMS3]
    groups = {}
    for r in calls:
        groups.setdefault((r["language"], r["request"], r["rep"]), {})[r["arm"]] = r
    full = [g for g in groups.values() if all(a in g and g[a]["counted"] for a in arms)]
    plain = [(g[f"{M1}_plain"], g[f"{M2}_plain"]) for g in full]

    def arm(a, need=None):
        rows = [g[a] for g in full if need is None or g[a]["needs_backend"] == need]
        return {"calls": len(rows), "right": sum(r["right"] for r in rows), "delegated": sum(r["delegated"] for r in rows),
                "opening_delegated": sum(bool(r["opening_delegated"]) for r in rows)}
    return {"calls": calls, "cost": ca.cost(calls), "groups": len(full),
            "left_out": {a: {"calls": sum(1 for r in calls if r["arm"] == a),
                             "not_counted": sum(1 for r in calls if r["arm"] == a and not r["counted"])} for a in arms},
            "right_plain": ca.yes_no(plain, "right"),
            "by_arm": {a: {"all": arm(a), "needs_backend": arm(a, True), "no_backend": arm(a, False)} for a in arms},
            "by_language": {g: ca.yes_no([p for p in plain if p[0]["language"] == g], "right") for g in c3.DELEG3_LANGS},
            "by_request": {k: {"needs_backend": c3.c2.FOLLOWUP_REQUESTS[k][0]}
                           | {a: sum(g[a]["right"] for g in full if g[a]["request"] == k) for a in arms}
                           | {"groups": sum(1 for g in full if g[arms[0]]["request"] == k)}
                           for k in c3.DELEG3_REQUESTS if any(g[arms[0]]["request"] == k for g in full)}}


def bleed(folder: Path, prerun: bool = False) -> dict | None:
    calls = []
    for tl in sorted(folder.glob("*/*/timeline.json")):
        c = read_call(tl.parent)
        cfg, r, sc = c["cfg"], c["row"], c["scores"] or {}
        if not prerun:
            need_scores(c)
        o = sc.get("other") if isinstance(sc.get("other"), dict) else {}
        e = sc.get("english") if isinstance(sc.get("english"), dict) else {}
        calls.append(r | {"language": cfg["language"], "voice": cfg["voice"], "rep": cfg["rep"], "type": cfg["type"],
                          "scored": bool(sc), "answer": o.get("text"), "english_answer": e.get("text"),
                          "speech_s": o.get("speech_s"), "english_speech_s": e.get("speech_s"),
                          "heard": (o.get("heard") or {}).get("text"), "heard_status": (o.get("heard") or {}).get("status"),
                          "in_language": o.get("in_language"),
                          "accuracy": (o.get("pronunciation") or {}).get("accuracy"),
                          "accuracy_english": (e.get("pronunciation") or {}).get("accuracy"),
                          "embedding": o.get("embedding"), "english_embedding": e.get("embedding")})
    if not calls:
        return None
    if prerun:
        return {"calls": calls, "cost": ca.cost(calls)}
    units = {}
    for x in calls:
        units.setdefault((x["language"], x["voice"], x["rep"]), {}).setdefault(x["model"], {})[x["type"]] = x
    prints = {}
    for m in (M1, M2):
        for v in c3.BLEED_VOICES:
            es = [unit(x["english_embedding"]) for x in calls if x["model"] == m and x["voice"] == v and x["counted"]
                  and x["english_embedding"]]
            prints[(m, v)] = ([sum(col) / len(es) for col in zip(*es)], len(es)) if es else (None, 0)

    def cos_print(x):
        p = prints[(x["model"], x["voice"])][0]
        return ca.cosine(x["embedding"], p) if p and x["embedding"] else None

    def in_lang(x):
        return bool(x and x["counted"] and x["in_language"])
    rows = []
    for (lang, voice, rep), by_model in sorted(units.items()):
        row = {"language": lang, "voice": voice, "rep": rep}
        for m in (M1, M2):
            d, s = (by_model.get(m) or {}).get("direct"), (by_model.get(m) or {}).get("switch")
            acc_d = d["accuracy"] if in_lang(d) else None
            acc_s = s["accuracy"] if in_lang(s) else None
            sims = [cos_print(x) for x in (d, s) if in_lang(x)]
            sims = [v for v in sims if v is not None]
            row[m] = {"accuracy_direct": acc_d, "accuracy_switch": acc_s,
                      "bleed": None if acc_d is None or acc_s is None else round(acc_s - acc_d, 2),
                      "same_voice": round(sum(sims) / len(sims), 4) if sims else None,
                      "within_call": round(ca.cosine(s["embedding"], s["english_embedding"]), 4)
                      if in_lang(s) and s["embedding"] and s["english_embedding"] else None}
        rows.append(row)

    def paired(field):
        ps = [r for r in rows if r[M1][field] is not None and r[M2][field] is not None]
        d = [round(r[M2][field] - r[M1][field], 4) for r in ps]
        return {"pairs": len(ps), M1: ca.mean(r[M1][field] for r in ps), M2: ca.mean(r[M2][field] for r in ps),
                "difference_1.1_minus_1": d}
    accent = paired("bleed")
    accent |= {"accuracy_direct": {m: ca.mean(r[m]["accuracy_direct"] for r in rows if r[M1]["bleed"] is not None
                                               and r[M2]["bleed"] is not None) for m in (M1, M2)},
               "accuracy_switch": {m: ca.mean(r[m]["accuracy_switch"] for r in rows if r[M1]["bleed"] is not None
                                               and r[M2]["bleed"] is not None) for m in (M1, M2)}}
    voice = paired("same_voice")
    english_to_print = {m: ca.mean(ca.cosine(x["english_embedding"], prints[(m, x["voice"])][0]) for x in calls
                                   if x["model"] == m and x["counted"] and x["english_embedding"]
                                   and prints[(m, x["voice"])][0]) for m in (M1, M2)}
    two_voices = {m: ca.cosine(prints[(m, c3.BLEED_VOICES[0])][0], prints[(m, c3.BLEED_VOICES[1])][0])
                  if all(prints[(m, v)][0] for v in c3.BLEED_VOICES) else None for m in (M1, M2)}
    voice |= {"prints": {f"{m} {v}": prints[(m, v)][1] for m in (M1, M2) for v in c3.BLEED_VOICES},
              "reference": {"english_answers_to_their_print": english_to_print, "the_two_voice_prints": two_voices},
              "within_call": paired("within_call")}
    counted = [x for x in calls if x["counted"]]
    by_lang = {}
    for lang in c3.BLEED_LANGS:
        mine = [r for r in rows if r["language"] == lang]
        by_lang[lang] = {m: {"in_language": {t: sum(1 for x in counted if x["model"] == m and x["language"] == lang
                                                    and x["type"] == t and x["in_language"]) for t in c3.BLEED_TYPES},
                             "calls": {t: sum(1 for x in calls if x["model"] == m and x["language"] == lang
                                              and x["type"] == t) for t in c3.BLEED_TYPES},
                             "bleed": ca.mean(r[m]["bleed"] for r in mine if r[M1]["bleed"] is not None
                                              and r[M2]["bleed"] is not None),
                             "accuracy_direct": ca.mean(r[m]["accuracy_direct"] for r in mine),
                             "same_voice": ca.mean(r[m]["same_voice"] for r in mine if r[M1]["same_voice"] is not None
                                                   and r[M2]["same_voice"] is not None)}
                         for m in (M1, M2)} | {
            "pairs_bleed": sum(1 for r in mine if r[M1]["bleed"] is not None and r[M2]["bleed"] is not None),
            "pairs_voice": sum(1 for r in mine if r[M1]["same_voice"] is not None and r[M2]["same_voice"] is not None)}
    for x in calls:  # the vectors stay in scores.json
        x.pop("embedding")
        x.pop("english_embedding")
    return {"calls": calls, "units": rows, "left_out": ca.left_out(calls), "cost": ca.cost(calls),
            "in_language": {m: {t: {"calls": sum(1 for x in counted if x["model"] == m and x["type"] == t),
                                    "in_language": sum(1 for x in counted if x["model"] == m and x["type"] == t
                                                       and x["in_language"]),
                                    "not_determined": sum(1 for x in counted if x["model"] == m and x["type"] == t
                                                          and x["scored"] and x["in_language"] is None)}
                                for t in c3.BLEED_TYPES} for m in (M1, M2)},
            "accent_bleed": accent, "same_voice": voice, "by_language": by_lang}


ANALYZE = {"langfix": langfix, "codes3": codes3, "task3": task3, "deleg3": deleg3, "bleed": bleed}


# ------------------------------------------------------------------ the pre-run
def pooled(rows: list[dict], field: str | None) -> dict:
    """Both models together; nothing per model."""
    counted = [r for r in rows if r["counted"]]
    out = {"calls": len(rows), "counted": len(counted), "billed_s": round(sum(r["billed_s"] or 0 for r in rows), 1),
           "billed_s_per_call": round(sum(r["billed_s"] or 0 for r in rows) / len(rows), 2)}
    if field:
        passed = sum(bool(r[field]) for r in counted)
        out |= {"what": field, "passed": passed, "pass_rate": round(passed / len(counted), 4) if counted else None}
    return out


def prerun() -> None:
    root = c3.BASE / "prerun"
    out, missing = {}, []
    for stage in c3.STAGES_ORDER:
        if stage in c3.VARIANTS:
            found = {}
            for v in c3.VARIANTS[stage]:
                d = c3.prerun_dir(stage, v)
                res = ANALYZE[stage](d, prerun=True) if d.exists() else None
                if res:
                    found[v] = pooled(res["calls"], PASS_FIELD[stage])
            if found:
                out[stage] = {"variants": found}
            else:
                missing.append(stage)
        else:
            res = ANALYZE[stage](root / stage, prerun=True) if (root / stage).exists() else None
            if res:
                out[stage] = pooled(res["calls"], PASS_FIELD.get(stage))
            else:
                missing.append(stage)
    for stage, v in out.items():
        for name, row in (v["variants"].items() if "variants" in v else [("", v)]):
            rate = "" if row.get("pass_rate") is None else f"  pass rate of both models together {row['pass_rate']:.0%} ({row['passed']} of {row['counted']})"
            print(f"{stage:8} {name:11} calls {row['calls']:3}  counted {row['counted']:3}  billed s per call {row['billed_s_per_call']:5.1f}{rate}")
    total = sum(row["billed_s"] for v in out.values() for row in (v["variants"].values() if "variants" in v else [v]))
    print(f"billed seconds of the pre-run {total:.0f}, {total / 60 * c3.USD_PER_MIN:.2f} USD")
    if missing:
        print(f"CLAIMS3_PRERUN=INCOMPLETE no pre-run calls of: {', '.join(missing)}")
        raise SystemExit(1)
    doc = {"written_utc": it.utc(), "what": "calls of both models together; nothing here is per model",
           "billed_s": round(total, 1)} | out
    (root / "prerun.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"CLAIMS3_PRERUN=PASS {root / 'prerun.json'}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prerun", action="store_true")
    a = ap.parse_args()
    if a.prerun:
        return prerun()
    plan = c3.read_plan()
    out = {"plan_written_utc": plan["written_utc"], "variants": plan["variants"], "not_run": plan["not_run"],
           "usd_per_minute": c3.USD_PER_MIN}
    for name, fn in ANALYZE.items():
        res = fn(c3.BASE / name) if (c3.BASE / name).exists() else None
        if res:
            res["pairs_planned"] = c3.pairs()[name]
            runs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((c3.BASE / name / "runs").glob("run_*.json"))]
            res["runs"] = [{"started_utc": r["started_utc"], "ended_utc": r.get("ended_utc"), "resource": r["resource"],
                            "width": r["width"], "calls": len(r["calls"])} for r in runs]
            out[name] = res
    stages = [k for k in c3.STAGES_ORDER if k in out]
    if not stages:
        raise SystemExit(f"No calls under {c3.BASE}: run a stage of claims3.py first")
    seconds = sum(out[k]["cost"]["billed_seconds"] for k in stages)
    out["cost"] = {"calls": sum(out[k]["cost"]["calls"] for k in stages), "billed_seconds": round(seconds, 1),
                   "usd": round(seconds / 60 * c3.USD_PER_MIN, 2)}
    (c3.BASE / "claims3.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8",
                                          newline="\n")
    L, X, K, D, B = (out.get(k) for k in c3.STAGES_ORDER)
    if L:
        print(f"langfix  pairs {L['followed']['pairs']}  followed {L['followed'][M1]} | {L['followed'][M2]}  "
              + "  ".join(f"{f} {v[M1]} | {v[M2]} of {v['pairs']}" for f, v in L["by_form"].items()))
    if X:
        print("codes3   " + "  ".join(f"{g}: both called {v['pairs']}, exact {v[M1]} | {v[M2]}" for g, v in X["understood"].items()))
    if K:
        print(f"task3    {K['variant']}  pairs {K['desk_right']['pairs']}  desk right {K['desk_right'][M1]} | "
              f"{K['desk_right'][M2]}  told in digits {K['told_digits'][M1]} | {K['told_digits'][M2]}")
    if D:
        print(f"deleg3   groups {D['groups']}  right {D['right_plain'][M1]} | {D['right_plain'][M2]}")
    if B:
        print(f"bleed    accent pairs {B['accent_bleed']['pairs']}  {B['accent_bleed'][M1]} | {B['accent_bleed'][M2]}  "
              f"same voice pairs {B['same_voice']['pairs']}  {B['same_voice'][M1]} | {B['same_voice'][M2]}")
    print(f"cost     {out['cost']}")
    print(f"CLAIMS3_ANALYZE=PASS {c3.BASE / 'claims3.json'}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
