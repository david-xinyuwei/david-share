"""Standard-library offline checks for README evidence parity, script ASTs, and documentation links.

Run alongside tests/test_data_and_scoring.py from the project root:

    python -m unittest discover -s tests -v

Requires no GPU, Azure access, llama-server, or third-party packages. Gracefully skips any check whose
backing evidence file is a Git LFS pointer rather than hydrated content.
"""
import ast
import json
import statistics
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import vendor_policy as vp  # noqa: E402


def is_lfs_pointer(path: Path) -> bool:
    if not path.is_file():
        return False
    return path.read_bytes()[:64].startswith(b"version https://git-lfs.github.com/spec/v1")


def load_json_or_skip(test_case: unittest.TestCase, path: Path):
    if not path.is_file():
        test_case.skipTest(f"evidence file missing: {path.relative_to(ROOT)}")
    if is_lfs_pointer(path):
        test_case.skipTest(f"evidence file is an unhydrated Git LFS pointer: {path.relative_to(ROOT)}")
    return json.loads(path.read_text(encoding="utf-8-sig"))


def load_jsonl_or_skip(test_case: unittest.TestCase, path: Path):
    if not path.is_file():
        test_case.skipTest(f"evidence file missing: {path.relative_to(ROOT)}")
    if is_lfs_pointer(path):
        test_case.skipTest(f"evidence file is an unhydrated Git LFS pointer: {path.relative_to(ROOT)}")
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


class EvidenceParityTests(unittest.TestCase):
    """Recompute the headline figures of README.md and README_CN.md from saved evidence files."""

    def setUp(self):
        self.readme_en = (ROOT / "README.md").read_text(encoding="utf-8")
        self.readme_cn = (ROOT / "README_CN.md").read_text(encoding="utf-8")

    def test_training_accuracy_and_round2_numbers_match_summaries(self):
        first = load_json_or_skip(self, ROOT / "验证结果/微调评测_20261027-220226/summary/summary.json")
        second = load_json_or_skip(self, ROOT / "验证结果/第二轮微调评测_20261101-101948/summary/round2_summary.json")
        for dataset in ("test_support", "test_assistant", "ood_support", "ood_assistant"):
            b0 = first["sets"][f"0.8b/{dataset}"]["b0"]
            ftcf = first["sets"][f"0.8b/{dataset}"]["ftcf"]
            r2c = second["sets"][dataset]["questions"]["r2-C"]
            for value in (f"{b0['acc']:.1%}", f"{ftcf['acc']:.1%}", f"{r2c['acc']:.1%}"):
                self.assertIn(value, self.readme_en)
                self.assertIn(value, self.readme_cn)
        for dataset in ("test_support", "test_assistant", "ood_support", "ood_assistant"):
            b0_4b = first["sets"][f"4b/{dataset}"]["b0"]
            ftcf_4b = first["sets"][f"4b/{dataset}"]["ftcf"]
            for value in (f"{b0_4b['acc']:.1%}", f"{ftcf_4b['acc']:.1%}"):
                self.assertIn(value, self.readme_en)
                self.assertIn(value, self.readme_cn)

    def test_snapdragon_single_question_numbers_match_saved_summaries(self):
        base = ROOT / "验证结果/单题端侧评测_骁龙_20261103-111934/公开/r2c-kev-0.8b-Q8_0-cpu"
        run = load_json_or_skip(self, base / "run.json")
        peak = f"{run['peak_working_set_mib']:,}"
        self.assertIn(peak, self.readme_en)
        self.assertIn(peak, self.readme_cn)
        total_requests = 0
        for dataset in ("test_support", "test_assistant", "ood_support", "ood_assistant"):
            summary = load_json_or_skip(self, base / dataset / "summary.json")
            total_requests += summary["requests"]
            acc = f"{summary['accuracy']:.2%}"
            p50 = f"{summary['latency_ms']['p50']:.2f}"
            ece = f"{summary['calibration']['ece']:.3f}"
            for token in (acc, p50, ece):
                self.assertIn(token, self.readme_en)
                self.assertIn(token, self.readme_cn)
        self.assertEqual(total_requests, 2949)
        self.assertIn("2,949", self.readme_en)
        self.assertIn("2,949", self.readme_cn)

    def test_cloud_concurrency_numbers_match_saved_tiers(self):
        base = ROOT / "验证结果/云机单题并发容量_20261103-130933/公开"
        status = load_json_or_skip(self, base / "status.json")
        self.assertEqual(status["highest_passed_setting"], 16)
        self.assertEqual(status["first_nonpassing_tier"], 32)
        for concurrency in (1, 2, 4, 8, 16, 32):
            tier = load_json_or_skip(self, base / f"c{concurrency}-slots{concurrency}" / "result.json")
            p50_s = f"{tier['latency_p50_ms'] / 1000:.2f}"
            rps = f"{tier['requests_per_second']:.3f}"
            ws = f"{tier['peak_working_set_mib']:,.0f}"
            for token in (p50_s, rps, ws):
                self.assertIn(token, self.readme_en)
                self.assertIn(token, self.readme_cn)

    def test_long_history_numbers_match_saved_json(self):
        long_nums = load_json_or_skip(self, ROOT / "验证结果/端侧引擎_x64长输入真题_20261101-224312/summary/long_numbers.json")
        self.assertEqual(long_nums["rejected"], 7)
        self.assertEqual(long_nums["scored"], 153)
        for token in (long_nums["long_acc"], long_nums["long_acc_frac"], long_nums["long_lat_med"], long_nums["long_ws"]):
            self.assertIn(token, self.readme_en)
            self.assertIn(token, self.readme_cn)


class ScriptAndPolicyTests(unittest.TestCase):
    """Pure-Python checks on project scripts and vendor policy rules."""

    def test_all_python_scripts_parse_cleanly(self):
        scripts = sorted((ROOT / "scripts").glob("*.py"))
        self.assertGreaterEqual(len(scripts), 15)
        for script in scripts:
            with self.subTest(script=script.name):
                source = script.read_text(encoding="utf-8-sig")
                ast.parse(source, filename=str(script))

    def test_vendor_policy_region_flip_matches_examples(self):
        us_case = {
            "workload": "support",
            "scenario": "keyboard_hinge",
            "modifiers": {"deadline_today": False, "has_backup": True, "legal_deadline": False},
            "device": {
                "product_line": "AuraBook Pro 16",
                "region": "US",
                "warranty_plan": "Premium Care 3Y",
                "days_since_purchase": 731,
                "battery_cycles": 667,
                "last_error_code": "none",
                "bios_version": "1.18",
            },
        }
        sg_case = {**us_case, "device": {**us_case["device"], "region": "SG"}}
        us_labels = vp.support_labels(us_case)
        sg_labels = vp.support_labels(sg_case)
        self.assertEqual(us_labels["queue"], "onsite_repair")
        self.assertTrue(us_labels["onsite_eligible"])
        self.assertEqual(us_labels["urgency"], 1)
        self.assertEqual(sg_labels["queue"], "depot_repair")
        self.assertFalse(sg_labels["onsite_eligible"])
        self.assertEqual(sg_labels["urgency"], 1)

    def test_manifest_counts_match_readme_training_sizes(self):
        manifest = load_json_or_skip(self, ROOT / "data/contoso/final/manifest.json")
        self.assertEqual(manifest["train.jsonl"]["records"], 2147)
        self.assertEqual(manifest["train_cf.jsonl"]["records"], 3832)
        self.assertEqual(manifest["train_cf2.jsonl"]["records"], 4038)
        self.assertEqual(manifest["long_test_support.jsonl"]["records"], 160)
        for token in ("3,832", "4,038", "160"):
            self.assertIn(token, (ROOT / "README.md").read_text(encoding="utf-8"))
            self.assertIn(token, (ROOT / "README_CN.md").read_text(encoding="utf-8"))


class DocumentationParityTests(unittest.TestCase):
    """Verify required docs pages exist and link back to their matching README."""

    def test_docs_pages_exist_and_link_back_to_readme(self):
        pairs = (
            ("docs/RESULTS.md", "../README.md", "RESULTS_CN.md"),
            ("docs/RESULTS_CN.md", "../README_CN.md", "RESULTS.md"),
            ("docs/TESTING.md", "../README.md", "TESTING_CN.md"),
            ("docs/TESTING_CN.md", "../README_CN.md", "TESTING.md"),
        )
        for rel, readme_link, twin in pairs:
            with self.subTest(page=rel):
                path = ROOT / rel
                self.assertTrue(path.is_file(), f"Missing {rel}")
                text = path.read_text(encoding="utf-8")
                self.assertIn(f"]({readme_link})", text)
                self.assertIn(f"]({twin})", text)

    def test_single_question_examples_match_raw_rows(self):
        for dataset, expected_q, expected_pred in (
            ("test_support", "queue", "sales_ops"),
            ("test_assistant", "tool", "support_chat"),
            ("ood_support", "queue", "sales_ops"),
        ):
            rows = load_jsonl_or_skip(self, ROOT / "验证结果/单题接口验收_20261102-161257" / dataset / "rows.jsonl")
            first = rows[0]
            self.assertEqual(first["status"], "ok")
            self.assertIn(expected_q, first["questions"])
            self.assertEqual(first["questions"][expected_q]["pred"], expected_pred)
            self.assertGreater(statistics.median([first["latency_ms"]]), 0)


if __name__ == "__main__":
    unittest.main()
