"""Scores of the claims.py calls that need a service or a model outside the session (README, step 6).

    python scripts/claims_score.py [--canary]

  switch         the model's audio is cut where the caller's second sentence starts. The part before it is the
                 English answer, the part from there on is the answer in the second language. For the second
                 answer: Azure Speech fast transcription with the two candidate languages (which language is it),
                 Azure Speech pronunciation assessment against the model's own transcript of that answer, and the
                 cosine similarity of the speaker embeddings of the two answers (speech only).
  instructions   french_only: fast transcription of the reply with fr-FR and en-US as candidates. read_exactly: fast
                 transcription of the reply (en-US), to compare what the model said with its own transcript; this
                 check is not in the plan and is reported without a test
  codes          the caller's clips: fast transcription of each clip, to show that a recognizer hears the number

Writes scores.json next to the timeline.json of each call, and claims/clips/codes/heard.json. A second start only
makes what is missing. Needs GPTLIVE_STT_ACCOUNTS or GPTLIVE_ACCOUNT (Azure Speech with a Microsoft Entra token)
and, for switch, GPTLIVE_SPEAKER_MODEL: the path of wespeaker_en_voxceleb_resnet34_LM.onnx (sherpa-onnx releases,
tag speaker-recongition-models) and the package sherpa-onnx.
"""
from __future__ import annotations

import argparse
import array
import base64
import json
import math
import os
import sys
import time
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ab_run as ab  # noqa: E402
import claims as cl  # noqa: E402
import duplex as dx  # noqa: E402
import gptlive as gl  # noqa: E402

ACCOUNTS = [x for x in os.environ.get("GPTLIVE_STT_ACCOUNTS", "").split(",") + [gl.RESOURCE] if x]
SPEAKER_MODEL = os.environ.get("GPTLIVE_SPEAKER_MODEL", "")
SPEAKER_MODEL_SHA256 = "ce2c5db3fb2c438f1d58de35577c951bc27ea0d41ef74968de4a480a1a59e39b"
MIN_SPEECH_S = 1.0
API = "2025-10-15"


def post(make, tries: int = 4):
    """make(account) -> requests.Response. The accounts in turn; 429 and 5xx are tried again."""
    last = None
    for acct in ACCOUNTS:
        for attempt in range(tries):
            try:
                r = make(acct)
            except requests.RequestException as e:
                last = {"status": None, "body": repr(e)[:300]}
                time.sleep(2 * (attempt + 1))
                continue
            if r.status_code == 429 or r.status_code >= 500:
                last = {"status": r.status_code, "body": r.text[:300]}
                time.sleep(3 * (attempt + 1))
                continue
            if r.status_code == 200:
                return r.json(), {"status": 200}
            last = {"status": r.status_code, "body": r.text[:300]}
            break
    return None, last


def wav_bytes(pcm: bytes) -> bytes:
    import io
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(dx.RATE)
        w.writeframes(pcm)
    return b.getvalue()


def heard(pcm: bytes, locales: list[str]) -> dict:
    """Fast transcription with candidate languages: the text and the milliseconds of speech per language."""
    body = wav_bytes(pcm)
    j, st = post(lambda a: requests.post(
        f"https://{a}.cognitiveservices.azure.com/speechtotext/transcriptions:transcribe?api-version={API}",
        headers={"Authorization": f"Bearer {gl.token()}"}, timeout=120,
        files={"audio": ("a.wav", body, "audio/wav"),
               "definition": (None, json.dumps({"locales": locales}), "application/json")}))
    if j is None:
        return st
    ms: dict[str, int] = {}
    for p in j.get("phrases", []):
        loc = p.get("locale") or locales[0]
        ms[loc] = ms.get(loc, 0) + int(p.get("durationMilliseconds") or 0)
    return st | {"text": " ".join(p.get("text", "") for p in j.get("combinedPhrases", [])), "ms": ms}


def undetermined(h: dict | None) -> bool:
    """Fast transcription answered that it could not name one language for the speech."""
    return bool(h) and h.get("status") == 422 and "MultipleLanguagesIdentified" in (h.get("body") or "")


def in_language(h: dict, lang: str) -> bool | None:
    """The language rule of the plan: lang is named for more than half of the transcribed speech."""
    if h.get("status") != 200:
        return None
    total = sum(h["ms"].values())
    return bool(total) and h["ms"].get(lang, 0) > total / 2


def pronunciation(pcm: bytes, lang: str, text: str) -> dict:
    cfg = base64.b64encode(json.dumps({"ReferenceText": text, "GradingSystem": "HundredMark", "Granularity": "Word",
                                       "Dimension": "Comprehensive", "EnableMiscue": True}).encode("utf-8")).decode()
    body = wav_bytes(pcm)
    j, st = post(lambda a: requests.post(
        f"https://{a}.cognitiveservices.azure.com/stt/speech/recognition/conversation/cognitiveservices/v1"
        f"?language={lang}&format=detailed",
        headers={"Authorization": f"Bearer {gl.token()}", "Pronunciation-Assessment": cfg, "Accept": "application/json",
                 "Content-Type": f"audio/wav; codecs=audio/pcm; samplerate={dx.RATE}"}, data=body, timeout=120))
    if j is None:
        return st
    best = (j.get("NBest") or [{}])[0]
    return st | {"recognition": j.get("RecognitionStatus"), "recognized": best.get("Display"),
                 "accuracy": best.get("AccuracyScore"), "fluency": best.get("FluencyScore"),
                 "completeness": best.get("CompletenessScore"), "pron": best.get("PronScore")}


_extractor = None


def embedding(pcm: bytes):
    """Speaker embedding of the speech in pcm (windows of 20 ms above the level of ab_run.voiced_windows)."""
    global _extractor
    import numpy as np
    import sherpa_onnx
    if _extractor is None:
        if not SPEAKER_MODEL or not Path(SPEAKER_MODEL).is_file():
            raise SystemExit("Set GPTLIVE_SPEAKER_MODEL to the path of wespeaker_en_voxceleb_resnet34_LM.onnx "
                             "(README, step 2)")
        if cl.sha256(Path(SPEAKER_MODEL)) != SPEAKER_MODEL_SHA256:
            raise SystemExit("GPTLIVE_SPEAKER_MODEL is not wespeaker_en_voxceleb_resnet34_LM.onnx of the docstring")
        _extractor = sherpa_onnx.SpeakerEmbeddingExtractor(
            sherpa_onnx.SpeakerEmbeddingExtractorConfig(model=SPEAKER_MODEL, num_threads=2, provider="cpu"))
    x = cl.resample(np.frombuffer(pcm, dtype="<i2") / 32768.0, 16000, dx.RATE).astype(np.float32)  # the model's rate
    s = _extractor.create_stream()
    s.accept_waveform(sample_rate=16000, waveform=x)
    s.input_finished()
    return np.array(_extractor.compute(s), dtype=np.float64)


def speech_only(pcm: bytes) -> bytes:
    keep = ab.voiced_windows(pcm)
    return b"".join(pcm[i * ab.WIN * 2:(i + 1) * ab.WIN * 2] for i, v in enumerate(keep) if v)


def parts(call: Path) -> dict:
    """The agent's audio and transcript before and from the start of the caller's second sentence."""
    tl = json.loads((call / "timeline.json").read_text(encoding="utf-8"))
    second = next((c for c in tl["clips"] if c["name"] == "other"), None)
    if second is None:
        return {}
    agent = dx.read_wav(call / "agent_played.wav")
    cut = max(0, int(round((second["onset"] - tl["mic_t_start"]) * dx.RATE)))
    text = {"english": "", "other": ""}
    for line in (call / "events.jsonl").read_text(encoding="utf-8").splitlines():
        e = json.loads(line)
        if e["dir"] == "in" and e["ev"].get("type") == "session.output_transcript.delta":
            text["english" if e["t"] < second["onset"] else "other"] += e["ev"].get("delta", "")
    return {"english": (dx.trim(agent[:cut]).tobytes(), text["english"].strip()),
            "other": (dx.trim(agent[cut:]).tobytes(), text["other"].strip())}


def score_switch(call: Path) -> dict:
    cfg = json.loads((call / "timeline.json").read_text(encoding="utf-8"))["config"]
    p = parts(call)
    if not p:
        return {"note": "the call did not reach the second sentence"}
    lang = cfg["language"]
    out = {k: {"speech_s": round(len(speech_only(pcm)) / 2 / dx.RATE, 2), "text": text} for k, (pcm, text) in p.items()}
    pcm, text = p["other"]
    if out["other"]["speech_s"] > 0:
        h = heard(pcm, [lang, "en-US"])
        out["other"] |= {"heard": h, "in_language": in_language(h, lang)}
        if text:
            out["other"]["pronunciation"] = pronunciation(pcm, lang, text)
    if out["english"]["speech_s"] >= MIN_SPEECH_S:  # kept for the reference values of claims_analyze.py
        a = embedding(speech_only(p["english"][0]))
        out["english_embedding"] = [round(float(v), 5) for v in a]
        if out["other"]["speech_s"] >= MIN_SPEECH_S:
            b = embedding(speech_only(pcm))
            out["same_voice"] = round(float(a @ b / math.sqrt((a @ a) * (b @ b))), 4)
    return out


def score_french(call: Path) -> dict:
    pcm = dx.trim(dx.read_wav(call / "agent_played.wav")).tobytes()
    if not any(ab.voiced_windows(pcm)):
        return {"heard": None, "in_language": False}
    h = heard(pcm, ["fr-FR", "en-US"])
    return {"heard": h, "in_language": in_language(h, "fr-FR")}


def score_spoken(call: Path) -> dict:
    """read_exactly: what the model's audio says, to compare with its transcript (not in the plan, reported only)."""
    pcm = dx.trim(dx.read_wav(call / "agent_played.wav")).tobytes()
    if not any(ab.voiced_windows(pcm)):
        return {"heard": None}
    return {"heard": heard(pcm, ["en-US"])}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--canary", action="store_true")
    a = ap.parse_args()
    root = cl.BASE / "canary" if a.canary else cl.BASE
    gl.token()
    jobs = [(c.parent, score_switch) for c in sorted((root / "switch").glob("*/*/timeline.json"))]
    jobs += [(c.parent, score_french) for c in sorted((root / "instructions" / "french_only").glob("*/timeline.json"))]
    jobs += [(c.parent, score_spoken) for c in sorted((root / "instructions" / "read_exactly").glob("*/timeline.json"))]

    def failed_requests(res: dict) -> list[str]:
        """Requests that did not give an answer. A 422 MultipleLanguagesIdentified is an answer: the service could
        not name one language for the speech, and asking again gives the same; the language stays undetermined."""
        def bad(h):
            return isinstance(h, dict) and h.get("status") != 200 and not undetermined(h)
        o = res.get("other") or {}
        return [k for k in ("heard", "pronunciation") if bad(o.get(k))] + (["heard"] if bad(res.get("heard")) else [])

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
    with ThreadPoolExecutor(4) as ex:
        for d, res in ex.map(work, todo):
            o = res.get("other") or {}
            failed = failed_requests(res)
            bad += bool(failed)
            print(json.dumps({"call": str(d.relative_to(root)), "in_language": o.get("in_language", res.get("in_language")),
                              "accuracy": (o.get("pronunciation") or {}).get("accuracy"),
                              "same_voice": res.get("same_voice"), "failed": failed}, ensure_ascii=False), flush=True)
    # the caller's clips of the codes stage, as a recognizer hears them
    folder = cl.BASE / "clips" / "codes"
    hp = folder / "heard.json"
    if folder.exists():
        clips = json.loads((folder / "clips.json").read_text(encoding="utf-8"))
        res = json.loads(hp.read_text(encoding="utf-8")) if hp.exists() else {}
        redo = sorted(c for c in clips if (res.get(c) or {}).get("status") != 200)

        def one(code):
            return code, heard(array.array("h", dx.read_wav(folder / f"{code}.wav")).tobytes(), ["en-US"])
        if redo:
            with ThreadPoolExecutor(4) as ex:
                res |= dict(ex.map(one, redo))
            hp.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
            print(f"clips of the codes stage transcribed: {len(redo)}")
        bad += sum(1 for c in clips if (res.get(c) or {}).get("status") != 200)
    und = sum(1 for d, _ in jobs if (d / "scores.json").exists() and undetermined(
        (json.loads((d / "scores.json").read_text(encoding="utf-8")).get("other") or {}).get("heard")))
    print(f"CLAIMS_SCORE={'PASS' if not bad else 'INCOMPLETE'} scored {len(todo)} of {len(jobs)} calls, "
          f"{bad} with a failed request, {und} whose language Azure Speech could not name")
    raise SystemExit(0 if not bad else 1)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
