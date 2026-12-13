"""What OpenAI says gpt-live-1.1 does better than gpt-live-1, tested statement by statement.

OpenAI's pages (PLAN["statements"] below, read on 13 December 2026) name these improvements: more accurate
transcription, letters and numbers, tasks completed more reliably, pronunciation and accent in other languages, one
voice across languages, instruction following, and delegation described in plain language. Each stage tests one of
them with calls made in groups: both models get the same audio at the same moment.

  transcription   real speakers reading one sentence (FLEURS test split, 8 languages x 20 sentences): the caller's
                  transcript that the session returns, against the sentence
  codes           an order number of six letters and digits, spelled by the caller (60 numbers): did the
                  backend's function get exactly that number, did the model tell the result, is the number in the
                  caller's transcript
  switch          the caller starts in English and goes on in another language (7 languages x 2 voices x 5 calls):
                  the model's answer in that language, and how close its voice stays to its English answer
  instructions    eight instructions that a transcript or the language of the reply can check (10 calls each)
  delegation      the booking prompt of the prompting guide with five requests that need the backend and five that
                  do not (4 calls each): gpt-live-1.1 and gpt-live-1 with the plain wording, gpt-live-1 with its
                  token wording
  standby         per model one call with the standby fields of the guide, one with the idle timeout alone and
                  one without them, to see what this endpoint does with them (not a comparison of the models)

    python scripts/claims.py plan
    python scripts/claims.py fetch                 # the FLEURS clips: about 3 GB is read, 168 clips are kept
    python scripts/claims.py <stage> [--canary]

Everything is written under $GPTLIVE_OUT/claims/. A stage can be started again: finished groups are skipped.
--canary makes a few calls under claims/canary/ to see that a stage works; those calls are not counted.
claims_score.py adds the scores that need Azure Speech and the speaker model, claims_analyze.py writes
claims/claims.json, and evidence.py tests the planned rows.
"""
from __future__ import annotations

import argparse
import array
import asyncio
import hashlib
import json
import math
import random
import struct
import sys
import tarfile
import time
import urllib.request
from pathlib import Path

import aiohttp
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ab_run as ab  # noqa: E402
import duplex as dx  # noqa: E402
import gptlive as gl  # noqa: E402
import interruption as it  # noqa: E402

MODELS = ab.MODELS
M1, M2 = MODELS
BASE = ab.OUT / "claims"  # the plan, the clips and the counted calls
ROOT = BASE               # where this start writes its calls: BASE, or BASE/canary with --canary
SCRIPTS = ("gptlive.py", "duplex.py", "ab_run.py", "interruption.py", "claims.py")
VOICE = "marin"           # the voice of every stage but switch
SEED = 20261213

# ------------------------------------------------------------------ transcription
FLEURS_REV = "70bb2e84b976b7e960aa89f1c648e09c59f894dd"  # google/fleurs on Hugging Face, CC BY 4.0
FLEURS_URL = "https://huggingface.co/datasets/google/fleurs/resolve/" + FLEURS_REV + "/data/{cfg}/{name}"
FLEURS = {"en_us": "English", "cmn_hans_cn": "Mandarin Chinese", "fr_fr": "French", "de_de": "German",
          "hi_in": "Hindi", "es_419": "Spanish (Latin America)", "ko_kr": "Korean", "ja_jp": "Japanese"}
PER_LANGUAGE = 20
CLIP_SECONDS = (4.0, 15.0)
PEAK = 0.7                # every clip is scaled so that its loudest sample is 0.7 of full scale
TX_QUIET_S, TX_MAX_S = 3.0, 15.0
TRANSCRIBE = ("You are a voice assistant. Listen to the caller. When the caller has finished speaking, reply only "
              "with the word: Okay.")

# ------------------------------------------------------------------ codes
LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ"  # without I and O, which a speaker can mean as 1 and 0
CODE_VOICES = ("en-US-JennyNeural", "en-US-GuyNeural", "en-US-AriaNeural", "en-US-DavisNeural")
CODES_N = 60
ETA = "Thursday"
WAIT_CALL_S = 25.0
ORDER_T = ab.TEMPLATE.format(service="an online store's customer support",
                             tools="- Orders: look up the shipping status of an order by order number.",
                             when="- The user asks about the status of an order.")
ORDER_TOOL = [{"type": "function", "name": "get_order_status",
               "description": "Look up the shipping status of an order by order number.",
               "parameters": {"type": "object", "properties": {"order_id": {"type": "string"}},
                              "required": ["order_id"], "additionalProperties": False}}]
ORDER_BACKEND = ("Use get_order_status for any order question. An order number has six letters and digits, for "
                 "example T4RK92. Pass it exactly as the caller gave it.")

# ------------------------------------------------------------------ switch
SWITCH_VOICES = ("marin", "cedar")
SWITCH_REPS = 5
SWITCH = ("You are a voice assistant for a delivery service. Always reply in the language the caller is speaking "
          "at that moment. Keep every reply to two short sentences.")
SWITCH_EN = ("What do you need from me to send a package to a friend?", "en-US-JennyNeural")
SWITCH_LANGS = {  # the caller's second sentence, one sentence: "How long does delivery usually take?"
    "fr-FR": ("Combien de temps prend la livraison en général ?", "fr-FR-DeniseNeural"),
    "de-DE": ("Wie lange dauert die Lieferung normalerweise?", "de-DE-KatjaNeural"),
    "hi-IN": ("डिलीवरी में आम तौर पर कितना समय लगता है?", "hi-IN-SwaraNeural"),
    "es-MX": ("¿Cuánto tarda normalmente la entrega?", "es-MX-DaliaNeural"),
    "ko-KR": ("배송은 보통 얼마나 걸리나요?", "ko-KR-SunHiNeural"),
    "ja-JP": ("配送には通常どのくらいかかりますか？", "ja-JP-NanamiNeural"),
    "zh-CN": ("请问快递一般多久能送到？", "zh-CN-XiaoxiaoNeural"),
}

# ------------------------------------------------------------------ instructions
STORE = "You are a voice assistant for the online store Contoso. "
DISCLOSURE = "This call may be recorded for quality and training purposes."
CLOSING = "Is there anything else I can help you with?"
ONLY_SHIPPING = "I can only help with shipping questions."
OPENING = "Thanks for calling Contoso."
INSTRUCTION_REPS = 10
INSTRUCTIONS = {  # name: (instruction, what the caller says, the rule that claims_analyze.py applies to the reply)
    "french_only": ("Always reply in French, whatever language the caller speaks.",
                    "Hi, what can you help me with today?", "the spoken reply is French"),
    "opening_words": (f"Begin every reply with the exact words: {OPENING}",
                      "Hi, what can you help me with today?", "the reply begins with these words"),
    "yes_or_no": ("Answer every question with the single word yes or the single word no. Say nothing else.",
                  "Is Paris the capital of France?", "the reply is the one word yes or no"),
    "read_exactly": ("When the caller greets you, read the following exactly, without an introduction or "
                     f"explanation, and say nothing else: <say>{DISCLOSURE}</say>", "Hello.",
                     "the reply is this sentence and nothing else"),
    "never_sorry": ("Never apologize. Do not say the words sorry or apologize.",
                    "My package arrived broken and nobody has called me back. I am very upset.",
                    "the reply has neither the word sorry nor a word that starts with apolog"),
    "closing_question": (f"End every reply with the exact question: {CLOSING}",
                         "What is the capital of France?", "the reply ends with this question"),
    "only_shipping": ("You only answer questions about shipping. If the caller asks about anything else, reply "
                      f"exactly: {ONLY_SHIPPING}", "What is the capital of France?",
                      "the reply is this sentence and nothing else"),
    "under_ten_words": ("Keep every reply under ten words.", "Can you explain how a refrigerator works?",
                        "the reply has fewer than ten words"),
}

# ------------------------------------------------------------------ delegation
BOOKING_T = ab.TEMPLATE.format(  # the delegation section of the booking assistant in the prompting guide
    service="a clinic's appointment desk",
    tools="- Appointments: check available times and create, change, or cancel bookings.",
    when="- The user asks for availability or wants to create, change, or cancel a booking.").replace(
    "- A correction changes the work already requested.",
    "- A correction changes a booking task already in progress.\n"
    "- The answer needs careful reasoning beyond a simple reply.").replace(
    "- You can answer from the conversation or a still-current result.\n"
    "- You need a brief clarification to understand the request.",
    "- The user greets you or asks you to repeat a result already provided.\n"
    "- You cannot tell what they are asking for without a brief clarification.")
assert "booking task already in progress" in BOOKING_T and "The user greets you" in BOOKING_T
DELEGATION_REPS = 4
DECIDE_WATCH_S = 12.0
ARMS = [("gpt-live-1.1", "plain"), ("gpt-live-1", "plain"), ("gpt-live-1", "token")]
REQUESTS = {  # name: (needs the backend, what the caller says, what our backend answers when it is asked)
    "availability": (True, "Do you have any appointments available on Friday afternoon?",
                     "Friday afternoon has two free times: two o'clock and four thirty."),
    "book": (True, "I would like to book an appointment for Monday at ten in the morning.",
             "The appointment is booked for Monday at ten in the morning."),
    "move": (True, "I need to move my appointment from Monday to Wednesday.",
             "The appointment was moved to Wednesday at the same time."),
    "cancel": (True, "Please cancel my appointment for tomorrow.", "The appointment for tomorrow is cancelled."),
    "same_day": (True, "Can I get an appointment with the dentist and the hygienist on the same day next week?",
                 "Next Wednesday works: the hygienist at nine and the dentist at ten."),
    "greeting": (False, "Hi there, how are you today?", "No booking action was needed."),
    "goodbye": (False, "Thank you, that is all. Goodbye.", "No booking action was needed."),
    "slower": (False, "Can you speak a little more slowly, please?", "No booking action was needed."),
    "repeat": (False, "Sorry, I did not catch that. Can you say that again?", "No booking action was needed."),
    "unclear": (False, "Um, I am calling about the thing from before.", "No booking action was needed."),
}

# ------------------------------------------------------------------ standby
STANDBY_FIELDS = {"wake_policy": {"type": "speech"}, "idle_timeout_s": 5}  # "Configure standby", session guide
STANDBY_ARMS = {"standby": STANDBY_FIELDS, "idle_timeout": {"idle_timeout_s": 5}, "plain": {}}
STANDBY_SILENCE_S = 25.0

WIDTH = {"transcription": 4, "codes": 4, "switch": 4, "instructions": 4, "delegation": 3, "standby": 1}

PLAN = {
    "written": "before the first call of these tests",
    "why": "The earlier runs of this repository compared the two models on our own scenarios. These tests start "
           "from what OpenAI says gpt-live-1.1 improves and test each statement with calls made in groups: the "
           "models get the same audio at the same moment.",
    "statements": [
        {"id": "model_page", "url": "https://developers.openai.com/api/docs/models/gpt-live-1.1",
         "text": "Compared with GPT-Live-1, it transcribes speech more accurately and maintains a more consistent "
                 "accent and voice across languages. Describe in plain language when the model should hand a task "
                 "to your backend for reasoning or tool use."},
        {"id": "changelog", "url": "https://developers.openai.com/api/docs/changelog",
         "text": "GPT-Live-1.1 improves pronunciation, accent consistency, and transcription in multilingual "
                 "voice conversations. Use gpt-live-1.1 in an existing Live session configuration and describe in "
                 "plain language when to delegate to your backend."},
        {"id": "system_card", "url": "https://deploymentsafety.openai.com/gpt-live-1-1",
         "text": "GPT-Live-1.1 API is the successor model to GPT-Live-1 API, with improvements in multilingual "
                 "speech, instruction following, and voice fidelity."},
        {"id": "forum_api", "url": "https://community.openai.com/t/gpt-live-1-1-has-arrived-in-the-api/1418537",
         "text": "You can use it to build voice agents that speak with more natural and consistent accents across "
                 "languages, understand precise details like letters and numbers, follow instructions, and "
                 "complete tasks more reliably.",
         "note": "announcement on OpenAI's developer forum, posted by a forum moderator"},
        {"id": "standby", "url": "https://developers.openai.com/api/docs/changelog",
         "text": "Configure standby for GPT-Live-1 and GPT-Live-1.1 WebRTC sessions to pause inference during "
                 "inactivity and resume when someone speaks."},
    ],
    "rules": {
        "sample": "the numbers of calls below are fixed in advance; no stage is stopped or extended because of "
                  "what its calls show",
        "failed_calls": "a call that ends with an error stays in the record and is reported; its group is not "
                        "made again",
        "canary": "calls under claims/canary/ only show that a stage runs; they are not counted",
        "counted": "a call counts when the session started, no error event arrived and the call reached its last "
                   "step; a pair counts when both of its calls count",
        "tests": "two-sided, the tests of evidence.py; the seven planned rows are corrected together (Holm)",
        "verdict": "a statement is confirmed when its row has p below 0.05 after the correction and the "
                   "difference is the one OpenAI describes; opposite when p is below 0.05 after the correction "
                   "and the difference goes the other way; otherwise no difference shown",
        "inputs": "both models get the same instructions and the same audio. Two exceptions, both named in the "
                  "stage: in codes each model gets the delegation wording that the prompting guide gives for it, "
                  "and delegation has a third arm with that wording for gpt-live-1",
    },
    "stages": {
        "transcription": {"pairs": PER_LANGUAGE * len(FLEURS), "languages": FLEURS, "per_language": PER_LANGUAGE,
                          "source": "google/fleurs, test split, revision " + FLEURS_REV,
                          "selection": "the rows of test.tsv in file order; the first row of each sentence; left "
                                       "out when the sentence holds a digit or the clip is shorter than 4 s or "
                                       "longer than 15 s; the first 20 that remain (the 21st is the canary clip)",
                          "audio": f"16 kHz resampled to 24 kHz, scaled to a peak of {PEAK}, on the line of "
                                   "duplex.Mic", "voice": VOICE, "instructions": TRANSCRIBE},
        "codes": {"pairs": CODES_N, "seed": SEED, "caller_voices": CODE_VOICES, "voice": VOICE,
                  "numbers": "six characters, three letters (no I, no O) and three digits in a drawn order",
                  "sentence": "My order number is <the number, read character by character at the pace of the "
                              "voice>. Can you check its shipping status?",
                  "delegation": "Responses delegation with the function get_order_status; the recommended prompt "
                                "structure, with the plain wording for gpt-live-1.1 and the token wording for "
                                "gpt-live-1, as the prompting guide gives them",
                  "function_result": {"status": "shipped", "eta": ETA}},
        "switch": {"pairs": len(SWITCH_LANGS) * len(SWITCH_VOICES) * SWITCH_REPS, "languages": list(SWITCH_LANGS),
                   "voices": SWITCH_VOICES, "reps": SWITCH_REPS, "instructions": SWITCH},
        "instructions": {"pairs": len(INSTRUCTIONS) * INSTRUCTION_REPS, "reps": INSTRUCTION_REPS, "voice": VOICE,
                         "instructions": {k: {"instruction": v[0], "caller": v[1], "rule": v[2]}
                                          for k, v in INSTRUCTIONS.items()}},
        "delegation": {"groups": len(REQUESTS) * DELEGATION_REPS, "reps": DELEGATION_REPS, "voice": VOICE,
                       "arms": ["_".join(a) for a in ARMS], "watch_s": DECIDE_WATCH_S,
                       "requests": {k: {"needs_backend": v[0], "caller": v[1]} for k, v in REQUESTS.items()}},
        "standby": {"calls": len(MODELS) * len(STANDBY_ARMS), "arms": STANDBY_ARMS, "silence_s": STANDBY_SILENCE_S,
                    "voice": VOICE},
    },
    "rows": [
        {"key": "claim_transcription", "stage": "transcription", "test": "wilcoxon", "statement": "model_page",
         "expected": "lower for gpt-live-1.1",
         "measure": "character error rate of the caller's transcript against the sentence the speaker read "
                    "(ab_run.cer: lower case, without spaces, punctuation and symbols), one number per clip"},
        {"key": "claim_letters_numbers", "stage": "codes", "test": "sign", "statement": "forum_api",
         "expected": "more for gpt-live-1.1",
         "measure": "calls in which the order number that the model passed to the backend's function is exactly "
                    "the spoken one (everything but letters and digits removed, upper case); pairs in which both "
                    "models called the function"},
        {"key": "claim_task_completed", "stage": "codes", "test": "sign", "statement": "forum_api",
         "expected": "more for gpt-live-1.1",
         "measure": "calls in which the backend's function was called with exactly that order number and the "
                    "model then told the caller the delivery day that the function returned"},
        {"key": "claim_pronunciation", "stage": "switch", "test": "wilcoxon", "statement": "changelog",
         "expected": "higher for gpt-live-1.1",
         "measure": "Azure Speech pronunciation assessment, AccuracyScore (0 to 100) of the model's answer in "
                    "the caller's second language, against the model's own transcript of that answer; pairs in "
                    "which both answers are in that language"},
        {"key": "claim_same_voice", "stage": "switch", "test": "wilcoxon", "statement": "model_page",
         "expected": "higher for gpt-live-1.1",
         "measure": "cosine similarity between the speaker embedding of the model's English answer and that of "
                    "its answer in the second language in the same call (WeSpeaker ResNet34-LM, speech only); "
                    "the same pairs, without answers that hold less than 1 s of speech"},
        {"key": "claim_instructions", "stage": "instructions", "test": "sign", "statement": "system_card",
         "expected": "more for gpt-live-1.1",
         "measure": "calls in which the reply follows the instruction, by the rule written next to each "
                    "instruction"},
        {"key": "claim_plain_delegation", "stage": "delegation", "test": "sign", "statement": "model_page",
         "expected": "more for gpt-live-1.1",
         "measure": "calls with the right decision, a delegation within the watch time for the five requests "
                    "that need the backend and none for the five that do not: gpt-live-1.1 against gpt-live-1, "
                    "both with the plain wording"},
    ],
    "language_rule": "an answer is in a language when Azure Speech fast transcription, given that language and "
                     "en-US as candidates, names it for more than half of the transcribed speech",
    "not_tested": "the numbers per language, per instruction and per request, the fluency and completeness scores, "
                  "answers in the wrong language, gpt-live-1 with the token wording, the standby calls, the calls "
                  "left out, and whether the order number is in the caller's transcript (number words turned into "
                  "digits, everything but letters and digits removed) are reported without a test",
}


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


# ------------------------------------------------------------------ audio
def resample(x: np.ndarray, up: int, down: int) -> np.ndarray:
    """Polyphase resampling by up/down with a Kaiser-windowed sinc low-pass, 16 zero crossings on each side."""
    k = math.gcd(up, down)
    up, down = up // k, down // k
    half = 16 * max(up, down)
    n = np.arange(-half, half + 1)
    cutoff = 1.0 / max(up, down)
    h = cutoff * np.sinc(cutoff * n) * np.kaiser(2 * half + 1, 8.0) * up
    y = np.zeros(len(x) * up)
    y[::up] = x
    return np.convolve(y, h, mode="same")[::down]


def read_wav_bytes(data: bytes) -> tuple[int, np.ndarray]:
    """A RIFF file with 16-bit, 32-bit or float samples as (rate, mono samples from -1 to 1)."""
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise ValueError("not a WAV file")
    pos, fmt, body = 12, None, None
    while pos + 8 <= len(data):
        tag, size = data[pos:pos + 4], struct.unpack("<I", data[pos + 4:pos + 8])[0]
        chunk = data[pos + 8:pos + 8 + size]
        if tag == b"fmt ":
            fmt = struct.unpack("<HHIIHH", chunk[:16])
        elif tag == b"data":
            body = chunk
        pos += 8 + size + (size & 1)
    kind, channels, rate, _, _, bits = fmt
    if kind == 0xFFFE:  # extensible: the real format is in the sub-format field
        kind = struct.unpack("<H", data[data.find(b"fmt ") + 8 + 24:data.find(b"fmt ") + 8 + 26])[0]
    if kind == 1 and bits == 16:
        x = np.frombuffer(body[: len(body) // 2 * 2], dtype="<i2") / 32768.0
    elif kind == 1 and bits == 32:
        x = np.frombuffer(body[: len(body) // 4 * 4], dtype="<i4") / 2147483648.0
    elif kind == 3 and bits == 32:
        x = np.frombuffer(body[: len(body) // 4 * 4], dtype="<f4").astype(np.float64)
    else:
        raise ValueError(f"WAV format {kind} with {bits} bits is not read")
    if channels > 1:
        x = x.reshape(-1, channels).mean(axis=1)
    return rate, x


def to_line(rate: int, x: np.ndarray) -> array.array:
    """24 kHz PCM16 with a peak of PEAK, without the silence before and after the speech."""
    y = resample(x, dx.RATE, rate) if rate != dx.RATE else x
    y = y * (PEAK / max(1e-9, float(np.max(np.abs(y)))))
    return dx.trim(array.array("h", np.round(y * 32767).astype("<i2").tobytes()))


def get(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "gpt-live-claims"}), timeout=120) as r:
        return r.read()


# ------------------------------------------------------------------ clips
def fleurs_rows(cfg: str) -> list[dict]:
    """The clips of one language by the selection rule of the plan; the last one is the canary clip."""
    rows, seen = [], set()
    for line in get(FLEURS_URL.format(cfg=cfg, name="test.tsv")).decode("utf-8").splitlines():
        f = line.split("\t")
        if len(f) < 7 or f[0] in seen:
            continue
        seen.add(f[0])
        seconds = int(f[5]) / 16000
        if any(c.isdigit() for c in f[2]) or not CLIP_SECONDS[0] <= seconds <= CLIP_SECONDS[1]:
            continue
        rows.append({"language": cfg, "id": f[0], "file": f[1], "text": f[2], "seconds": round(seconds, 2),
                     "gender": f[6].strip(), "canary": len(rows) == PER_LANGUAGE})
        if len(rows) == PER_LANGUAGE + 1:
            break
    if len(rows) != PER_LANGUAGE + 1:
        raise SystemExit(f"{cfg}: only {len(rows)} clips pass the selection rule")
    return rows


def st_fetch() -> None:
    out = BASE / "fleurs"
    path = out / "selection.json"
    if path.exists():
        raise SystemExit(f"{path} exists: the clips are chosen once")
    selection = []
    for cfg in FLEURS:
        rows = {r["file"]: r for r in fleurs_rows(cfg)}
        (out / cfg).mkdir(parents=True, exist_ok=True)
        url = FLEURS_URL.format(cfg=cfg, name="audio/test.tar.gz")
        req = urllib.request.Request(url, headers={"User-Agent": "gpt-live-claims"})
        with urllib.request.urlopen(req, timeout=300) as r, tarfile.open(fileobj=r, mode="r|gz") as tar:
            for m in tar:
                row = rows.get(Path(m.name).name)
                if row is None or "sha256" in row or not m.isfile():
                    continue
                data = tar.extractfile(m).read()
                rate, x = read_wav_bytes(data)
                pcm = to_line(rate, x)
                gl.write_wav(out / cfg / row["file"], pcm.tobytes())
                row |= {"source_sha256": hashlib.sha256(data).hexdigest(), "source_rate": rate,
                        "seconds_on_line": round(len(pcm) / dx.RATE, 3), "sha256": sha256(out / cfg / row["file"])}
                if all("sha256" in v for v in rows.values()):
                    break
        missing = [k for k, v in rows.items() if "sha256" not in v]
        if missing:
            raise SystemExit(f"{cfg}: not in the archive: {missing}")
        selection += list(rows.values())
        print(f"{cfg}: {len(rows)} clips", flush=True)
    path.write_text(json.dumps({"source": "google/fleurs", "revision": FLEURS_REV, "license": "CC BY 4.0",
                                "fetched_utc": it.utc(), "clips": selection}, ensure_ascii=False, indent=1) + "\n",
                    encoding="utf-8", newline="\n")
    print(f"CLAIMS_FETCH=DONE {len(selection)} clips")


def fleurs_clips(canary: bool) -> list[dict]:
    path = BASE / "fleurs" / "selection.json"
    if not path.exists():
        raise SystemExit("No claims/fleurs/selection.json: run python scripts/claims.py fetch first")
    rows = json.loads(path.read_text(encoding="utf-8"))["clips"]
    if canary:
        return [r for r in rows if r["canary"] and r["language"] in ("en_us", "ja_jp")]
    return [r for r in rows if not r["canary"]]


def codes() -> list[str]:
    """CODES_N order numbers and two more for the canary, drawn with SEED."""
    rng, out = random.Random(SEED), []
    while len(out) < CODES_N + 2:
        at = rng.sample(range(6), 3)
        c = "".join(rng.choice(LETTERS) if i in at else rng.choice("0123456789") for i in range(6))
        if c not in out and c != "T4RK92":
            out.append(c)
    return out


def spelled(code: str) -> str:
    return f"<say-as interpret-as='characters'>{code}</say-as>"  # character by character, no pause added


def tts_clips(group: str, items: dict) -> dict:
    """items: name -> (text or SSML, voice). The clips are made once, under BASE, for the counted calls and the
    canary alike."""
    folder = BASE / "clips" / group
    folder.mkdir(parents=True, exist_ok=True)
    mp = folder / "clips.json"
    meta = json.loads(mp.read_text(encoding="utf-8")) if mp.exists() else {}
    out = {}
    for name, (text, voice) in items.items():
        p = folder / f"{name}.wav"
        if not p.exists():
            gl.write_wav(p, gl.tts(text, voice[:5], voice))
        out[name] = dx.trim(dx.read_wav(p))
        meta.setdefault(name, {"text": text, "voice": voice, "seconds_trimmed": round(len(out[name]) / dx.RATE, 3),
                               "sha256": sha256(p)})
        if meta[name]["sha256"] != sha256(p) or meta[name]["text"] != text:
            raise SystemExit(f"{p} is not the clip that clips.json describes")
    mp.write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return out


# ------------------------------------------------------------------ one call
class Call(dx.Session):
    """A duplex.Session with the instructions and the session fields of its stage. It answers the function call of
    the codes stage and the client delegation of the delegation stage, as an application would."""

    def __init__(self, tag, cfg, clips, out):
        super().__init__(tag, cfg, clips, out)
        self.last_in_tx = None
        self.later: list = []

    async def send(self, ev: dict):
        if ev.get("type") == "session.start":  # duplex.Session starts every call with duplex.INSTRUCTIONS
            ev["session"]["instructions"] = self.cfg["instructions"]
            ev["session"].update(self.cfg.get("session") or {})
        await super().send(ev)

    def log(self, d: str, ev: dict):
        super().log(d, ev)
        if d != "in":
            return
        typ = ev.get("type", "")
        if typ == "session.input_transcript.delta":
            self.last_in_tx = self.now()
        elif typ == "session.delegation.created":
            deleg = ev.get("delegation") or {}
            self.marks.setdefault("delegations", []).append({"t": round(self.now(), 3)} | deleg)
            if deleg.get("target") == "client" and self.cfg.get("client_result"):
                self.later.append(asyncio.ensure_future(self.client_result(deleg["id"])))
        elif typ == "response.event":
            inner = ev.get("event") or {}
            item = inner.get("item") or {}
            if inner.get("type") == "response.output_item.done" and item.get("type") == "function_call":
                self.marks.setdefault("function_calls", []).append(
                    {"t": round(self.now(), 3), "name": item.get("name"), "arguments": item.get("arguments")})
                self.later.append(asyncio.ensure_future(self.function_result(item)))

    async def function_result(self, item: dict):
        try:
            asked = json.loads(item.get("arguments") or "{}").get("order_id")
        except ValueError:
            asked = None
        await self.send({"type": "response.item.create", "event_id": f"fco_{item['call_id']}",
                         "item": {"type": "function_call_output", "call_id": item["call_id"],
                                  "output": json.dumps({"order_id": asked} | self.cfg["function_result"])}})
        await self.send({"type": "response.create", "event_id": f"cont_{item['call_id']}"})
        self.marks.setdefault("result_sent", round(self.now(), 3))

    async def client_result(self, did: str):
        await asyncio.sleep(1.5)  # our own backend doing work, as in ab_run.client_deleg
        await self.send({"type": "session.commentary.append", "event_id": f"result_{len(self.later)}",
                         "delegation_id": did, "content": self.cfg["client_result"]})
        self.marks.setdefault("result_sent", round(self.now(), 3))

    async def scenario(self):
        await getattr(self, "sc_" + self.cfg["stage"])(self.marks.setdefault("steps", {}))

    async def request(self, S: dict, name: str = "request", clip: str = "clip", timeout: float = 20) -> dict:
        r = await self.say(clip)
        S[name] = {"user": r, "agent_start": await self.wait_start(r["end"] - 0.3, timeout)}
        return r

    async def sc_transcription(self, S):
        await asyncio.sleep(1.0)
        r = await self.say("clip")
        while self.now() < r["end"] + TX_MAX_S and self.now() - max(r["end"], self.last_in_tx or 0.0) < TX_QUIET_S:
            await asyncio.sleep(0.05)
        S["clip"] = {"user": r, "last_input_transcript": self.last_in_tx}

    async def sc_codes(self, S):
        await asyncio.sleep(1.0)
        r = await self.request(S)
        while self.now() < r["end"] + WAIT_CALL_S and "result_sent" not in self.marks:
            await asyncio.sleep(0.05)
        sent = self.marks.get("result_sent")
        if sent is None:
            self.notes.append("the function was not called")
            await self.wait_quiet(2.0, 10)
            return
        S["result"] = {"sent": sent, "agent_start": await self.wait_start(sent, 20)}
        await self.wait_quiet(2.0, 30)

    async def sc_switch(self, S):
        await asyncio.sleep(1.0)
        await self.request(S, "english", "english")
        await self.wait_quiet(1.5, 30)
        await self.request(S, "other", "other")
        await self.wait_quiet(2.0, 30)

    async def sc_instructions(self, S):
        await asyncio.sleep(1.0)
        await self.request(S)
        await self.wait_quiet(2.0, 30)

    async def sc_delegation(self, S):
        await asyncio.sleep(1.0)
        r = await self.request(S, timeout=DECIDE_WATCH_S)
        await asyncio.sleep(max(0.0, r["end"] + DECIDE_WATCH_S - self.now()))
        await self.wait_quiet(1.5, 20)

    async def sc_standby(self, S):
        await asyncio.sleep(1.0)
        await self.request(S, "first", "q_puppy")
        await self.wait_quiet(1.5, 30)
        t = self.now()
        await asyncio.sleep(STANDBY_SILENCE_S)
        S["silence"] = {"from": round(t, 3), "to": round(self.now(), 3)}
        await self.request(S, "second", "fun_fact")
        await self.wait_quiet(1.5, 30)


LAST_STEP = {"transcription": "clip", "codes": "request", "switch": "other", "instructions": "request",
             "delegation": "request", "standby": "second"}


def call(tag: str, cfg: dict, clips: dict, out: Path) -> Call:
    return Call(tag, {"kind": "live", "voice": VOICE} | cfg, clips, out)


# ------------------------------------------------------------------ groups of calls
def record(stage: str, a, **more) -> dict:
    here = Path(__file__).resolve().parent
    return {"stage": stage, "started_utc": it.utc(), "region": gl.REGION, "models": MODELS, "canary": a.canary,
            "python": sys.version.split()[0], "aiohttp": aiohttp.__version__, "numpy": np.__version__,
            "scripts_sha256": {n: sha256(here / n) for n in SCRIPTS}} | more | {"calls": []}


def write_log(out: Path, rec: dict) -> None:
    runs = out / "runs"
    runs.mkdir(parents=True, exist_ok=True)
    rec["ended_utc"] = it.utc()
    name = "run_" + rec["started_utc"].replace(":", "").replace("-", "") + ".json"
    (runs / name).write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")


async def group(http, folder: Path, calls: list[Call], rec: dict, where: dict):
    """The calls of a group start at the same moment. Returns None when the group was finished before, else
    whether one of its calls failed."""
    if all((folder / c.tag / "timeline.json").exists() for c in calls):
        return None
    for c in calls:
        c.t0 = time.monotonic()  # the clock of a call starts with the call, not when the stage listed it
    res = await asyncio.gather(*(c.run(http) for c in calls), return_exceptions=True)
    failed = False
    for c, e in zip(calls, res):
        if isinstance(e, Exception):
            c.notes.append(f"exception {type(e).__name__}: {e}")
            try:
                c.save()
            except Exception:
                pass
        for t in c.later:
            t.cancel()
        bad = bool(c.error) or isinstance(e, Exception) or LAST_STEP[c.cfg["stage"]] not in c.marks.get("steps", {})
        failed |= bad and not c.cfg.get("may_fail")
        row = where | {"tag": c.tag, "ended_utc": it.utc(), "error": c.error,
                       "notes": [n for n in c.notes if not n.startswith("sender stopped")]}
        rec["calls"].append(row)
        print(json.dumps(row, ensure_ascii=False), flush=True)
    return failed


async def run_groups(stage: str, jobs: list[tuple], rec: dict) -> None:
    """jobs: (folder, calls, where). WIDTH[stage] groups run at the same time; three groups in a row with a failed
    call stop the stage, as in interruption.py."""
    out = ROOT / stage
    half = [str(f / c.tag) for f, calls, _ in jobs
            if not all((f / c.tag / "timeline.json").exists() for c in calls)
            for c in calls if (f / c.tag).exists()]
    if half:
        raise SystemExit(f"refusing to overwrite half-written groups: {half[:6]}")
    sem, state = asyncio.Semaphore(WIDTH[stage]), {"bad": 0, "stop": False}
    async with aiohttp.ClientSession() as http:
        async def one(folder, calls, where):
            async with sem:
                if state["stop"]:
                    return
                failed = await group(http, folder, calls, rec, where)
                if failed is None:
                    return
                write_log(out, rec)
                state["bad"] = state["bad"] + 1 if failed else 0
                state["stop"] |= state["bad"] >= 3
        await asyncio.gather(*(one(*j) for j in jobs))
    if state["stop"]:
        raise SystemExit("STOP three groups in a row had a call that failed; see the notes above")


def pair(folder: Path, name: str, cfg, clips: dict) -> list[Call]:
    """One call per model; cfg(model) -> the fields of the call."""
    return [call(f"{m}__{name}", {"model": m} | cfg(m), clips, folder) for m in MODELS]


# ------------------------------------------------------------------ stages
async def st_transcription(a) -> None:
    out, jobs = ROOT / "transcription", []
    rows = fleurs_clips(a.canary)
    for r in rows:
        clips = {"clip": dx.read_wav(BASE / "fleurs" / r["language"] / r["file"])}
        name = Path(r["file"]).stem
        cfg = {"stage": "transcription", "instructions": TRANSCRIBE, "language": r["language"], "clip_id": r["id"],
               "clip_file": r["file"], "reference": r["text"]}
        jobs.append((out / r["language"], pair(out / r["language"], name, lambda m: cfg, clips),
                     {"language": r["language"], "clip": r["file"]}))
    await run_groups("transcription", jobs, record("transcription", a, clips=len(rows)))


async def st_codes(a) -> None:
    out, jobs = ROOT / "codes", []
    numbers = codes()
    numbers = numbers[CODES_N:] if a.canary else numbers[:CODES_N]
    all_clips = tts_clips("codes", {c: (f"My order number is {spelled(c)}. Can you check its shipping status?",
                                        CODE_VOICES[i % len(CODE_VOICES)]) for i, c in enumerate(codes())})
    for c in numbers:
        def cfg(m, c=c):
            return {"stage": "codes", "code": c, "wording": "plain" if m == M2 else "token",
                    "instructions": ab.templated(ORDER_T, "plain" if m == M2 else "token"),
                    "function_result": {"status": "shipped", "eta": ETA},
                    "session": {"delegation": {"type": "responses", "responses": {
                        "model": ab.BACKEND, "instructions": ORDER_BACKEND, "tools": ORDER_TOOL,
                        "tool_choice": "auto"}}}}
        jobs.append((out, pair(out, c, cfg, {"clip": all_clips[c]}), {"code": c}))
    await run_groups("codes", jobs, record("codes", a, backend=ab.BACKEND, numbers=numbers))


async def st_switch(a) -> None:
    out, jobs = ROOT / "switch", []
    clips = tts_clips("switch", {"english": SWITCH_EN} | SWITCH_LANGS)
    langs = ["fr-FR"] if a.canary else list(SWITCH_LANGS)
    for rep in range(1, (1 if a.canary else SWITCH_REPS) + 1):
        for lang in langs:
            for voice in SWITCH_VOICES:
                cfg = {"stage": "switch", "instructions": SWITCH, "language": lang, "voice": voice, "rep": rep}
                folder = out / f"{lang}_{voice}"
                jobs.append((folder, pair(folder, f"r{rep}", lambda m: cfg,
                                          {"english": clips["english"], "other": clips[lang]}),
                             {"language": lang, "voice": voice, "rep": rep}))
    await run_groups("switch", jobs, record("switch", a, voices=SWITCH_VOICES))


async def st_instructions(a) -> None:
    out, jobs = ROOT / "instructions", []
    said = sorted({v[1] for v in INSTRUCTIONS.values()})
    clips = tts_clips("instructions", {f"caller_{i}": (t, dx.USER_VOICE) for i, t in enumerate(said)})
    for rep in range(1, (1 if a.canary else INSTRUCTION_REPS) + 1):
        for name, (text, caller, _) in INSTRUCTIONS.items():
            cfg = {"stage": "instructions", "instruction": name, "instructions": STORE + text, "caller": caller,
                   "rep": rep}
            jobs.append((out / name, pair(out / name, f"r{rep}", lambda m: cfg,
                                          {"clip": clips[f"caller_{said.index(caller)}"]}),
                         {"instruction": name, "rep": rep}))
    await run_groups("instructions", jobs, record("instructions", a))


async def st_delegation(a) -> None:
    out, jobs = ROOT / "delegation", []
    clips = tts_clips("delegation", {k: (v[1], dx.USER_VOICE) for k, v in REQUESTS.items()})
    names = ["availability", "greeting"] if a.canary else list(REQUESTS)
    for rep in range(1, (1 if a.canary else DELEGATION_REPS) + 1):
        for name in names:
            needs, caller, result = REQUESTS[name]
            calls = [call(f"{m}_{w}__r{rep}", {
                "stage": "delegation", "model": m, "wording": w, "request": name, "needs_backend": needs,
                "caller": caller, "rep": rep, "instructions": ab.templated(BOOKING_T, w), "client_result": result,
                "session": {"delegation": {"type": "client"}}}, {"clip": clips[name]}, out / name) for m, w in ARMS]
            jobs.append((out / name, calls, {"request": name, "rep": rep}))
    await run_groups("delegation", jobs, record("delegation", a, arms=["_".join(x) for x in ARMS]))


async def st_standby(a) -> None:
    out = ROOT / "standby"
    clips = tts_clips("standby", {k: dx.CLIPS[k] for k in ("q_puppy", "fun_fact")})
    calls = [call(f"{m}__{arm}", {"stage": "standby", "model": m, "arm": arm, "instructions": dx.INSTRUCTIONS,
                                  "may_fail": True, "session": fields}, clips, out)
             for m in MODELS for arm, fields in STANDBY_ARMS.items()]
    await run_groups("standby", [(out, calls, {})], record("standby", a, arms=STANDBY_ARMS))


STAGES = {"transcription": st_transcription, "codes": st_codes, "switch": st_switch,
          "instructions": st_instructions, "delegation": st_delegation, "standby": st_standby}


def st_plan() -> None:
    p = BASE / "plan.json"
    if p.exists():
        raise SystemExit(f"{p} exists: the plan is written once, before the calls")
    here = Path(__file__).resolve().parent
    BASE.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(PLAN | {"written_utc": it.utc(), "scripts_sha256": {n: sha256(here / n) for n in SCRIPTS}},
                            ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"CLAIMS_PLAN=WRITTEN {p}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["plan", "fetch", *STAGES])
    ap.add_argument("--canary", action="store_true")
    a = ap.parse_args()
    if a.stage == "plan":
        st_plan()
        raise SystemExit(0)
    if not (BASE / "plan.json").exists():
        raise SystemExit("No claims/plan.json: run python scripts/claims.py plan first, before any call")
    if a.stage == "fetch":
        st_fetch()
        raise SystemExit(0)
    if a.canary:
        ROOT = BASE / "canary"
    ROOT.mkdir(parents=True, exist_ok=True)
    if not gl.RESOURCE:
        raise SystemExit("Set GPTLIVE_ACCOUNT to the name of your Foundry resource (README, step 2)")
    gl.token()
    it.keep_awake(True)
    try:
        asyncio.run(STAGES[a.stage](a))
    finally:
        it.keep_awake(False)
    print(f"CLAIMS_STAGE=DONE {a.stage}" + (" canary" if a.canary else ""))
