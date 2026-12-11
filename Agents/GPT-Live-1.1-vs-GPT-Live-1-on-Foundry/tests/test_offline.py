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
import evidence  # noqa: E402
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
            if f.name not in ("summary.json", "languages_table.json", "report_figures.json", "evidence.json"):
                shutil.copy2(f, cls.out / f.name)
        cls.steps = [run("ab_run.py", "summary", GPTLIVE_OUT=str(cls.out)),
                     run("analyze_languages.py", GPTLIVE_OUT=str(cls.out)),
                     run("report_figures.py", GPTLIVE_OUT=str(cls.out)),
                     run("evidence.py", GPTLIVE_OUT=str(cls.out))]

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

    def test_evidence(self):
        new = load(self.out / "evidence.json")
        self.assertEqual(new, load(RESULTS / "evidence.json"))
        self.assertEqual(new["records_missing"], [])
        self.assertEqual(new["count"]["rows"], len(new["rows"]))
        self.assertEqual(new["count"]["tested"], sum(1 for r in new["rows"] if r["p"] is not None))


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
        for name, sha in R["scripts_sha256_at_end"].items():
            self.assertEqual(hashlib.sha256((SCRIPTS / name).read_bytes()).hexdigest(), sha, name)
        # the scripts of the interruption test were written after the rehearsal; class Interruption checks their run.
        # evidence.py, also written later, makes no call: RebuildFromRecords runs it on the published records
        later = {p.name for p in SCRIPTS.glob("*.py")} - set(R["scripts_sha256_at_end"])
        self.assertEqual(later, {"interruption.py", "interruption_analyze.py", "interruption_words.py",
                                 "evidence.py"})
        last = {s["step"]: s["exit"] for s in R["steps"]}
        self.assertEqual(set(last.values()), {0}, last)


class Interruption(unittest.TestCase):
    """results/interruption.json: its tables follow from its calls, and the run used the scripts of this folder."""

    @classmethod
    def setUpClass(cls):
        import interruption
        import interruption_analyze
        cls.it, cls.ia = interruption, interruption_analyze
        cls.I = load(RESULTS / "interruption.json")

    def test_tables_follow_from_the_calls(self):
        ia, I = self.ia, self.I

        def rows(**want):
            return [c for c in I["calls"] if all(c[k] == v for k, v in want.items())]
        for t in I["by_probe"]:
            head = {"probe": t["probe"], "model": t["model"]}
            self.assertEqual(head | ia.stats(rows(**head), t["probe"]), t)
        for t in I["all_calls"]["by_probe"]:
            head = {"probe": t["probe"], "model": t["model"]}
            self.assertEqual(head | ia.stats(rows(**head), t["probe"], every=True), t)
        for key in ("prompt", "voice", "case"):
            for t in I[f"by_{key}"]:
                head = {key: t[key], "probe": t["probe"], "model": t["model"]}
                self.assertEqual(head | ia.stats(rows(**head), t["probe"]), t)
        for m, t in I["interjections"]["all"].items():
            both = [c for c in I["calls"] if c["model"] == m and c["probe"] in ("wait", "stop")]
            self.assertEqual(ia.stats(both, "wait"), t)
        models = list(I["story_start"]["by_model"])  # the request that opens every call
        self.assertEqual(I["story_start"], ia.story_start(I["calls"], models) | {
            "all_calls": ia.story_start(I["calls"], models, every=True),
            "by_prompt": {p: ia.story_start([c for c in I["calls"] if c["prompt"] == p], models)
                          for p in I["method"]["prompts"]},
            "by_voice": {v: ia.story_start([c for c in I["calls"] if c["voice"] == v], models)
                         for v in I["method"]["voices"]}})
        self.assertEqual(I["calls_total"], len(I["calls"]))
        self.assertEqual(I["calls_valid"], sum(1 for c in I["calls"] if c["valid"]))
        self.assertEqual(sum(I["invalid_reasons"].values()), I["calls_total"] - I["calls_valid"])

    def test_run_used_these_scripts(self):
        def sha(name):
            return hashlib.sha256((SCRIPTS / name).read_bytes()).hexdigest()
        self.assertTrue(self.I["runs"])
        for r in self.I["runs"]:
            self.assertEqual(r["scripts_sha256"], {n: sha(n) for n in ("gptlive.py", "duplex.py", "interruption.py")})
        self.assertEqual(self.I["analyzer_sha256"], sha("interruption_analyze.py"))

    def test_instructions_are_the_ones_of_the_script(self):
        self.assertEqual(self.I["method"]["prompts"], self.it.PROMPTS)
        self.assertEqual(self.I["method"]["app_stop_content"], self.it.APP_STOP)
        self.assertEqual(self.I["method"]["voices"], self.it.VOICES)

    def test_other_calls_add_up(self):
        O = load(RESULTS / "interruption_other_calls.json")
        parts = (O["first_design"], O["trial_calls"])
        self.assertEqual(O["calls"], sum(p["calls"] for p in parts))
        self.assertEqual(O["billed_seconds"], round(sum(p["billed_seconds"] for p in parts), 1))
        self.assertEqual(O["billed_minutes"], round(O["billed_seconds"] / 60, 1))
        self.assertEqual(O["usd"], round(O["billed_seconds"] / 60 * O["rate_usd_per_min"], 2))
        self.assertEqual(O["rate_usd_per_min"], self.I["run_summary"]["rate_usd_per_min"])

    def test_stop_rule(self):
        def stop(talk):  # the interruption starts at 0 s and 8 s are watched
            return self.ia.quiet_stop(talk, talk, 0.0, 8.0, self.ia.ACK_MAX_S)
        self.assertEqual(stop([(-2.0, 2.0), (2.7, 3.1)]), 2.0)              # stops, then says "Okay."
        self.assertIsNone(stop([(-2.0, 2.0), (2.7, 7.5)]))                   # pauses, then goes on with the story
        self.assertEqual(stop([(-2.0, 1.0), (1.6, 3.0), (3.6, 3.9)]), 3.0)  # goes on once, then stops
        self.assertIsNone(stop([(-2.0, 5.5)]))                               # a stop later than 5 s is not seen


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


class EvidenceRules(unittest.TestCase):
    """The tests of evidence.py give the values that can be worked out by hand."""

    def test_fisher(self):
        self.assertAlmostEqual(evidence.fisher(3, 4, 1, 4), 34 / 70)        # the tea-tasting table
        self.assertAlmostEqual(evidence.fisher(2, 10, 9, 10), 920 / 167960)
        self.assertEqual(evidence.fisher(6, 6, 6, 6), 1.0)

    def test_sign(self):
        self.assertEqual(evidence.sign(10, 0), 2 / 1024)
        self.assertEqual(evidence.sign(6, 2), 74 / 256)
        self.assertEqual(evidence.sign(0, 0), 1.0)

    def test_wilcoxon(self):
        self.assertEqual(evidence.ranks([10, 20, 20, 30]), [1, 2.5, 2.5, 4])
        self.assertEqual(evidence.wilcoxon([1, 2, 3, 4, 5]), 2 / 32)        # all five pairs in one direction
        self.assertEqual(evidence.wilcoxon([-1, 2, 3, 4, 5]), 4 / 32)       # the smallest difference the other way
        self.assertEqual(evidence.wilcoxon([1, 1, -1]), 1.0)                # equal sizes share a rank
        self.assertEqual(evidence.wilcoxon([0, 0]), 1.0)                    # differences of 0 are left out
        many = [0.5 + i / 100 for i in range(143)] + [-0.01]                # more pairs than the exact count takes
        self.assertLess(evidence.wilcoxon(many), 1e-6)

    def test_mann_whitney(self):
        self.assertEqual(evidence.mann_whitney([1, 2, 3], [4, 5, 6]), 2 / 20)
        self.assertEqual(evidence.mann_whitney([1, 2, 3], [1, 2, 3]), 1.0)
        x, y = list(range(0, 40, 2)), list(range(1, 41, 2))                 # too many splits: the approximation
        self.assertGreater(evidence.mann_whitney(x, y), 0.5)
        self.assertLess(evidence.mann_whitney(x, [v + 100 for v in y]), 1e-6)

    def test_levels(self):
        rows = [evidence.row(str(i), 1, "", "fisher", 5, 5, 0, 0, p, None)
                for i, p in enumerate((0.0001, 0.02, 0.04, 0.1, 0.5))] + [
            evidence.row("one", 1, "", None, 1, 1, 0, 1, None, None)]
        self.assertEqual(evidence.finish(rows), 5)
        # five rows with a test: the smallest p must be below 0.05 / 5; 0.02 is not below 0.05 / 4
        self.assertEqual([r["level"] for r in rows], ["solid", "likely", "likely", "hint", "not shown", "single"])
        self.assertEqual([r["p"] for r in rows], [0.001, 0.02, 0.04, 0.1, 0.5, None])
        self.assertEqual([r["p_below_floor"] for r in rows], [True, False, False, False, False, False])


class Guards(unittest.TestCase):
    def test_evidence_needs_the_figures_and_skips_a_missing_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = run("evidence.py", GPTLIVE_OUT=tmp)
            self.assertEqual(r.returncode, 1)
            self.assertIn("run python scripts/report_figures.py first", r.stderr)
            for f in RESULTS.glob("*.json"):
                if f.name not in ("interruption.json", "evidence.json"):
                    shutil.copy2(f, tmp)
            r = run("evidence.py", GPTLIVE_OUT=tmp)
            self.assertEqual(r.returncode, 0, r.stderr[-1500:])
            self.assertIn("no record of: interruption", r.stdout)
            E = load(Path(tmp) / "evidence.json")
            self.assertEqual({row["result"] for row in E["rows"]} & {7}, set())

    def test_scripts_stop_without_their_variables(self):
        r = run("ab_run.py", "canary")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Set GPTLIVE_ACCOUNT", r.stderr)
        r = run("foundry.py", "preflight")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Set the environment variable", r.stderr)

    def test_interruption_scripts_stop_with_a_message(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = run("interruption.py", "--reps", "1", GPTLIVE_OUT=tmp)
            self.assertEqual(r.returncode, 1)
            self.assertIn("Set GPTLIVE_ACCOUNT", r.stderr)
            for script, text in (("interruption_analyze.py", "no calls under"),
                                 ("interruption_words.py", "no question calls under")):
                r = run(script, GPTLIVE_OUT=tmp)
                self.assertEqual(r.returncode, 1, script)
                self.assertIn(text, r.stderr)
                self.assertIn("run interruption.py first", r.stderr)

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
