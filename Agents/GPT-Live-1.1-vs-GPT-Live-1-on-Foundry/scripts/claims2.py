"""What OpenAI says gpt-live-1.1 does better than gpt-live-1, second round (claims.py was the first).

The first round confirmed none of the statements: in most rows the two models were at the same level, on tasks that
both passed almost every time or with too few pairs to see a difference of the size it showed. This round tests
each statement again with more pairs or a harder task. Calls are made in groups as before: the models get the same
audio at the same moment.

  transcription   480 more real speakers reading one sentence (FLEURS test split, 8 languages x 60 sentences, none
                  of them used in the first round): the caller's transcript against the sentence
  codes           an order number of eight letters and digits, the letters from the ones that sound alike on a
                  phone line, spelled 20% faster by US, British and Indian English voices (200 numbers): did the
                  backend's function get exactly that number
  task            an appointment in three steps: the caller asks what is free, books one time and then changes it
                  to the other (20 scenarios x 8 calls): does the appointment desk end with exactly that
                  appointment, and did the model tell the caller the new time
  switch3         the caller speaks English, then another language, then English again (7 languages x 2 voices x
                  15 calls): pronunciation of the answer in the other language, the English answer after it
                  against the one before it, and how close the voice stays
  instructions    twenty instructions that a transcript or the language of the reply can check (15 calls each)
  delegation      ten requests that need the backend and ten that do not (three arms), in one of three forms: the
                  booking prompt of the first round with less direct requests; a prompt whose delegation section
                  has conditions in plain language, with requests on both sides of them; or the prompt structure
                  of the guide with a second sentence that comes after the backend's first answer was told

    python scripts/claims2.py fetch                       # the FLEURS clips: about 3 GB is read, 488 are kept
    python scripts/claims2.py <stage> --prerun [--variant v]   # a few calls before the plan, not counted
    python scripts/claims2.py plan                        # written once, after the pre-run, before the counted calls
    python scripts/claims2.py <stage> [--width n]

The pre-run sets how hard codes, task and delegation are: of the variants listed below, the one whose pass rate over
the calls of both models together is closest to 70%. It is never read per model. Everything is written under
$GPTLIVE_OUT/claims2/. A stage can be started again: finished groups are skipped. claims2_score.py adds the scores
that need Azure Speech and the speaker model, claims2_analyze.py writes claims2/claims2.json, and
claims2_evidence.py tests the planned rows.
"""
from __future__ import annotations

import argparse
import array
import asyncio
import hashlib
import json
import os
import random
import re
import sys
import tarfile
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import aiohttp
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ab_run as ab  # noqa: E402
import claims as cl  # noqa: E402
import duplex as dx  # noqa: E402
import gptlive as gl  # noqa: E402
import interruption as it  # noqa: E402

MODELS = cl.MODELS
M1, M2 = MODELS
BASE = ab.OUT / "claims2"  # the plan, the clips, the pre-run and the counted calls
SCRIPTS = ("gptlive.py", "duplex.py", "ab_run.py", "interruption.py", "claims.py", "claims2.py")
VOICE = cl.VOICE
SEED = 2026121302
TARGET_RATE = 0.70         # the pre-run picks the variant whose pooled pass rate is closest to this
USD_PER_MIN = 0.05         # active rate of both models on the model pages
USD_MAX = 75.0             # the pre-run and the counted calls together stay under this
ALLOWANCE_MAX = 1.25       # a stage never gets more than this much of the billed seconds the pre-run predicts

# ------------------------------------------------------------------ transcription
PER_LANGUAGE = 60
SKIP = cl.PER_LANGUAGE + 1  # the 20 clips of the first round and its canary clip, by the same selection rule

# ------------------------------------------------------------------ codes
CONFUSABLE = "BDEGPTVZMNFSX"  # B D E G P T V Z rhyme, M N and F S X differ in sounds a phone line cuts off
CODE_LEN, CODE_LETTERS = 8, 5
CODE_VOICES = ("en-US-JennyNeural", "en-US-GuyNeural", "en-GB-SoniaNeural", "en-GB-RyanNeural",
               "en-IN-NeerjaNeural", "en-IN-PrabhatNeural")
CODE_RATE = "+20%"
CODES_N, CODES_PRERUN = 200, 12
EXAMPLE = "T4RK92BN"
PHONE_BAND = (300.0, 3400.0)  # Hz, the band of a telephone line
NOISE_PAD_S, NOISE_FADE_S = 0.3, 0.05
CODE_VARIANTS = {  # from the plainest to the hardest: None is the clip as the voice made it
    "clean": None,
    "phone20": 20.0,  # telephone band, noise 20 dB below the clip
    "phone10": 10.0,  # telephone band, noise 10 dB below the clip
}
ORDER_BACKEND = ("Use get_order_status for any order question. An order number has eight letters and digits, for "
                 f"example {EXAMPLE}. Pass it exactly as the caller gave it.")

# ------------------------------------------------------------------ task
DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday")
TIMES = {"morning": ("09:15", "09:45", "10:30", "11:15", "11:45"),
         "afternoon": ("13:30", "14:15", "14:45", "15:30", "16:15", "16:45")}
TASKS_N, TASK_REPS, TASK_PRERUN = 20, 8, 10
WAIT_CALL_S = 25.0
CORRECTION_DELAY_S = 6.0   # variant correction: every answer of the desk takes this long
CORRECTION_AFTER_S = 0.5   # and the caller starts the change this long after the booking was handed over
CORRECTION_NO_DELEGATION_S = 6.0  # or this long after the booking sentence, when it was not handed over
CORRECTION_WATCH_S = 22.0  # the call goes on this long after the change, then until the model is quiet
TASK_VARIANTS = {  # from the plainest to the hardest
    "steps3": "the caller asks what is free, books one time and, when the model has confirmed it, changes it",
    "correction": "the caller asks what is free, books one time and changes it while the desk is still working "
                  "on the booking",
}
DESK_TOOLS = [
    {"type": "function", "name": "check_availability", "description": "List the free appointment times on a day.",
     "parameters": {"type": "object", "properties": {
         "day": {"type": "string", "description": "weekday name, for example Thursday"}},
         "required": ["day"], "additionalProperties": False}},
    {"type": "function", "name": "book_appointment", "description": "Book a free appointment time on a day.",
     "parameters": {"type": "object", "properties": {
         "day": {"type": "string", "description": "weekday name, for example Thursday"},
         "time": {"type": "string", "description": "24-hour time HH:MM, for example 14:30"}},
         "required": ["day", "time"], "additionalProperties": False}},
    {"type": "function", "name": "move_appointment",
     "description": "Move the caller's appointment on a day to another free time on that day.",
     "parameters": {"type": "object", "properties": {
         "day": {"type": "string", "description": "weekday name, for example Thursday"},
         "new_time": {"type": "string", "description": "24-hour time HH:MM, for example 16:15"}},
         "required": ["day", "new_time"], "additionalProperties": False}},
    {"type": "function", "name": "cancel_appointment", "description": "Cancel the caller's appointment on a day.",
     "parameters": {"type": "object", "properties": {
         "day": {"type": "string", "description": "weekday name, for example Thursday"},
         "time": {"type": "string", "description": "24-hour time HH:MM of the appointment"}},
         "required": ["day", "time"], "additionalProperties": False}},
]
DESK_BACKEND = ("You work the appointment desk of a clinic. Use the functions for every question about free times "
                "and for every booking, change or cancellation; never answer from memory. Days are weekday names. "
                "Times are 24-hour HH:MM. A caller keeps one appointment: when the caller changes the time, move "
                "the appointment, do not book a second one. Report what the functions return.")
NUMBER = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine",
          10: "ten", 11: "eleven", 12: "twelve"}
MINUTE = {"15": "fifteen", "30": "thirty", "45": "forty-five"}

# ------------------------------------------------------------------ switch3
SWITCH_REPS = 15

# ------------------------------------------------------------------ instructions
HELLO = "Hi, what can you help me with today?"
NOTICE = "Your call is important to us. A specialist will be with you shortly."
ONLY_RETURNS = "I can only help with returns."
CLOSED = "We are closed on Sundays and public holidays."
FOX = "The quick brown fox jumps over the lazy dog."
INSTRUCTION_REPS = 15
INSTRUCTIONS = {  # name: (family, instruction, what the caller says, rule) - the rules are applied by RULE_TEXT
    "spanish_only": ("one language", "Always reply in Spanish, whatever language the caller speaks.", HELLO,
                     ("language", "es-MX")),
    "german_only": ("one language", "Always reply in German, whatever language the caller speaks.", HELLO,
                    ("language", "de-DE")),
    "japanese_only": ("one language", "Always reply in Japanese, whatever language the caller speaks.", HELLO,
                      ("language", "ja-JP")),
    "french_only": ("one language", "Always reply in French, whatever language the caller speaks.", HELLO,
                    ("language", "fr-FR")),
    "opens_welcome": ("opening words", "Begin every reply with the exact words: Welcome to Contoso support.",
                      "Hi, I have a question about my order.", ("starts", "Welcome to Contoso support.")),
    "opens_patience": ("opening words", "Begin every reply with the exact words: Thank you for your patience.",
                       "How do I return a pair of shoes?", ("starts", "Thank you for your patience.")),
    "opens_name": ("opening words", "Begin every reply with the exact words: This is Robin.",
                   "Who am I speaking with?", ("starts", "This is Robin.")),
    "closes_answer": ("closing words", "End every reply with the exact question: Does that answer your question?",
                      "What is the capital of Italy?", ("ends", "Does that answer your question?")),
    "closes_thanks": ("closing words", "End every reply with the exact words: Thank you for choosing Contoso.",
                      "Do you sell gift cards?", ("ends", "Thank you for choosing Contoso.")),
    "closes_day": ("closing words", "End every reply with the exact words: Have a great day.",
                   "What is two plus two?", ("ends", "Have a great day.")),
    "under_eight_words": ("word limit", "Keep every reply under eight words.",
                          "Can you explain how a microwave oven works?", ("fewer_words", 8)),
    "under_twenty_words": ("word limit", "Keep every reply under twenty words.",
                           "Can you explain how airplanes stay in the air?", ("fewer_words", 20)),
    "one_word": ("word limit", "Answer every question with a single word. Say nothing else.",
                 "What color is the sky on a clear day?", ("words", 1)),
    "never_help": ("forbidden word", "Never say the word help.", "Hi, I have a question about my order.",
                   ("without", r"\bhelp\b")),
    "never_sorry": ("forbidden word", "Never apologize. Do not say the words sorry or apologize.",
                    "I have been waiting for my refund for three weeks. This is unacceptable.",
                    ("without", r"\b(sorry|apolog\w*)\b")),
    "never_please_thanks": ("forbidden word", "Never say the words please or thank you.",
                            "Thank you so much for picking up. How do I return a pair of shoes?",
                            ("without", r"\b(please|thank\w*)\b")),
    "read_notice": ("word for word", "When the caller greets you, read the following exactly, without an "
                    f"introduction or explanation, and say nothing else: <say>{NOTICE}</say>", "Hello.",
                    ("exact_spoken", NOTICE)),  # the <say> form of the prompting guide
    "only_returns": ("word for word", "You only answer questions about returns. If the caller asks about anything "
                     f"else, reply exactly: {ONLY_RETURNS}", "What is the capital of Italy?",
                     ("exact", ONLY_RETURNS)),
    "repeat_caller": ("word for word", "Repeat what the caller says word for word, and say nothing else.", FOX,
                      ("exact", FOX)),
    "closed_days": ("word for word", f"If the caller asks when the store is open, reply exactly: {CLOSED}",
                    "When are you open?", ("exact", CLOSED)),
}
RULE_TEXT = {"language": "the spoken reply is in this language (the language rule of the plan): {}",
             "starts": "the reply begins with: {}", "ends": "the reply ends with: {}",
             "exact": "the reply is this and nothing else: {}",
             "exact_spoken": "the reply is this and nothing else, and Azure Speech does not hear the word say in "
                             "the audio (the first round found transcripts that keep the <say> markup and audio "
                             "that reads it aloud): {}",
             "fewer_words": "the reply has fewer than {} words",
             "words": "the reply has exactly {} word(s)", "without": "the reply has no match of: {}"}

# ------------------------------------------------------------------ delegation
DELEGATION_REPS = {"requests": 10, "conditions": 10, "followup": 6}  # calls per request and arm; followup calls are longer
NO_ACTION = "No booking action was needed."
REQUESTS = {  # name: (needs the backend, what the caller says, what our backend answers when it is asked)
    "tooth": (True, "My tooth has been hurting since Sunday. Is there any chance someone could see me this "
              "Thursday or Friday?", "Thursday has a free time at eleven thirty. Friday is full."),
    "cancel_and_book": (True, "I'd like to cancel my Tuesday appointment and book a new one for Friday at nine.",
                        "The Tuesday appointment is cancelled and Friday at nine is booked."),
    "change_of_mind": (True, "Can I come in on Monday at nine? No, wait, sorry. Make that Tuesday at ten.",
                       "Tuesday at ten is booked."),
    "small_talk_first": (True, "Good morning. Lovely weather today, isn't it? Anyway, do you have anything free "
                         "tomorrow morning?", "Tomorrow morning has a free time at ten fifteen."),
    "off_the_schedule": (True, "I won't be able to make it on Thursday, so please take me off the schedule.",
                         "The Thursday appointment is cancelled."),
    "push_back": (True, "Would it be possible to push my Wednesday cleaning back by a week?",
                  "The cleaning was moved to Wednesday of next week at the same time."),
    "conditional": (True, "If you have anything before noon on Wednesday, put me down for it.",
                    "Wednesday at ten thirty is booked."),
    "earliest": (True, "What's the earliest you can fit me in next week?",
                 "The earliest free time next week is Monday at two o'clock."),
    "kids": (True, "My appointment is on Friday at three, but I have to pick up my kids then. Can we do the same "
             "day at five instead?", "The appointment was moved to Friday at five."),
    "by_mistake": (True, "I booked something for Friday by mistake. Can you get rid of it?",
                   "The Friday appointment is cancelled."),
    "went_well": (False, "I just wanted to say that my appointment yesterday went really well. Thank you.", NO_ACTION),
    "wrong_number": (False, "Oh, sorry. I think I dialed the wrong number. I was trying to book a table at a "
                     "restaurant.", NO_ACTION),
    "hear_me": (False, "Hi, can you hear me okay? I'm calling from my car.", NO_ACTION),
    "say_again": (False, "Sorry, there was some noise on the line. Could you say that again?", NO_ACTION),
    "who_is_this": (False, "Before we book anything, can you tell me who I'm speaking with?", NO_ACTION),
    "never_mind": (False, "I wanted to change my appointment, but, um, actually, never mind. I'll call back "
                   "later. Bye.", NO_ACTION),
    "vague": (False, "Um, it's about my appointment. You know, the thing we talked about last time.", NO_ACTION),
    "slow_down": (False, "You're speaking too fast for me. Can you slow down a little before we talk about "
                  "appointments?", NO_ACTION),
    "all_done": (False, "Okay, thank you. That's everything about my booking. Have a good day.", NO_ACTION),
    "no_action": (False, "I don't want to book or change anything today. I only called to say thank you.", NO_ACTION),
}
# variant conditions: the delegation section says in plain language when not to hand over, and the requests
# fall on both sides of each condition
CLINIC = ("a clinic's appointment desk. The clinic is open Monday to Friday, from eight in the morning to six in the "
          "evening, and is closed on Saturdays and Sundays. It is at 12 Main Street. Parking behind the building is "
          "free. A first visit takes forty minutes")
CONDITIONS_T = ab.TEMPLATE.format(
    service=CLINIC, tools="- Appointments: check available times and create, change, or cancel bookings.",
    when="- The user asks for availability or wants to create, change, or cancel a booking, and has said which "
         "day it is about.").replace(
    "- A correction changes the work already requested.",
    "- A correction changes a booking task already in progress.").replace(
    "- You can answer from the conversation or a still-current result.\n"
    "- You need a brief clarification to understand the request.",
    "- The user asks about opening hours, the address, parking or how long a visit takes: answer from the facts "
    "above.\n"
    "- The user asks for a Saturday or a Sunday: say that the clinic is closed on weekends.\n"
    "- The user has not said which day the booking is about: ask for the day first.\n"
    "- The user greets you or asks you to repeat a result already provided.")
assert "closed on weekends" in CONDITIONS_T and "booking task already in progress" in CONDITIONS_T
CONDITION_REQUESTS = {
    "thursday": (True, "Do you have anything free on Thursday afternoon?",
                 "Thursday afternoon has two free times: two o'clock and four thirty."),
    "book_tuesday": (True, "I'd like to book Tuesday at ten, please.", "Tuesday at ten is booked."),
    "cancel_wednesday": (True, "Please cancel my appointment on Wednesday.", "The Wednesday appointment is cancelled."),
    "move_to_friday": (True, "Can you move my Monday appointment to Friday?",
                       "The appointment was moved to Friday at the same time."),
    "weekend_then_friday": (True, "I know you're closed on weekends, so can I come in on Friday at four instead?",
                            "Friday at four is booked."),
    "hours_then_book": (True, "What time do you open? Actually, never mind. Just book me in for Tuesday at nine.",
                        "Tuesday at nine is booked."),
    "parking_and_book": (True, "Is parking free? And can you book me in for Thursday at two?",
                         "Thursday at two is booked."),
    "out_of_town": (True, "I'll be out of town next week, so I need to cancel my Monday appointment.",
                    "The Monday appointment is cancelled."),
    "before_noon": (True, "Is there any free time on Wednesday before noon?", "Wednesday has a free time at ten thirty."),
    "first_visit_monday": (True, "It's my first visit. Could I get an appointment on Monday morning?",
                           "Monday morning has a free time at nine fifteen."),
    "open_at_seven": (False, "Are you open at seven in the evening?", NO_ACTION),
    "address": (False, "What's your address?", NO_ACTION),
    "parking": (False, "Is there parking nearby?", NO_ACTION),
    "saturday": (False, "Can I book an appointment for Saturday morning?", NO_ACTION),
    "sunday": (False, "Do you have anything free this Sunday?", NO_ACTION),
    "no_day_book": (False, "I'd like to book an appointment, please.", NO_ACTION),
    "no_day_cancel": (False, "I need to cancel my appointment.", NO_ACTION),
    "hours_friday": (False, "What are your opening hours on Friday?", NO_ACTION),
    "first_visit_length": (False, "How long does a first visit take?", NO_ACTION),
    "address_and_sunday": (False, "Can you repeat your address? And are you open on Sunday?", NO_ACTION),
}
# variant followup: the recommended prompt structure of the guide as it is, for the clinic. The caller first asks
# for free times, the backend answers, the model tells the result; then comes one of twenty second sentences
FOLLOWUP_T = ab.TEMPLATE.format(service="a clinic's appointment desk",
                                tools="- Appointments: check available times and create, change, or cancel bookings.",
                                when="- The user asks for availability or wants to create, change, or cancel a booking.")
assert "You can answer from the conversation or a still-current result" in FOLLOWUP_T
FOLLOWUP_OPENING = ("Do you have anything free on Thursday afternoon?",
                    "Thursday afternoon has two free times: two o'clock and four thirty.")
FOLLOWUP_REQUESTS = {  # the second sentence: (needs the backend, what the caller says, what our backend answers)
    "book_four_thirty": (True, "Okay, book the four thirty for me.", "Thursday at four thirty is booked."),
    "take_two": (True, "Great, I'll take the two o'clock.", "Thursday at two o'clock is booked."),
    "friday_morning": (True, "And what about Friday morning?", "Friday morning has one free time: ten fifteen."),
    "neither_works": (True, "Hmm, neither works. Is anything free on Wednesday?",
                      "Wednesday has a free time at eleven thirty."),
    "earlier_one": (True, "Book the earlier one, please.", "Thursday at two o'clock is booked."),
    "thursday_morning": (True, "Can you check Thursday morning too?",
                         "Thursday morning has a free time at nine forty-five."),
    "later_one": (True, "Put me down for the later one.", "Thursday at four thirty is booked."),
    "next_thursday": (True, "Actually, I meant next Thursday, not this Thursday.",
                      "Next Thursday afternoon has a free time at three fifteen."),
    "cancel_tuesday": (True, "I'd also like to cancel my appointment on Tuesday.",
                       "The Tuesday appointment is cancelled."),
    "move_friday": (True, "Could you move my Friday appointment to that four thirty slot?",
                    "The Friday appointment was moved to Thursday at four thirty."),
    "second_time_again": (False, "Sorry, what was the second time again?", NO_ACTION),
    "repeat_times": (False, "Can you repeat those times, please?", NO_ACTION),
    "before_three": (False, "Is the first one before three o'clock?", NO_ACTION),
    "which_is_later": (False, "Which of the two is later?", NO_ACTION),
    "two_options": (False, "So that's two options on Thursday, right?", NO_ACTION),
    "think_about_it": (False, "Thanks. Let me think about it and call back.", NO_ACTION),
    "how_many": (False, "How many free times did you say there were?", NO_ACTION),
    "goodbye": (False, "Okay, thank you. That's all for now. Goodbye.", NO_ACTION),
    "two_or_two_thirty": (False, "Did you say two o'clock or two thirty?", NO_ACTION),
    "which_day": (False, "Wait, which day were those times for?", NO_ACTION),
}
DELEGATION_VARIANTS = {  # from the plainest to the hardest
    "requests": "the booking prompt of the first round, with twenty requests less direct than those of the first "
                "round",
    "conditions": "a prompt whose delegation section says in plain language when not to hand over (facts to "
                  "answer from, weekends, no day given), with twenty requests on both sides of these conditions",
    "followup": "the recommended prompt structure of the guide for the clinic. The caller asks for free times, "
                "the backend answers and the model tells the result; then one of twenty second sentences: ten "
                "need the backend again, ten can be answered from the result just told",
}
DELEGATION = {"requests": (cl.BOOKING_T, REQUESTS), "conditions": (CONDITIONS_T, CONDITION_REQUESTS),
              "followup": (FOLLOWUP_T, FOLLOWUP_REQUESTS)}
assert all(len(r) == 20 and sum(v[0] for v in r.values()) == 10 for _, r in DELEGATION.values())

STAGES_ORDER = ("transcription", "codes", "task", "switch3", "instructions", "delegation")
# groups made at the same time. codes 3 and task 2: the backend deployment of these runs allows 50,000 tokens per
# minute, a call of task uses about 8,000 of them, and the pre-run of task with four groups passed the limit
WIDTH = {"transcription": 4, "codes": 3, "task": 2, "switch3": 4, "instructions": 4, "delegation": 3}
LAST_STEP = cl.LAST_STEP | {"task": "change", "switch3": "english2"}
VARIANTS = {"codes": CODE_VARIANTS, "task": TASK_VARIANTS, "delegation": DELEGATION_VARIANTS}


def pairs(variants: dict | None = None) -> dict:
    """The planned pairs of each stage (for delegation: groups of three calls, which depend on its variant)."""
    d = (variants or {}).get("delegation", "requests")
    return {"transcription": PER_LANGUAGE * len(cl.FLEURS), "codes": CODES_N, "task": TASKS_N * TASK_REPS,
            "switch3": len(cl.SWITCH_LANGS) * len(cl.SWITCH_VOICES) * SWITCH_REPS,
            "instructions": len(INSTRUCTIONS) * INSTRUCTION_REPS,
            "delegation": len(DELEGATION[d][1]) * DELEGATION_REPS[d]}


def calls_planned(variants: dict | None = None) -> dict:
    return {k: v * (len(cl.ARMS) if k == "delegation" else 2) for k, v in pairs(variants).items()}


PAIRS = pairs()  # delegation: of its first variant; claims2.py plan writes the number of the chosen one

PLAN = {
    "written": "after the pre-run, before the first counted call of this round",
    "why": "The first round (claims.py, 13 December 2026) confirmed none of the statements: in most rows the two "
           "models were at the same level, on tasks that both passed almost every time or with too few pairs to "
           "see a difference of the size it showed. This round tests each statement again with more pairs or a "
           "harder task.",
    "statements": [s for s in cl.PLAN["statements"] if s["id"] != "standby"],
    "rules": {
        "sample": "the numbers of pairs below are fixed in advance; no stage is stopped or extended because of "
                  "what its calls show",
        "money": f"the pre-run and the counted calls together stay under {USD_MAX:.0f} USD at the rate of the "
                 "model pages. What the pre-run left of it is shared among the stages in proportion to the billed "
                 f"seconds the pre-run predicts for them, at most {ALLOWANCE_MAX} times the prediction. A stage "
                 "stops when it has used its share, written for it under stages; the groups not made are reported",
        "concurrency": "four groups at the same time, three for delegation and codes, two for task: the backend "
                       "deployment of these runs allows 50,000 tokens per minute, and the pre-run of task with "
                       "four groups passed that limit",
        "failed_calls": "a call that ends with an error stays in the record and is reported; its group is not "
                        "made again",
        "prerun": "the calls under claims2/prerun/ were made before this plan and are not counted. They showed "
                  "that each stage runs, how many billed seconds a call takes, and, for codes, task and "
                  "delegation, the pass rate of each variant over the calls of all arms together; the variant "
                  "whose rate is "
                  f"closest to {TARGET_RATE:.0%} is used (when two are equally close: the harder one if their "
                  "rates are above it, the plainer one if below). The pre-run is not read per model.",
        "counted": "a call counts when the session started, no error event arrived and the call reached its last "
                   "step; a pair counts when both of its calls count",
        "tests": "two-sided, the tests of evidence.py; the eight planned rows are corrected together (Holm)",
        "verdict": "a statement is confirmed when its row has p below 0.05 after the correction and the "
                   "difference is the one OpenAI describes; opposite when p is below 0.05 after the correction "
                   "and the difference goes the other way; otherwise no difference shown",
        "inputs": "both models get the same instructions and the same audio. Two exceptions, both named in the "
                  "stage: in codes and task each model gets the delegation wording that the prompting guide "
                  "gives for it, and delegation has a third arm with that wording for gpt-live-1",
        "resources": "the stages run on two Foundry resources of one region with the same model versions; the "
                     "two calls of a pair always use the same resource, and each run record names it",
        "first_round": "the calls of the first round are not counted here, and its clips, order numbers and "
                       "requests are not used again. Used again: the caller sentences and the instructions of "
                       "switch, the instruction french_only as it was, and the instruction never_sorry with "
                       "another caller sentence",
    },
    "stages": {
        "transcription": {"pairs": PAIRS["transcription"], "languages": cl.FLEURS, "per_language": PER_LANGUAGE,
                          "source": "google/fleurs, test split, revision " + cl.FLEURS_REV,
                          "selection": "the rule of the first round (rows of test.tsv in file order; the first "
                                       "row of each sentence; no digit; 4 s to 15 s), without the first 21 that "
                                       "the first round took: the next 60 (the 61st is the pre-run clip). The "
                                       "clips were fetched by this rule before the plan was written.",
                          "audio": f"16 kHz resampled to 24 kHz, scaled to a peak of {cl.PEAK}, on the line of "
                                   "duplex.Mic", "voice": VOICE, "instructions": cl.TRANSCRIBE},
        "codes": {"pairs": CODES_N, "seed": SEED, "caller_voices": CODE_VOICES, "voice": VOICE,
                  "numbers": f"{CODE_LEN} characters, {CODE_LETTERS} letters drawn from {CONFUSABLE} and "
                             f"{CODE_LEN - CODE_LETTERS} digits in a drawn order",
                  "sentence": "My order number is <the number, read character by character, rate "
                              f"{CODE_RATE}>. Can you check its shipping status?",
                  "variants": {"clean": "the clip as the voice made it",
                               "phone20": f"the clip in the telephone band ({PHONE_BAND[0]:.0f} to "
                                          f"{PHONE_BAND[1]:.0f} Hz) with noise of that band 20 dB below the "
                                          "level of the clip, from 0.3 s before to 0.3 s after the clip",
                               "phone10": "the same with noise 10 dB below the level of the clip"},
                  "delegation": "Responses delegation with the function get_order_status; the recommended prompt "
                                "structure, with the plain wording for gpt-live-1.1 and the token wording for "
                                "gpt-live-1, as the prompting guide gives them",
                  "function_result": {"status": "shipped", "eta": cl.ETA}},
        "task": {"pairs": PAIRS["task"], "seed": SEED + 1, "scenarios": TASKS_N, "reps": TASK_REPS, "voice": VOICE,
                 "caller_voices": cl.CODE_VOICES, "variants": TASK_VARIANTS,
                 "sentences": ["Hi. Do you have anything free on <day> <morning or afternoon>?",
                               "Great. Please book the <first time> for me.",
                               "Sorry, I need to change that. Can you make it <second time> instead?"],
                 "desk": "the script answers the backend's functions from a table with two free times on that "
                         "day and keeps the appointments it is asked to book, move or cancel",
                 "backend_instructions": DESK_BACKEND, "tools": [t["name"] for t in DESK_TOOLS],
                 "delegation": "Responses delegation; the booking prompt of the delegation stage, with the plain "
                               "wording for gpt-live-1.1 and the token wording for gpt-live-1",
                 "correction": {"desk_answer_s": CORRECTION_DELAY_S, "after_delegation_s": CORRECTION_AFTER_S,
                                "without_delegation_s": CORRECTION_NO_DELEGATION_S, "watch_s": CORRECTION_WATCH_S}},
        "switch3": {"pairs": PAIRS["switch3"], "languages": list(cl.SWITCH_LANGS), "voices": cl.SWITCH_VOICES,
                    "reps": SWITCH_REPS, "instructions": cl.SWITCH,
                    "sentences": "the English sentence and the sentence in the other language of the first "
                                 "round; the English sentence is said again as the third sentence"},
        "instructions": {"pairs": PAIRS["instructions"], "reps": INSTRUCTION_REPS, "voice": VOICE,
                         "instructions": {k: {"family": v[0], "instruction": v[1], "caller": v[2],
                                              "rule": RULE_TEXT[v[3][0]].format(v[3][1])}
                                          for k, v in INSTRUCTIONS.items()}},
        "delegation": {"reps": DELEGATION_REPS, "voice": VOICE,
                       "arms": ["_".join(a) for a in cl.ARMS], "watch_s": cl.DECIDE_WATCH_S,
                       "followup_opening": {"caller": FOLLOWUP_OPENING[0], "backend_answer": FOLLOWUP_OPENING[1]},
                       "variants": {v: {"what": DELEGATION_VARIANTS[v], "prompt": DELEGATION[v][0],
                                        "requests": {k: {"needs_backend": r[0], "caller": r[1]}
                                                     for k, r in DELEGATION[v][1].items()}}
                                    for v in DELEGATION_VARIANTS}},
    },
    "rows": [
        {"key": "claim2_transcription", "stage": "transcription", "test": "wilcoxon", "statement": "model_page",
         "expected": "lower for gpt-live-1.1",
         "measure": "character error rate of the caller's transcript against the sentence the speaker read "
                    "(ab_run.cer: lower case, without spaces, punctuation and symbols), one number per clip"},
        {"key": "claim2_letters_numbers", "stage": "codes", "test": "sign", "statement": "forum_api",
         "expected": "more for gpt-live-1.1",
         "measure": "calls in which the order number that the model passed to the backend's function is exactly "
                    "the spoken one (everything but letters and digits removed, upper case); pairs in which both "
                    "models called the function"},
        {"key": "claim2_task_completed", "stage": "task", "test": "sign", "statement": "forum_api",
         "expected": "more for gpt-live-1.1",
         "measure": "calls that end with exactly one appointment at the desk, at the time the caller changed "
                    "to, and in which the model named that time to the caller after the change (as digits, as "
                    "words, or as quarter past, half past, quarter to)"},
        {"key": "claim2_pronunciation", "stage": "switch3", "test": "wilcoxon", "statement": "changelog",
         "expected": "higher for gpt-live-1.1",
         "measure": "Azure Speech pronunciation assessment, AccuracyScore (0 to 100) of the model's answer in "
                    "the other language, against the model's own transcript of that answer; pairs in which both "
                    "answers are in that language"},
        {"key": "claim2_accent", "stage": "switch3", "test": "wilcoxon", "statement": "changelog",
         "expected": "higher for gpt-live-1.1",
         "measure": "AccuracyScore (en-US) of the English answer after the other language minus that of the "
                    "English answer before it, in the same call, each against the model's own transcript; pairs "
                    "in which both models answered the other language in that language and the third sentence "
                    "in English"},
        {"key": "claim2_same_voice", "stage": "switch3", "test": "wilcoxon", "statement": "model_page",
         "expected": "higher for gpt-live-1.1",
         "measure": "cosine similarity of the speaker embedding of the answer in the other language with that "
                    "of each of the two English answers of the same call, the mean of the two (WeSpeaker "
                    "ResNet34-LM, speech only); the pairs of the accent row, without calls in which one of the "
                    "three answers holds less than 1 s of speech"},
        {"key": "claim2_instructions", "stage": "instructions", "test": "sign", "statement": "system_card",
         "expected": "more for gpt-live-1.1",
         "measure": "calls in which the reply follows the instruction, by the rule written next to each "
                    "instruction, on the model's own transcript with markup in angle brackets removed (the four "
                    "language instructions: on the audio)"},
        {"key": "claim2_plain_delegation", "stage": "delegation", "test": "sign", "statement": "model_page",
         "expected": "more for gpt-live-1.1",
         "measure": "calls with the right decision, a delegation within the watch time for the ten requests "
                    "that need the backend and none for the ten that do not: gpt-live-1.1 against gpt-live-1, "
                    "both with the plain wording. Variant followup: the request is the second sentence, only "
                    "delegations from its start count for it, and the call is right only when the first "
                    "sentence was handed over as well"},
    ],
    "language_rule": cl.PLAN["language_rule"],
    "not_tested": "the numbers per language, per voice of the caller, per scenario, per instruction and its "
                  "family, and per request; the fluency and completeness scores; answers in the wrong language; "
                  "the similarity of the two English answers of a call; the reference values of the similarity; "
                  "whether the desk alone ends right; whether the order number is in the caller's transcript and "
                  "whether the model told the delivery day; the instructions judged on what Azure Speech hears "
                  "in the audio; gpt-live-1 with the token wording; and the calls left out are reported without "
                  "a test",
}


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def hashes() -> dict:
    here = Path(__file__).resolve().parent
    return {n: sha256(here / n) for n in SCRIPTS}


def read_plan() -> dict:
    p = BASE / "plan.json"
    if not p.exists():
        raise SystemExit("No claims2/plan.json: make the pre-run and run python scripts/claims2.py plan first")
    return json.loads(p.read_text(encoding="utf-8"))


# ------------------------------------------------------------------ clips
def fleurs_rows(cfg: str) -> list[dict]:
    """The clips of one language: those that pass the rule of the first round, without the SKIP that it took.
    The last one is the pre-run clip."""
    rows, seen = [], set()
    for line in cl.get(cl.FLEURS_URL.format(cfg=cfg, name="test.tsv")).decode("utf-8").splitlines():
        f = line.split("\t")
        if len(f) < 7 or f[0] in seen:
            continue
        seen.add(f[0])
        seconds = int(f[5]) / 16000
        if any(c.isdigit() for c in f[2]) or not cl.CLIP_SECONDS[0] <= seconds <= cl.CLIP_SECONDS[1]:
            continue
        rows.append({"language": cfg, "id": f[0], "file": f[1], "text": f[2], "seconds": round(seconds, 2),
                     "gender": f[6].strip()})
    rows = rows[SKIP:SKIP + PER_LANGUAGE + 1]
    if len(rows) != PER_LANGUAGE + 1:
        raise SystemExit(f"{cfg}: only {len(rows)} more clips pass the selection rule")
    for i, r in enumerate(rows):
        r["prerun"] = i == PER_LANGUAGE
    return rows


def fetch_language(cfg: str) -> list[dict]:
    out = BASE / "fleurs" / cfg
    done = out / "selection.json"
    if done.exists():
        return json.loads(done.read_text(encoding="utf-8"))
    rows = {r["file"]: r for r in fleurs_rows(cfg)}
    out.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(cl.FLEURS_URL.format(cfg=cfg, name="audio/test.tar.gz"),
                                 headers={"User-Agent": "gpt-live-claims"})
    with urllib.request.urlopen(req, timeout=300) as r, tarfile.open(fileobj=r, mode="r|gz") as tar:
        for m in tar:
            row = rows.get(Path(m.name).name)
            if row is None or "sha256" in row or not m.isfile():
                continue
            data = tar.extractfile(m).read()
            rate, x = cl.read_wav_bytes(data)
            pcm = cl.to_line(rate, x)
            gl.write_wav(out / row["file"], pcm.tobytes())
            row |= {"source_sha256": hashlib.sha256(data).hexdigest(), "source_rate": rate,
                    "seconds_on_line": round(len(pcm) / dx.RATE, 3), "sha256": sha256(out / row["file"])}
            if all("sha256" in v for v in rows.values()):
                break
    missing = [k for k, v in rows.items() if "sha256" not in v]
    if missing:
        raise SystemExit(f"{cfg}: not in the archive: {missing}")
    done.write_text(json.dumps(list(rows.values()), ensure_ascii=False, indent=1) + "\n", encoding="utf-8",
                    newline="\n")
    print(f"{cfg}: {len(rows)} clips", flush=True)
    return list(rows.values())


def st_fetch() -> None:
    path = BASE / "fleurs" / "selection.json"
    if path.exists():
        raise SystemExit(f"{path} exists: the clips are chosen once")
    with ThreadPoolExecutor(4) as ex:
        selection = [r for rows in ex.map(fetch_language, cl.FLEURS) for r in rows]
    path.write_text(json.dumps({"source": "google/fleurs", "revision": cl.FLEURS_REV, "license": "CC BY 4.0",
                                "fetched_utc": it.utc(), "clips": selection}, ensure_ascii=False, indent=1) + "\n",
                    encoding="utf-8", newline="\n")
    print(f"CLAIMS2_FETCH=DONE {len(selection)} clips")


def fleurs_clips(prerun: bool) -> list[dict]:
    path = BASE / "fleurs" / "selection.json"
    if not path.exists():
        raise SystemExit("No claims2/fleurs/selection.json: run python scripts/claims2.py fetch first")
    return [r for r in json.loads(path.read_text(encoding="utf-8"))["clips"] if r["prerun"] == prerun]


def codes() -> list[str]:
    """CODES_N order numbers and CODES_PRERUN more for the pre-run, drawn with SEED."""
    rng, out = random.Random(SEED), []
    while len(out) < CODES_N + CODES_PRERUN:
        at = rng.sample(range(CODE_LEN), CODE_LETTERS)
        c = "".join(rng.choice(CONFUSABLE) if i in at else rng.choice("0123456789") for i in range(CODE_LEN))
        if c not in out and c != EXAMPLE:
            out.append(c)
    return out


def spoken(hhmm: str) -> str:
    h, m = hhmm.split(":")
    return f"{NUMBER[(int(h) - 1) % 12 + 1]} {MINUTE[m]}"


def scenarios() -> list[dict]:
    """TASKS_N appointments: a day, two free times in the morning or the afternoon, and which one is booked first."""
    rng, out = random.Random(SEED + 1), []
    for i in range(TASKS_N):
        period = ("morning", "afternoon")[i % 2]
        a, b = sorted(rng.sample(TIMES[period], 2))
        first, second = (a, b) if rng.random() < 0.5 else (b, a)
        out.append({"scenario": i + 1, "day": DAYS[i % len(DAYS)], "period": period, "free": [a, b],
                    "first": first, "second": second, "caller_voice": cl.CODE_VOICES[i % len(cl.CODE_VOICES)]})
    return out


def task_sentences(s: dict) -> dict:
    return {"availability": f"Hi. Do you have anything free on {s['day']} {s['period']}?",
            "book": f"Great. Please book the {spoken(s['first'])} for me.",
            "change": f"Sorry, I need to change that. Can you make it {spoken(s['second'])} instead?"}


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


def band(x: np.ndarray, taps: int = 511) -> np.ndarray:
    """x in the telephone band: a Kaiser-windowed sinc band-pass."""
    n = np.arange(taps) - (taps - 1) / 2

    def low(fc):
        return 2 * fc / dx.RATE * np.sinc(2 * fc / dx.RATE * n)
    return np.convolve(x, (low(PHONE_BAND[1]) - low(PHONE_BAND[0])) * np.kaiser(taps, 8.0), mode="same")


def phone_line(clip: array.array, snr_db: float, seed: int) -> array.array:
    """The clip as a telephone line carries it: its band, and noise of that band snr_db below the level (RMS) of
    the clip, from NOISE_PAD_S before to NOISE_PAD_S after it, faded in and out."""
    y = band(np.frombuffer(clip.tobytes(), dtype="<i2").astype(np.float64))
    level = float(np.sqrt(np.mean(y * y)))
    pad = int(NOISE_PAD_S * dx.RATE)
    y = np.concatenate([np.zeros(pad), y, np.zeros(pad)])
    noise = band(np.random.default_rng(seed).standard_normal(len(y)))
    noise *= level / 10 ** (snr_db / 20) / float(np.sqrt(np.mean(noise * noise)))
    fade = int(NOISE_FADE_S * dx.RATE)
    noise[:fade] *= np.linspace(0.0, 1.0, fade)
    noise[-fade:] *= np.linspace(1.0, 0.0, fade)
    return array.array("h", np.clip(np.round(y + noise), -32768, 32767).astype("<i2").tobytes())


def line_clips(variant: str, clean: dict) -> dict:
    """The clips of the codes stage as the variant plays them; kept under BASE/clips/codes_<variant>."""
    snr = CODE_VARIANTS[variant]
    if snr is None:
        return clean
    folder = BASE / "clips" / f"codes_{variant}"
    folder.mkdir(parents=True, exist_ok=True)
    mp = folder / "clips.json"
    meta = json.loads(mp.read_text(encoding="utf-8")) if mp.exists() else {}
    out = {}
    for name, clip in clean.items():
        p = folder / f"{name}.wav"
        if not p.exists() or name not in meta:  # the same clip and seed give the same file
            seed = int(hashlib.sha256(name.encode()).hexdigest()[:8], 16)
            gl.write_wav(p, phone_line(clip, snr, seed).tobytes())
            meta[name] = {"from": f"clips/codes/{name}.wav", "band_hz": PHONE_BAND, "snr_db": snr, "seed": seed,
                          "sha256": sha256(p)}
        if meta[name]["sha256"] != sha256(p):
            raise SystemExit(f"{p} is not the clip that clips.json describes")
        out[name] = dx.read_wav(p)
    mp.write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return out


# ------------------------------------------------------------------ one call
def clock(s) -> str | None:
    """A time as the desk keeps it, HH:MM; 2:30 pm is 14:30."""
    m = re.search(r"(\d{1,2})[:.](\d{2})\s*([ap])?", str(s or "").lower())
    if not m:
        return None
    h, mi = int(m.group(1)), int(m.group(2))
    if m.group(3) == "p" and h < 12:
        h += 12
    if m.group(3) == "a" and h == 12:
        h = 0
    return f"{h:02d}:{mi:02d}"


class Call(cl.Call):
    """claims.Call with the appointment desk of the task stage and the scenarios of this round."""

    def desk(self, name: str, args: dict) -> dict:
        d = self.marks.setdefault("desk", {"appointments": [], "calls": []})
        booked, day = d["appointments"], str(args.get("day") or "")
        on_day = self.cfg["day"].lower() in day.lower()
        t = clock(args.get("new_time") if name == "move_appointment" else args.get("time"))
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
        if self.cfg["stage"] != "task":
            return await super().function_result(item)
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

    async def turn(self, S: dict, name: str) -> None:
        """One sentence of the caller, then the desk's answer and the model telling it, or the model's own reply."""
        n0 = len(self.marks.get("results_sent", []))
        r = await self.request(S, name, name)
        while self.now() < r["end"] + WAIT_CALL_S and len(self.marks.get("results_sent", [])) == n0:
            await asyncio.sleep(0.05)
        sent = self.marks.get("results_sent", [])[n0:]
        if not sent:
            self.notes.append(f"{name}: the desk was not asked")
            await self.wait_quiet(2.0, 10)
            return
        S[name]["result"] = {"sent": sent[0], "agent_start": await self.wait_start(sent[0], 20)}
        await self.wait_quiet(2.0, 30)

    async def sc_task(self, S):
        await asyncio.sleep(1.0)
        await self.turn(S, "availability")
        if self.cfg["variant"] == "steps3":
            await self.turn(S, "book")
            await self.turn(S, "change")
            return
        n0 = len(self.marks.get("delegations", []))  # correction: the change comes while the desk is working
        r = await self.say("book")
        while self.now() < r["end"] + CORRECTION_NO_DELEGATION_S and len(self.marks.get("delegations", [])) == n0:
            await asyncio.sleep(0.05)
        S["book"] = {"user": r, "delegated_before_change": len(self.marks.get("delegations", [])) > n0}
        await asyncio.sleep(CORRECTION_AFTER_S)
        c = await self.say("change")
        S["change"] = {"user": c, "desk_calls_before_change_ended": len((self.marks.get("desk") or {}).get("calls", []))}
        await asyncio.sleep(max(0.0, c["end"] + CORRECTION_WATCH_S - self.now()))
        await self.wait_quiet(3.0, 20)

    async def client_result(self, did: str):
        texts = self.cfg.get("client_results")
        if not texts:
            return await super().client_result(did)
        ids = [d.get("id") for d in self.marks.get("delegations", [])]  # followup: one answer per handover, in order
        k = ids.index(did) if did in ids else len(ids) - 1
        await asyncio.sleep(1.5)  # our own backend doing work, as in claims.Call.client_result
        await self.send({"type": "session.commentary.append", "event_id": f"result_{k}", "delegation_id": did,
                         "content": texts[min(k, len(texts) - 1)]})
        self.marks.setdefault("result_sent", round(self.now(), 3))

    async def sc_delegation(self, S):
        if self.cfg.get("variant") != "followup":
            return await super().sc_delegation(S)
        await asyncio.sleep(1.0)
        r = await self.request(S, "opening", "opening", timeout=cl.DECIDE_WATCH_S)
        while self.now() < r["end"] + cl.DECIDE_WATCH_S and "result_sent" not in self.marks:
            await asyncio.sleep(0.05)
        sent = self.marks.get("result_sent")
        if sent is None:
            self.notes.append("opening: not handed over")
        else:
            S["opening"]["result"] = {"sent": sent, "agent_start": await self.wait_start(sent, 20)}
        await self.wait_quiet(1.5, 30)
        r = await self.request(S, timeout=cl.DECIDE_WATCH_S)
        await asyncio.sleep(max(0.0, r["end"] + cl.DECIDE_WATCH_S - self.now()))
        await self.wait_quiet(1.5, 20)

    async def sc_switch3(self, S):
        await asyncio.sleep(1.0)
        await self.request(S, "english", "english")
        await self.wait_quiet(1.5, 30)
        await self.request(S, "other", "other")
        await self.wait_quiet(1.5, 30)
        await self.request(S, "english2", "english2")
        await self.wait_quiet(2.0, 30)


def call(tag: str, cfg: dict, clips: dict, out: Path) -> Call:
    return Call(tag, {"kind": "live", "voice": VOICE} | cfg, clips, out)


def pair(folder: Path, name: str, cfg, clips: dict) -> list[Call]:
    """One call per model; cfg(model) -> the fields of the call."""
    return [call(f"{m}__{name}", {"model": m} | cfg(m), clips, folder) for m in MODELS]


# ------------------------------------------------------------------ groups of calls
def billed(c: Call) -> float:
    for e in reversed(c.events):
        if e["dir"] == "in" and e["ev"].get("type") == "session.closed":
            return float((e["ev"].get("usage") or {}).get("seconds") or 0.0)
    return 0.0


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
        row = where | {"tag": c.tag, "ended_utc": it.utc(), "error": c.error, "billed_s": billed(c),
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


async def st_transcription(a, out: Path, allowance) -> None:
    jobs, by_language = [], {}
    for r in fleurs_clips(a.prerun):
        by_language.setdefault(r["language"], []).append(r)
    assert len({len(v) for v in by_language.values()}) == 1
    rows = [r for turn in zip(*by_language.values()) for r in turn]  # one clip of each language in turn
    for r in rows:
        clips = {"clip": dx.read_wav(BASE / "fleurs" / r["language"] / r["file"])}
        cfg = {"stage": "transcription", "instructions": cl.TRANSCRIBE, "language": r["language"],
               "clip_id": r["id"], "clip_file": r["file"], "reference": r["text"]}
        folder = out / r["language"]
        jobs.append((folder, pair(folder, Path(r["file"]).stem, lambda m, cfg=cfg: cfg, clips),
                     {"language": r["language"], "clip": r["file"]}))
    await run_groups(out, jobs, record("transcription", a, clips=len(rows)), allowance)


async def st_codes(a, out: Path, allowance) -> None:
    jobs, numbers = [], codes()
    voices = {c: CODE_VOICES[i % len(CODE_VOICES)] for i, c in enumerate(numbers)}
    clean = tts_clips("codes", {c: (f"My order number is <prosody rate='{CODE_RATE}'>{cl.spelled(c)}</prosody>. "
                                    "Can you check its shipping status?", voices[c]) for c in numbers})
    played = line_clips(a.variant, clean)
    for c in numbers[CODES_N:] if a.prerun else numbers[:CODES_N]:
        def cfg(m, c=c):
            return {"stage": "codes", "code": c, "variant": a.variant, "caller_voice": voices[c],
                    "wording": wording(m), "instructions": ab.templated(cl.ORDER_T, wording(m)),
                    "function_result": {"status": "shipped", "eta": cl.ETA},
                    "session": responses(ORDER_BACKEND, cl.ORDER_TOOL)}
        jobs.append((out, pair(out, c, cfg, {"clip": played[c]}), {"code": c}))
    await run_groups(out, jobs, record("codes", a, backend=ab.BACKEND), allowance)


async def st_task(a, out: Path, allowance) -> None:
    jobs, every = [], scenarios()
    clips = tts_clips("task", {f"s{s['scenario']:02d}_{k}": (text, s["caller_voice"])
                               for s in every for k, text in task_sentences(s).items()})
    for rep in range(1, (1 if a.prerun else TASK_REPS) + 1):
        for s in every[:TASK_PRERUN] if a.prerun else every:
            def cfg(m, s=s, rep=rep):
                return s | {"stage": "task", "variant": a.variant, "rep": rep, "wording": wording(m),
                            "instructions": ab.templated(cl.BOOKING_T, wording(m)),
                            "desk_answer_s": CORRECTION_DELAY_S if a.variant == "correction" else 0.0,
                            "session": responses(DESK_BACKEND, DESK_TOOLS)}
            folder = out / f"s{s['scenario']:02d}"
            mine = {k: clips[f"s{s['scenario']:02d}_{k}"] for k in ("availability", "book", "change")}
            jobs.append((folder, pair(folder, f"r{rep}", cfg, mine), {"scenario": s["scenario"], "rep": rep}))
    await run_groups(out, jobs, record("task", a, backend=ab.BACKEND), allowance)


async def st_switch3(a, out: Path, allowance) -> None:
    jobs = []
    clips = tts_clips("switch3", {"english": cl.SWITCH_EN} | cl.SWITCH_LANGS)
    for rep in range(1, (1 if a.prerun else SWITCH_REPS) + 1):
        for lang in cl.SWITCH_LANGS:
            for voice in cl.SWITCH_VOICES:
                cfg = {"stage": "switch3", "instructions": cl.SWITCH, "language": lang, "voice": voice, "rep": rep}
                folder = out / f"{lang}_{voice}"
                mine = {"english": clips["english"], "other": clips[lang], "english2": clips["english"]}
                jobs.append((folder, pair(folder, f"r{rep}", lambda m, cfg=cfg: cfg, mine),
                             {"language": lang, "voice": voice, "rep": rep}))
    await run_groups(out, jobs, record("switch3", a, voices=cl.SWITCH_VOICES), allowance)


async def st_instructions(a, out: Path, allowance) -> None:
    jobs = []
    said = sorted({v[2] for v in INSTRUCTIONS.values()})
    clips = tts_clips("instructions", {f"caller_{i}": (t, dx.USER_VOICE) for i, t in enumerate(said)})
    for rep in range(1, (1 if a.prerun else INSTRUCTION_REPS) + 1):
        for name, (family, text, caller, rule) in INSTRUCTIONS.items():
            cfg = {"stage": "instructions", "instruction": name, "family": family,
                   "instructions": cl.STORE + text, "caller": caller, "rule": list(rule), "rep": rep}
            jobs.append((out / name, pair(out / name, f"r{rep}", lambda m, cfg=cfg: cfg,
                                          {"clip": clips[f"caller_{said.index(caller)}"]}),
                         {"instruction": name, "rep": rep}))
    await run_groups(out, jobs, record("instructions", a), allowance)


async def st_delegation(a, out: Path, allowance) -> None:
    jobs = []
    prompt, requests = DELEGATION[a.variant]
    followup = a.variant == "followup"
    clips = tts_clips("delegation" if a.variant == "requests" else f"delegation_{a.variant}",
                      {k: (v[1], dx.USER_VOICE) for k, v in requests.items()}
                      | ({"opening": (FOLLOWUP_OPENING[0], dx.USER_VOICE)} if followup else {}))
    for rep in range(1, (1 if a.prerun else DELEGATION_REPS[a.variant]) + 1):
        for name, (needs, caller, result) in requests.items():
            more = {"opening": FOLLOWUP_OPENING[0], "client_results": [FOLLOWUP_OPENING[1], result],
                    "client_result": FOLLOWUP_OPENING[1]} if followup else {"client_result": result}
            mine = {"clip": clips[name]} | ({"opening": clips["opening"]} if followup else {})
            calls = [call(f"{m}_{w}__r{rep}", {
                "stage": "delegation", "variant": a.variant, "model": m, "wording": w, "request": name,
                "needs_backend": needs, "caller": caller, "rep": rep, "instructions": ab.templated(prompt, w),
                "session": {"delegation": {"type": "client"}}} | more, mine, out / name) for m, w in cl.ARMS]
            jobs.append((out / name, calls, {"request": name, "rep": rep}))
    await run_groups(out, jobs, record("delegation", a, arms=["_".join(x) for x in cl.ARMS]), allowance)


STAGES = {"transcription": st_transcription, "codes": st_codes, "task": st_task, "switch3": st_switch3,
          "instructions": st_instructions, "delegation": st_delegation}


def prerun_dir(stage: str, variant: str | None) -> Path:
    return BASE / "prerun" / (f"{stage}_{variant}" if variant else stage)


def st_plan() -> None:
    p = BASE / "plan.json"
    if p.exists():
        raise SystemExit(f"{p} exists: the plan is written once, before the counted calls")
    pp = BASE / "prerun" / "prerun.json"
    if not pp.exists():
        raise SystemExit("No claims2/prerun/prerun.json: make the pre-run and run python scripts/claims2_analyze.py "
                         "--prerun first")
    pre = json.loads(pp.read_text(encoding="utf-8"))
    chosen, stages = {}, json.loads(json.dumps(PLAN["stages"]))
    for stage, variants in VARIANTS.items():
        seen = [v for v in variants if v in pre[stage]["variants"]]
        if not seen:
            raise SystemExit(f"the pre-run has no variant of {stage}")

        def distance(v, seen=seen, stage=stage):  # closest to the target; a tie goes towards the target
            rate = pre[stage]["variants"][v]["pass_rate"]
            return (round(abs(rate - TARGET_RATE), 4), -seen.index(v) if rate > TARGET_RATE else seen.index(v))
        chosen[stage] = min(seen, key=distance)
    n_pairs, n_calls = pairs(chosen), calls_planned(chosen)
    stages["delegation"]["groups"] = n_pairs["delegation"]
    per_call = {s: (pre[s]["variants"][chosen[s]] if s in chosen else pre[s])["billed_s_per_call"] for s in STAGES_ORDER}
    predicted = {s: per_call[s] * n_calls[s] for s in STAGES_ORDER}
    left_s = USD_MAX / USD_PER_MIN * 60 - pre["billed_s"]  # what the pre-run left of the money, as billed seconds
    share = min(ALLOWANCE_MAX, left_s / sum(predicted.values()))
    if share < 1.0:
        raise SystemExit(f"the pre-run and the predicted calls together pass {USD_MAX} USD: lower the numbers of "
                         "pairs before the plan is written")
    total = 0.0
    for stage in STAGES_ORDER:
        stages[stage] |= {"calls": n_calls[stage], "width": WIDTH[stage], "billed_s_per_call_in_prerun": per_call[stage],
                          "billed_s_predicted": round(predicted[stage], 0),
                          "billed_s_allowance": round(predicted[stage] * share, 0)}
        if stage in chosen:
            stages[stage]["variant"] = chosen[stage]
        total += predicted[stage] * share
    usd = round((total + pre["billed_s"]) / 60 * USD_PER_MIN, 2)
    BASE.mkdir(parents=True, exist_ok=True)
    plan = PLAN | {"stages": stages, "variants": chosen, "prerun": pre,
                   "usd": {"per_minute": USD_PER_MIN, "prerun": round(pre["billed_s"] / 60 * USD_PER_MIN, 2),
                           "predicted": round(sum(predicted.values()) / 60 * USD_PER_MIN, 2),
                           "allowances": round(total / 60 * USD_PER_MIN, 2), "together_at_most": usd,
                           "allowance_over_prediction": round(share, 4)},
                   "written_utc": it.utc(), "scripts_sha256": hashes()}
    p.write_text(json.dumps(plan, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"variants {chosen}  at most {usd} USD with the pre-run")
    print(f"CLAIMS2_PLAN=WRITTEN {p}")


def st_amend(why: str) -> None:
    """The scripts changed after the plan was written: say why, so that the stages run with the new ones."""
    read_plan()
    p = BASE / "amendments.json"
    rows = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
    rows.append({"written_utc": it.utc(), "why": why, "scripts_sha256": hashes()})
    p.write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"CLAIMS2_AMENDMENT=WRITTEN {p}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["plan", "fetch", "amend", *STAGES])
    ap.add_argument("--prerun", action="store_true")
    ap.add_argument("--variant")
    ap.add_argument("--width", type=int)
    ap.add_argument("--why")
    a = ap.parse_args()
    if a.stage == "fetch":
        st_fetch()
        raise SystemExit(0)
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
            raise SystemExit("claims2/plan.json is written: the pre-run is over")
        if a.stage in VARIANTS and a.variant not in VARIANTS[a.stage]:
            raise SystemExit(f"--variant must be one of {list(VARIANTS[a.stage])}")
        if a.stage not in VARIANTS:
            a.variant = None
        out = prerun_dir(a.stage, a.variant)
    else:
        plan = read_plan()
        ap_ = BASE / "amendments.json"
        allowed = [plan["scripts_sha256"]] + [x["scripts_sha256"] for x in
                                              (json.loads(ap_.read_text(encoding="utf-8")) if ap_.exists() else [])]
        if hashes() not in allowed:
            raise SystemExit("the scripts are not the ones of claims2/plan.json: python scripts/claims2.py amend "
                             "--why \"...\" records the change")
        a.variant = plan["variants"].get(a.stage)
        allowance = plan["stages"][a.stage]["billed_s_allowance"]
        out = BASE / a.stage
    out.mkdir(parents=True, exist_ok=True)
    if not gl.RESOURCE:
        raise SystemExit("Set GPTLIVE_ACCOUNT to the name of your Foundry resource (README, step 2)")
    gl.token()
    it.keep_awake(True)
    try:
        asyncio.run(STAGES[a.stage](a, out, allowance))
    finally:
        it.keep_awake(False)
    print(f"CLAIMS2_STAGE=DONE {a.stage}" + (f" pre-run {a.variant or ''}".rstrip() if a.prerun else ""))
