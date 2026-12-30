"""python -m localfirst "your question"          one answer
python -m localfirst                          keep asking until an empty line
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import sys

from . import PlaceFailed, open_router

PLACES = {"on_device": "on this computer", "cloud": "in the cloud"}


def show(answer, cutoff: float, as_json: bool) -> None:
    if as_json:
        print(json.dumps(dataclasses.asdict(answer), ensure_ascii=False))
        return
    if answer.p_cloud is None:
        why = "you asked to keep it here"
    else:
        why = f"score {answer.p_cloud:.2f}, cut-off {cutoff:.2f}"
    print(f"answered  {PLACES[answer.place]} by {answer.model} ({why})")
    print(f"time      selector {answer.selector_seconds:.1f} s, answer {answer.answer_seconds:.1f} s")
    print(answer.text)


def main() -> int:
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="python -m localfirst", description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("question", nargs="?")
    parser.add_argument("--keep-on-device", action="store_true", help="never contact the cloud for these questions")
    parser.add_argument("--json", action="store_true", help="one JSON object per answer")
    args = parser.parse_args()

    router = open_router(sign_in=not args.keep_on_device)
    failed = False
    try:
        while True:
            question = args.question if args.question is not None else input("\nquestion> ")
            if not question.strip():
                break
            try:
                show(router.ask(question, keep_on_device=args.keep_on_device), router.cutoff, args.json)
            except PlaceFailed as error:
                failed = True
                print(f"no answer: {error}", file=sys.stderr)
            if args.question is not None:
                break
    except (EOFError, KeyboardInterrupt):
        pass
    finally:
        router.close()
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
