"""Choose the cut-off for the on-device model you use, from what the selector said and what that model got right.

    python tools/calibrate.py --selector runs/selector.jsonl --on-device runs/on_device.jsonl

A question counts as hard when the on-device model answered it wrongly. "on_these_questions" shows the cut-off on the
questions it was chosen from. "on_new_questions" is the figure to rely on: every question is judged with a cut-off that
was chosen without it. --cutoff 0.33 shows what a cut-off you already have does on these questions.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def separation(rows: list[dict]) -> float:
    """Chance that a hard question gets a higher score than an easy one: 0.5 is a coin toss, 1 is perfect."""
    hard, easy = [r["p"] for r in rows if not r["right"]], [r["p"] for r in rows if r["right"]]
    return sum((h > e) + 0.5 * (h == e) for h in hard for e in easy) / (len(hard) * len(easy))


def separation_range(rows: list[dict], draws: int = 2000) -> list[float]:
    """Where 95% of the separations fall when the questions are drawn again, each together with its translations."""
    by_id, chance, seen = {}, random.Random(0), []
    for r in rows:
        by_id.setdefault(r["id"], []).append(r)
    for _ in range(draws):
        drawn = [r for i in chance.choices(list(by_id), k=len(by_id)) for r in by_id[i]]
        if len({r["right"] for r in drawn}) == 2:
            seen.append(separation(drawn))
    seen.sort()
    return [round(seen[int(share * len(seen))], 2) for share in (0.025, 0.975)]


def choose(rows: list[dict], allowed_misses: float) -> float:
    """The highest cut-off that keeps at most this share of the hard questions on the device."""
    hard = sorted(r["p"] for r in rows if not r["right"])
    return hard[int(allowed_misses * len(hard))]


def rounded_down(cutoff: float) -> float:
    """Two decimals, never rounded up: the question the cut-off was taken from has to go to the cloud still."""
    return math.floor(cutoff * 100) / 100


def left_out(rows: list[dict], allowed_misses: float) -> list[bool]:
    """Which questions go to the cloud when each is judged without itself. Its translations are left out with it."""
    cutoffs = {i: choose([r for r in rows if r["id"] != i], allowed_misses) for i in {r["id"] for r in rows}}
    return [r["p"] >= cutoffs[r["id"]] for r in rows]


def report(rows: list[dict], to_cloud: list[bool]) -> dict:
    hard = [up for r, up in zip(rows, to_cloud) if not r["right"]]
    easy = [up for r, up in zip(rows, to_cloud) if r["right"]]
    return {"questions": len(rows), "sent_to_cloud": sum(to_cloud), "hard": len(hard),
            "hard_kept_on_device": hard.count(False), "easy": len(easy), "easy_sent_to_cloud": easy.count(True)}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--questions", type=Path, default=ROOT / "data" / "questions.jsonl")
    parser.add_argument("--selector", type=Path, required=True)
    parser.add_argument("--on-device", type=Path, required=True)
    parser.add_argument("--allowed-misses", type=float, default=0.2, help="share of the hard questions that may stay on the device")
    parser.add_argument("--cutoff", type=float, help="do not choose; show what this cut-off does")
    args = parser.parse_args()

    known = {q["id"] for q in load(args.questions)}
    scores = {(r["id"], r["lang"]): r["p_cloud"] for r in load(args.selector)}
    answers = [r for r in load(args.on_device) if r["id"] in known]
    missing = [(r["id"], r["lang"]) for r in answers if (r["id"], r["lang"]) not in scores]
    if missing:
        raise SystemExit(f"{len(missing)} answered questions have no selector score, for example {missing[0]}")
    rows = [{"id": r["id"], "lang": r["lang"], "p": scores[(r["id"], r["lang"])], "right": r["right"]} for r in answers]
    if len({r["id"] for r in rows if not r["right"]}) < 2 or not any(r["right"] for r in rows):
        raise SystemExit("Choosing a cut-off takes at least two questions the on-device model got wrong and one it got right.")

    by_language = {}
    for lang in sorted({r["lang"] for r in rows}):
        mine = [r for r in rows if r["lang"] == lang]
        if len({r["right"] for r in mine}) == 2:  # it takes a hard and an easy question to tell them apart
            by_language[lang] = round(separation(mine), 3)
    result = {"on_device_model": answers[0]["model"], "separation": round(separation(rows), 3),
              "separation_95_percent_range": separation_range(rows), "separation_by_language": by_language}
    if args.cutoff is not None:
        result |= {"cutoff": args.cutoff, "on_these_questions": report(rows, [r["p"] >= args.cutoff for r in rows])}
    else:
        cutoff = rounded_down(choose(rows, args.allowed_misses))
        result |= {"cutoff": cutoff, "on_these_questions": report(rows, [r["p"] >= cutoff for r in rows]),
                   "on_new_questions": report(rows, left_out(rows, args.allowed_misses))}
    print(json.dumps(result, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
