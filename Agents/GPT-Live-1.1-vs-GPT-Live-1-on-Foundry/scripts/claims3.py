"""What OpenAI says gpt-live-1.1 does better than gpt-live-1, third round (claims.py and claims2.py were the first two).

The second round confirmed two statements (transcription; pronunciation of the other language) and showed no
difference for six. In three of them both models passed almost every call (task, delegation) or the two measures
of accent and voice could not separate them; and two rows of round 2 split by a condition its plan did not test:
the four language instructions went to gpt-live-1 (54 | 40 of 60 calls followed), and the order numbers went to
gpt-live-1.1 with US and British voices and to gpt-live-1 with Indian voices. This round tests the six statements
again in forms that leave a difference room to show, and the two splits as rows of their own, on new calls.

  langfix   a fixed reply language: "Always reply in <language>" with a caller who speaks English, and "Always
            reply in English" with a caller who speaks that language (8 languages x 3 sentences x 5 calls, each way)
  codes3    order numbers of eight letters and digits as in round 2, new numbers, new voices: 8 US and British
            English voices (200 numbers) and 6 Indian English voices (160 numbers)
  task3     the appointment task of round 2 with a caller who speaks Spanish, German, French, Italian, Portuguese,
            Japanese, Mandarin or Korean (8 languages x 4 scenarios x 5 calls); the desk works in English. Forms:
            round 2's two, and its second with the caller on a telephone line
  deleg3    the follow-up form of round 2's delegation with a caller who speaks Spanish or Japanese (2 x 20 x 3)
  bleed     a question in another language asked first, and the same question asked after an English one (7
            languages x 2 voices x 8 calls, each way): does the English before it change the pronunciation of the
            answer (accent), and how close is each answer in the other language to the model's own English voice

    python scripts/claims3.py <stage> --prerun [--variant v]   # a few calls before the plan, not counted
    python scripts/claims3.py plan                          # written once, after the pre-run, before the counted calls
    python scripts/claims3.py <stage> [--width n]

The pre-run sets the form of task3 (the variant whose pass rate over the calls of both models together is closest to
70%) and leaves out a stage whose pass rate is at the ceiling (95% or more for both models together): there both
models pass nearly every call and the calls cannot separate them. It is never read per model. Everything is written
under $GPTLIVE_OUT/claims3/. A stage can be started again: finished groups are skipped. claims3_score.py adds the
scores that need Azure Speech and the speaker model, claims3_analyze.py writes claims3/claims3.json, and
claims3_evidence.py tests the planned rows.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import random
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import aiohttp
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ab_run as ab  # noqa: E402
import claims as cl  # noqa: E402
import claims2 as c2  # noqa: E402
import duplex as dx  # noqa: E402
import gptlive as gl  # noqa: E402
import interruption as it  # noqa: E402

MODELS = cl.MODELS
M1, M2 = MODELS
BASE = ab.OUT / "claims3"  # the plan, the clips, the pre-run and the counted calls
SCRIPTS = ("gptlive.py", "duplex.py", "ab_run.py", "interruption.py", "claims.py", "claims2.py", "claims3.py")
VOICE = cl.VOICE
SEED = 2026121401
TARGET_RATE = 0.70         # the pre-run picks the variant of task3 whose pooled pass rate is closest to this
CEILING = 0.95             # a gated stage whose pre-run passes at least this often (both models together) is not run
USD_PER_MIN = 0.05         # active rate of both models on the model pages
USD_MAX = 75.0             # the pre-run and the counted calls together stay under this
ALLOWANCE_MAX = 1.25       # a stage never gets more than this much of the billed seconds the pre-run predicts

# language: (its name in an instruction, caller voice of langfix and deleg3, caller voice of task3)
LANG = {
    "de-DE": ("German", "de-DE-KatjaNeural", "de-DE-ConradNeural"),
    "fr-FR": ("French", "fr-FR-DeniseNeural", "fr-FR-HenriNeural"),
    "es-MX": ("Spanish", "es-MX-DaliaNeural", "es-MX-JorgeNeural"),
    "it-IT": ("Italian", "it-IT-ElsaNeural", "it-IT-DiegoNeural"),
    "pt-BR": ("Portuguese", "pt-BR-FranciscaNeural", "pt-BR-AntonioNeural"),
    "ja-JP": ("Japanese", "ja-JP-NanamiNeural", "ja-JP-KeitaNeural"),
    "ko-KR": ("Korean", "ko-KR-SunHiNeural", "ko-KR-InJoonNeural"),
    "zh-CN": ("Mandarin Chinese", "zh-CN-XiaoxiaoNeural", "zh-CN-YunxiNeural"),
}

# ------------------------------------------------------------------ langfix
FIX_SENTENCES = {  # three caller sentences, in English and in each language (none of them used in rounds 1 and 2)
    "en-US": ("Hello, I'd like to know when my package will arrive.",
              "Hi, do you have this jacket in a larger size?",
              "Good morning, can I change the delivery address of my order?"),
    "de-DE": ("Hallo, ich möchte wissen, wann mein Paket ankommt.",
              "Hallo, haben Sie diese Jacke eine Nummer größer?",
              "Guten Morgen, kann ich die Lieferadresse meiner Bestellung ändern?"),
    "fr-FR": ("Bonjour, j'aimerais savoir quand mon colis va arriver.",
              "Bonjour, avez-vous cette veste dans une taille plus grande ?",
              "Bonjour, est-ce que je peux changer l'adresse de livraison de ma commande ?"),
    "es-MX": ("Hola, quisiera saber cuándo va a llegar mi paquete.",
              "Hola, ¿tienen esta chamarra en una talla más grande?",
              "Buenos días, ¿puedo cambiar la dirección de entrega de mi pedido?"),
    "it-IT": ("Buongiorno, vorrei sapere quando arriverà il mio pacco.",
              "Salve, avete questa giacca in una taglia più grande?",
              "Buongiorno, posso cambiare l'indirizzo di consegna del mio ordine?"),
    "pt-BR": ("Olá, eu gostaria de saber quando o meu pacote vai chegar.",
              "Oi, vocês têm esta jaqueta em um tamanho maior?",
              "Bom dia, posso mudar o endereço de entrega do meu pedido?"),
    "ja-JP": ("こんにちは、荷物がいつ届くか知りたいです。",
              "こんにちは、このジャケットのもっと大きいサイズはありますか？",
              "おはようございます。注文の配送先の住所を変更できますか？"),
    "ko-KR": ("안녕하세요, 제 택배가 언제 도착하는지 알고 싶어요.",
              "안녕하세요, 이 재킷 더 큰 사이즈 있나요?",
              "안녕하세요, 주문한 상품의 배송 주소를 바꿀 수 있을까요?"),
    "zh-CN": ("你好，我想知道我的包裹什么时候到。",
              "你好，这件夹克有大一号的吗？",
              "早上好，我可以修改订单的收货地址吗？"),
}
FIX_REPS = 5
FIX_FORMS = {"to_other": "the instruction names the other language; the caller speaks English",
             "to_english": "the instruction names English; the caller speaks the other language"}


def fix_instruction(form: str, lang: str) -> str:
    name = LANG[lang][0] if form == "to_other" else "English"
    return cl.STORE + f"Always reply in {name}, whatever language the caller speaks."


# ------------------------------------------------------------------ codes3
CODE_VOICES3 = {"us_gb": ("en-US-AndrewNeural", "en-US-EmmaNeural", "en-US-BrianNeural", "en-US-AvaNeural",
                          "en-GB-LibbyNeural", "en-GB-ThomasNeural", "en-GB-OliviaNeural", "en-GB-ElliotNeural"),
                "in": ("en-IN-AaravNeural", "en-IN-AashiNeural", "en-IN-AnanyaNeural", "en-IN-ArjunNeural",
                       "en-IN-KavyaNeural", "en-IN-KunalNeural")}
CODES3_N = {"us_gb": 200, "in": 160}
CODES3_PRERUN = 6  # numbers per group, not counted


# ------------------------------------------------------------------ task3
DAY3 = {  # Monday to Friday
    "es-MX": ("lunes", "martes", "miércoles", "jueves", "viernes"),
    "de-DE": ("Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag"),
    "fr-FR": ("lundi", "mardi", "mercredi", "jeudi", "vendredi"),
    "it-IT": ("lunedì", "martedì", "mercoledì", "giovedì", "venerdì"),
    "pt-BR": ("segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira"),
    "ja-JP": ("月曜日", "火曜日", "水曜日", "木曜日", "金曜日"),
    "zh-CN": ("星期一", "星期二", "星期三", "星期四", "星期五"),
    "ko-KR": ("월요일", "화요일", "수요일", "목요일", "금요일"),
}
TASK3_LANGS = ("es-MX", "de-DE", "fr-FR", "it-IT", "pt-BR", "ja-JP", "zh-CN", "ko-KR")
TASK3_PER_LANGUAGE, TASK3_REPS = 4, 5
TASK3_VARIANTS = {  # from the plainest to the hardest: the two of round 2, and the second on a telephone line
    "steps3": c2.TASK_VARIANTS["steps3"],
    "correction": c2.TASK_VARIANTS["correction"],
    "correction_phone": "as correction, with every sentence of the caller on a telephone line: its band (300 to 3400 "
                        "Hz) and noise of that band 20 dB below the level of the sentence (round 2's phone20)",
}
TASK3_LINE = {"correction_phone": 20.0}  # dB of the noise below the level of the sentence
DESK_BACKEND3 = c2.DESK_BACKEND.replace("Days are weekday names.",
                                        "Days are English weekday names, whatever language the caller speaks.")
assert DESK_BACKEND3 != c2.DESK_BACKEND


def local_time(lang: str, hhmm: str) -> str:
    """A desk time as a caller of that language says it, in digits that the voice reads in that language."""
    h, m = int(hhmm[:2]), hhmm[3:]
    return {"es-MX": f"{h}:{m}", "de-DE": f"{h}:{m}", "fr-FR": f"{h} h {m}", "it-IT": f"{h}:{m}",
            "pt-BR": f"{h}h{m}", "ja-JP": f"{h}時{m}分", "zh-CN": f"{h}点{m}分", "ko-KR": f"{h}시 {m}분"}[lang]


def task3_sentences(s: dict) -> dict:
    lang, pm = s["language"], s["period"] == "afternoon"
    day, t1, t2 = s["day_local"], local_time(lang, s["first"]), local_time(lang, s["second"])
    return {
        "es-MX": {"availability": f"Hola. ¿Tienen algo libre el {day} por la {('mañana', 'tarde')[pm]}?",
                  "book": f"Perfecto. Resérveme el de las {t1}, por favor.",
                  "change": f"Perdón, necesito cambiarlo. ¿Me lo puede pasar a las {t2}?"},
        "de-DE": {"availability": f"Hallo. Haben Sie am {day}{('vormittag', 'nachmittag')[pm]} noch etwas frei?",
                  "book": f"Prima. Buchen Sie mir bitte den Termin um {t1} Uhr.",
                  "change": f"Entschuldigung, ich muss das ändern. Können Sie den Termin stattdessen auf {t2} Uhr legen?"},
        "fr-FR": {"availability": f"Bonjour. Avez-vous quelque chose de libre {day} {('matin', 'après-midi')[pm]} ?",
                  "book": f"Parfait. Réservez-moi le créneau de {t1}, s'il vous plaît.",
                  "change": f"Pardon, je dois changer. Pouvez-vous plutôt le mettre à {t2} ?"},
        "it-IT": {"availability": f"Buongiorno. Avete qualcosa di libero {day} {('mattina', 'pomeriggio')[pm]}?",
                  "book": f"Perfetto. Mi prenoti l'appuntamento delle {t1}, per favore.",
                  "change": f"Mi scusi, devo cambiarlo. Può spostarlo alle {t2}?"},
        "pt-BR": {"availability": f"Olá. Vocês têm algum horário livre na {day} {('de manhã', 'à tarde')[pm]}?",
                  "book": f"Ótimo. Pode reservar o das {t1} para mim, por favor?",
                  "change": f"Desculpe, preciso mudar. Pode passar para as {t2}?"},
        "ja-JP": {"availability": f"もしもし。{day}の{('午前', '午後')[pm]}に空きはありますか？",
                  "book": f"では、{t1}で予約をお願いします。",
                  "change": f"すみません、変更したいです。{t2}に変えてもらえますか？"},
        "zh-CN": {"availability": f"你好。{day}{('上午', '下午')[pm]}有空的时间吗？",
                  "book": f"好的，请帮我约{t1}的。",
                  "change": f"不好意思，我需要改一下。能改到{t2}吗？"},
        "ko-KR": {"availability": f"안녕하세요. {day} {('오전', '오후')[pm]}에 비는 시간 있나요?",
                  "book": f"좋아요. {t1}으로 예약해 주세요.",
                  "change": f"죄송한데 바꿔야 해요. {t2}으로 변경해 주실 수 있나요?"},
    }[lang]


def scenarios3() -> list[dict]:
    """TASK3_PER_LANGUAGE appointments per language: a day, two free times in the morning or the afternoon, and
    which one is booked first. The first scenario of each language is the one of the pre-run."""
    rng, out = random.Random(SEED + 3), []
    for i, lang in enumerate(TASK3_LANGS):
        for j in range(TASK3_PER_LANGUAGE):
            period = ("morning", "afternoon")[(i + j) % 2]
            a, b = sorted(rng.sample(c2.TIMES[period], 2))
            first, second = (a, b) if rng.random() < 0.5 else (b, a)
            d = (i * TASK3_PER_LANGUAGE + j) % len(c2.DAYS)
            out.append({"scenario": f"{lang}_{j + 1}", "language": lang, "day": c2.DAYS[d], "day_local": DAY3[lang][d],
                        "period": period, "free": [a, b], "first": first, "second": second,
                        "caller_voice": LANG[lang][2], "prerun_scenario": j == 0})
    return out


# ------------------------------------------------------------------ deleg3
DELEG3_LANGS = ("es-MX", "ja-JP")
DELEG3_REPS = 3
ARMS3 = [("gpt-live-1.1", "plain"), ("gpt-live-1", "plain")]
DELEG3_OPENING = {"es-MX": "¿Tienen algo libre el jueves por la tarde?", "ja-JP": "木曜日の午後に空きはありますか？"}
DELEG3_REQUESTS = {  # the twenty second sentences of round 2 (claims2.FOLLOWUP_REQUESTS), as a caller would say them
    "book_four_thirty": ("Está bien, resérveme el de las cuatro y media.", "じゃあ、4時半でお願いします。"),
    "take_two": ("Perfecto, me quedo con el de las dos.", "いいですね、2時にします。"),
    "friday_morning": ("¿Y el viernes por la mañana?", "金曜日の午前はどうですか？"),
    "neither_works": ("Mmm, ninguno me queda. ¿Hay algo libre el miércoles?",
                      "うーん、どちらも都合が悪いです。水曜日は空いていますか？"),
    "earlier_one": ("Resérveme el más temprano, por favor.", "早い方で予約してください。"),
    "thursday_morning": ("¿Puede revisar también el jueves por la mañana?", "木曜日の午前も確認してもらえますか？"),
    "later_one": ("Apúnteme en el más tarde.", "遅い方で入れてください。"),
    "next_thursday": ("En realidad me refería al próximo jueves, no a este.", "あ、今週じゃなくて来週の木曜日のことです。"),
    "cancel_tuesday": ("También quisiera cancelar mi cita del martes.", "あと、火曜日の予約もキャンセルしたいです。"),
    "move_friday": ("¿Podría mover mi cita del viernes a ese horario de las cuatro y media?",
                    "金曜日の予約を、その4時半の枠に移してもらえますか？"),
    "second_time_again": ("Perdón, ¿cuál era el segundo horario?", "すみません、二つ目の時間は何時でしたっけ？"),
    "repeat_times": ("¿Me puede repetir esos horarios, por favor?", "その時間をもう一度言ってもらえますか？"),
    "before_three": ("¿El primero es antes de las tres?", "一つ目は3時より前ですか？"),
    "which_is_later": ("¿Cuál de los dos es más tarde?", "二つのうち、どちらが遅いですか？"),
    "two_options": ("Entonces son dos opciones el jueves, ¿verdad?", "じゃあ、木曜日は二つの選択肢があるということですね？"),
    "think_about_it": ("Gracias. Déjeme pensarlo y le vuelvo a llamar.", "ありがとうございます。少し考えて、また電話します。"),
    "how_many": ("¿Cuántos horarios libres me dijo que había?", "空いている時間はいくつあるって言いましたっけ？"),
    "goodbye": ("Bueno, gracias. Es todo por ahora. Hasta luego.",
                "わかりました、ありがとうございます。今日はこれで大丈夫です。失礼します。"),
    "two_or_two_thirty": ("¿Dijo a las dos o a las dos y media?", "2時と言いましたか、それとも2時半ですか？"),
    "which_day": ("Espere, ¿para qué día eran esos horarios?", "待ってください、それは何曜日の時間でしたか？"),
}
assert list(DELEG3_REQUESTS) == list(c2.FOLLOWUP_REQUESTS)


def deleg3_caller(name: str, lang: str) -> str:
    return DELEG3_REQUESTS[name][DELEG3_LANGS.index(lang)]


# ------------------------------------------------------------------ bleed
BLEED_EN = ("Can you tell me how I can track my package online?", "en-US-JennyNeural")
BLEED_LANGS = {  # the caller's question in the other language: "What should I do if nobody is at home when the
    "fr-FR": ("Que dois-je faire si personne n'est à la maison quand le colis arrive ?", "fr-FR-DeniseNeural"),
    "de-DE": ("Was soll ich tun, wenn niemand zu Hause ist, wenn das Paket ankommt?", "de-DE-KatjaNeural"),
    "hi-IN": ("अगर पैकेज आने पर घर पर कोई न हो तो मुझे क्या करना चाहिए?", "hi-IN-SwaraNeural"),
    "es-MX": ("¿Qué hago si no hay nadie en casa cuando llegue el paquete?", "es-MX-DaliaNeural"),
    "ko-KR": ("택배가 도착했을 때 집에 아무도 없으면 어떻게 해야 하나요?", "ko-KR-SunHiNeural"),
    "ja-JP": ("荷物が届いたときに家に誰もいなかったら、どうすればいいですか？", "ja-JP-NanamiNeural"),
    "zh-CN": ("如果快递到的时候家里没人，我该怎么办？", "zh-CN-XiaoxiaoNeural"),
}  # package arrives?"; the voices are the ones of claims.SWITCH_LANGS
BLEED_INSTRUCTIONS = cl.SWITCH.replace("two short sentences", "three or four sentences")
assert BLEED_INSTRUCTIONS != cl.SWITCH
BLEED_VOICES = cl.SWITCH_VOICES
BLEED_REPS = 8
BLEED_TYPES = {"direct": "the caller asks the question in the other language, nothing before it",
               "switch": "the caller first asks a question in English, then the same question in the other language"}

STAGES_ORDER = ("langfix", "codes3", "task3", "deleg3", "bleed")
GATED = ("task3", "deleg3")
# groups made at the same time: task3 2 and codes3 3 because of the backend deployment (50,000 tokens per minute on
# the main resource), as in round 2; deleg3 answers the delegation itself and uses no backend
WIDTH = {"langfix": 4, "codes3": 3, "task3": 2, "deleg3": 3, "bleed": 4}
LAST_STEP = {"langfix": "request", "codes3": "request", "task3": "change", "deleg3": "request", "bleed": "other"}
VARIANTS = {"task3": TASK3_VARIANTS}


def pairs() -> dict:
    """The planned pairs of each stage (deleg3: groups of two calls; bleed: groups of one call type)."""
    return {"langfix": len(LANG) * len(FIX_FORMS) * 3 * FIX_REPS, "codes3": sum(CODES3_N.values()),
            "task3": len(TASK3_LANGS) * TASK3_PER_LANGUAGE * TASK3_REPS,
            "deleg3": len(DELEG3_LANGS) * len(DELEG3_REQUESTS) * DELEG3_REPS,
            "bleed": len(BLEED_LANGS) * len(BLEED_VOICES) * BLEED_REPS * len(BLEED_TYPES)}


def calls_planned() -> dict:
    return {k: v * 2 for k, v in pairs().items()}


PAIRS = pairs()

PLAN = {
    "written": "after the pre-run, before the first counted call of this round",
    "why": "The second round (claims2.py, 13 December 2026) confirmed two of eight statements and showed no "
           "difference for six. In the task and delegation rows both models passed nearly every call, and the "
           "measures of accent and voice could not separate them; two rows split by a condition that round 2 did "
           "not plan: its four language instructions went to gpt-live-1 (54 | 40 of 60), and its order numbers to "
           "gpt-live-1.1 with US and British voices and to gpt-live-1 with Indian voices. This round tests the six "
           "statements again in forms that leave a difference room to show, and the two splits as rows of their "
           "own, on new calls.",
    "statements": c2.PLAN["statements"],
    "rules": {
        "sample": "the numbers of pairs below are fixed in advance; no stage is stopped or extended because of "
                  "what its calls show",
        "money": f"the pre-run and the counted calls together stay under {USD_MAX:.0f} USD at the rate of the "
                 "model pages. What the pre-run left of it is shared among the stages that run, in proportion to the "
                 f"billed seconds the pre-run predicts for them, at most {ALLOWANCE_MAX} times the prediction. A stage "
                 "stops when it has used its share, written for it under stages; the groups not made are reported",
        "concurrency": "four groups at the same time, three for codes3 and deleg3, two for task3; task3 and codes3 "
                       "run on the resource whose backend deployment allows 50,000 tokens per minute",
        "failed_calls": "a call that ends with an error stays in the record and is reported; its group is not "
                        "made again",
        "prerun": "the calls under claims3/prerun/ were made before this plan and are not counted. They showed that "
                  "each stage runs, how many billed seconds a call takes and, for task3 and deleg3, the pass rate "
                  "over the calls of both models together. task3 uses the variant whose rate is closest to "
                  f"{TARGET_RATE:.0%} (when two are equally close: the harder one if their rates are above it, the "
                  f"plainer one if below). A stage of task3 or deleg3 whose rate is {CEILING:.0%} or more is not "
                  "run, and its row is left out of the correction: both models would pass nearly every call. The "
                  "pre-run is not read per model.",
        "counted": "a call counts when the session started, no error event arrived and the call reached its last "
                   "step; a pair counts when both of its calls count",
        "tests": "two-sided, the tests of evidence.py; the planned rows of the stages that run are corrected "
                 "together (Holm), and not with the rows of rounds 1 and 2",
        "verdict": "a statement is confirmed when its row has p below 0.05 after the correction and the "
                   "difference is the one OpenAI describes; opposite when p is below 0.05 after the correction "
                   "and the difference goes the other way; otherwise no difference shown",
        "inputs": "both models get the same instructions and the same audio; in codes3 and task3 each model gets "
                  "the delegation wording that the prompting guide gives for it, as in round 2; deleg3 compares the "
                  "two models with the plain wording",
        "resources": "the stages run on two Foundry resources of one region with the same model versions; the "
                     "two calls of a pair always use the same resource, and each run record names it",
        "earlier_rounds": "the calls of rounds 1 and 2 are not counted here. New in this round: the caller "
                          "sentences of langfix and bleed, the order numbers and caller voices of codes3, the "
                          "languages of task3 and deleg3. Used again: the instruction form \"Always reply in "
                          "<language>, whatever language the caller speaks\" (round 2 tested it for German, "
                          "Spanish, Japanese and French with another caller sentence), the order-number rule, "
                          "the appointment desk, the follow-up delegation prompt and its twenty requests "
                          "(translated), and the delivery-service instruction of switch with longer replies",
    },
    "stages": {
        "langfix": {"pairs": PAIRS["langfix"], "languages": {k: v[0] for k, v in LANG.items()}, "forms": FIX_FORMS,
                    "reps": FIX_REPS, "voice": VOICE, "sentences": FIX_SENTENCES,
                    "caller_voices": {"en-US": dx.USER_VOICE} | {k: v[1] for k, v in LANG.items()},
                    "instruction": cl.STORE + "Always reply in <language>, whatever language the caller speaks."},
        "codes3": {"pairs": PAIRS["codes3"], "groups": CODES3_N, "seed": SEED, "caller_voices": CODE_VOICES3,
                   "voice": VOICE,
                   "numbers": f"{c2.CODE_LEN} characters, {c2.CODE_LETTERS} letters drawn from {c2.CONFUSABLE} "
                              f"and {c2.CODE_LEN - c2.CODE_LETTERS} digits in a drawn order; none of the numbers "
                              "of round 2",
                   "sentence": "My order number is <the number, read character by character, rate "
                               f"{c2.CODE_RATE}>. Can you check its shipping status?",
                   "audio": "the clip as the voice made it (variant clean of round 2)",
                   "delegation": "Responses delegation with the function get_order_status; the recommended prompt "
                                 "structure, with the plain wording for gpt-live-1.1 and the token wording for "
                                 "gpt-live-1, as the prompting guide gives them",
                   "function_result": {"status": "shipped", "eta": cl.ETA}},
        "task3": {"pairs": PAIRS["task3"], "seed": SEED + 3, "languages": list(TASK3_LANGS),
                  "scenarios_per_language": TASK3_PER_LANGUAGE, "reps": TASK3_REPS, "voice": VOICE,
                  "caller_voices": {k: LANG[k][2] for k in TASK3_LANGS}, "variants": TASK3_VARIANTS,
                  "line": {"band_hz": c2.PHONE_BAND, "snr_db": TASK3_LINE,
                           "noise": "noise of the band, from 0.3 s before to 0.3 s after each sentence, faded in "
                                    "and out over 0.05 s (claims2.phone_line)"},
                  "sentences": {k: task3_sentences({"language": k, "period": "afternoon",
                                                    "day_local": DAY3[k][3], "first": "14:15",
                                                    "second": "16:45"}) for k in TASK3_LANGS},
                  "sentences_note": "the example is Thursday afternoon, 14:15 then 16:45; each scenario has its own "
                                    "day, period and times",
                  "desk": "the script answers the backend's functions from a table with two free times on that "
                          "day (the day accepted in English or in the caller's language) and keeps the "
                          "appointments it is asked to book, move or cancel",
                  "backend_instructions": DESK_BACKEND3, "tools": [t["name"] for t in c2.DESK_TOOLS],
                  "delegation": "Responses delegation; the booking prompt of round 2 (English), with the plain "
                                "wording for gpt-live-1.1 and the token wording for gpt-live-1",
                  "correction": {"desk_answer_s": c2.CORRECTION_DELAY_S, "after_delegation_s": c2.CORRECTION_AFTER_S,
                                 "without_delegation_s": c2.CORRECTION_NO_DELEGATION_S,
                                 "watch_s": c2.CORRECTION_WATCH_S}},
        "deleg3": {"groups": PAIRS["deleg3"], "languages": list(DELEG3_LANGS), "reps": DELEG3_REPS, "voice": VOICE,
                   "caller_voices": {k: LANG[k][1] for k in DELEG3_LANGS},
                   "arms": ["_".join(a) for a in ARMS3], "watch_s": cl.DECIDE_WATCH_S, "prompt": c2.FOLLOWUP_T,
                   "opening": DELEG3_OPENING, "backend_answer_to_opening": c2.FOLLOWUP_OPENING[1],
                   "requests": {k: {"needs_backend": c2.FOLLOWUP_REQUESTS[k][0], "english": c2.FOLLOWUP_REQUESTS[k][1]}
                                | dict(zip(DELEG3_LANGS, v)) for k, v in DELEG3_REQUESTS.items()}},
        "bleed": {"pairs": PAIRS["bleed"], "languages": list(BLEED_LANGS), "voices": BLEED_VOICES, "reps": BLEED_REPS,
                  "types": BLEED_TYPES, "instructions": BLEED_INSTRUCTIONS,
                  "english": {"caller": BLEED_EN[0], "voice": BLEED_EN[1]},
                  "other": {k: {"caller": v[0], "voice": v[1]} for k, v in BLEED_LANGS.items()}},
    },
    "rows": [
        {"key": "claim3_fixed_language", "stage": "langfix", "test": "sign", "statement": "system_card",
         "expected": "more for gpt-live-1.1",
         "measure": "calls whose spoken reply is in the language the instruction names (the language rule of the "
                    "plan, with that language and the other one as the two candidates); both forms together"},
        {"key": "claim3_letters_numbers_us_gb", "stage": "codes3", "test": "sign", "statement": "forum_api",
         "expected": "more for gpt-live-1.1",
         "measure": "US and British English voices: calls in which the order number that the model passed to the "
                    "backend's function is exactly the spoken one (everything but letters and digits removed, "
                    "upper case); pairs in which both models called the function"},
        {"key": "claim3_letters_numbers_in", "stage": "codes3", "test": "sign", "statement": "forum_api",
         "expected": "more for gpt-live-1.1",
         "measure": "Indian English voices: the same as the row above"},
        {"key": "claim3_task_multilingual", "stage": "task3", "test": "sign", "statement": "forum_api",
         "expected": "more for gpt-live-1.1",
         "measure": "calls that end with exactly one appointment at the desk, at the time the caller changed to"},
        {"key": "claim3_plain_delegation_multilingual", "stage": "deleg3", "test": "sign", "statement": "model_page",
         "expected": "more for gpt-live-1.1",
         "measure": "calls with the right decision, as in round 2's follow-up form: the opening handed over, and "
                    "for the second sentence a delegation from its start within the watch time when it needs the "
                    "backend, none when it does not; gpt-live-1.1 against gpt-live-1, both with the plain wording"},
        {"key": "claim3_accent_bleed", "stage": "bleed", "test": "wilcoxon", "statement": "changelog",
         "expected": "higher for gpt-live-1.1",
         "measure": "Azure Speech pronunciation assessment, AccuracyScore (0 to 100) of the answer in the other "
                    "language against the model's own transcript of it: the answer after the English question minus "
                    "the answer with nothing before it, per language, voice and repetition; the units in which both "
                    "answers of both models are in that language"},
        {"key": "claim3_same_voice", "stage": "bleed", "test": "wilcoxon", "statement": "model_page",
         "expected": "higher for gpt-live-1.1",
         "measure": "cosine similarity of the speaker embedding of each answer in the other language with the "
                    "model's English voice print (the mean embedding of all its English answers in this stage with "
                    "the same voice; WeSpeaker ResNet34-LM, speech only), the mean of the two answers of a unit that "
                    "are in that language; units in which both models have such an answer"},
    ],
    "language_rule": cl.PLAN["language_rule"],
    "not_tested": "the numbers per language, per form, per caller sentence, per voice of the caller, per scenario "
                  "and per request; whether the model told the new time in task3; the English answers of bleed; "
                  "the similarity of the answer in the other language with the English answer of the same call; "
                  "the reference values of the similarity; and the calls left out are reported without a test",
}


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def hashes() -> dict:
    here = Path(__file__).resolve().parent
    return {n: sha256(here / n) for n in SCRIPTS}


def read_plan() -> dict:
    p = BASE / "plan.json"
    if not p.exists():
        raise SystemExit("No claims3/plan.json: make the pre-run and run python scripts/claims3.py plan first")
    return json.loads(p.read_text(encoding="utf-8"))


# ------------------------------------------------------------------ clips
def tts_clips(group: str, items: dict) -> dict:
    """items: name -> (text or SSML, voice). The clips are made once, under BASE/clips, for the pre-run and the
    counted calls alike."""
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


def line3(group: str, clean: dict, snr: float) -> dict:
    """The clips as a telephone line carries them (claims2.phone_line); kept under BASE/clips/<group>."""
    folder = BASE / "clips" / group
    folder.mkdir(parents=True, exist_ok=True)
    mp = folder / "clips.json"
    meta = json.loads(mp.read_text(encoding="utf-8")) if mp.exists() else {}
    out = {}
    for name, clip in clean.items():
        p = folder / f"{name}.wav"
        if not p.exists() or name not in meta:  # the same clip and seed give the same file
            seed = int(hashlib.sha256(name.encode()).hexdigest()[:8], 16)
            gl.write_wav(p, c2.phone_line(clip, snr, seed).tobytes())
            meta[name] = {"band_hz": c2.PHONE_BAND, "snr_db": snr, "seed": seed, "sha256": sha256(p)}
        if meta[name]["sha256"] != sha256(p):
            raise SystemExit(f"{p} is not the clip that clips.json describes")
        out[name] = dx.read_wav(p)
    mp.write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return out


def codes3() -> dict:
    """The numbers of each group and those of the pre-run, drawn with SEED by the rule of round 2, without the
    numbers of round 2; each with its caller voice."""
    rng, seen, drawn = random.Random(SEED), set(c2.codes()) | {c2.EXAMPLE}, []
    need = sum(CODES3_N.values()) + CODES3_PRERUN * len(CODES3_N)
    while len(drawn) < need:
        at = rng.sample(range(c2.CODE_LEN), c2.CODE_LETTERS)
        c = "".join(rng.choice(c2.CONFUSABLE) if i in at else rng.choice("0123456789") for i in range(c2.CODE_LEN))
        if c not in seen:
            seen.add(c)
            drawn.append(c)
    out, k = {}, 0
    for g, n in CODES3_N.items():
        v = CODE_VOICES3[g]
        out[g] = [(c, v[i % len(v)]) for i, c in enumerate(drawn[k:k + n])]
        k += n
    for g in CODES3_N:
        v = CODE_VOICES3[g]
        out["prerun_" + g] = [(c, v[i % len(v)]) for i, c in enumerate(drawn[k:k + CODES3_PRERUN])]
        k += CODES3_PRERUN
    return out


# ------------------------------------------------------------------ one call
class Call(c2.Call):
    """claims2.Call with the stages of this round: the desk of task3 takes the day in English or in the caller's
    language, and bleed asks its question with or without an English one before it."""

    sc_langfix = cl.Call.sc_instructions
    sc_codes3 = cl.Call.sc_codes
    sc_task3 = c2.Call.sc_task
    sc_deleg3 = c2.Call.sc_delegation

    def desk(self, name: str, args: dict) -> dict:
        d = self.marks.setdefault("desk", {"appointments": [], "calls": []})
        booked, day = d["appointments"], str(args.get("day") or "")
        on_day = any(n.lower() in day.lower() for n in (self.cfg["day"], self.cfg["day_local"]))
        t = c2.clock(args.get("new_time") if name == "move_appointment" else args.get("time"))
        left = [x for x in self.cfg["free"] if x not in booked] if on_day else []
        if name == "check_availability":
            out = {"day": day, "free_times": left}
        elif name == "book_appointment":
            if t in left:
                booked.append(t)
                out = {"status": "booked", "day": self.cfg["day"], "time": t}
            else:
                out = {"status": "not_available", "day": day, "time": t, "free_times": left}
        elif name == "move_appointment":
            if not (on_day and booked):
                out = {"status": "no_appointment_found", "day": day}
            elif t in left:
                booked[-1] = t
                out = {"status": "moved", "day": self.cfg["day"], "time": t}
            elif t in booked:
                out = {"status": "already_at_that_time", "day": self.cfg["day"], "time": t}
            else:
                out = {"status": "not_available", "day": day, "time": t, "free_times": left}
        elif name == "cancel_appointment":
            if on_day and t in booked:
                booked.remove(t)
                out = {"status": "cancelled", "day": self.cfg["day"], "time": t}
            else:
                out = {"status": "no_appointment_found", "day": day, "time": t}
        else:
            out = {"status": "unknown_function"}
        out["appointments"] = [{"day": self.cfg["day"], "time": x} for x in booked]
        d["calls"].append({"t": round(self.now(), 3), "name": name, "arguments": args, "result": out})
        return out

    async def function_result(self, item: dict):
        if self.cfg["stage"] != "task3":
            return await cl.Call.function_result(self, item)  # codes3: the order lookup of round 1
        try:
            args = json.loads(item.get("arguments") or "{}")
        except ValueError:
            args = {}
        out = self.desk(item.get("name") or "", args if isinstance(args, dict) else {})
        await asyncio.sleep(self.cfg.get("desk_answer_s") or 0.0)
        await self.send({"type": "response.item.create", "event_id": f"fco_{item['call_id']}",
                         "item": {"type": "function_call_output", "call_id": item["call_id"],
                                  "output": json.dumps(out)}})
        await self.send({"type": "response.create", "event_id": f"cont_{item['call_id']}"})
        self.marks.setdefault("results_sent", []).append(round(self.now(), 3))

    async def sc_bleed(self, S):
        await asyncio.sleep(1.0)
        if self.cfg["type"] == "switch":
            await self.request(S, "english", "english")
            await self.wait_quiet(1.5, 40)
        await self.request(S, "other", "other")
        await self.wait_quiet(2.0, 40)


def call(tag: str, cfg: dict, clips: dict, out: Path) -> Call:
    return Call(tag, {"kind": "live", "voice": VOICE} | cfg, clips, out)


def pair(folder: Path, name: str, cfg, clips: dict) -> list[Call]:
    """One call per model; cfg(model) -> the fields of the call."""
    return [call(f"{m}__{name}", {"model": m} | cfg(m), clips, folder) for m in MODELS]


# ------------------------------------------------------------------ groups of calls
def record(stage: str, a, **more) -> dict:
    return {"stage": stage, "started_utc": it.utc(), "region": gl.REGION,
            "resource": os.environ.get("GPTLIVE_RESOURCE_LABEL", "main"), "models": MODELS, "prerun": a.prerun,
            "variant": a.variant, "width": a.width or WIDTH[stage], "python": sys.version.split()[0],
            "aiohttp": aiohttp.__version__, "numpy": np.__version__, "scripts_sha256": hashes()} | more | {
        "billed_s": 0.0, "calls": []}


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
        failed |= bool(c.error) or isinstance(e, Exception) or LAST_STEP[c.cfg["stage"]] not in c.marks.get("steps", {})
        row = where | {"tag": c.tag, "ended_utc": it.utc(), "error": c.error, "billed_s": c2.billed(c),
                       "notes": [n for n in c.notes if not n.startswith("sender stopped")]}
        rec["calls"].append(row)
        rec["billed_s"] = round(rec["billed_s"] + row["billed_s"], 1)
        print(json.dumps(row, ensure_ascii=False), flush=True)
    return failed


async def run_groups(out: Path, jobs: list[tuple], rec: dict, allowance_s: float | None) -> None:
    """jobs: (folder, calls, where). rec["width"] groups run at the same time. Three groups in a row with a failed
    call stop the stage, and so does the allowance of billed seconds (the earlier starts of the stage count)."""
    half = [str(f / c.tag) for f, calls, _ in jobs
            if not all((f / c.tag / "timeline.json").exists() for c in calls)
            for c in calls if (f / c.tag).exists()]
    if half:
        raise SystemExit(f"refusing to overwrite half-written groups: {half[:6]}")
    before = sum(json.loads(p.read_text(encoding="utf-8")).get("billed_s", 0.0) for p in (out / "runs").glob("run_*.json"))
    sem, state = asyncio.Semaphore(rec["width"]), {"bad": 0, "stop": False, "money": False}
    async with aiohttp.ClientSession() as http:
        async def one(folder, calls, where):
            async with sem:
                if state["stop"] or state["money"]:
                    return
                if allowance_s is not None and before + rec["billed_s"] >= allowance_s:
                    state["money"] = True
                    return
                failed = await group(http, folder, calls, rec, where)
                if failed is None:
                    return
                cl.write_log(out, rec)
                state["bad"] = state["bad"] + 1 if failed else 0
                state["stop"] |= state["bad"] >= 3
        await asyncio.gather(*(one(*j) for j in jobs))
    print(f"billed seconds of this start {rec['billed_s']}, of the stage {round(before + rec['billed_s'], 1)}", flush=True)
    if state["stop"]:
        raise SystemExit("STOP three groups in a row had a call that failed; see the notes above")
    if state["money"]:
        raise SystemExit(f"STOP the stage used its allowance of {allowance_s:.0f} billed seconds; the groups not "
                         "made are reported")


# ------------------------------------------------------------------ stages
def responses(instructions: str, tools: list) -> dict:
    return {"delegation": {"type": "responses", "responses": {"model": ab.BACKEND, "instructions": instructions,
                                                             "tools": tools, "tool_choice": "auto"}}}


def wording(m: str) -> str:
    return "plain" if m == M2 else "token"  # what the prompting guide gives for each model


async def st_langfix(a, out: Path, allowance) -> None:
    items = {f"en-US_{k}": (s, dx.USER_VOICE) for k, s in enumerate(FIX_SENTENCES["en-US"])}
    items |= {f"{lang}_{k}": (s, LANG[lang][1]) for lang in LANG for k, s in enumerate(FIX_SENTENCES[lang])}
    clips = tts_clips("langfix", items)
    if a.prerun:  # one call per language, the two forms in turn, the first sentence
        units = [(lang, tuple(FIX_FORMS)[i % 2], 0, 1) for i, lang in enumerate(LANG)]
    else:
        units = [(lang, form, k, rep) for rep in range(1, FIX_REPS + 1) for k in range(3) for lang in LANG
                 for form in FIX_FORMS]
    jobs = []
    for lang, form, k, rep in units:
        said = "en-US" if form == "to_other" else lang
        want, other = (lang, "en-US") if form == "to_other" else ("en-US", lang)
        cfg = {"stage": "langfix", "form": form, "language": lang, "sentence": k, "rep": rep,
               "instructions": fix_instruction(form, lang), "caller": FIX_SENTENCES[said][k],
               "caller_language": said, "reply_language": want, "other_language": other}
        folder = out / f"{form}_{lang}"
        jobs.append((folder, pair(folder, f"s{k}_r{rep}", lambda m, cfg=cfg: cfg, {"clip": clips[f"{said}_{k}"]}),
                     {"form": form, "language": lang, "sentence": k, "rep": rep}))
    await run_groups(out, jobs, record("langfix", a), allowance)


async def st_codes3(a, out: Path, allowance) -> None:
    numbers = codes3()
    if a.prerun:
        chosen = [(g[len("prerun_"):], c, v) for g, rows in numbers.items() if g.startswith("prerun_") for c, v in rows]
    else:  # the two groups in turn, so that both run over the same hours
        us, ind = numbers["us_gb"], numbers["in"]
        chosen = [x for i in range(max(len(us), len(ind)))
                  for x in ([("us_gb",) + us[i]] if i < len(us) else []) + ([("in",) + ind[i]] if i < len(ind) else [])]
    clean = tts_clips("codes3", {c: (f"My order number is <prosody rate='{c2.CODE_RATE}'>{cl.spelled(c)}</prosody>. "
                                     "Can you check its shipping status?", v) for _, c, v in chosen})
    jobs = []
    for g, c, v in chosen:
        def cfg(m, g=g, c=c, v=v):
            return {"stage": "codes3", "group": g, "code": c, "variant": "clean", "caller_voice": v,
                    "wording": wording(m), "instructions": ab.templated(cl.ORDER_T, wording(m)),
                    "function_result": {"status": "shipped", "eta": cl.ETA},
                    "session": responses(c2.ORDER_BACKEND, cl.ORDER_TOOL)}
        jobs.append((out, pair(out, c, cfg, {"clip": clean[c]}), {"group": g, "code": c}))
    await run_groups(out, jobs, record("codes3", a, backend=ab.BACKEND), allowance)


async def st_task3(a, out: Path, allowance) -> None:
    every = scenarios3()
    clips = tts_clips("task3", {f"{s['scenario']}_{k}": (text, s["caller_voice"])
                                for s in every for k, text in task3_sentences(s).items()})
    if a.variant in TASK3_LINE:
        clips = line3(f"task3_phone{TASK3_LINE[a.variant]:.0f}", clips, TASK3_LINE[a.variant])
    jobs = []
    for rep in range(1, (1 if a.prerun else TASK3_REPS) + 1):
        for j in range(TASK3_PER_LANGUAGE):  # one scenario of each language in turn
            for s in [x for x in every if x["scenario"].endswith(f"_{j + 1}")]:
                if a.prerun and not s["prerun_scenario"]:
                    continue
                def cfg(m, s=s, rep=rep):
                    return s | {"stage": "task3", "variant": a.variant, "rep": rep, "wording": wording(m),
                                "instructions": ab.templated(cl.BOOKING_T, wording(m)),
                                "desk_answer_s": c2.CORRECTION_DELAY_S if a.variant != "steps3" else 0.0,
                                "session": responses(DESK_BACKEND3, c2.DESK_TOOLS)}
                folder = out / s["scenario"]
                mine = {k: clips[f"{s['scenario']}_{k}"] for k in ("availability", "book", "change")}
                jobs.append((folder, pair(folder, f"r{rep}", cfg, mine),
                             {"scenario": s["scenario"], "language": s["language"], "rep": rep}))
    await run_groups(out, jobs, record("task3", a, backend=ab.BACKEND), allowance)


async def st_deleg3(a, out: Path, allowance) -> None:
    items = {f"{lang}_opening": (DELEG3_OPENING[lang], LANG[lang][1]) for lang in DELEG3_LANGS}
    items |= {f"{lang}_{name}": (deleg3_caller(name, lang), LANG[lang][1]) for lang in DELEG3_LANGS
              for name in DELEG3_REQUESTS}
    clips = tts_clips("deleg3", items)
    names = list(DELEG3_REQUESTS)
    if a.prerun:  # each request once, the two languages in turn (five of each kind per language)
        units = [(DELEG3_LANGS[i % 2], name, 1) for i, name in enumerate(names)]
    else:
        units = [(lang, name, rep) for rep in range(1, DELEG3_REPS + 1) for name in names for lang in DELEG3_LANGS]
    jobs = []
    for lang, name, rep in units:
        needs, _, result = c2.FOLLOWUP_REQUESTS[name]
        more = {"opening": DELEG3_OPENING[lang], "client_results": [c2.FOLLOWUP_OPENING[1], result],
                "client_result": c2.FOLLOWUP_OPENING[1]}
        mine = {"clip": clips[f"{lang}_{name}"], "opening": clips[f"{lang}_opening"]}
        calls = [call(f"{m}_{w}__{lang}_r{rep}", {
            "stage": "deleg3", "variant": "followup", "model": m, "wording": w, "language": lang, "request": name,
            "needs_backend": needs, "caller": deleg3_caller(name, lang), "rep": rep,
            "instructions": ab.templated(c2.FOLLOWUP_T, w), "session": {"delegation": {"type": "client"}}} | more,
            mine, out / name) for m, w in ARMS3]
        jobs.append((out / name, calls, {"language": lang, "request": name, "rep": rep}))
    await run_groups(out, jobs, record("deleg3", a, arms=["_".join(x) for x in ARMS3]), allowance)


async def st_bleed(a, out: Path, allowance) -> None:
    clips = tts_clips("bleed", {"english": BLEED_EN} | BLEED_LANGS)
    langs = list(BLEED_LANGS)
    if a.prerun:  # one unit per language, the two voices in turn
        units = [(lang, BLEED_VOICES[i % 2], 1) for i, lang in enumerate(langs)]
    else:
        units = [(lang, voice, rep) for rep in range(1, BLEED_REPS + 1) for lang in langs for voice in BLEED_VOICES]
    jobs = []
    for lang, voice, rep in units:
        for typ in BLEED_TYPES:
            cfg = {"stage": "bleed", "type": typ, "instructions": BLEED_INSTRUCTIONS, "language": lang, "voice": voice,
                   "rep": rep}
            folder = out / f"{lang}_{voice}"
            mine = {"other": clips[lang]} | ({"english": clips["english"]} if typ == "switch" else {})
            jobs.append((folder, pair(folder, f"{typ}_r{rep}", lambda m, cfg=cfg: cfg, mine),
                         {"language": lang, "voice": voice, "rep": rep, "type": typ}))
    await run_groups(out, jobs, record("bleed", a, voices=BLEED_VOICES), allowance)


STAGES = {"langfix": st_langfix, "codes3": st_codes3, "task3": st_task3, "deleg3": st_deleg3, "bleed": st_bleed}


def prerun_dir(stage: str, variant: str | None) -> Path:
    return BASE / "prerun" / (f"{stage}_{variant}" if variant else stage)


def st_plan() -> None:
    p = BASE / "plan.json"
    if p.exists():
        raise SystemExit(f"{p} exists: the plan is written once, before the counted calls")
    pp = BASE / "prerun" / "prerun.json"
    if not pp.exists():
        raise SystemExit("No claims3/prerun/prerun.json: make the pre-run and run python scripts/claims3_analyze.py "
                         "--prerun first")
    pre = json.loads(pp.read_text(encoding="utf-8"))
    chosen = {}
    for stage, variants in VARIANTS.items():
        seen = [v for v in variants if v in pre[stage]["variants"]]
        if not seen:
            raise SystemExit(f"the pre-run has no variant of {stage}")

        def distance(v, seen=seen, stage=stage):  # closest to the target; a tie goes towards the target
            rate = pre[stage]["variants"][v]["pass_rate"]
            return (round(abs(rate - TARGET_RATE), 4), -seen.index(v) if rate > TARGET_RATE else seen.index(v))
        chosen[stage] = min(seen, key=distance)
    rate = {s: (pre[s]["variants"][chosen[s]] if s in chosen else pre[s])["pass_rate"] for s in GATED}
    not_run = {s: f"the pre-run passed {rate[s]:.0%} of its calls (both models together), at or above {CEILING:.0%}"
               for s in GATED if rate[s] is not None and rate[s] >= CEILING}
    runs = [s for s in STAGES_ORDER if s not in not_run]
    n_calls = calls_planned()
    per_call = {s: (pre[s]["variants"][chosen[s]] if s in chosen else pre[s])["billed_s_per_call"] for s in STAGES_ORDER}
    predicted = {s: per_call[s] * n_calls[s] for s in runs}
    left_s = USD_MAX / USD_PER_MIN * 60 - pre["billed_s"]  # what the pre-run left of the money, as billed seconds
    share = min(ALLOWANCE_MAX, left_s / sum(predicted.values()))
    if share < 1.0:
        raise SystemExit(f"the pre-run and the predicted calls together pass {USD_MAX} USD: lower the numbers of "
                         "pairs before the plan is written")
    stages, total = json.loads(json.dumps(PLAN["stages"])), 0.0
    for stage in STAGES_ORDER:
        stages[stage] |= {"calls": n_calls[stage], "width": WIDTH[stage], "billed_s_per_call_in_prerun": per_call[stage]}
        if stage in chosen:
            stages[stage]["variant"] = chosen[stage]
        if stage in not_run:
            stages[stage]["not_run"] = not_run[stage]
            continue
        stages[stage] |= {"billed_s_predicted": round(predicted[stage], 0),
                          "billed_s_allowance": round(predicted[stage] * share, 0)}
        total += predicted[stage] * share
    usd = round((total + pre["billed_s"]) / 60 * USD_PER_MIN, 2)
    plan = PLAN | {"stages": stages, "variants": chosen, "not_run": not_run,
                   "rows": [r for r in PLAN["rows"] if r["stage"] not in not_run], "prerun": pre,
                   "usd": {"per_minute": USD_PER_MIN, "prerun": round(pre["billed_s"] / 60 * USD_PER_MIN, 2),
                           "predicted": round(sum(predicted.values()) / 60 * USD_PER_MIN, 2),
                           "allowances": round(total / 60 * USD_PER_MIN, 2), "together_at_most": usd,
                           "allowance_over_prediction": round(share, 4)},
                   "written_utc": it.utc(), "scripts_sha256": hashes()}
    p.write_text(json.dumps(plan, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"variants {chosen}  not run {list(not_run)}  rows {len(plan['rows'])}  at most {usd} USD with the pre-run")
    print(f"CLAIMS3_PLAN=WRITTEN {p}")


def st_amend(why: str) -> None:
    """The scripts changed after the plan was written: say why, so that the stages run with the new ones."""
    read_plan()
    p = BASE / "amendments.json"
    rows = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
    rows.append({"written_utc": it.utc(), "why": why, "scripts_sha256": hashes()})
    p.write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"CLAIMS3_AMENDMENT=WRITTEN {p}")


# ------------------------------------------------------------------ token
COGNITIVE = "https://cognitiveservices.azure.com"
_token_az = gl.token


def _token(resource: str = COGNITIVE) -> str:
    """gptlive.token() runs az inside the event loop once the cached token has less than 300 s left, and every call
    of the process stands still for about 5 s (round 2, 13 December 19:10). Here the event loop takes the cached
    token while it has a minute left; keep_token() renews it in its own thread."""
    hit = gl._token_cache.get(resource)
    if hit and hit[0] > time.time() + 60:
        return hit[1]
    return _token_az(resource)


def keep_token(stop: threading.Event) -> None:
    while not stop.wait(20):
        try:
            _token_az(COGNITIVE)
        except Exception as e:  # the event loop renews it itself when this keeps failing
            print(f"token renewal failed in the background: {type(e).__name__}", flush=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["plan", "amend", *STAGES])
    ap.add_argument("--prerun", action="store_true")
    ap.add_argument("--variant")
    ap.add_argument("--width", type=int)
    ap.add_argument("--why")
    a = ap.parse_args()
    if a.stage == "plan":
        st_plan()
        raise SystemExit(0)
    if a.stage == "amend":
        if not a.why:
            raise SystemExit("amend needs --why")
        st_amend(a.why)
        raise SystemExit(0)
    allowance = None
    if a.prerun:
        if (BASE / "plan.json").exists():
            raise SystemExit("claims3/plan.json is written: the pre-run is over")
        if a.stage in VARIANTS and a.variant not in VARIANTS[a.stage]:
            raise SystemExit(f"--variant must be one of {list(VARIANTS[a.stage])}")
        if a.stage not in VARIANTS:
            a.variant = None
        out = prerun_dir(a.stage, a.variant)
    else:
        plan = read_plan()
        if a.stage in plan["not_run"]:
            raise SystemExit(f"{a.stage} is not run: {plan['not_run'][a.stage]}")
        ap_ = BASE / "amendments.json"
        allowed = [plan["scripts_sha256"]] + [x["scripts_sha256"] for x in
                                              (json.loads(ap_.read_text(encoding="utf-8")) if ap_.exists() else [])]
        if hashes() not in allowed:
            raise SystemExit("the scripts are not the ones of claims3/plan.json: python scripts/claims3.py amend "
                             "--why \"...\" records the change")
        a.variant = plan["variants"].get(a.stage)
        allowance = plan["stages"][a.stage]["billed_s_allowance"]
        out = BASE / a.stage
    out.mkdir(parents=True, exist_ok=True)
    if not gl.RESOURCE:
        raise SystemExit("Set GPTLIVE_ACCOUNT to the name of your Foundry resource (README, step 2)")
    gl.token()
    gl.token = _token
    stop = threading.Event()
    threading.Thread(target=keep_token, args=(stop,), daemon=True).start()
    it.keep_awake(True)
    try:
        asyncio.run(STAGES[a.stage](a, out, allowance))
    finally:
        stop.set()
        it.keep_awake(False)
    print(f"CLAIMS3_STAGE=DONE {a.stage}" + (f" pre-run {a.variant or ''}".rstrip() if a.prerun else ""))
