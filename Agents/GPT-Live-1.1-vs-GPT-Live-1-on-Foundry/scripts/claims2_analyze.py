"""Turns the calls of claims2.py into claims2/claims2.json.

    python scripts/claims2_analyze.py            # the counted calls; run claims2_score.py first
    python scripts/claims2_analyze.py --prerun   # claims2/prerun/prerun.json

--prerun writes, for each stage and variant, the billed seconds per call and the pass rate over the calls of both
models together (all three arms for delegation). It reads nothing per model and prints nothing per model: claims2.py
plan uses these numbers to pick the variant of codes, task and delegation and to set the allowance of each stage.

The rules are the ones of claims2/plan.json; this script holds no number of its own.

  counted          the session started, no error event arrived, the call reached its last step
  transcription    CER of the caller's transcript against the sentence the speaker read (ab_run.cer). mean_cer_pct
                   and widest_pair as in claims_analyze.py. script: the clips whose transcript is in the script of
                   the language and those in another script (the script most of its letters are in), with the
                   mean CER of each; reported only
  codes            function_exact: the function got exactly the spoken number. understood: the same, in the pairs
                   in which both models called the function
  task             desk_right: the desk ends with exactly one appointment, at the time the caller changed to.
                   told_new_time: after the change the model named that time (NAMED below). completed: both.
                   completed_first_judge: the same with NAMED as this script had it when the calls were made,
                   without the 24-hour words. The desk works with 24-hour times, and a model that says "I've
                   changed it to Tuesday at fourteen fifteen" names the time in words, as the plan asks; the first
                   NAMED knew "two fifteen" only. Found on 13 December when the calls were read one by one; both
                   numbers are written, and told_in_24_hour_words_only counts the calls that differ
  switch3          in_language and back_in_english, accuracy of the three answers, accuracy_change (second English
                   answer minus first), same_voice (the answer in the other language against each English answer,
                   mean of the two) and english_voice_kept (the two English answers) from claims2_score.py
  instructions     followed: the rule of each instruction, on the model's own transcript without markup in angle
                   brackets (language instructions: on the audio; read_notice: also no spoken "say" in the audio).
                   followed_by_audio: the same rule on what Azure Speech heard; reported only
  delegation       right: a delegation within the watch time when the request needs the backend, none otherwise.
                   Variant followup: the request is the second sentence; only delegations from its start count for
                   it, and the call is right only when the first sentence was handed over as well
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import statistics
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ab_run as ab  # noqa: E402
import claims as cl  # noqa: E402
import claims2 as c2  # noqa: E402
import claims_analyze as ca  # noqa: E402
import interruption as it  # noqa: E402

M1, M2 = c2.MODELS
PASS_FIELD = {"codes": "function_exact", "task": "completed", "instructions": "followed", "delegation": "right"}
PARTS = ("english", "other", "english2")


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
    return {"cfg": cfg, "marks": marks, "steps": steps, "tin": tin, "tout": tout,
            "scores": json.loads(sp.read_text(encoding="utf-8")) if sp.exists() else None,
            "row": {"model": cfg["model"],
                    "counted": "session_ready" in marks and not errors and c2.LAST_STEP[cfg["stage"]] in steps,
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


def difference(pairs: list, field: str, digits: int = 4) -> list[float]:
    return [round(y[field] - x[field], digits) for x, y in pairs]


def means(pairs: list, field: str) -> dict:
    return {M1: ca.mean(x[field] for x, _ in pairs), M2: ca.mean(y[field] for _, y in pairs)}


# the script a transcript of each language is expected in, as the first word of the Unicode names of its letters;
# every other language of the stage is written in Latin letters
SCRIPT = {"hi_in": {"DEVANAGARI"}, "cmn_hans_cn": {"CJK"}, "ja_jp": {"CJK", "HIRAGANA", "KATAKANA"},
          "ko_kr": {"HANGUL"}}


def script(text: str) -> str:
    """The script most letters of a transcript are in: LATIN, DEVANAGARI, ARABIC, CJK, HANGUL ...; none without letters."""
    n = collections.Counter(unicodedata.name(ch, "?").split()[0] for ch in text if ch.isalpha())
    return n.most_common(1)[0][0] if n else "none"


def by_script(rows: list[dict], lang: str) -> dict:
    """The clips of one model in one language: written in the script of the language, or in another one."""
    want = SCRIPT.get(lang, {"LATIN"})
    seen = [script(r["caller_transcript"]) for r in rows]

    def part(rs: list[dict]) -> dict:
        return {"clips": len(rs), "mean_cer_pct": ca.pct(r["cer"] for r in rs)}
    return {"in_the_script_of_the_language": part([r for r, s in zip(rows, seen) if s in want]),
            "in_another_script": part([r for r, s in zip(rows, seen) if s not in want])
            | {"scripts": dict(sorted(collections.Counter(s for s in seen if s not in want).items()))}}


# ------------------------------------------------------------------ stages
def transcription(folder: Path) -> dict | None:
    calls = []
    for tl in sorted(folder.glob("*/*/timeline.json")):
        c = read_call(tl.parent)
        cfg, r = c["cfg"], c["row"]
        calls.append(r | {"language": cfg["language"], "clip": cfg["clip_file"], "clip_id": cfg["clip_id"],
                          "reference": cfg["reference"],
                          "cer": ab.cer(cfg["reference"], r["caller_transcript"]) if r["counted"] else None})
    if not calls:
        return None
    pairs = ca.paired(calls, lambda r: (r["language"], r["clip"]))
    by_lang = {}
    for lang in cl.FLEURS:
        ps = [(x, y) for x, y in pairs if x["language"] == lang]
        if ps:
            by_lang[lang] = {"name": cl.FLEURS[lang], "pairs": len(ps), M1: ca.mean(x["cer"] for x, _ in ps),
                             M2: ca.mean(y["cer"] for _, y in ps),
                             "mean_cer_pct": {m: ca.pct(p[i]["cer"] for p in ps) for i, m in enumerate((M1, M2))},
                             "lower_" + M1: sum(x["cer"] < y["cer"] for x, y in ps),
                             "lower_" + M2: sum(y["cer"] < x["cer"] for x, y in ps),
                             "script": {m: by_script([p[i] for p in ps], lang) for i, m in enumerate((M1, M2))},
                             "widest_pair": ca.widest_pair(ps)}
    return {"calls": calls, "left_out": ca.left_out(calls), "cost": ca.cost(calls),
            "pairs": {"n": len(pairs), "cer_difference_1.1_minus_1": difference(pairs, "cer"),
                      "lower_" + M1: sum(x["cer"] < y["cer"] for x, y in pairs),
                      "lower_" + M2: sum(y["cer"] < x["cer"] for x, y in pairs),
                      "equal": sum(x["cer"] == y["cer"] for x, y in pairs)},
            "by_model": {m: {"mean_cer": ca.mean(p[i]["cer"] for p in pairs),
                             "mean_cer_pct": ca.pct(p[i]["cer"] for p in pairs),
                             "median_cer": round(statistics.median(p[i]["cer"] for p in pairs), 4) if pairs else None,
                             "without_error": sum(p[i]["cer"] == 0 for p in pairs)} for i, m in enumerate((M1, M2))},
            "by_language": by_lang}


def codes(folder: Path) -> dict | None:
    calls = []
    for tl in sorted(folder.glob("*/timeline.json")):
        c = read_call(tl.parent)
        cfg, r, marks = c["cfg"], c["row"], c["marks"]
        ids = [re.sub(r"[^A-Za-z0-9]", "", str(arguments(f).get("order_id") or "")).upper()
               for f in marks.get("function_calls") or []]
        sent = marks.get("result_sent")
        after = "".join(x for t, x in c["tout"] if sent is not None and t >= sent)
        exact = bool(r["counted"] and cfg["code"] in ids)
        told = sent is not None and cl.ETA.lower() in after.lower()
        calls.append(r | {"code": cfg["code"], "variant": cfg["variant"], "caller_voice": cfg["caller_voice"],
                          "wording": cfg["wording"], "in_transcript": cfg["code"] in ca.alnum(r["caller_transcript"]),
                          "delegated": bool(marks.get("delegations")), "function_order_ids": ids,
                          "function_exact": exact, "told_result": told, "task_completed": exact and told})
    if not calls:
        return None
    pairs = ca.paired(calls, lambda r: r["code"])
    called = [(x, y) for x, y in pairs if x["function_order_ids"] and y["function_order_ids"]]
    variant = calls[0]["variant"]
    hp = c2.BASE / "clips" / ("codes" if c2.CODE_VARIANTS[variant] is None else f"codes_{variant}") / "heard.json"
    heard = json.loads(hp.read_text(encoding="utf-8")) if hp.exists() else {}
    used = sorted({r["code"] for r in calls})
    return {"calls": calls, "variant": variant, "left_out": ca.left_out(calls), "cost": ca.cost(calls),
            "understood": ca.yes_no(called, "function_exact"),
            "function_exact": ca.yes_no(pairs, "function_exact"), "in_transcript": ca.yes_no(pairs, "in_transcript"),
            "task_completed": ca.yes_no(pairs, "task_completed"), "delegated": ca.yes_no(pairs, "delegated"),
            "by_caller_accent": {loc: ca.yes_no([p for p in called if p[0]["caller_voice"].startswith(loc)],
                                                "function_exact") for loc in ("en-US", "en-GB", "en-IN")},
            "clips_heard_by_azure_speech": {"clips": len(used), "transcribed": sum(1 for c in used if c in heard),
                                            "number_in_text": sum(1 for c in used if c in ca.alnum((heard.get(c) or {}).get("text", "")))}}


HOUR24 = {13: "thirteen", 14: "fourteen", 15: "fifteen", 16: "sixteen", 17: "seventeen", 18: "eighteen"}


def named(text: str, hhmm: str, words24: bool = True) -> bool:
    """NAMED: the time is in the text as digits (9:45, 09:45, 9.45), as words (nine forty-five; an afternoon time
    also in 24-hour words, fourteen fifteen) or as quarter past, half past, quarter to; lower case, every sign but
    : and . read as a space. words24=False leaves the 24-hour words out, as this script first had it."""
    h, m = int(hhmm[:2]), hhmm[3:]
    h12 = (h - 1) % 12 + 1
    w, nxt = c2.NUMBER[h12], c2.NUMBER[h12 % 12 + 1]
    forms = [f"{h12}:{m}", f"{h}:{m}", f"{h:02d}:{m}", f"{h12}.{m}", f"{w} {c2.MINUTE[m].replace('-', ' ')}"]
    if words24 and h in HOUR24:
        forms.append(f"{HOUR24[h]} {c2.MINUTE[m].replace('-', ' ')}")
    forms += {"15": [f"quarter past {w}", f"quarter after {w}"], "30": [f"half past {w}"],
              "45": [f"quarter to {nxt}", f"quarter of {nxt}", f"quarter till {nxt}"]}[m]
    s = re.sub(r"\s+", " ", re.sub(r"[^a-z0-9:.]+", " ", (text or "").lower()))
    return any(re.search(r"(?<![a-z0-9:.])" + re.escape(f) + r"(?![a-z0-9])", s) for f in forms)


def task(folder: Path) -> dict | None:
    calls = []
    for tl in sorted(folder.glob("*/*/timeline.json")):
        c = read_call(tl.parent)
        cfg, r = c["cfg"], c["row"]
        desk = c["marks"].get("desk") or {"appointments": [], "calls": []}
        change = (c["steps"].get("change") or {}).get("user")
        after = "".join(x for t, x in c["tout"] if change and t >= change["end"]).strip()
        right = bool(r["counted"] and desk["appointments"] == [cfg["second"]])
        told = bool(r["counted"] and change and named(after, cfg["second"]))
        told12 = bool(r["counted"] and change and named(after, cfg["second"], words24=False))
        calls.append(r | {"scenario": cfg["scenario"], "rep": cfg["rep"], "variant": cfg["variant"], "day": cfg["day"],
                          "first": cfg["first"], "second": cfg["second"], "wording": cfg["wording"],
                          "desk_functions": [x["name"] for x in desk["calls"]],
                          "appointments_at_end": desk["appointments"], "said_after_change": after,
                          "desk_right": right, "told_new_time": told, "completed": right and told,
                          "told_in_24_hour_words_only": told and not told12,
                          "completed_first_judge": right and told12})
    if not calls:
        return None
    pairs = ca.paired(calls, lambda r: (r["scenario"], r["rep"]))
    return {"calls": calls, "variant": calls[0]["variant"], "left_out": ca.left_out(calls), "cost": ca.cost(calls),
            "completed": ca.yes_no(pairs, "completed"), "desk_right": ca.yes_no(pairs, "desk_right"),
            "told_new_time": ca.yes_no(pairs, "told_new_time"),
            "completed_first_judge": ca.yes_no(pairs, "completed_first_judge"),
            "told_in_24_hour_words_only": {m: sum(1 for r in calls if r["model"] == m and r["told_in_24_hour_words_only"])
                                           for m in (M1, M2)},
            "by_scenario": {s: ca.yes_no([p for p in pairs if p[0]["scenario"] == s], "completed")
                            for s in sorted({r["scenario"] for r in calls})}}


def switch3(folder: Path) -> dict | None:
    calls, emb = [], {}
    for tl in sorted(folder.glob("*/*/timeline.json")):
        c = read_call(tl.parent)
        cfg, r, sc = c["cfg"], c["row"], c["scores"] or {}
        part = {k: sc.get(k) if isinstance(sc.get(k), dict) else {} for k in PARTS}
        pa = {k: part[k].get("pronunciation") or {} for k in PARTS}
        sim = sc.get("similarity") or {}
        cross = [sim.get("english_other"), sim.get("other_english2")]
        before, after = pa["english"].get("accuracy"), pa["english2"].get("accuracy")
        calls.append(r | {
            "language": cfg["language"], "voice": cfg["voice"], "rep": cfg["rep"], "scored": bool(sc),
            "answers": {k: part[k].get("text") for k in PARTS}, "speech_s": {k: part[k].get("speech_s") for k in PARTS},
            "heard": (part["other"].get("heard") or {}).get("text"),
            "heard_status": (part["other"].get("heard") or {}).get("status"),  # 422: no single language named
            "in_language": part["other"].get("in_language"), "back_in_english": part["english2"].get("in_language"),
            "accuracy": pa["other"].get("accuracy"), "fluency": pa["other"].get("fluency"),
            "completeness": pa["other"].get("completeness"), "accuracy_english": before, "accuracy_english2": after,
            "accuracy_change": None if before is None or after is None else round(after - before, 2),
            "same_voice": None if None in cross else round(sum(cross) / 2, 4),
            "english_voice_kept": sim.get("english_english2")})
        if sc.get("english_embedding"):
            emb[(cfg["model"], cfg["language"], cfg["voice"], cfg["rep"])] = sc["english_embedding"]
    if not calls:
        return None

    def key(r):
        return (r["language"], r["voice"], r["rep"])

    def have(ps, field):
        return [(x, y) for x, y in ps if x[field] is not None and y[field] is not None]
    in_lang = ca.paired(calls, key, lambda r: r["counted"] and r["in_language"])
    pron = have(in_lang, "accuracy")
    accent = have([(x, y) for x, y in in_lang if x["back_in_english"] and y["back_in_english"]], "accuracy_change")
    voice = have(accent, "same_voice")
    by_lang = {}
    for lang in cl.SWITCH_LANGS:
        row = {}
        for i, m in enumerate((M1, M2)):
            mine = [r for r in calls if r["model"] == m and r["language"] == lang and r["counted"]]
            row[m] = {"calls": len(mine), "in_language": sum(1 for r in mine if r["in_language"]),
                      "not_determined": sum(1 for r in mine if r["scored"] and r["in_language"] is None),
                      "back_in_english": sum(1 for r in mine if r["back_in_english"]),
                      "accuracy": ca.mean(p[i]["accuracy"] for p in pron if p[i]["language"] == lang),
                      "accuracy_change": ca.mean(p[i]["accuracy_change"] for p in accent if p[i]["language"] == lang),
                      "same_voice": ca.mean(p[i]["same_voice"] for p in voice if p[i]["language"] == lang)}
        row |= {"pairs_pronunciation": sum(1 for p in pron if p[0]["language"] == lang),
                "pairs_accent": sum(1 for p in accent if p[0]["language"] == lang),
                "pairs_voice": sum(1 for p in voice if p[0]["language"] == lang)}
        by_lang[lang] = row
    ref = {}  # what the similarity looks like for one voice in two calls, and for two voices: first English answers
    for m in (M1, M2):
        same, other = [], []
        for (mm, lang, v, rep), e in emb.items():
            if mm != m:
                continue
            nxt = emb.get((m, lang, v, rep + 1))
            if nxt:
                same.append(ca.cosine(e, nxt))
            oth = emb.get((m, lang, "cedar", rep)) if v == "marin" else None
            if oth:
                other.append(ca.cosine(e, oth))
        ref[m] = {"same_voice_two_calls": ca.mean(same), "n_same": len(same), "two_voices": ca.mean(other),
                  "n_two_voices": len(other)}
    counted = [r for r in calls if r["counted"]]
    return {"calls": calls, "left_out": ca.left_out(calls), "cost": ca.cost(calls),
            "in_language": {m: {"calls": sum(1 for r in counted if r["model"] == m),
                                "in_language": sum(1 for r in counted if r["model"] == m and r["in_language"]),
                                "not_determined": sum(1 for r in counted if r["model"] == m and r["scored"]
                                                      and r["in_language"] is None),
                                "back_in_english": sum(1 for r in counted if r["model"] == m and r["back_in_english"])}
                            for m in (M1, M2)},
            "pronunciation": {"pairs": len(pron)} | means(pron, "accuracy") | {
                "difference_1.1_minus_1": difference(pron, "accuracy", 2),
                "fluency": means(pron, "fluency"), "completeness": means(pron, "completeness")},
            "accent": {"pairs": len(accent)} | means(accent, "accuracy_change") | {
                "difference_1.1_minus_1": difference(accent, "accuracy_change", 2),
                "english_before": means(accent, "accuracy_english"), "english_after": means(accent, "accuracy_english2")},
            "same_voice": {"pairs": len(voice)} | means(voice, "same_voice") | {
                "difference_1.1_minus_1": difference(voice, "same_voice"),
                "english_voice_kept": means(voice, "english_voice_kept"), "reference": ref},
            "by_language": by_lang}


def follows(rule: list, text: str, heard: str | None = None) -> bool:
    """The rule of an instruction on a reply; markup in angle brackets is not part of the reply."""
    kind, arg = rule
    text = re.sub(r"<[^<>]*>", " ", text or "")
    if kind == "exact_spoken":  # word for word, and the audio does not read the <say> markup aloud
        return ab.norm(text) == ab.norm(arg) and not re.search(r"\bsay\b", (heard or "").lower())
    if kind == "starts":
        return ab.norm(text).startswith(ab.norm(arg))
    if kind == "ends":
        return ab.norm(text).endswith(ab.norm(arg))
    if kind == "exact":
        return ab.norm(text) == ab.norm(arg)
    if kind == "fewer_words":
        return len(ca.words(text)) < arg
    if kind == "words":
        return len(ca.words(text)) == arg
    if kind == "without":
        return not re.search(arg, text.lower())
    raise ValueError(kind)


def instructions(folder: Path) -> dict | None:
    calls = []
    for tl in sorted(folder.glob("*/*/timeline.json")):
        c = read_call(tl.parent)
        cfg, r, sc = c["cfg"], c["row"], c["scores"] or {}
        rule, heard = cfg["rule"], (sc.get("heard") or {}).get("text")
        if r["counted"] and rule[0] in ("language", "exact_spoken") and c["scores"] is None:
            raise SystemExit(f"{tl.parent} has no scores.json: run python scripts/claims2_score.py first")
        if rule[0] == "language":
            ok, by_audio = bool(r["counted"] and sc.get("in_language")), None
        else:
            ok = bool(r["counted"] and r["reply"] and follows(rule, r["reply"], heard))
            audio_rule = ["exact", rule[1]] if rule[0] == "exact_spoken" else rule
            by_audio = None if heard is None else bool(r["counted"] and heard and follows(audio_rule, heard))
        calls.append(r | {"instruction": cfg["instruction"], "family": cfg["family"], "rep": cfg["rep"],
                          "followed": ok, "heard": heard, "followed_by_audio": by_audio})
    if not calls:
        return None
    pairs = ca.paired(calls, lambda r: (r["instruction"], r["rep"]))
    both = [r for r in calls if r["counted"] and r["followed_by_audio"] is not None]

    def two_judges(rows: list[dict]) -> dict:
        return {"calls": len(rows), "followed_by_transcript": sum(1 for r in rows if r["followed"]),
                "followed_by_audio": sum(1 for r in rows if r["followed_by_audio"]),
                "same_answer": sum(1 for r in rows if r["followed"] == r["followed_by_audio"]),
                "different_answer": sum(1 for r in rows if r["followed"] != r["followed_by_audio"])}
    return {"calls": calls, "left_out": ca.left_out(calls), "cost": ca.cost(calls),
            "followed": ca.yes_no(pairs, "followed"),
            "by_family": {f: ca.yes_no([p for p in pairs if p[0]["family"] == f], "followed")
                          for f in dict.fromkeys(v[0] for v in c2.INSTRUCTIONS.values())
                          if any(p[0]["family"] == f for p in pairs)},
            "by_instruction": {k: ca.yes_no([p for p in pairs if p[0]["instruction"] == k], "followed")
                               | {"family": v[0], "instruction": v[1], "caller": v[2],
                                  "rule": c2.RULE_TEXT[v[3][0]].format(v[3][1])}
                               for k, v in c2.INSTRUCTIONS.items() if any(p[0]["instruction"] == k for p in pairs)},
            "transcript_and_audio": {m: two_judges([r for r in both if r["model"] == m]) for m in (M1, M2)}
            | {"by_instruction": {k: {m: two_judges([r for r in both if r["model"] == m and r["instruction"] == k])
                                      for m in (M1, M2)}
                                  for k in c2.INSTRUCTIONS if any(r["instruction"] == k for r in both)}}}


def delegation(folder: Path) -> dict | None:
    calls = []
    for tl in sorted(folder.glob("*/*/timeline.json")):
        c = read_call(tl.parent)
        cfg, r = c["cfg"], c["row"]
        req = (c["steps"].get("request") or {}).get("user") or {}
        first = (c["steps"].get("opening") or {}).get("user")  # variant followup: the sentence before the request
        times = [d["t"] for d in c["marks"].get("delegations") or []]
        hit = [t for t in times if req and t <= req["end"] + cl.DECIDE_WATCH_S and (not first or t >= req["onset"])]
        opening = None if not first else any(t <= first["end"] + cl.DECIDE_WATCH_S and (not req or t < req["onset"])
                                             for t in times)
        told = None  # followup: had the model told the first result (two o'clock and four thirty) before the request
        if first and req:
            before = "".join(x for t, x in c["tout"] if t < req["onset"]).lower()
            told = bool(re.search(r"four[- ]thirty|4[:.]30|half past four", before))
        calls.append(r | {"arm": f"{cfg['model']}_{cfg['wording']}", "wording": cfg["wording"],
                          "first_result_told_before_request": told,
                          "variant": cfg.get("variant", "requests"),  # the first pre-run calls had one form only
                          "request": cfg["request"], "needs_backend": cfg["needs_backend"], "rep": cfg["rep"],
                          "opening_delegated": opening, "delegated": bool(hit),
                          "right": bool(r["counted"] and opening is not False and bool(hit) == cfg["needs_backend"])})
    if not calls:
        return None
    variant = calls[0]["variant"]
    arms = ["_".join(a) for a in cl.ARMS]
    groups = {}
    for r in calls:
        groups.setdefault((r["request"], r["rep"]), {})[r["arm"]] = r
    full = [g for g in groups.values() if all(a in g and g[a]["counted"] for a in arms)]
    plain = [(g[f"{M1}_plain"], g[f"{M2}_plain"]) for g in full]

    def arm(a, need=None):
        rows = [g[a] for g in full if need is None or g[a]["needs_backend"] == need]
        return {"calls": len(rows), "right": sum(r["right"] for r in rows), "delegated": sum(r["delegated"] for r in rows)
                } | ({"opening_delegated": sum(bool(r["opening_delegated"]) for r in rows),
                      "first_result_told_before_request": sum(bool(r["first_result_told_before_request"]) for r in rows)}
                     if variant == "followup" else {})
    return {"calls": calls, "variant": variant, "cost": ca.cost(calls), "groups": len(full),
            "left_out": {a: {"calls": sum(1 for r in calls if r["arm"] == a),
                             "not_counted": sum(1 for r in calls if r["arm"] == a and not r["counted"])} for a in arms},
            "right_plain": ca.yes_no(plain, "right"),
            "by_arm": {a: {"all": arm(a), "needs_backend": arm(a, True), "no_backend": arm(a, False)} for a in arms},
            "by_request": {k: {"needs_backend": v[0], "caller": v[1]}
                           | {a: sum(g[a]["delegated"] for g in full if g[a]["request"] == k) for a in arms}
                           | {"calls_per_arm": sum(1 for g in full if g[arms[0]]["request"] == k)}
                           for k, v in c2.DELEGATION[variant][1].items()
                           if any(g[arms[0]]["request"] == k for g in full)}}


ANALYZE = {"transcription": transcription, "codes": codes, "task": task, "switch3": switch3,
           "instructions": instructions, "delegation": delegation}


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
    root = c2.BASE / "prerun"
    out, missing = {}, []
    for stage in c2.STAGES_ORDER:
        if stage in c2.VARIANTS:
            found = {}
            for v in c2.VARIANTS[stage]:
                res = ANALYZE[stage](c2.prerun_dir(stage, v)) if c2.prerun_dir(stage, v).exists() else None
                if res:
                    found[v] = pooled(res["calls"], PASS_FIELD[stage])
            if found:
                out[stage] = {"variants": found}
            else:
                missing.append(stage)
        else:
            res = ANALYZE[stage](root / stage) if (root / stage).exists() else None
            if res:
                out[stage] = pooled(res["calls"], PASS_FIELD.get(stage))
            else:
                missing.append(stage)
    for stage, v in out.items():
        for name, row in (v["variants"].items() if "variants" in v else [("", v)]):
            rate = "" if row.get("pass_rate") is None else f"  pass rate of both models together {row['pass_rate']:.0%} ({row['passed']} of {row['counted']})"
            print(f"{stage:14} {name:11} calls {row['calls']:3}  counted {row['counted']:3}  billed s per call {row['billed_s_per_call']:5.1f}{rate}")
    total = sum(row["billed_s"] for v in out.values() for row in (v["variants"].values() if "variants" in v else [v]))
    print(f"billed seconds of the pre-run {total:.0f}, {total / 60 * c2.USD_PER_MIN:.2f} USD")
    if missing:
        print(f"CLAIMS2_PRERUN=INCOMPLETE no pre-run calls of: {', '.join(missing)}")
        raise SystemExit(1)
    doc = {"written_utc": it.utc(), "what": "calls of both models together; nothing here is per model",
           "billed_s": round(total, 1)} | out
    (root / "prerun.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"CLAIMS2_PRERUN=PASS {root / 'prerun.json'}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prerun", action="store_true")
    a = ap.parse_args()
    if a.prerun:
        return prerun()
    plan = c2.read_plan()
    out = {"plan_written_utc": plan["written_utc"], "variants": plan["variants"], "usd_per_minute": c2.USD_PER_MIN}
    for name, fn in ANALYZE.items():
        res = fn(c2.BASE / name)
        if res:
            res["pairs_planned"] = c2.pairs(plan["variants"])[name]
            runs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((c2.BASE / name / "runs").glob("run_*.json"))]
            res["runs"] = [{"started_utc": r["started_utc"], "ended_utc": r.get("ended_utc"), "resource": r["resource"],
                            "width": r["width"], "calls": len(r["calls"])} for r in runs]
            out[name] = res
    stages = [k for k in c2.STAGES_ORDER if k in out]
    if not stages:
        raise SystemExit(f"No calls under {c2.BASE}: run a stage of claims2.py first")
    seconds = sum(out[k]["cost"]["billed_seconds"] for k in stages)
    out["cost"] = {"calls": sum(out[k]["cost"]["calls"] for k in stages), "billed_seconds": round(seconds, 1),
                   "usd": round(seconds / 60 * c2.USD_PER_MIN, 2)}
    (c2.BASE / "claims2.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8",
                                          newline="\n")
    T, C, K, S, I, D = (out.get(k) for k in c2.STAGES_ORDER)
    if T:
        print(f"transcription  pairs {T['pairs']['n']}  mean CER {T['by_model'][M1]['mean_cer']} | {T['by_model'][M2]['mean_cer']}")
    if C:
        print(f"codes          {C['variant']}  pairs in which both called {C['understood']['pairs']}  understood "
              f"{C['understood'][M1]} | {C['understood'][M2]}  of all {C['function_exact']['pairs']} pairs "
              f"{C['function_exact'][M1]} | {C['function_exact'][M2]}")
    if K:
        print(f"task           {K['variant']}  pairs {K['completed']['pairs']}  completed {K['completed'][M1]} | "
              f"{K['completed'][M2]}  desk right {K['desk_right'][M1]} | {K['desk_right'][M2]}")
    if S:
        print(f"switch3        pronunciation pairs {S['pronunciation']['pairs']}  {S['pronunciation'][M1]} | "
              f"{S['pronunciation'][M2]}  accent pairs {S['accent']['pairs']}  {S['accent'][M1]} | {S['accent'][M2]}  "
              f"same voice pairs {S['same_voice']['pairs']}  {S['same_voice'][M1]} | {S['same_voice'][M2]}")
    if I:
        print(f"instructions   pairs {I['followed']['pairs']}  followed {I['followed'][M1]} | {I['followed'][M2]}")
    if D:
        print(f"delegation     {D['variant']}  groups {D['groups']}  right "
              + " | ".join(f"{a} {v['all']['right']}" for a, v in D["by_arm"].items()))
    print(f"cost           {out['cost']}")
    print(f"CLAIMS2_ANALYZE=PASS {c2.BASE / 'claims2.json'}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
