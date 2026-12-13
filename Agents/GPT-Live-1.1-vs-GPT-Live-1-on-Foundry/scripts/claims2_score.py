"""Scores of the claims2.py calls that need a service or a model outside the session.

    python scripts/claims2_score.py [--prerun]

  switch3        the model's audio is cut where the caller's second and third sentences start: the English answer,
                 the answer in the other language, the second English answer. For the last two: Azure Speech fast
                 transcription with the two candidate languages (which language is it). For all three: Azure
                 Speech pronunciation assessment against the model's own transcript of that answer, and the
                 speaker embedding of its speech; then the cosine similarity of each two answers.
  instructions   the four language instructions: fast transcription of the reply with that language and en-US as
                 candidates. The others: fast transcription of the reply (en-US), so that claims2_analyze.py can
                 apply the rule to what the model said as well as to its transcript; reported without a test
  codes          the caller's clips as the variant of the plan plays them: fast transcription of each clip, to
                 show what a recognizer hears (not with --prerun)

Writes scores.json next to the timeline.json of each call, and heard.json next to the clips of codes. A second
start only makes what is missing. The functions and their needs are the ones of claims_score.py:
GPTLIVE_STT_ACCOUNTS or GPTLIVE_ACCOUNT, GPTLIVE_SPEAKER_MODEL and the package sherpa-onnx.
"""
from __future__ import annotations

import argparse
import array
import json
import math
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ab_run as ab  # noqa: E402
import claims2 as c2  # noqa: E402
import claims_score as cs  # noqa: E402
import duplex as dx  # noqa: E402
import gptlive as gl  # noqa: E402

PARTS = ("english", "other", "english2")
THREADS = 6
_lock = threading.Lock()


def cosine(a, b) -> float:
    return round(float(a @ b / math.sqrt((a @ a) * (b @ b))), 4)


def parts3(call: Path) -> dict:
    """The agent's audio and transcript in the three parts of a switch3 call."""
    tl = json.loads((call / "timeline.json").read_text(encoding="utf-8"))
    on = {c["name"]: c["onset"] for c in tl["clips"]}
    if "other" not in on or "english2" not in on:
        return {}
    agent = dx.read_wav(call / "agent_played.wav")

    def pos(t):
        return min(len(agent), max(0, int(round((t - tl["mic_t_start"]) * dx.RATE))))
    cuts = [0, pos(on["other"]), pos(on["english2"]), len(agent)]
    text = dict.fromkeys(PARTS, "")
    for line in (call / "events.jsonl").read_text(encoding="utf-8").splitlines():
        e = json.loads(line)
        if e["dir"] == "in" and e["ev"].get("type") == "session.output_transcript.delta":
            k = "english" if e["t"] < on["other"] else "other" if e["t"] < on["english2"] else "english2"
            text[k] += e["ev"].get("delta", "")
    return {k: (dx.trim(agent[cuts[i]:cuts[i + 1]]).tobytes(), text[k].strip()) for i, k in enumerate(PARTS)}


def score_switch3(call: Path) -> dict:
    cfg = json.loads((call / "timeline.json").read_text(encoding="utf-8"))["config"]
    p = parts3(call)
    if not p:
        return {"note": "the call did not reach the third sentence"}
    lang, emb = cfg["language"], {}
    out = {k: {"speech_s": round(len(cs.speech_only(pcm)) / 2 / dx.RATE, 2), "text": text} for k, (pcm, text) in p.items()}
    for k, (pcm, text) in p.items():
        o = out[k]
        if o["speech_s"] <= 0:
            continue
        mine, other = (lang, "en-US") if k == "other" else ("en-US", lang)
        if k != "english":  # which language the answer is in
            h = cs.heard(pcm, [mine, other])
            o |= {"heard": h, "in_language": cs.in_language(h, mine)}
        if text:
            o["pronunciation"] = cs.pronunciation(pcm, mine, text)
        if o["speech_s"] >= cs.MIN_SPEECH_S:
            with _lock:
                emb[k] = cs.embedding(cs.speech_only(pcm))
    out["similarity"] = {f"{a}_{b}": cosine(emb[a], emb[b]) for a, b in (("english", "other"), ("other", "english2"),
                                                                        ("english", "english2")) if a in emb and b in emb}
    if "english" in emb:  # kept for the reference values of claims2_analyze.py
        out["english_embedding"] = [round(float(v), 5) for v in emb["english"]]
    return out


def score_reply(call: Path) -> dict:
    """instructions: the language of the reply for the language instructions, else what the audio says."""
    kind, arg = json.loads((call / "timeline.json").read_text(encoding="utf-8"))["config"]["rule"]
    pcm = dx.trim(dx.read_wav(call / "agent_played.wav")).tobytes()
    if not any(ab.voiced_windows(pcm)):
        return {"heard": None} | ({"in_language": False} if kind == "language" else {})
    if kind == "language":
        h = cs.heard(pcm, [arg, "en-US"])
        return {"heard": h, "in_language": cs.in_language(h, arg)}
    return {"heard": cs.heard(pcm, ["en-US"])}


def not_named(h) -> bool:
    """Fast transcription answered 422: it heard both candidate languages (MultipleLanguagesIdentified,
    claims_score.py) or, in a few tenths of a second of speech, none (NoLanguageIdentified). Both are answers:
    asking again gives the same, and the language of that reply stays undetermined."""
    return cs.undetermined(h) or (isinstance(h, dict) and h.get("status") == 422
                                  and "NoLanguageIdentified" in (h.get("body") or ""))


def failed_requests(res: dict) -> list[str]:
    """Requests that did not give an answer; a 422 of not_named() is one."""
    def bad(h):
        return isinstance(h, dict) and h.get("status") != 200 and not not_named(h)
    out = [f"{k}.{f}" for k in PARTS for f in ("heard", "pronunciation")
           if isinstance(res.get(k), dict) and bad(res[k].get(f))]
    return out + (["heard"] if bad(res.get("heard")) else [])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prerun", action="store_true")
    a = ap.parse_args()
    root = c2.BASE / "prerun" if a.prerun else c2.BASE
    gl.token()
    jobs = [(c.parent, score_switch3) for c in sorted((root / "switch3").glob("*/*/timeline.json"))]
    jobs += [(c.parent, score_reply) for c in sorted((root / "instructions").glob("*/*/timeline.json"))]

    def missing(d: Path) -> bool:  # no scores yet, or a request of the last start failed: scored again
        p = d / "scores.json"
        return not p.exists() or bool(failed_requests(json.loads(p.read_text(encoding="utf-8"))))
    todo = [(d, fn) for d, fn in jobs if missing(d)]

    def work(job):
        d, fn = job
        res = fn(d)
        (d / "scores.json").write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8",
                                       newline="\n")
        return d, res

    bad = 0
    with ThreadPoolExecutor(THREADS) as ex:
        for d, res in ex.map(work, todo):
            failed = failed_requests(res)
            bad += bool(failed)
            if failed:
                print(json.dumps({"call": str(d.relative_to(root)), "failed": failed}, ensure_ascii=False), flush=True)
    und = 0
    for d, _ in jobs:
        res = json.loads((d / "scores.json").read_text(encoding="utf-8")) if (d / "scores.json").exists() else {}
        und += any(not_named(h) for h in [res.get("heard")] + [(res.get(k) or {}).get("heard") for k in PARTS
                                                                if isinstance(res.get(k), dict)])
    if not a.prerun and (c2.BASE / "plan.json").exists():  # the caller's clips of the codes stage, as a recognizer hears them
        variant = c2.read_plan()["variants"]["codes"]
        folder = c2.BASE / "clips" / ("codes" if c2.CODE_VARIANTS[variant] is None else f"codes_{variant}")
        hp = folder / "heard.json"
        if folder.exists():
            res = json.loads(hp.read_text(encoding="utf-8")) if hp.exists() else {}
            redo = [c for c in c2.codes()[:c2.CODES_N] if (res.get(c) or {}).get("status") != 200]

            def one(code):
                return code, cs.heard(array.array("h", dx.read_wav(folder / f"{code}.wav")).tobytes(), ["en-US"])
            if redo:
                with ThreadPoolExecutor(THREADS) as ex:
                    res |= dict(ex.map(one, redo))
                hp.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
                print(f"clips of the codes stage transcribed: {len(redo)}")
            bad += sum(1 for c in c2.codes()[:c2.CODES_N] if (res.get(c) or {}).get("status") != 200)
    print(f"CLAIMS2_SCORE={'PASS' if not bad else 'INCOMPLETE'} scored {len(todo)} of {len(jobs)} calls, "
          f"{bad} with a failed request, {und} with an answer whose language Azure Speech could not name")
    raise SystemExit(0 if not bad else 1)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
