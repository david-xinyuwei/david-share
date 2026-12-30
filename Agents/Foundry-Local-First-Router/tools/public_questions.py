"""Build a larger question file from two public question sets, to compare selectors on questions nobody wrote for this repository.

    python tools/public_questions.py --out runs/public_questions.jsonl

40 calculations from MGSM (juletxara/mgsm, CC BY-SA 4.0) and 80 multiple-choice questions from Global-MMLU-Lite
(CohereLabs/Global-MMLU-Lite, Apache 2.0), each in English and in Chinese, always the same random sample. The text is downloaded
from Hugging Face and is not part of this repository. tools/collect.py and tools/calibrate.py read the file with --questions.
"""
from __future__ import annotations

import argparse
import json
import random
import urllib.parse
import urllib.request
from pathlib import Path


def rows(dataset: str, language: str, count: int) -> list[dict]:
    got: list[dict] = []
    while len(got) < count:
        query = urllib.parse.urlencode({"dataset": dataset, "config": language, "split": "test", "offset": len(got), "length": 100})
        with urllib.request.urlopen(f"https://datasets-server.huggingface.co/rows?{query}", timeout=60) as page:
            new = [r["row"] for r in json.load(page)["rows"]]
        if not new:
            raise RuntimeError(f"{dataset} ({language}) has only {len(got)} rows; {count} were expected")
        got += new
    return got


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    pick, out = random.Random(20261230), []

    en, zh = (rows("juletxara/mgsm", language, 250) for language in ("en", "zh"))
    for i in sorted(pick.sample(range(250), 40)):
        rule = {"type": "numeric", "expected": en[i]["answer_number"], "tolerance": 0}
        out.append({"id": f"M{i:03d}", "kind": "math", "en": en[i]["question"].removeprefix("Question: ") + "\nReply with only the final number.",
                    "zh": zh[i]["question"].removeprefix("问题：") + "\n只回复最后的数字。", "answer_en": rule, "answer_zh": rule})

    en, zh = ({r["sample_id"]: r for r in rows("CohereLabs/Global-MMLU-Lite", language, 400)} for language in ("en", "zh"))
    same = sorted(k for k in set(en) & set(zh) if en[k]["answer"] == zh[k]["answer"])  # a few rows name another option in the two languages

    def options(row: dict, ending: str) -> str:
        # Numbered, not lettered: d3.1-nano itself chooses between A and B, and letters in the question pull its score.
        return "\n".join([row["question"].strip(), *(f"{n}. {row['option_' + letter]}" for n, letter in enumerate("abcd", 1)), ending])

    for k in sorted(pick.sample(same, 80)):
        rule = {"type": "exact", "expected": str("ABCD".index(en[k]["answer"]) + 1)}
        out.append({"id": f"K{k}", "kind": "knowledge", "en": options(en[k], "Reply with only the number of the right option."),
                    "zh": options(zh[k], "只回复正确选项的编号。"), "answer_en": rule, "answer_zh": rule})

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("".join(json.dumps(q, ensure_ascii=False) + "\n" for q in out), encoding="utf-8", newline="\n")
    print(f"{len(out)} questions, each in English and Chinese, are in {args.out}")


if __name__ == "__main__":
    main()
