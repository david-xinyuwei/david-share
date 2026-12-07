"""Top-level offline verification suite for Deep-Learning/Speculative-Decoding.

Standard-library unittest only: no GPU, network, model download or Azure call.
Covers pure helper functions, published prompt/request data integrity,
recomputation parity between saved evidence and both README pages, and the two
experiment report validators.
"""

from contextlib import redirect_stdout
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import re
from statistics import median
import sys
import unittest


ROOT = Path(__file__).resolve().parent.parent
QWEN38 = ROOT / "experiments/20260906-qwen38"
ADAPT = ROOT / "experiments/20260909-drafter-adaptation"


def load_module(name, path):
    parent = str(path.parent)
    added = parent not in sys.path
    saved = {k: sys.modules.pop(k) for k in ("analyze_results", "validate_report") if k in sys.modules}
    if added:
        sys.path.insert(0, parent)
    try:
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        if added and parent in sys.path:
            sys.path.remove(parent)
        for k in ("analyze_results", "validate_report"):
            sys.modules.pop(k, None)
        sys.modules.update(saved)


def sha256_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def extract_results_list(readme_path, heading):
    text = readme_path.read_text(encoding="utf-8")
    section = text.split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0]
    items = []
    started = False
    for line in section.splitlines():
        if re.match(r"^\d+\.\s", line):
            items.append(line)
            started = True
        elif started and line.strip() and not line.startswith((" ", "\t")):
            break
    return items


class PureFunctionTests(unittest.TestCase):
    def test_draft_metrics_prefix_and_repetition(self):
        dm = load_module("sd_draft_metrics", ADAPT / "source/round4/draft_metrics.py")
        self.assertEqual(dm.leading_correct_count([True, True, False, True]), 2)
        self.assertEqual(dm.leading_correct_count([False, True]), 0)
        self.assertEqual(dm.leading_correct_count([True, True, True]), 3)
        stats = dm.repetition_statistics(["a", "b", "c", "d", "a", "b", "c", "d"], ngram_size=4)
        self.assertEqual(stats["ngram_count"], 5)
        self.assertEqual(stats["max_count"], 2)
        self.assertAlmostEqual(stats["repeat_fraction"], 0.2, places=9)
        with self.assertRaisesRegex(ValueError, "ngram_size must be positive"):
            dm.repetition_statistics(["a", "b"], ngram_size=0)

    def test_qwen38_timestamp_normalization(self):
        ar = load_module("sd_qwen38_analyze", QWEN38 / "analyze_results.py")
        self.assertEqual(
            ar.parse_timestamp("2026-09-06T15:22:13Z"),
            ar.parse_timestamp("2026-09-06T15:22:13+00:00"),
        )
        self.assertEqual(ar.parse_timestamp("2026-09-06T15:22:53.681726Z").microsecond, 681726)

    def test_adaptation_training_window_statistics(self):
        ar = load_module("sd_adapt_analyze", ADAPT / "analyze_results.py")
        measured = ar.training_statistics({
            "history": list(range(20)),
            "selector_history": [0.5] * 20,
            "args": {"gamma": "7.0"},
        })
        self.assertEqual(measured["steps"], 20)
        self.assertEqual(measured["window_steps"], 2)
        self.assertEqual(measured["backbone_loss_first_window"], 0.5)
        self.assertEqual(measured["backbone_loss_last_window"], 18.5)
        self.assertEqual(measured["selector_loss_last_window"], 0.5)

    def test_adaptation_paired_agreement_rejects_mismatched_text(self):
        ar = load_module("sd_adapt_analyze_pair", ADAPT / "analyze_results.py")
        ref = json.loads((ADAPT / "results/round4/agreement/ftzh_released.json").read_text(encoding="utf-8"))
        cand = json.loads((ADAPT / "results/round4/agreement/ftzh_ours.json").read_text(encoding="utf-8"))
        cand["per_request"][0]["completion_ids_sha256"] = "0" * 64
        result = ar.paired_agreement(ref, cand)
        self.assertEqual(result["status"], "NOT_PAIRED")
        self.assertEqual(result["prompts_with_identical_text"], 199)


class PublishedDataTests(unittest.TestCase):
    def test_request_examples_cover_datasets_and_match_hashes(self):
        samples = json.loads((QWEN38 / "evidence/request-examples.json").read_text(encoding="utf-8"))
        self.assertEqual({s["dataset"] for s in samples}, {"humaneval_plus", "math_500"})
        for sample in samples:
            canonical = (
                json.dumps(sample["request"], ensure_ascii=False, sort_keys=True,
                           separators=(",", ":"), allow_nan=False) + "\n"
            ).encode("utf-8")
            self.assertEqual(hashlib.sha256(canonical).hexdigest(), sample["request_sha256"])

    def test_adaptation_held_out_jsonl_counts_fields_and_hashes(self):
        for lang in ("en", "zh"):
            with self.subTest(language=lang):
                manifest = json.loads(
                    (ADAPT / f"inputs/round4/split_manifest_{lang}.json").read_text(encoding="utf-8")
                )
                jsonl_path = ADAPT / f"inputs/round4/eval_prompts_{lang}200.jsonl"
                rows = [json.loads(line) for line in jsonl_path.read_text(encoding="utf-8").splitlines() if line.strip()]
                self.assertEqual(len(rows), manifest["eval_rows"])
                self.assertEqual(len(rows), 200)
                self.assertTrue(all(isinstance(r.get("prompt"), str) and r["prompt"].strip() for r in rows))
                self.assertEqual(sha256_file(jsonl_path), manifest["eval_sha256"])

    def test_qwen38_summary_recomputes_from_groups(self):
        ar = load_module("sd_qwen38_reagg", QWEN38 / "analyze_results.py")
        saved = json.loads((QWEN38 / "data/groups.json").read_text(encoding="utf-8"))
        expected = json.loads((QWEN38 / "data/summary.json").read_text(encoding="utf-8"))
        self.assertEqual(ar.summarize(saved["groups"], saved["coverage"]), expected)

    def test_adaptation_summary_recomputes_from_per_request_records(self):
        ar = load_module("sd_adapt_reagg", ADAPT / "analyze_results.py")
        expected = json.loads((ADAPT / "data/summary.json").read_text(encoding="utf-8"))
        self.assertEqual(ar.summarize(ADAPT), expected)


class ReadmeEvidenceParityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.q_groups = json.loads((QWEN38 / "data/groups.json").read_text(encoding="utf-8"))["groups"]
        cls.q_summary = json.loads((QWEN38 / "data/summary.json").read_text(encoding="utf-8"))
        cls.a_summary = json.loads((ADAPT / "data/summary.json").read_text(encoding="utf-8"))
        cls.en_items = extract_results_list(ROOT / "README.md", "Results")
        cls.cn_items = extract_results_list(ROOT / "README_CN.md", "实现效果")

    def test_result_1_inference_numbers_match_summary(self):
        cells = {(c["concurrency"], c["route"]): c for c in self.q_summary["matched_summary"]}
        by_id = {g["group_id"]: g for g in self.q_groups}
        expected_tokens = []
        for route in ("mtp7", "dflash2_7"):
            for level in (1, 4, 8):
                med = cells[(level, route)]["throughput_tok_s"]["median"]
                base = cells[(level, "baseline")]["throughput_tok_s"]["median"]
                expected_tokens.extend((f"{med:.2f}", f"{med / base:.2f}×"))
        for route in ("baseline", "mtp7", "dflash2_7"):
            for level in (1, 8):
                clients = [by_id[name]["client"]["all"] for name in cells[(level, route)]["source_groups"]]
                tpot_ms = median(c["tpot_s"]["p50"] for c in clients) * 1000
                expected_tokens.append(f"{tpot_ms:.3f}")
        for items in (self.en_items, self.cn_items):
            self.assertEqual(len(items), 4)
            for token in expected_tokens:
                self.assertIn(token, items[0])

    def test_result_2_counterexample_numbers_match_group_record(self):
        selected = {
            g["route"]: g for g in self.q_groups
            if g["stage"] == "S" and g["concurrency"] == 4 and g["base_seed"] == 20260908
        }
        mtp, dflash = selected["mtp7"], selected["dflash2_7"]
        code_ratio = (
            (dflash["scores"]["datasets"]["humaneval_plus"]["normal_correct"] / dflash["elapsed_wall_s"])
            / (mtp["scores"]["datasets"]["humaneval_plus"]["normal_correct"] / mtp["elapsed_wall_s"])
        )
        math_ratio = (
            (dflash["scores"]["datasets"]["math_500"]["normal_correct"] / dflash["elapsed_wall_s"])
            / (mtp["scores"]["datasets"]["math_500"]["normal_correct"] / mtp["elapsed_wall_s"])
        )
        expected = [
            f"{dflash['elapsed_wall_s']:.2f}",
            f"{mtp['elapsed_wall_s']:.2f}",
            f"{code_ratio:.4f}",
            f"{math_ratio:.4f}",
        ]
        for items in (self.en_items, self.cn_items):
            for token in expected:
                self.assertIn(token, items[1])

    def test_result_3_adaptation_numbers_match_summary(self):
        r3, r4 = self.a_summary["round3"], self.a_summary["round4"]
        a_s0 = r4["agreement_paired"]["english_v3_seed0_minus_released"]["first_offset_hit_rate"]
        a_s2 = r4["agreement_paired"]["english_v3_seed2_minus_released"]["first_offset_hit_rate"]
        b_sel = r4["agreement_paired"]["chinese_ours_minus_released_selector"]
        expected = [
            str(r4["agreement_paired"]["english_v3_seed0_minus_released"]["paired_prompts"]),
            f"{a_s2['candidate']:.3f}",
            f"{a_s0['candidate']:.3f}",
            f"{a_s0['reference']:.3f}",
            f"{r3['vllm']['dflash_v3']['levels']['1']['tokens_per_second']:.1f}",
            f"{r3['vllm']['dflash_released']['levels']['1']['tokens_per_second']:.1f}",
            str(b_sel["paired_prompts"]),
            f"{b_sel['first_offset_hit_rate']['reference']:.3f}",
            f"{b_sel['first_offset_hit_rate']['candidate']:.3f}",
            f"{b_sel['joint_prefix_acceptance_length']['reference']:.2f}",
            f"{b_sel['joint_prefix_acceptance_length']['candidate']:.2f}",
            f"{r4['vllm']['dflash_released']['levels']['1']['tokens_per_second']:.1f}",
            f"{r4['vllm']['dflash_ours']['levels']['1']['tokens_per_second']:.1f}",
        ]
        for items in (self.en_items, self.cn_items):
            for token in expected:
                self.assertIn(token, items[2])

    def test_result_4_repeats_and_blocks_numbers_match_summary(self):
        r5 = self.a_summary["round5"]["vllm"]["adapted_vs_released"]
        r6 = self.a_summary["round6"]["vllm"]["per_concurrency"]
        ident = self.a_summary["round6"]["text_identity"]["1"]["baseline_vs_released_per_block"]
        expected = [
            f"+{r5['1']['adapted_over_released_mean_pct']:.1f}%",
            f"+{r5['4']['adapted_over_released_mean_pct']:.1f}%",
            f"+{r5['8']['adapted_over_released_mean_pct']:.1f}%",
            f"+{r6['1']['gain_mean']:.1f}%",
            f"+{r6['4']['gain_mean']:.1f}%",
            f"+{r6['8']['gain_mean']:.1f}%",
            f"+{r6['16']['gain_mean']:.1f}%",
            f"+{min(v['gain_min'] for v in r6.values()):.1f}%",
            str(min(ident)),
            str(max(ident)),
        ]
        for items in (self.en_items, self.cn_items):
            for token in expected:
                self.assertIn(token, items[3])


class ReportGateIntegrationTests(unittest.TestCase):
    def test_qwen38_report_validator_passes(self):
        vr = load_module("sd_qwen38_validate", QWEN38 / "validate_report.py")
        buf = io.StringIO()
        with redirect_stdout(buf):
            result = vr.validate(QWEN38)
        self.assertEqual(len(result["checks"]), 8)
        self.assertTrue(all(check["status"] == "PASS" for check in result["checks"]))
        self.assertIn("REPORT_GATE=PASS", buf.getvalue())

    def test_adaptation_report_validator_passes(self):
        vr = load_module("sd_adapt_validate", ADAPT / "validate_report.py")
        buf = io.StringIO()
        with redirect_stdout(buf):
            result = vr.validate(ADAPT)
        self.assertEqual(len(result["checks"]), 9)
        self.assertTrue(all(check["status"] == "PASS" for check in result["checks"]))
        self.assertIn("ADAPTATION_GATE=PASS", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
