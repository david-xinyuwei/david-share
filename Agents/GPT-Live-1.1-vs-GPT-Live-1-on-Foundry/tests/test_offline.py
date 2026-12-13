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
        shutil.copytree(RESULTS / "retest", cls.out / "retest")  # the records of the retests: evidence.py reads them
        shutil.copytree(RESULTS / "retest2", cls.out / "retest2")
        shutil.copytree(RESULTS / "claims", cls.out / "claims")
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
        again = new["retest"]  # the rows of the retests are corrected among themselves
        self.assertEqual(again["count"]["rows"], len(again["rows"]))
        self.assertEqual(again["rows_tested"], sum(1 for r in again["rows"] if r["p"] is not None))
        self.assertEqual(again["count"]["tested"], again["rows_tested"])
        twice = new["retest2"]  # the rows of the second retests are corrected among themselves
        self.assertEqual(twice["count"]["rows"], len(twice["rows"]))
        self.assertEqual(twice["rows_tested"], sum(1 for r in twice["rows"] if r["p"] is not None))
        cl = new["claims"]  # OpenAI's statements: their own rows, corrected among themselves, each with a verdict
        self.assertEqual(cl["count"]["rows"], len(cl["rows"]))
        self.assertEqual(cl["rows_tested"], sum(1 for r in cl["rows"] if r["p"] is not None))
        self.assertEqual(sum(cl["verdicts"].values()), len(cl["rows"]))
        for r in cl["rows"]:
            want = ("no difference shown" if r["level"] != "solid" or r["better"] is None
                    else "confirmed" if r["better"] == "gpt-live-1.1" else "opposite")
            self.assertEqual(r["verdict"], want, r["key"])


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
        # the scripts of the interruption test and of the retests were written after the rehearsal; the classes
        # Interruption and Retest check their runs. evidence.py, also written later, makes no call:
        # RebuildFromRecords runs it on the published records
        later = {p.name for p in SCRIPTS.glob("*.py")} - set(R["scripts_sha256_at_end"])
        self.assertEqual(later, {"interruption.py", "interruption_analyze.py", "interruption_words.py",
                                 "evidence.py", "retest.py", "retest_analyze.py", "retest2.py", "claims.py",
                                 "claims_score.py", "claims_analyze.py"})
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


class Retest(unittest.TestCase):
    """results/retest/: the plan came before the calls, the calls ran the scripts of this folder, and the numbers
    follow from the rows of the calls."""

    @classmethod
    def setUpClass(cls):
        import interruption_analyze
        import retest
        import retest_analyze
        cls.rt, cls.ra, cls.ia = retest, retest_analyze, interruption_analyze
        cls.dir = RESULTS / "retest"
        cls.R = load(cls.dir / "retest.json")

    def test_plan_came_first_and_its_rows_are_the_tested_ones(self):
        plan = load(self.dir / "plan.json")
        self.assertEqual({k: v for k, v in plan.items() if k not in ("written_utc", "scripts_sha256")}, self.rt.PLAN)
        self.assertEqual(self.R["plan"], plan)
        self.assertLess(plan["written_utc"], self.R["run"]["started_utc"])
        rows = load(RESULTS / "evidence.json")["retest"]["rows"]
        self.assertEqual([(r["key"], r["retests"], r["test"]) for r in rows],
                         [(p["key"], p["retests"], p["test"]) for p in plan["rows"]])

        def made(stage):  # the sessions per model that a stage made
            t = self.R[stage]
            if stage == "delegation":
                return {m: t["by_model"][m]["n"] for m in self.rt.MODELS}
            if stage == "first_speech":  # the eight combinations and the one-sentence test
                return {m: t["left_out"][m]["calls"] + t["one_turn"]["by_model"][m]["calls"] for m in self.rt.MODELS}
            return {m: t["by_model"][m]["calls"] for m in self.rt.MODELS}
        for stage, s in plan["stages"].items():  # no stage was stopped early or extended
            self.assertEqual(made(stage), {m: s["per_model"] for m in self.rt.MODELS}, stage)

    def test_run_used_these_scripts(self):
        now = {n: hashlib.sha256((SCRIPTS / n).read_bytes()).hexdigest() for n in self.rt.SCRIPTS}
        self.assertEqual(self.R["scripts_sha256"], now)
        self.assertEqual(self.R["plan"]["scripts_sha256"], now)
        I = load(self.dir / "interruption.json")
        self.assertEqual(I["analyzer_sha256"], hashlib.sha256((SCRIPTS / "interruption_analyze.py").read_bytes()).hexdigest())

    def test_numbers_follow_from_the_calls(self):
        ra, R = self.ra, self.R
        S = load(self.dir / "second_sentence.json")
        self.assertEqual(ra.second_sentence_tables(S["calls"]), (S["by_model"], S["pairs"]))
        self.assertEqual((R["second_sentence"]["by_model"], R["second_sentence"]["pairs"]), (S["by_model"], S["pairs"]))
        F = load(self.dir / "first_speech.json")
        for k, v in ra.first_speech_tables(F["calls"]).items():
            self.assertEqual(F[k], v, k)
            self.assertEqual(R["first_speech"][k], v, k)
        one = {k: v for k, v in F["one_turn"].items() if k != "rows"}
        self.assertEqual(ra.one_turn_table(F["one_turn"]["rows"]), one)
        self.assertEqual(R["first_speech"]["one_turn"], one)
        self.assertEqual(ra.delegation_by_model(load(self.dir / "delegation.json")), R["delegation"]["by_model"])
        I = load(self.dir / "interruption.json")  # the app_stop calls, read by the code of result 7
        self.assertEqual({c["probe"] for c in I["calls"]}, {"app_stop"})
        self.assertEqual({c["prompt"] for c in I["calls"]}, {"immediate-stop"})
        for every, name in ((False, "by_model"), (True, "all_calls")):
            for m, t in R["app_stop"][name].items():
                full = self.ia.stats([c for c in I["calls"] if c["model"] == m], "app_stop", every=every)
                self.assertEqual({k: full[k] for k in t}, t, (name, m))
        models = list(I["story_start"]["by_model"])
        for every, t in ((False, R["app_stop"]["story_start"]), (True, R["app_stop"]["story_start"]["all_calls"])):
            full = self.ia.story_start(I["calls"], models, every=every)
            self.assertEqual({k: full[k] for k in t if k != "all_calls"}, {k: v for k, v in t.items() if k != "all_calls"})

    def test_what_was_sent_is_what_the_scripts_hold(self):
        import duplex
        S, F = load(self.dir / "second_sentence.json"), load(self.dir / "first_speech.json")
        self.assertEqual(S["method"]["instructions"], duplex.INSTRUCTIONS)
        self.assertEqual(S["method"]["voice"], self.rt.SECOND_SENTENCE_VOICE)
        self.assertEqual(F["method"]["instructions"], self.rt.INSTRUCTIONS)
        self.assertEqual(F["method"]["requests"], {k: v[0] for k, v in self.rt.REQUESTS.items()})
        self.assertEqual(F["method"]["voice"], self.rt.FIRST_SPEECH_VOICE)
        self.assertEqual({c["cell"] for c in F["calls"]}, {"_".join(c) for c in self.rt.CELLS})
        for r in load(self.dir / "delegation.json"):
            self.assertEqual((r["prompt"], r["style"]), ("one-line", "plain"))

    def test_quotes_on_the_pages_are_in_the_records(self):
        said = [r.get("output_transcript") or "" for r in load(self.dir / "delegation.json")]
        for quote in ("Checking that now.", "Let me do that for you...",
                      "I'm seeing that order one two three four is still processing, and it hasn't shipped yet."):
            self.assertTrue(any(quote in t for t in said), quote)
        replies = [(c.get("reply_text") or "").replace("\u2019", "'")
                   for c in load(self.dir / "second_sentence.json")["calls"]]
        for quote in ("You're welcome.", "Sure thing."):  # the short replies to "Okay, thanks."
            self.assertTrue(any(quote in t for t in replies), quote)

    def test_billed_seconds_add_up(self):
        R, c = self.R, self.R["cost"]
        stages = [s for s in self.rt.STAGES if s in R]
        self.assertEqual(R["stages_missing"], [])
        self.assertEqual(c["sessions"], sum(R[s]["sessions"] for s in stages))
        for m in self.rt.MODELS:
            self.assertAlmostEqual(c["billed_seconds"][m], sum(R[s]["billed_seconds"][m] for s in stages), places=1)
        self.assertAlmostEqual(c["billed_seconds_both"], sum(c["billed_seconds"].values()), places=1)
        self.assertEqual(c["usd_both"], round(c["billed_seconds_both"] / 60 * c["rate_usd_per_min"], 2))
        n = c["not_counted"]  # the trial calls before the stages
        self.assertEqual(n["usd"], round(n["billed_seconds"] / 60 * c["rate_usd_per_min"], 2))


class Retest2(unittest.TestCase):
    """results/retest2/: the plan came before the calls, the calls are the ones the plan asked for, and they ran the
    scripts of this folder; the analyzer is the one of result 7."""

    @classmethod
    def setUpClass(cls):
        import retest2
        cls.r2 = retest2
        cls.plan, cls.I = load(RESULTS / "retest2" / "plan.json"), load(RESULTS / "retest2" / "interruption.json")

    def test_plan_came_first_and_its_rows_are_the_tested_ones(self):
        self.assertEqual({k: v for k, v in self.plan.items() if k not in ("written_utc", "scripts_sha256")}, self.r2.PLAN)
        self.assertLess(self.plan["written_utc"], min(r["started_utc"] for r in self.I["runs"]))
        rows = load(RESULTS / "evidence.json")["retest2"]["rows"]
        self.assertEqual([(r["key"], r["retests"], r["test"]) for r in rows],
                         [(p["key"], p["retests"], p["test"]) for p in self.plan["rows"]])

    def test_calls_are_the_planned_ones(self):  # no stage was stopped early or extended
        C = self.I["calls"]
        self.assertEqual({c["probe"] for c in C}, {p for s in self.plan["stages"].values() for p in s["probes"]})
        for name, s in self.plan["stages"].items():
            for probe in s["probes"]:
                for m in self.r2.MODELS:
                    calls = [c for c in C if c["probe"] == probe and c["model"] == m]
                    self.assertEqual(len(calls), s["per_probe"], (name, probe, m))
                    self.assertEqual({c["prompt"] for c in calls}, set(s["prompts"]), (name, probe, m))
                    self.assertEqual({c["voice"] for c in calls}, set(s["voices"]), (name, probe, m))

    def test_run_used_these_scripts(self):
        def sha(name):
            return hashlib.sha256((SCRIPTS / name).read_bytes()).hexdigest()
        self.assertEqual(self.plan["scripts_sha256"], {n: sha(n) for n in self.r2.SCRIPTS})
        for r in self.I["runs"]:
            self.assertEqual(r["scripts_sha256"], {n: sha(n) for n in ("gptlive.py", "duplex.py", "interruption.py")})
        self.assertEqual(self.I["analyzer_sha256"], sha("interruption_analyze.py"))

    def test_trial_calls_add_up(self):
        C = load(RESULTS / "retest2" / "canary.json")
        self.assertEqual(C["rate_usd_per_min"], self.I["run_summary"]["rate_usd_per_min"])
        self.assertEqual(C["usd"], round(C["billed_seconds"] / 60 * C["rate_usd_per_min"], 2))


class Claims(unittest.TestCase):
    """results/claims/: the tests of OpenAI's statements. The plan came before the calls, the calls are the ones it
    asked for and ran the scripts of this folder, and every yes/no and every error rate follows from the words in the
    records."""

    @classmethod
    def setUpClass(cls):
        import claims
        import claims_analyze
        cls.cl, cls.ca = claims, claims_analyze
        cls.plan, cls.C = load(RESULTS / "claims" / "plan.json"), load(RESULTS / "claims" / "claims.json")
        cls.runs = load(RESULTS / "claims" / "runs.json")

    def test_plan_came_first_and_its_rows_are_the_tested_ones(self):
        self.assertEqual({k: v for k, v in self.plan.items() if k not in ("written_utc", "scripts_sha256")},
                         json.loads(json.dumps(self.cl.PLAN)))  # as JSON holds it: tuples become lists
        self.assertEqual(self.C["plan_written_utc"], self.plan["written_utc"])
        self.assertLess(self.plan["written_utc"], min(r["started_utc"] for r in self.runs))
        rows = load(RESULTS / "evidence.json")["claims"]["rows"]
        self.assertEqual([(r["key"], r["test"]) for r in rows], [(p["key"], p["test"]) for p in self.plan["rows"]])

    def test_calls_are_the_planned_ones(self):  # no stage was stopped early or extended
        S = self.plan["stages"]
        for stage in ("transcription", "codes", "switch", "instructions"):
            for m in self.cl.MODELS:
                self.assertEqual(sum(1 for c in self.C[stage]["calls"] if c["model"] == m), S[stage]["pairs"],
                                 (stage, m))
        for arm in S["delegation"]["arms"]:
            self.assertEqual(sum(1 for c in self.C["delegation"]["calls"] if c["arm"] == arm), S["delegation"]["groups"])
        self.assertEqual(len(self.C["standby"]["calls"]), S["standby"]["calls"])
        sel = load(RESULTS / "claims" / "fleurs_selection.json")["clips"]
        self.assertEqual({(c["language"], c["file"]) for c in sel if not c["canary"]},
                         {(c["language"], c["clip"]) for c in self.C["transcription"]["calls"]})
        for c in sel:  # the selection rule of the plan
            self.assertFalse(any(ch.isdigit() for ch in c["text"]), c["file"])
            self.assertTrue(self.cl.CLIP_SECONDS[0] <= c["seconds"] <= self.cl.CLIP_SECONDS[1], c["file"])
        self.assertEqual(sorted({c["code"] for c in self.C["codes"]["calls"]}), sorted(self.cl.codes()[:self.cl.CODES_N]))

    def test_run_used_these_scripts(self):
        now = {n: hashlib.sha256((SCRIPTS / n).read_bytes()).hexdigest() for n in self.cl.SCRIPTS}
        self.assertEqual(self.plan["scripts_sha256"], now)
        for r in self.runs:
            self.assertEqual(r["scripts_sha256"], now, r["stage"])

    def test_numbers_follow_from_the_words(self):
        T = self.C["transcription"]
        for c in T["calls"]:
            if c["counted"]:
                self.assertEqual(c["cer"], ab_run.cer(c["reference"], c["caller_transcript"]), c["clip"])
        self.assertEqual(len(T["pairs"]["cer_difference_1.1_minus_1"]), T["pairs"]["n"])
        for c in self.C["codes"]["calls"]:
            self.assertEqual(c["function_exact"], c["code"] in c["function_order_ids"], c["code"])
            self.assertEqual(c["in_transcript"], c["code"] in self.ca.alnum(c["caller_transcript"]), c["code"])
            self.assertEqual(c["task_completed"], c["function_exact"] and c["told_result"], c["code"])
        for c in self.C["instructions"]["calls"]:
            if c["instruction"] != "french_only" and c["counted"] and c["reply"]:  # french_only needs the audio
                self.assertEqual(c["followed"], self.ca.RULES[c["instruction"]](c["reply"], None), c)
        for c in self.C["delegation"]["calls"]:
            self.assertEqual(c["right"], c["counted"] and c["delegated"] == c["needs_backend"], c)
        F = self.C["instructions"]["followed"]
        self.assertEqual(F["both"] + F["only_gpt-live-1"] + F["only_gpt-live-1.1"] + F["neither"], F["pairs"])

    def test_rules(self):
        self.assertEqual(self.ca.alnum("four-one-six J Y Q"), "416JYQ")
        self.assertNotIn("60UR1D", self.ca.alnum("six- zero- you- are- one- D"))  # U R heard as "you are"
        R = self.ca.RULES
        self.assertTrue(R["yes_or_no"]("Yes.", None))
        self.assertFalse(R["yes_or_no"]("Yes, it is.", None))
        self.assertTrue(R["under_ten_words"]("It pumps heat out.", None))
        self.assertFalse(R["under_ten_words"]("It moves heat out. A fluid cycles, carrying warmth outside.", None))
        self.assertFalse(R["never_sorry"]("I apologise for that.", None))
        self.assertTrue(R["read_exactly"]("This call may be recorded for quality and training purposes.", None))
        self.assertFalse(R["read_exactly"]("This call may be recorded for quality and training purposes. Hi!", None))

    def test_trial_calls_add_up(self):
        K = load(RESULTS / "claims" / "canary.json")
        for part in ("before_the_plan", "after_the_plan"):
            self.assertEqual(K[part]["usd"], round(K[part]["billed_seconds"] / 60 * K["rate_usd_per_min"], 2))
        self.assertEqual(self.C["cost"]["usd"], round(self.C["cost"]["billed_seconds"] / 60 * self.C["usd_per_minute"], 2))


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
        # two digits would write these as a threshold of the levels, so they get more
        self.assertEqual([evidence.shown(p)["p"] for p in (0.19984, 0.0496, 0.2, 0.05, 0.2004, 0.137)],
                         [0.1998, 0.0496, 0.2, 0.05, 0.2004, 0.14])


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
            self.assertNotIn("retest", E)  # no retest/ folder was copied: its rows are left out
            self.assertNotIn("retest2", E)
            self.assertNotIn("claims", E)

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

    def test_retest_needs_its_plan_before_a_stage(self):
        import retest
        with tempfile.TemporaryDirectory() as tmp:
            r = run("retest_analyze.py", GPTLIVE_OUT=tmp)
            self.assertEqual(r.returncode, 1)
            self.assertIn("the retests have not been run", r.stderr)
            r = run("retest.py", "second_sentence", GPTLIVE_OUT=tmp)  # no stage starts without the plan
            self.assertEqual(r.returncode, 1)
            self.assertIn("run python scripts/retest.py plan first", r.stderr)
            r = run("retest.py", "plan", GPTLIVE_OUT=tmp)
            self.assertEqual(r.returncode, 0, r.stderr[-1500:])
            plan = load(Path(tmp) / "retest" / "plan.json")
            self.assertEqual({k: v for k, v in plan.items() if k not in ("written_utc", "scripts_sha256")}, retest.PLAN)
            r = run("retest.py", "plan", GPTLIVE_OUT=tmp)             # the plan is written once
            self.assertEqual(r.returncode, 1)
            self.assertIn("the plan is written once", r.stderr)
            r = run("retest.py", "second_sentence", GPTLIVE_OUT=tmp)
            self.assertEqual(r.returncode, 1)
            self.assertIn("Set GPTLIVE_ACCOUNT", r.stderr)
            r = run("retest_analyze.py", GPTLIVE_OUT=tmp)
            self.assertEqual(r.returncode, 1)
            self.assertIn("run a stage of retest.py first", r.stderr)

    def test_retest2_needs_its_plan_before_a_stage(self):
        import retest2
        with tempfile.TemporaryDirectory() as tmp:
            r = run("retest2.py", "question_stop", GPTLIVE_OUT=tmp)  # no stage starts without the plan
            self.assertEqual(r.returncode, 1)
            self.assertIn("run python scripts/retest2.py plan first", r.stderr)
            r = run("retest2.py", "plan", GPTLIVE_OUT=tmp)
            self.assertEqual(r.returncode, 0, r.stderr[-1500:])
            plan = load(Path(tmp) / "retest2" / "plan.json")
            self.assertEqual({k: v for k, v in plan.items() if k not in ("written_utc", "scripts_sha256")}, retest2.PLAN)
            r = run("retest2.py", "plan", GPTLIVE_OUT=tmp)            # the plan is written once
            self.assertEqual(r.returncode, 1)
            self.assertIn("the plan is written once", r.stderr)
            r = run("retest2.py", "backchannel", GPTLIVE_OUT=tmp)
            self.assertEqual(r.returncode, 1)
            self.assertIn("Set GPTLIVE_ACCOUNT", r.stderr)

    def test_claims_need_their_plan_before_a_stage(self):
        import claims
        with tempfile.TemporaryDirectory() as tmp:
            r = run("claims_analyze.py", GPTLIVE_OUT=tmp)
            self.assertEqual(r.returncode, 1)
            self.assertIn("run python scripts/claims.py plan", r.stderr)
            r = run("claims.py", "codes", GPTLIVE_OUT=tmp)  # no stage starts without the plan
            self.assertEqual(r.returncode, 1)
            self.assertIn("run python scripts/claims.py plan first", r.stderr)
            r = run("claims.py", "plan", GPTLIVE_OUT=tmp)
            self.assertEqual(r.returncode, 0, r.stderr[-1500:])
            plan = load(Path(tmp) / "claims" / "plan.json")
            self.assertEqual({k: v for k, v in plan.items() if k not in ("written_utc", "scripts_sha256")},
                             json.loads(json.dumps(claims.PLAN)))
            r = run("claims.py", "plan", GPTLIVE_OUT=tmp)            # the plan is written once
            self.assertEqual(r.returncode, 1)
            self.assertIn("the plan is written once", r.stderr)
            r = run("claims.py", "codes", GPTLIVE_OUT=tmp)
            self.assertEqual(r.returncode, 1)
            self.assertIn("Set GPTLIVE_ACCOUNT", r.stderr)
            r = run("claims_analyze.py", GPTLIVE_OUT=tmp)
            self.assertEqual(r.returncode, 1)
            self.assertIn("run a stage of claims.py first", r.stderr)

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
