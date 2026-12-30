"""Run every question of a question file and write one line per answer.

    python tools/collect.py selector  --out runs/selector.jsonl    the score the selector gives (this computer only)
    python tools/collect.py on-device --out runs/on_device.jsonl   the on-device model alone (this computer only)
    python tools/collect.py router    --out runs/router.jsonl      the whole chain; hard questions go to the cloud and are billed
    python tools/collect.py cloud     --out runs/cloud.jsonl       the cloud model alone; every question is billed

The first two are what tools/calibrate.py needs. A question may be written in one language only: leave out the two fields of the
other one. A run can be split over processes with --part 0/4 ... 3/4.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

from grading import is_right  # noqa: E402
from localfirst.config import load_config  # noqa: E402


def questions(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("what", choices=("selector", "on-device", "router", "cloud"))
    parser.add_argument("--questions", type=Path, default=ROOT / "data" / "questions.jsonl")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--model", help="Foundry Local alias; default: the one in the configuration")
    parser.add_argument("--threads", type=int)
    parser.add_argument("--part", default="0/1")
    args = parser.parse_args()
    part, parts = map(int, args.part.split("/"))
    config = load_config()
    chosen = questions(args.questions)[part::parts]

    if args.what == "selector":
        from localfirst.selector import D3Selector

        selector = D3Selector(config.selector_path, args.threads, config.selector_both_orders)
        name, run = Path(config.selector_path).name, lambda q, lang: {"p_cloud": selector.p_cloud(q[lang])}
    elif args.what == "router":
        from localfirst import PlaceFailed, open_router

        router = open_router(config)
        name = "router"

        def run(q, lang):
            before = router.cloud.input_tokens, router.cloud.output_tokens
            try:
                a = router.ask(q[lang])
            except PlaceFailed as error:
                return {"place": error.place, "p_cloud": error.p_cloud, "error": str(error), "right": False}
            return {"place": a.place, "p_cloud": a.p_cloud, "answered_by": a.model, "answer": a.text,
                    "right": is_right(a.text, q[f"answer_{lang}"]), "selector_seconds": round(a.selector_seconds, 3),
                    "answer_seconds": round(a.answer_seconds, 3), "cloud_input_tokens": router.cloud.input_tokens - before[0],
                    "cloud_output_tokens": router.cloud.output_tokens - before[1]}
    elif args.what == "cloud":
        from localfirst.engines import CloudModel

        cloud = CloudModel(config.cloud_endpoint, config.cloud_deployment, config.cloud_effort)
        name = cloud.name

        def run(q, lang):
            before = cloud.input_tokens, cloud.output_tokens
            text = cloud.answer(q[lang])
            return {"answer": text, "right": is_right(text, q[f"answer_{lang}"]),
                    "cloud_input_tokens": cloud.input_tokens - before[0], "cloud_output_tokens": cloud.output_tokens - before[1]}
    else:
        from localfirst.engines import OnDeviceModel

        model = OnDeviceModel(args.model or config.on_device_model, config.context_tokens)
        name = model.name

        def run(q, lang):
            text = model.answer(q[lang])
            return {"answer": text, "right": is_right(text, q[f"answer_{lang}"])}

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="\n") as out:
        for lang in ("en", "zh"):
            for q in (q for q in chosen if lang in q):
                started = time.perf_counter()
                row = {"id": q["id"], "lang": lang, "model": name, **run(q, lang)}
                row["seconds"] = round(time.perf_counter() - started, 3)
                out.write(json.dumps(row, ensure_ascii=False) + "\n")
                out.flush()


if __name__ == "__main__":
    main()
