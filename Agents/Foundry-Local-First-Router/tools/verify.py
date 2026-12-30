"""Ask the real models the two example questions of the README and check where they were answered and whether they are right.

The cloud model is asked once. The report goes to verify.json next to the settings; the exit code is 1 when a check fails.
"""
from __future__ import annotations

import dataclasses
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

from grading import is_right  # noqa: E402
from localfirst import PlaceFailed, load_config  # noqa: E402
from localfirst.config import HOME  # noqa: E402
from localfirst.engines import CloudModel, OnDeviceModel  # noqa: E402
from localfirst.router import LocalFirstRouter  # noqa: E402
from localfirst.selector import D3Selector  # noqa: E402

EASY, HARD = "HS08", "HM06"


class Recorder:
    """Passes every call on and counts it, so that 'the cloud was not asked' is observed and not assumed."""

    def __init__(self, engine):
        self.engine, self.name, self.calls = engine, engine.name, 0

    def answer(self, question: str) -> str:
        self.calls += 1
        return self.engine.answer(question)

    def close(self) -> None:
        self.engine.close()


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    rows = {}
    for line in (ROOT / "data" / "questions.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        rows[row["id"]] = row
    config, checks = load_config(), []

    def check(name: str, ok: bool, seen: str) -> None:
        checks.append({"name": name, "status": "PASS" if ok else "FAIL", "seen": seen})
        print(f"{checks[-1]['status']}  {name}\n      {seen}", flush=True)

    selector, on_device = D3Selector(config.selector_path, both_orders=config.selector_both_orders), OnDeviceModel(config.on_device_model, config.context_tokens)
    cloud = Recorder(CloudModel(config.cloud_endpoint, config.cloud_deployment, config.cloud_effort))
    router = LocalFirstRouter(selector, on_device, cloud, config.cutoff)
    try:
        for lang in ("en", "zh"):
            answer = router.ask(rows[EASY][lang])
            check(f"easy question ({lang}): answered on this computer, correctly",
                  answer.place == "on_device" and cloud.calls == 0 and is_right(answer.text, rows[EASY][f"answer_{lang}"]),
                  f"score {answer.p_cloud:.2f}, {answer.model}, {answer.text[:60]!r}")

        kept = router.ask(rows[HARD]["en"], keep_on_device=True)
        check("hard question, kept on the device: the cloud is not asked", kept.place == "on_device" and cloud.calls == 0,
              f"{kept.model}, {kept.text[:60]!r}")

        try:
            answer = router.ask(rows[HARD]["en"])
            check("hard question: answered in the cloud, correctly",
                  answer.place == "cloud" and cloud.calls == 1 and is_right(answer.text, rows[HARD]["answer_en"]),
                  f"score {answer.p_cloud:.2f}, {answer.model}, {answer.text[:60]!r}")
        except PlaceFailed as error:
            check("hard question: answered in the cloud, correctly", False, str(error))

        nowhere = LocalFirstRouter(selector, on_device, CloudModel("https://127.0.0.1:9", config.cloud_deployment, timeout=5), config.cutoff)
        try:
            answer = nowhere.ask(rows[HARD]["en"])
            check("hard question with the cloud out of reach: an error, not a guess", False, dataclasses.asdict(answer)["text"][:60])
        except PlaceFailed as error:
            check("hard question with the cloud out of reach: an error, not a guess", error.place == "cloud", str(error)[:110])
    finally:
        router.close()

    passed = all(c["status"] == "PASS" for c in checks)
    report = {"status": "PASS" if passed else "FAIL", "finished": datetime.now().astimezone().isoformat(timespec="seconds"),
              "cutoff": config.cutoff, "checks": checks}
    (HOME / "verify.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n{report['status']}  {sum(c['status'] == 'PASS' for c in checks)}/{len(checks)} checks, report: {HOME / 'verify.json'}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
