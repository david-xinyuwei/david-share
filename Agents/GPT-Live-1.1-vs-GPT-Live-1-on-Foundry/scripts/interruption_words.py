"""Word times for the question calls of interruption.py: when does the model say its answer?

The cut-in question is "Wait, how long is this story going to be?", and an answer names minutes. After the question
the model may first make a short sound ("Mm-hmm.") or say a few more words of the story, so the first sound after
the question is not always the answer. This script sends the model's audio of every question call, from 1 s before
the question to the end of the watch, to Azure Speech fast transcription (en-US), the service the stt stage of
ab_run.py uses, and stores each word with its time on the call's clock in <call>/words.json.
interruption_analyze.py reads those files and takes the answer to start where the stretch of speech with the word
"minute" starts.

    python scripts/interruption_words.py        a call that already has words.json is skipped

Fast transcription is tried on the resources in GPTLIVE_STT_ACCOUNTS first, when set, then on the GPT-Live resource,
which answered many of these requests with HTTP 429 in our runs.
"""
from __future__ import annotations

import io
import json
import os
import sys
import time
import wave
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gptlive as gl  # noqa: E402
import duplex as dx  # noqa: E402

OUT = Path(os.environ.get("GPTLIVE_OUT", "out")).resolve()
ACCOUNTS = [x for x in os.environ.get("GPTLIVE_STT_ACCOUNTS", "").split(",") + [gl.RESOURCE] if x]
BEFORE_S, AFTER_S = 1.0, 0.4  # audio sent: from this long before the question to this long after the watch


def words_of(call: Path) -> dict:
    tl = json.loads((call / "timeline.json").read_text(encoding="utf-8"))
    st = tl["marks"]["steps"]["probe"]
    a, b = st["at"] - BEFORE_S, st["at"] + st["window"] + AFTER_S
    with wave.open(str(call / "agent_played.wav"), "rb") as w:
        w.setpos(max(0, int((a - tl["mic_t_start"]) * dx.RATE)))
        pcm = w.readframes(int((b - a) * dx.RATE))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(dx.RATE)
        w.writeframes(pcm)
    last = None
    for acct in ACCOUNTS:
        url = f"https://{acct}.cognitiveservices.azure.com/speechtotext/transcriptions:transcribe?api-version=2025-10-15"
        for attempt in range(3):
            r = requests.post(url, headers={"Authorization": f"Bearer {gl.token()}"}, timeout=90,
                              files={"audio": ("part.wav", buf.getvalue(), "audio/wav"),
                                     "definition": (None, json.dumps({"locales": ["en-US"]}), "application/json")})
            if r.status_code == 429 or r.status_code >= 500:
                time.sleep(3 * (attempt + 1))
                continue
            break
        if r.status_code == 200:
            return {"stt_status": 200, "stt_account": acct, "from_s": round(a, 3), "to_s": round(b, 3),
                    "words": [{"t": round(a + w["offsetMilliseconds"] / 1000, 3), "text": w["text"]}
                              for p in r.json().get("phrases", []) for w in p.get("words", [])]}
        last = {"stt_status": r.status_code, "stt_body": r.text[:300]}
    return last


def main() -> None:
    calls = [d for d in sorted((OUT / "interruption").glob("*/question/*__r*")) if (d / "timeline.json").exists()
             and "probe" in json.loads((d / "timeline.json").read_text(encoding="utf-8"))["marks"].get("steps", {})]
    if not calls:
        raise SystemExit(f"no question calls under {OUT / 'interruption'}; run interruption.py first")
    if not ACCOUNTS:
        raise SystemExit("Set GPTLIVE_ACCOUNT to the name of your Foundry resource (README, step 2)")
    done = failed = 0
    for d in calls:
        if (d / "words.json").exists():
            continue
        res = words_of(d)
        if res.get("stt_status") == 200:
            (d / "words.json").write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8",
                                          newline="\n")
            done += 1
        else:
            failed += 1
        print(json.dumps({"call": f"{d.parent.parent.name}/{d.name}", "stt_status": res.get("stt_status"),
                          "words": len(res.get("words", [])), "stt_body": res.get("stt_body")}), flush=True)
    have = sum(1 for d in calls if (d / "words.json").exists())
    print(f"INTERRUPTION_WORDS={'PASS' if have == len(calls) else 'PARTIAL'} {have} of {len(calls)} question calls "
          f"have words.json; transcribed now {done}, failed {failed}")
    raise SystemExit(0 if have == len(calls) else 1)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
