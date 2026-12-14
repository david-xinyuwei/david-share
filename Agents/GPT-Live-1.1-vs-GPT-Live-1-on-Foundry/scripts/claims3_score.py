"""Scores of the claims3.py calls that need a service or a model outside the session.

    python scripts/claims3_score.py

  langfix   the reply: Azure Speech fast transcription with the language the instruction names and the other one as
            candidates (which language is it)
  bleed     the model's audio is cut where the caller's question in the other language starts: the English answer
            (switch calls) and the answer in the other language. For the answer in the other language: fast
            transcription with that language and en-US as candidates. For both: Azure Speech pronunciation
            assessment against the model's own transcript of that answer, and the speaker embedding of its speech
            (kept in scores.json for claims3_analyze.py)

Writes scores.json next to the timeline.json of each call. A second start only makes what is missing or failed. The
functions and their needs are the ones of claims_score.py: GPTLIVE_STT_ACCOUNTS or GPTLIVE_ACCOUNT,
GPTLIVE_SPEAKER_MODEL and the package sherpa-onnx.
"""
from __future__ import annotations

import json
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ab_run as ab  # noqa: E402
import claims2_score as c2s  # noqa: E402
import claims3 as c3  # noqa: E402
import claims_score as cs  # noqa: E402
import duplex as dx  # noqa: E402
import gptlive as gl  # noqa: E402

PARTS = ("english", "other")
THREADS = 6
_lock = threading.Lock()


def score_langfix(call: Path) -> dict:
    cfg = json.loads((call / "timeline.json").read_text(encoding="utf-8"))["config"]
    pcm = dx.trim(dx.read_wav(call / "agent_played.wav")).tobytes()
    if not any(ab.voiced_windows(pcm)):
        return {"heard": None, "in_language": False}
    h = cs.heard(pcm, [cfg["reply_language"], cfg["other_language"]])
    return {"heard": h, "in_language": cs.in_language(h, cfg["reply_language"])}


def parts(call: Path) -> dict:
    """The agent's audio and transcript before and from the start of the caller's question in the other language."""
    tl = json.loads((call / "timeline.json").read_text(encoding="utf-8"))
    on = {c["name"]: c["onset"] for c in tl["clips"]}
    if "other" not in on:
        return {}
    agent = dx.read_wav(call / "agent_played.wav")
    cut = min(len(agent), max(0, int(round((on["other"] - tl["mic_t_start"]) * dx.RATE))))
    text = dict.fromkeys(PARTS, "")
    for line in (call / "events.jsonl").read_text(encoding="utf-8").splitlines():
        e = json.loads(line)
        if e["dir"] == "in" and e["ev"].get("type") == "session.output_transcript.delta":
            text["english" if e["t"] < on["other"] else "other"] += e["ev"].get("delta", "")
    out = {"other": (dx.trim(agent[cut:]).tobytes(), text["other"].strip())}
    if "english" in on:
        out["english"] = (dx.trim(agent[:cut]).tobytes(), text["english"].strip())
    return out


def score_bleed(call: Path) -> dict:
    cfg = json.loads((call / "timeline.json").read_text(encoding="utf-8"))["config"]
    p = parts(call)
    if not p:
        return {"note": "the call did not reach the question in the other language"}
    lang, out = cfg["language"], {}
    for k, (pcm, text) in p.items():
        o = {"speech_s": round(len(cs.speech_only(pcm)) / 2 / dx.RATE, 2), "text": text}
        out[k] = o
        if o["speech_s"] <= 0:
            continue
        mine = lang if k == "other" else "en-US"
        if k == "other":
            h = cs.heard(pcm, [lang, "en-US"])
            o |= {"heard": h, "in_language": cs.in_language(h, lang)}
        if text:
            o["pronunciation"] = cs.pronunciation(pcm, mine, text)
        if o["speech_s"] >= cs.MIN_SPEECH_S:
            with _lock:
                o["embedding"] = [round(float(v), 5) for v in cs.embedding(cs.speech_only(pcm))]
    return out


def failed_requests(res: dict) -> list[str]:
    """Requests that did not give an answer; a 422 that names no single language is an answer (claims2_score.py)."""
    def bad(h):
        return isinstance(h, dict) and h.get("status") != 200 and not c2s.not_named(h)
    out = [f"{k}.{f}" for k in PARTS for f in ("heard", "pronunciation")
           if isinstance(res.get(k), dict) and bad(res[k].get(f))]
    return out + (["heard"] if bad(res.get("heard")) else [])


def main() -> None:
    root = c3.BASE
    gl.token()
    jobs = [(c.parent, score_langfix) for c in sorted((root / "langfix").glob("*/*/timeline.json"))]
    jobs += [(c.parent, score_bleed) for c in sorted((root / "bleed").glob("*/*/timeline.json"))]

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
        und += any(c2s.not_named(h) for h in [res.get("heard")] + [(res.get(k) or {}).get("heard") for k in PARTS
                                                                    if isinstance(res.get(k), dict)])
    print(f"CLAIMS3_SCORE={'PASS' if not bad else 'INCOMPLETE'} scored {len(todo)} of {len(jobs)} calls, "
          f"{bad} with a failed request, {und} with an answer whose language Azure Speech could not name")
    raise SystemExit(0 if not bad else 1)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
