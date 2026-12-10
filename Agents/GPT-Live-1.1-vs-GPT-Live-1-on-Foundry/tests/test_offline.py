"""Offline tests: no sign-in, no network. Run from the repository folder:

    python -m unittest discover -s tests
"""
from __future__ import annotations

import array
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
RESULTS = ROOT / "results"
sys.path.insert(0, str(SCRIPTS))
import ab_run  # noqa: E402
import report_figures  # noqa: E402


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def run(script: str, *args: str, **env) -> subprocess.CompletedProcess:
    e = dict(os.environ, PYTHONUTF8="1")
    for k in ("GPTLIVE_ACCOUNT", "GPTLIVE_RESOURCE_GROUP"):
        e.pop(k, None)
    e.update(env)
    return subprocess.run([sys.executable, str(SCRIPTS / script), *args], env=e, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", cwd=ROOT)


class RebuildFromRecords(unittest.TestCase):
    """The published numbers come back when the scripts run again on the published records."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name)
        for f in RESULTS.glob("*.json"):
            if f.name not in ("summary.json", "languages_table.json", "report_figures.json"):
                shutil.copy2(f, cls.out / f.name)
        cls.steps = [run("ab_run.py", "summary", GPTLIVE_OUT=str(cls.out)),
                     run("analyze_languages.py", GPTLIVE_OUT=str(cls.out)),
                     run("report_figures.py", GPTLIVE_OUT=str(cls.out))]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_scripts_exit_zero(self):
        for r in self.steps:
            self.assertEqual(r.returncode, 0, r.stderr[-1500:])

    def test_summary(self):
        new, old = load(self.out / "summary.json"), load(RESULTS / "summary.json")
        for s in (new, old):
            s.pop("run_folder"), s.pop("account")
        self.assertEqual(new, old)

    def test_language_table(self):
        self.assertEqual(load(self.out / "languages_table.json"), load(RESULTS / "languages_table.json"))

    def test_report_figures(self):
        self.assertEqual(load(self.out / "report_figures.json"), load(RESULTS / "report_figures.json"))


class Evidence(unittest.TestCase):
    def test_audio_clips_match_their_hashes(self):
        clips = load(ROOT / "media" / "clips.json")
        listed = set()
        for c in clips:
            data = (ROOT / "media" / c["file"]).read_bytes()
            self.assertEqual(len(data), c["bytes"], c["file"])
            self.assertEqual(hashlib.sha256(data).hexdigest(), c["sha256"], c["file"])
            listed.add(c["file"])
        on_disk = {p.relative_to(ROOT / "media").as_posix() for p in (ROOT / "media").rglob("*.mp3")}
        self.assertEqual(on_disk, listed)

    def test_judgement_quotes_are_in_the_records(self):
        X = {m["tag"]: m for m in load(RESULTS / "duplex.json")}
        J = load(RESULTS / "duplex_judgement.json")["sessions"]
        self.assertEqual({j["tag"] for j in J}, set(X))
        for j in J:
            for q, f in (("side_talk_quote", "side_talk_field"), ("tv_quote", "tv_field"),
                         ("address_quote", "address_field")):
                a, b = j[f].split(".")
                self.assertIn(j[q], X[j["tag"]][a][b] or "", (j["tag"], f))

    def test_billed_seconds_add_up(self):
        F = load(RESULTS / "report_figures.json")["cost"]
        for m in ab_run.MODELS:
            self.assertAlmostEqual(sum(s["seconds"][m] for s in F["stages"]), F["seconds"][m], places=1)
        self.assertAlmostEqual(F["usd_both"], round(F["seconds_both"] / 60 * F["rate_usd_per_min"], 2))

    def test_rehearsal_ran_these_scripts(self):
        R = load(RESULTS / "rehearsal.json")
        here = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in SCRIPTS.glob("*.py")}
        self.assertEqual(R["scripts_sha256_at_end"], here)
        last = {s["step"]: s["exit"] for s in R["steps"]}
        self.assertEqual(set(last.values()), {0}, last)


class Rules(unittest.TestCase):
    def test_character_error_rate(self):
        self.assertEqual(ab_run.cer("Paris.", " paris"), 0)
        self.assertEqual(ab_run.cer("巴黎。", "巴里。"), 0.5)
        self.assertIsNone(ab_run.cer("", "x"))

    def test_voiced_windows(self):
        silence = bytes(2 * 4800)
        tone = array.array("h", (int(1000 * math.sin(2 * math.pi * 1000 * i / 24000)) for i in range(4800))).tobytes()
        self.assertFalse(any(ab_run.voiced_windows(silence)))
        self.assertTrue(all(ab_run.voiced_windows(tone)))

    def test_backend_answer_check(self):
        self.assertTrue(ab_run.g.says_391("It's three hundred ninety-one."))
        self.assertTrue(ab_run.g.says_391("That's 391."))
        self.assertFalse(ab_run.g.says_391("It's three hundred and nineteen."))

    def test_tool_outcome(self):
        o = report_figures.tool_outcome
        self.assertEqual(o({"case": "web_search", "started": False})["outcome"], "session refused")
        self.assertEqual(o({"case": "web_search", "started": True, "backend_items": [
            {"type": "web_search_call", "status": "completed"}]})["outcome"], "worked")
        self.assertEqual(o({"case": "function", "started": True, "backend_items": [
            {"type": "message", "status": "completed"}]})["outcome"], "no tool call")
        self.assertEqual(o({"case": "decisions", "started": True})["outcome"], "accepted, no delegation")

    def test_closed_usage(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "events.jsonl"
            p.write_text("\n".join(json.dumps({"t": t, "dir": "in", "ev": ev}) for t, ev in (
                (1.0, {"type": "session.usage.updated", "usage": {"seconds": 1}}),
                (9.0, {"type": "session.closed", "usage": {"seconds": 9}}))), encoding="utf-8")
            self.assertEqual(ab_run.closed_usage(p), 9)

    def test_stage_refuses_to_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = ab_run.OUT
            try:
                ab_run.OUT = Path(tmp)
                (ab_run.OUT / "voices.json").write_text("[]", encoding="utf-8")
                with self.assertRaises(SystemExit):
                    ab_run.refuse_overwrite("voices")
            finally:
                ab_run.OUT = old


class Guards(unittest.TestCase):
    def test_scripts_stop_without_their_variables(self):
        r = run("ab_run.py", "canary")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Set GPTLIVE_ACCOUNT", r.stderr)
        r = run("foundry.py", "preflight")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Set the environment variable", r.stderr)

    def test_figures_skip_a_stage_that_did_not_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            for f in RESULTS.glob("*.json"):
                if f.name != "delegation.json":
                    shutil.copy2(f, tmp)
            r = run("report_figures.py", GPTLIVE_OUT=tmp)
            self.assertEqual(r.returncode, 0, r.stderr[-1500:])
            self.assertIn("no record of: delegation", r.stdout)
            F = load(Path(tmp) / "report_figures.json")
            self.assertNotIn("delegation", [s["stage"] for s in F["cost"]["stages"]])

    def test_no_local_paths_or_secrets(self):
        bad = re.compile(r"[A-Za-z]:\\\\?Users\\\\?|/subscriptions/[0-9a-f]{8}-|Account[K]ey=|api-key\s*[:=]\s*['\"]?\w{20}")
        for p in ROOT.rglob("*"):
            if p.is_file() and p.suffix in (".py", ".json", ".md", ".txt") and "__pycache__" not in p.parts:
                self.assertIsNone(bad.search(p.read_text(encoding="utf-8")), p.relative_to(ROOT).as_posix())


if __name__ == "__main__":
    unittest.main()
