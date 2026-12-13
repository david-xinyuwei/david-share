"""Second retests (13 December 2026): the three rows of result 7 that the first run left as likely (p below 0.05
for the row alone, not after the correction over all rows), measured again with new calls of interruption.py.

The plan (PLAN below) is written before the calls: `retest2.py plan` saves it with the time and the hashes of the
scripts, and no stage starts without it. Both stages run the calls of interruption.py as they are:

  question_stop  the cut-in question and "Stop.", with the three instructions and both voices: 10 rounds, 60 calls
                 per model and interruption (the first run had 30)
  backchannel    "Mm-hmm." with the one-line instructions and both voices: 15 rounds, 30 calls per model (the first
                 run had 10)

    python scripts/retest2.py plan
    python scripts/retest2.py <stage> [--canary]

Everything is written under $GPTLIVE_OUT/retest2/, never over the records of the first runs or of retest.py. A stage
can be started again: finished pairs are skipped. --canary makes one pair per interruption with the first voice and
the first instructions of the stage under retest2/canary/, to see that it works; those calls are not counted.
interruption_analyze.py with GPTLIVE_OUT set to $GPTLIVE_OUT/retest2 turns the calls into retest2/interruption.json,
and evidence.py tests the planned rows.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gptlive as gl  # noqa: E402
import interruption as it  # noqa: E402

MODELS = it.MODELS
BASE = it.OUT / "retest2"  # the plan and the counted calls
SCRIPTS = ("gptlive.py", "duplex.py", "interruption.py", "retest2.py")

PLAN = {
    "written": "before the first call of the second retests",
    "why": "The first run of the interruption test left three rows of evidence.json as likely: p below 0.05 for the "
           "row alone, but not after the correction over all its rows. Each is measured again with new calls and "
           "the same code: twice as many calls per model for the two times, three times as many for the pauses.",
    "rules": {
        "sample": "the numbers of calls below are fixed in advance; no stage is stopped or extended because of what "
                  "its calls show",
        "failed_calls": "a call that ends with an error stays in the record and is reported; its pair is not made "
                        "again",
        "canary": "calls under retest2/canary/ only show that a stage runs; they are not counted",
        "counted": "every row counts its calls by the rule the first run used for that row: interruption_analyze.py "
                   "and evidence.py, unchanged",
        "tests": "two-sided, the tests of evidence.py; the three planned rows are corrected together (Holm)",
        "first_runs": "the records of the first runs and of retest.py are not changed and their calls are not added "
                      "here",
    },
    "stages": {
        "question_stop": {"reps": 10, "per_model": 120, "per_probe": 60, "voices": it.VOICES,
                          "prompts": list(it.PROMPTS), "probes": ["question", "stop"]},
        "backchannel": {"reps": 15, "per_model": 30, "per_probe": 30, "voices": it.VOICES, "prompts": ["one-line"],
                        "probes": ["backchannel"]},
    },
    "rows": [
        {"key": "retest2_cut_in_answer", "retests": "cut_in_answer", "stage": "question_stop", "test": "wilcoxon",
         "measure": "seconds from the end of the cut-in question to the start of the answer, pairs in which both "
                    "calls count and both answered"},
        {"key": "retest2_stop_time_stop", "retests": "stop_time_stop", "stage": "question_stop", "test": "wilcoxon",
         "measure": "seconds from \"Stop.\" until the model stopped, pairs in which both calls count and both "
                    "models stopped"},
        {"key": "retest2_backchannel_one_line", "retests": "backchannel_one_line", "stage": "backchannel",
         "test": "fisher", "measure": "calls in which the model paused after \"Mm-hmm.\", of the calls that count"},
    ],
}


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def st_plan() -> None:
    p = BASE / "plan.json"
    if p.exists():
        raise SystemExit(f"{p} exists: the plan is written once, before the calls")
    here = Path(__file__).resolve().parent
    BASE.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(PLAN | {"written_utc": it.utc(), "scripts_sha256": {n: sha256(here / n) for n in SCRIPTS}},
                            ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"RETEST2_PLAN=WRITTEN {p}")


async def stage(name: str, canary: bool) -> None:
    s = PLAN["stages"][name]
    it.OUT = BASE / "canary" if canary else BASE  # interruption.run writes under it.OUT / "interruption"
    await it.run(argparse.Namespace(reps=1 if canary else s["reps"], voices=s["voices"][:1] if canary else s["voices"],
                                    prompts=s["prompts"][:1] if canary else s["prompts"], probes=s["probes"]))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["plan", *PLAN["stages"]])
    ap.add_argument("--canary", action="store_true")
    a = ap.parse_args()
    if a.stage == "plan":
        st_plan()
        raise SystemExit(0)
    if not (BASE / "plan.json").exists():
        raise SystemExit("No retest2/plan.json: run python scripts/retest2.py plan first, before any call")
    if not gl.RESOURCE:
        raise SystemExit("Set GPTLIVE_ACCOUNT to the name of your Foundry resource (README, step 2)")
    gl.token()
    it.keep_awake(True)
    try:
        asyncio.run(stage(a.stage, a.canary))
    finally:
        it.keep_awake(False)
    print(f"RETEST2_STAGE=DONE {a.stage}" + (" canary" if a.canary else ""))
