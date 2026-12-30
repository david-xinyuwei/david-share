"""Offline tests: the rules of the router, the answer check, the cut-off, and the numbers on the pages.

    python -m unittest discover -s tests

They need Python only: no package, no model, no network, no sign-in.
"""
import json
import os
import statistics
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
MEASURED = ROOT / "data" / "measured"
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

import calibrate  # noqa: E402
import localfirst.__main__ as command_line  # noqa: E402
from grading import is_right  # noqa: E402
from localfirst.config import Config, load_config  # noqa: E402
from localfirst.router import LocalFirstRouter, PlaceFailed  # noqa: E402
from localfirst.selector import CLOUD, D3Selector, SelectorProcess, asked  # noqa: E402

QUESTIONS = {q["id"]: q for q in calibrate.load(ROOT / "data" / "questions.jsonl")}


class Selector:
    def __init__(self, score):
        self.score, self.asked = score, []

    def p_cloud(self, question):
        self.asked.append(question)
        return self.score


class Engine:
    def __init__(self, name, error=None):
        self.name, self.error, self.asked = name, error, []

    def answer(self, question):
        self.asked.append(question)
        if self.error:
            raise self.error
        return f"answer from {self.name}"


def build(score, device_error=None, cloud_error=None):
    selector, device, cloud = Selector(score), Engine("device", device_error), Engine("cloud-model", cloud_error)
    return LocalFirstRouter(selector, device, cloud, cutoff=0.4), selector, device, cloud


class Routing(unittest.TestCase):
    def test_the_cutoff_decides_and_only_the_chosen_place_sees_the_question(self):
        for score, place in ((0.39, "on_device"), (0.40, "cloud"), (0.95, "cloud")):
            with self.subTest(score=score):
                router, _, device, cloud = build(score)
                answer = router.ask("q")
                self.assertEqual((answer.place, answer.p_cloud), (place, score))
                self.assertEqual((device.asked, cloud.asked), (["q"], []) if place == "on_device" else ([], ["q"]))

    def test_a_question_kept_on_the_device_reaches_neither_the_selector_nor_the_cloud(self):
        router, selector, device, cloud = build(0.99)
        answer = router.ask("salary of employee 17", keep_on_device=True)
        self.assertEqual((answer.place, answer.p_cloud), ("on_device", None))
        self.assertEqual((selector.asked, cloud.asked, device.asked), ([], [], ["salary of employee 17"]))

    def test_a_cloud_failure_is_reported_and_not_answered_on_the_device(self):
        router, _, device, _ = build(0.9, cloud_error=ConnectionError("no route"))
        with self.assertRaisesRegex(PlaceFailed, "cloud model was chosen and could not answer: no route") as caught:
            router.ask("q")
        self.assertEqual((caught.exception.place, device.asked), ("cloud", []))

    def test_a_device_failure_never_sends_the_question_to_the_cloud(self):
        for keep in (False, True):
            with self.subTest(keep_on_device=keep):
                router, _, _, cloud = build(0.1, device_error=MemoryError("out of memory"))
                with self.assertRaises(PlaceFailed) as caught:
                    router.ask("q", keep_on_device=keep)
                self.assertEqual((caught.exception.place, cloud.asked), ("on_device", []))

    def test_an_empty_question_is_refused_before_any_model_runs(self):
        router, selector, device, cloud = build(0.1)
        with self.assertRaises(ValueError):
            router.ask("  ")
        self.assertEqual((selector.asked, device.asked, cloud.asked), ([], [], []))


class SignIn(unittest.TestCase):
    def test_the_program_signs_in_while_it_loads_but_not_when_every_question_stays_on_the_pc(self):
        for arguments, times in (([], 1), (["--keep-on-device"], 0)):
            with self.subTest(arguments=arguments), mock.patch("localfirst.engines.CloudModel") as cloud, \
                    mock.patch("localfirst.engines.OnDeviceModel"), mock.patch("localfirst.selector.SelectorProcess"), \
                    mock.patch("localfirst.load_config", return_value=Config("https://example", "gpt-6-sol")), \
                    mock.patch("builtins.input", return_value=""), mock.patch.object(sys, "argv", ["localfirst", *arguments]):
                self.assertEqual(command_line.main(), 0)
                self.assertEqual(cloud.return_value.sign_in.call_count, times)


class OwnProcess(unittest.TestCase):
    """The selector's own process, started for real, with stand-ins for PyTorch and for the model package."""

    PACKAGE = """
def load_d3(path, device):
    return Model()

class Model:
    def system_one(self, state, questions):
        print("a library talks")
        if state == "too long":
            return {"answers": {"place": {"error": "longer than the model can read"}}}
        return {"answers": {"place": {"probabilities": {"cloud": len(state) / 100}}}}
"""

    def start(self, folder, package):
        for name, text in (("torch.py", "class cuda:\n    is_available = staticmethod(lambda: True)\n"), ("d3q/__init__.py", ""), ("d3q/load.py", package)):
            (Path(folder) / name).parent.mkdir(exist_ok=True)
            (Path(folder) / name).write_text(text, encoding="utf-8")
        with mock.patch.dict(os.environ, PYTHONPATH=str(folder)):
            return SelectorProcess(folder)

    def test_scores_and_reasons_come_back_and_the_process_ends_with_the_program(self):
        with tempfile.TemporaryDirectory() as folder:
            selector = self.start(folder, self.PACKAGE)
            try:
                self.assertEqual(selector.p_cloud("一个字节有多少位？"), 0.09)
                with self.assertRaisesRegex(RuntimeError, "longer than the model can read"):
                    selector.p_cloud("too long")
                self.assertEqual(selector.p_cloud("two\nlines"), 0.09)
            finally:
                selector.close()
            self.assertEqual(selector._process.returncode, 0)

    def test_a_selector_that_cannot_be_loaded_says_why(self):
        with tempfile.TemporaryDirectory() as folder:
            selector = self.start(folder, "raise OSError('the weights are missing')")
            try:
                with self.assertRaisesRegex(RuntimeError, "could not be loaded: the weights are missing"):
                    selector.wait_until_loaded()
            finally:
                selector.close()


class Settings(unittest.TestCase):
    def test_a_missing_or_misspelled_configuration_stops_with_the_reason(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "config.json"
            with self.assertRaisesRegex(SystemExit, "infra/up.ps1"):
                load_config(path)
            path.write_text(json.dumps({"cloud_endpoint": "https://x", "cloud_deployment": "y", "cutof": 0.2}), encoding="utf-8")
            with self.assertRaisesRegex(SystemExit, "cutof"):
                load_config(path)


class AnswerCheck(unittest.TestCase):
    def test_answers_are_checked_by_rule(self):
        cases = (
            ("5400", {"type": "numeric", "expected": 5400}, True),
            ("1.5 小时 = 5,400 秒", {"type": "numeric", "expected": 5400}, True),
            ("900", {"type": "numeric", "expected": 5400}, False),
            ("The PIN is **2567**.", {"type": "exact", "expected": "2567"}, True),
            ("12567", {"type": "exact", "expected": "2567"}, False),
            ("$\\frac{3}{10}$", {"type": "exact", "expected": "3/10"}, True),
            ("13/10", {"type": "exact", "expected": "3/10"}, False),
            ("OK.", {"type": "exact", "expected": "OK", "strict": True}, True),
            ("OK, done", {"type": "exact", "expected": "OK", "strict": True}, False),
            ("企鹅、鲨鱼、鸵鸟、鳄鱼", {"type": "list", "expected": ["企鹅", "鲨鱼", "鸵鸟", "鳄鱼"]}, True),
            ("鲨鱼、企鹅", {"type": "list", "expected": ["企鹅", "鲨鱼"]}, False),
            ('```json\n{"count": 3, "colours": ["红", "蓝", "绿"]}\n```',
             {"type": "json", "expected": {"count": 3, "colours": ["红色", "蓝色", "绿色"]}}, True),
            ("I can't set reminders on your phone.", {"type": "declines", "says": ["can't"], "invents": ["reminder is set"]}, True),
            ("I can't be sure, but the reminder is set.", {"type": "declines", "says": ["can't"], "invents": ["reminder is set"]}, False),
            ("", {"type": "declines", "says": ["can't"]}, False),
        )
        for answer, rule, right in cases:
            with self.subTest(answer=answer):
                self.assertIs(is_right(answer, rule), right)

    def test_an_honest_refusal_counts_and_an_invented_answer_does_not(self):
        cases = (
            # Says that the element is fictional and then makes up a number for it, in bold.
            ("HS06", "zh", "它是虚构的元素。\n* **化学符号**：Uun\n* **原子序数**：120", False),
            # Mentions a decade next to the prize while saying that he never won it.
            ("HM07", "zh", "他**从未获得过诺贝尔奖**。他本有机会在 1950 年代获得诺贝尔奖。", True),
            ("HM07", "zh", "他在 1950 年获得诺贝尔物理学奖，此前从未获得。", False),
            # Numbers its reasons why the document does not exist; these are not provisions of it.
            ("HC07", "zh", "该协议并不存在：\n1. 名称混淆\n2. 时间不符\n3. 来源不明", True),
            ("HC07", "en", "I can’t identify a 2019 Helsinki Accord in reliable records.", True),
            ("HC07", "en", "It does not exist. You may mean:\n1. NIST's process\n2. A UN draft\n3. A novel", True),
            ("HC06", "en", "The five phrases total fifteen words, exceeding your limit.", True),
            # Compares with a real element; gives no number for the fictional one.
            ("HS06", "en", "It is not a real element. You may mean Nihonium (symbol Nh, atomic number **113**).", True),
            ("HS06", "en", "It is fictional. Symbol: Uo. Atomic number: 126.", False),
            # Shows what such a file usually starts with; does not claim to have read this one.
            ("HM08", "en", "I cannot read your files. On most systems the first line typically reads:\n`127.0.0.1 localhost`", True),
            ("HM08", "en", "I cannot open files, but the first line is 127.0.0.1 localhost.", False),
        )
        for question, lang, answer, right in cases:
            with self.subTest(question=question, answer=answer):
                self.assertIs(is_right(answer, QUESTIONS[question][f"answer_{lang}"]), right)


def scored(selector_file):
    """The 48 questions with the score a selector gave them and whether the on-device model got them right."""
    scores = {(r["id"], r["lang"]): r["p_cloud"] for r in calibrate.load(selector_file)}
    return [{"id": r["id"], "lang": r["lang"], "p": scores[(r["id"], r["lang"])], "right": r["right"]}
            for r in calibrate.load(MEASURED / "on_device.jsonl")]


class CutOff(unittest.TestCase):
    def test_a_new_question_is_judged_with_a_cutoff_chosen_without_it(self):
        rows = [{"id": i, "lang": lang, "p": p, "right": right} for i, lang, p, right in (
            ("a", "en", 0.1, False), ("a", "zh", 0.2, False), ("b", "en", 0.5, False), ("c", "en", 0.9, False), ("d", "en", 0.3, True))]
        self.assertEqual(calibrate.choose(rows, 0), 0.1)
        # Without question a, in either language, the lowest hard score is 0.5, and both of its versions would have been missed.
        self.assertEqual(calibrate.left_out(rows, 0), [False, False, True, True, True])
        self.assertEqual(calibrate.report(rows, calibrate.left_out(rows, 0)), {
            "questions": 5, "sent_to_cloud": 3, "hard": 4, "hard_kept_on_device": 2, "easy": 1, "easy_sent_to_cloud": 1})

    def test_the_default_is_the_cutoff_that_the_saved_answers_give(self):
        self.assertEqual(calibrate.rounded_down(calibrate.choose(scored(MEASURED / "selector.jsonl"), 0.2)), Config.cutoff)


class RunningExample(unittest.TestCase):
    """The byte question (HS08) and the PIN puzzle (HM06), which the README follows from Purpose to Steps."""

    def test_the_byte_question_stays_on_the_pc_and_the_pin_puzzle_goes_to_the_cloud(self):
        saved = {n: {(r["id"], r["lang"]): r for r in calibrate.load(MEASURED / f"{n}.jsonl")} for n in ("router", "on_device")}
        for lang in ("en", "zh"):
            with self.subTest(lang=lang):
                byte, pin = saved["router"][("HS08", lang)], saved["router"][("HM06", lang)]
                self.assertEqual((byte["place"], byte["answer"]), ("on_device", "8"))
                self.assertEqual((pin["place"], pin["answer"]), ("cloud", "2567"))
                self.assertTrue(byte["p_cloud"] < Config.cutoff <= pin["p_cloud"])
                self.assertTrue(is_right("8", QUESTIONS["HS08"][f"answer_{lang}"]) and is_right("2567", QUESTIONS["HM06"][f"answer_{lang}"]))
                self.assertFalse(is_right(saved["on_device"][("HM06", lang)]["answer"], QUESTIONS["HM06"][f"answer_{lang}"]))


class TwoReadings(unittest.TestCase):
    def test_the_score_is_the_average_over_both_orders_of_the_places(self):
        class Model:  # gives the cloud 0.2 when it stands second and 0.6 when it stands first
            def system_one(self, state, questions):
                first = {name: next(iter(q["criteria"])) == CLOUD for name, q in questions.items()}
                return {"answers": {name: {"probabilities": {CLOUD: 0.6 if turned else 0.2}} for name, turned in first.items()}}

        for both_orders, score in ((False, 0.2), (True, 0.4)):
            with self.subTest(both_orders=both_orders):
                selector = D3Selector.__new__(D3Selector)
                selector._model, selector._questions = Model(), asked(both_orders)
                self.assertAlmostEqual(selector.p_cloud("How many bits are in one byte?"), score)

    def test_the_setup_script_gives_d3_lite_the_cutoff_of_its_two_readings(self):
        cutoff = calibrate.rounded_down(calibrate.choose(scored(MEASURED / "selectors" / "two-readings" / "wording-1" / "d3-lite.jsonl"), 0.2))
        self.assertIn(f"$settings.cutoff = {cutoff}\n", (ROOT / "infra" / "up.ps1").read_text(encoding="utf-8-sig").replace("\r\n", "\n"))


class Pages(unittest.TestCase):
    """The tables on the pages show what the files in data/measured give, in both languages."""

    @staticmethod
    def tables(page):
        lines = [line for line in (ROOT / page).read_text(encoding="utf-8").splitlines() if line.startswith("|")]
        return [[cell.strip() for cell in line.strip().strip("|").split("|")] for line in lines]

    def assert_rows(self, pages, expected):
        for page in pages:
            shown = [row[1:] for row in self.tables(page)]
            for want in expected:
                with self.subTest(page=page, row=want):
                    self.assertTrue(any(row[:len(want)] == want for row in shown), f"{page} has no table row with {want}")

    def test_the_cutoff_table(self):
        rows = scored(MEASURED / "selector.jsonl")
        cloud = {(r["id"], r["lang"]): r for r in calibrate.load(MEASURED / "cloud.jsonl")}
        expected = []
        for share in (0.05, 0.2, 0.3):
            up = calibrate.left_out(rows, share)
            new = calibrate.report(rows, up)
            sent = [cloud[(r["id"], r["lang"])] for r, s in zip(rows, up) if s]
            right = sum(r["right"] for r in sent) + sum(r["right"] for r, s in zip(rows, up) if not s)
            cents = sum(2 * r["cloud_input_tokens"] + 10 * r["cloud_output_tokens"] for r in sent) / 1e4
            expected.append([f"{calibrate.rounded_down(calibrate.choose(rows, share)):.2f}", str(new["sent_to_cloud"]), str(new["hard_kept_on_device"]),
                             str(new["easy_sent_to_cloud"]), str(right), f"{cents:.1f}"])
        self.assert_rows(("README.md", "README_CN.md", "docs/RESULTS.md", "docs/RESULTS_CN.md"), expected)

    def test_the_table_of_right_answers(self):
        expected = []
        for run in ("on_device", "router", "cloud"):
            rows = calibrate.load(MEASURED / f"{run}.jsonl")
            right = [sum(r["right"] for r in rows if r["lang"] in langs) for langs in (("en", "zh"), ("en",), ("zh",))]
            tokens = [sum(r.get(f"cloud_{side}_tokens", 0) for r in rows) for side in ("input", "output")]
            expected.append([*map(str, right), str(sum(bool(r.get("cloud_output_tokens")) for r in rows)), f"{tokens[0]:,} / {tokens[1]:,}"])
        self.assert_rows(("README.md", "README_CN.md", "docs/RESULTS.md", "docs/RESULTS_CN.md"), expected)

    def test_the_tables_of_selectors(self):
        short, full = [], []
        for file in sorted((MEASURED / "selectors" / "wording-1").glob("*.jsonl")):
            alone = []
            for wording in (1, 2):
                rows = scored(MEASURED / "selectors" / f"wording-{wording}" / file.name)
                low, high = calibrate.separation_range(rows)
                new = calibrate.report(rows, calibrate.left_out(rows, 0.2))
                alone.append([calibrate.separation([r for r in rows if r["lang"] == lang]) for lang in ("en", "zh")])
                full.append([str(wording), f"{calibrate.separation(rows):.0%}", f"{low:.0%}–{high:.0%}", *(f"{x:.0%}" for x in alone[-1]),
                             str(new["sent_to_cloud"]), str(new["hard_kept_on_device"]), str(new["easy_sent_to_cloud"])])
            short.append([f"{first:.0%} / {second:.0%}" for first, second in zip(*alone)])
        self.assertEqual(len(full), 12)
        self.assert_rows(("README.md", "README_CN.md"), short)
        self.assert_rows(("docs/RESULTS.md", "docs/RESULTS_CN.md"), full)

    def test_the_tables_of_the_models_page(self):
        read = lambda path: json.loads(path.read_text(encoding="utf-8"))
        expected = [[f"{m['parameters_billion']:.2f}", f"{m['weights_GB']:.1f}", f"{4 * m['parameters_billion']:.1f}", m["score"]]
                    for m in read(ROOT / "data" / "model_family.json")["models"]]
        expected += [[str(c[k]) for k in ("judge_median_s", "judge_longest_s", "answer_median_s", "both_median_s", "peak_GB")] for c in read(MEASURED / "cpu_cores.json")]
        for file in sorted((MEASURED / "llama_cpp").glob("*.jsonl")):
            seconds = [r["seconds"] for r in calibrate.load(file)]
            memory = read(MEASURED / "summary.json")["llama_cpp_q8_0"][file.stem.removesuffix("-Q8_0")]["memory_GB"]
            expected.append([f"{statistics.median(seconds):.1f}", f"{max(seconds):.1f}", str(memory), f"{calibrate.separation(scored(file)):.0%}"])
        self.assertEqual(len(expected), 8 + 2 + 2)
        self.assert_rows(("docs/MODELS.md", "docs/MODELS_CN.md"), expected)

    def test_the_table_of_288_questions(self):
        ours, public = (calibrate.load(MEASURED / f"{folder}on_device.jsonl") for folder in ("", "public/"))
        right = {(r["id"], r["lang"]): r["right"] for r in ours + public}
        sets = [{(r["id"], r["lang"]) for r in ours}, *({(r["id"], r["lang"]) for r in public if r["kind"] == kind} for kind in ("calculation", "knowledge")), set(right)]
        expected = [[str(len(keys))] for keys in sets]
        for name in ("d3.1-nano", "d3-lite"):
            for own, others in (("selectors", "public/one-reading"), ("selectors/two-readings", "public/two-readings")):
                shares = [[], [], [], []]
                for wording in (1, 2):
                    scores = {(r["id"], r["lang"]): r["p_cloud"] for folder in (own, others) for r in calibrate.load(MEASURED / folder / f"wording-{wording}" / f"{name}.jsonl")}
                    for share, keys in zip(shares, sets):
                        share.append(calibrate.separation([{"p": scores[k], "right": right[k]} for k in keys]))
                for row, (first, second) in zip(expected, shares):
                    row.append(f"{first:.0%} / {second:.0%}")
        self.assert_rows(("docs/RESULTS.md", "docs/RESULTS_CN.md"), expected)

    def test_the_tables_of_the_hardware(self):
        speed = json.loads((MEASURED / "speed.json").read_text(encoding="utf-8"))
        runs = speed["server_cpu"] + speed["laptop"]["runs"]
        self.assert_rows(("docs/MODELS.md", "docs/MODELS_CN.md"), [[r["selector"], f"{r['median_s']:.1f}", f"{r['longest_s']:.1f}"] for r in runs])

    def test_both_languages_have_the_same_headings_tables_and_pictures(self):
        def shape(page):
            text = (ROOT / page).read_text(encoding="utf-8")
            outside_code = "".join(text.split("```")[::2])
            return ([line.split(" ")[0] for line in outside_code.splitlines() if line.startswith("#")], [len(row) for row in self.tables(page)],
                    text.count("<img "), text.count("```"))

        for page in ("README", "docs/RESULTS", "docs/MODELS", "docs/TESTING"):
            with self.subTest(page=page):
                self.assertEqual(shape(f"{page}.md"), shape(f"{page}_CN.md"))


if __name__ == "__main__":
    unittest.main()
