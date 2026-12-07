#!/usr/bin/env python3
"""Offline verification tests for DL-Algorithm-Insights/Multi-Expert-OPD-Distillation.

Uses the Python standard library only (no GPU, no Azure, no network, no torch/transformers).
Run from the project folder:
    python -m unittest discover -s tests -v
"""

import ast
import importlib.util
import json
import math
import pathlib
import re
import struct
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def load_module(rel_path: str, name: str):
    path = ROOT / rel_path
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


def kl_divergence(p, q):
    """Natural-log KL(p || q) = sum_i p_i * ln(p_i / q_i)."""
    total = 0.0
    for pi, qi in zip(p, q):
        if pi > 0.0:
            total += pi * math.log(pi / qi)
    return total


def gkd_loss(p_student, p_teacher, beta: float):
    """Generalized KL direction component: (1 - beta) * KL(T || S) + beta * KL(S || T)."""
    return (1.0 - beta) * kl_divergence(p_teacher, p_student) + beta * kl_divergence(p_student, p_teacher)


class RepositoryStructure(unittest.TestCase):
    def test_required_files_exist(self):
        expected = [
            "README.md",
            "README-CN.md",
            "requirements.txt",
            "gbb_share_opd_en.html",
            "gbb_share_opd_cn.html",
            "docs/EXPLANATION.md",
            "docs/EXPLANATION_CN.md",
            "docs/TESTING.md",
            "docs/TESTING_CN.md",
            "scripts/run_opd.py",
            "scripts/eval_opd.py",
            "scripts/generate_diagrams.py",
            "scripts/generate_loss_curve.py",
            "data/run11_train_script.py",
            "data/sft_v2_train_script.py",
            "images/opd_vs_offline.png",
            "images/multi_teacher_opd.png",
            "images/opd_loss_curve.png",
        ]
        for rel in expected:
            path = ROOT / rel
            self.assertTrue(path.is_file(), f"Missing required file: {rel}")
            self.assertGreater(path.stat().st_size, 0, f"Empty file: {rel}")

    def test_docs_backlinks_and_twins(self):
        docs_dir = ROOT / "docs"
        md_files = sorted(p.name for p in docs_dir.glob("*.md"))
        self.assertGreaterEqual(len(md_files), 4)
        for name in md_files:
            twin = re.sub(r"_CN\.md$", ".md", name) if name.endswith("_CN.md") else name[:-3] + "_CN.md"
            self.assertIn(twin, md_files, f"docs/{name} has no twin docs/{twin}")
            text = (docs_dir / name).read_text(encoding="utf-8")
            self.assertRegex(text, r"\]\(\.\./README(_CN)?\.md\)", f"docs/{name} missing ../README.md backlink")
            if name.endswith("_CN.md"):
                self.assertIn("](../README-CN.md)", text, f"docs/{name} missing ../README-CN.md backlink")

    def test_images_have_valid_png_signature(self):
        for name in ("opd_vs_offline.png", "multi_teacher_opd.png", "opd_loss_curve.png"):
            raw = (ROOT / "images" / name).read_bytes()
            self.assertEqual(raw[:8], b"\x89PNG\r\n\x1a\n", f"Invalid PNG header: {name}")
            width, height = struct.unpack(">II", raw[16:24])
            self.assertGreater(width, 100)
            self.assertGreater(height, 100)

    def test_data_json_files_valid_json_or_lfs_pointer(self):
        json_files = [
            "data/experiment_results.json",
            "data/run11_greedy_results.json",
            "data/run11_pass10_results.json",
            "data/sft_v1_eval_results.json",
            "data/sft_v2_eval_results.json",
            "data/sft_v2_meta.json",
        ]
        for rel in json_files:
            path = ROOT / rel
            self.assertTrue(path.is_file(), f"Missing data file: {rel}")
            text = path.read_text(encoding="utf-8").strip()
            if text.startswith("version https://git-lfs.github.com/spec/v1"):
                self.assertRegex(text, r"(?m)^oid sha256:[0-9a-f]{64}$", f"Malformed LFS oid in {rel}")
                m_size = re.search(r"(?m)^size (\d+)$", text)
                self.assertIsNotNone(m_size, f"Malformed LFS size in {rel}")
                self.assertGreater(int(m_size.group(1)), 0)
            else:
                parsed = json.loads(text)
                self.assertIsInstance(parsed, (dict, list))


class ScriptSyntaxAndConfiguration(unittest.TestCase):
    def test_all_python_scripts_parse_with_ast(self):
        py_files = [
            "scripts/run_opd.py",
            "scripts/eval_opd.py",
            "scripts/generate_diagrams.py",
            "scripts/generate_loss_curve.py",
            "data/run11_train_script.py",
            "data/sft_v2_train_script.py",
            "tests/test_offline.py",
        ]
        for rel in py_files:
            source = (ROOT / rel).read_text(encoding="utf-8")
            tree = ast.parse(source, filename=rel)
            self.assertIsInstance(tree, ast.Module)

    def test_run_opd_defaults_and_helpers(self):
        mod = load_module("scripts/run_opd.py", "run_opd_mod")
        self.assertEqual(mod.DEFAULT_STUDENT_ID, "deepseek-ai/DeepSeek-R1-Distill-Qwen-1.5B")
        self.assertEqual(mod.DEFAULT_TEACHER_ID, "hbx/JustRL-DeepSeek-1.5B")
        self.assertEqual(mod.extract_answer("Step 1\n#### 42"), "42")
        self.assertIsNone(mod.extract_answer("No marker here"))
        formatted = mod.format_for_gkd({"question": "1+1?", "answer": "#### 2"})
        self.assertEqual(formatted["messages"][0], {"role": "user", "content": "1+1?"})
        self.assertEqual(formatted["messages"][1], {"role": "assistant", "content": "#### 2"})

    def test_run11_script_static_config(self):
        src = (ROOT / "data/run11_train_script.py").read_text(encoding="utf-8")
        tree = ast.parse(src)
        assigns = {}
        for node in tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                try:
                    assigns[node.targets[0].id] = ast.literal_eval(node.value)
                except ValueError:
                    pass
        self.assertEqual(assigns.get("STUDENT_ID"), "Qwen/Qwen2.5-Math-1.5B-Instruct")
        self.assertEqual(assigns.get("TEACHER_ID"), "Qwen/Qwen2.5-Coder-7B-Instruct")
        self.assertEqual(assigns.get("STUDENT_VOCAB"), 151936)
        self.assertIn("lmbda=1.0, beta=1.0", src)
        self.assertIn("learning_rate=5e-7", src)
        self.assertIn("num_train_epochs=2", src)
        self.assertIn("max_grad_norm=0.5", src)
        self.assertIn("lm_head = trainer.model.lm_head.float()", src)
        self.assertIn('trainer.generation_kwargs["do_sample"] = True', src)

    def test_sft_v2_script_static_config(self):
        src = (ROOT / "data/sft_v2_train_script.py").read_text(encoding="utf-8")
        tree = ast.parse(src)
        assigns = {}
        for node in tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                try:
                    assigns[node.targets[0].id] = ast.literal_eval(node.value)
                except ValueError:
                    pass
        self.assertEqual(assigns.get("STUDENT_ID"), "Qwen/Qwen2.5-Math-1.5B-Instruct")
        self.assertIn("learning_rate=2e-5", src)
        self.assertIn("num_train_epochs=2", src)
        self.assertIn("warmup_ratio=0.03", src)
        self.assertIn('lr_scheduler_type="cosine"', src)
        self.assertIn("max_grad_norm=1.0", src)

    def test_loss_curve_script_constants_match_phase1_2(self):
        src = (ROOT / "scripts/generate_loss_curve.py").read_text(encoding="utf-8")
        tree = ast.parse(src)
        values = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                if node.targets[0].id in {"loss_run1", "loss_run3", "loss_run4", "loss_run5", "loss_run6", "accuracies"}:
                    values[node.targets[0].id] = ast.literal_eval(node.value)
        self.assertEqual(values["loss_run1"], [0.5337, 0.6157, 0.6218, 0.5715])
        self.assertEqual(values["loss_run3"], [0.5246, 0.5961, 0.5573])
        self.assertEqual(values["loss_run4"], [0.5788, 0.5744, 0.6239, 0.6444, 0.4863])
        self.assertEqual(values["loss_run5"], [0.4375, 0.4858])
        self.assertEqual(values["loss_run6"], [0.5302, 0.6091, 0.5683, 0.5165])
        self.assertEqual(values["accuracies"], [19.0, 18.0, 0.0])


class AnswerExtractorAndWilsonCI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.eval_mod = load_module("scripts/eval_opd.py", "eval_opd_mod")

    def test_extract_answer_gsm8k_marker_and_normalization(self):
        fn = self.eval_mod.extract_answer
        self.assertEqual(fn("Reasoning...\n#### 460"), "460")
        self.assertEqual(fn("Reasoning...\n#### 460."), "460")
        self.assertEqual(fn("Reasoning...\n#### 460,000"), "460000")
        self.assertEqual(fn("Reasoning...\n#### 460.0"), "460")
        self.assertEqual(fn("Reasoning...\n#### -12.5"), "-12.5")

    def test_extract_answer_fallback_and_empty(self):
        fn = self.eval_mod.extract_answer
        self.assertEqual(fn("The result is 12 plus 30 which equals 42."), "42")
        self.assertIsNone(fn("No numeric answer at all"))

    def test_wilson_ci_zero_samples_and_bounds(self):
        fn = self.eval_mod.wilson_ci
        self.assertEqual(fn(0, 0), (0.0, 0.0))
        for k, n in [(0, 100), (19, 100), (66, 100), (164, 164)]:
            lo, hi = fn(k, n)
            pct = 100.0 * k / n
            self.assertGreaterEqual(lo, 0.0)
            self.assertLessEqual(hi, 100.0)
            self.assertLessEqual(lo, pct + 1e-9)
            self.assertGreaterEqual(hi, pct - 1e-9)

    def test_wilson_ci_matches_run7e_gsm8k(self):
        fn = self.eval_mod.wilson_ci
        base_lo, base_hi = fn(66, 100)
        opd_lo, opd_hi = fn(65, 100)
        self.assertAlmostEqual(66 / 100 * 100, 66.00, places=2)
        self.assertAlmostEqual(65 / 100 * 100, 65.00, places=2)
        self.assertEqual((round(base_lo, 1), round(base_hi, 1)), (56.3, 74.5))
        self.assertEqual((round(opd_lo, 1), round(opd_hi, 1)), (55.3, 73.6))

    def test_wilson_ci_matches_run9_and_run11_humaneval(self):
        fn = self.eval_mod.wilson_ci
        cases = [
            (37, 164, 22.56, (16.8, 29.5)),
            (39, 164, 23.78, (17.9, 30.8)),
            (43, 164, 26.22, (20.1, 33.4)),
            (140, 164, 85.37, (79.1, 90.0)),
            (81, 164, 49.39, (41.8, 57.0)),
            (91, 164, 55.49, (47.8, 62.9)),
        ]
        for k, n, expected_pct, expected_ci in cases:
            self.assertEqual(round(100.0 * k / n, 2), expected_pct)
            lo, hi = fn(k, n)
            self.assertEqual((round(lo, 1), round(hi, 1)), expected_ci)

    def test_v3_evaluator_and_sft_deltas(self):
        base_g = round(56 / 164 * 100, 2)
        base_p10 = round(93 / 164 * 100, 2)
        opd_g = round(60 / 164 * 100, 2)
        opd_p10 = round(101 / 164 * 100, 2)
        sft1_g = round(57 / 164 * 100, 2)
        sft2_g = round(47 / 164 * 100, 2)
        sft_p10 = round(88 / 164 * 100, 2)

        self.assertEqual(base_g, 34.15)
        self.assertEqual(base_p10, 56.71)
        self.assertEqual(opd_g, 36.59)
        self.assertEqual(opd_p10, 61.59)
        self.assertEqual(round(opd_g - base_g, 2), 2.44)
        self.assertEqual(round(opd_p10 - base_p10, 2), 4.88)
        self.assertEqual(sft1_g, 34.76)
        self.assertEqual(round(sft1_g - base_g, 2), 0.61)
        self.assertEqual(sft2_g, 28.66)
        self.assertEqual(round(sft2_g - base_g, 2), -5.49)
        self.assertEqual(sft_p10, 53.66)
        self.assertEqual(round(sft_p10 - base_p10, 2), -3.05)


class OpdMathFormulas(unittest.TestCase):
    def test_reverse_kl_properties(self):
        p = [0.10, 0.70, 0.20]
        q = [0.30, 0.50, 0.20]
        self.assertAlmostEqual(kl_divergence(p, p), 0.0, places=12)
        rev = kl_divergence(p, q)
        fwd = kl_divergence(q, p)
        self.assertGreater(rev, 0.0)
        self.assertGreater(fwd, 0.0)
        self.assertNotAlmostEqual(rev, fwd, places=4)

    def test_gkd_loss_interpolates_forward_and_reverse_kl(self):
        ps = [0.20, 0.50, 0.30]
        pt = [0.05, 0.80, 0.15]
        self.assertAlmostEqual(gkd_loss(ps, pt, beta=0.0), kl_divergence(pt, ps), places=12)
        self.assertAlmostEqual(gkd_loss(ps, pt, beta=1.0), kl_divergence(ps, pt), places=12)
        expected_mid = 0.5 * kl_divergence(pt, ps) + 0.5 * kl_divergence(ps, pt)
        self.assertAlmostEqual(gkd_loss(ps, pt, beta=0.5), expected_mid, places=12)

    def test_multi_teacher_weighted_kl_matches_eq29(self):
        ps = [0.15, 0.65, 0.20]
        teachers = [[0.05, 0.85, 0.10], [0.30, 0.40, 0.30]]
        weights = [0.7, 0.3]
        total = sum(w * kl_divergence(ps, pt) for w, pt in zip(weights, teachers))
        direct = 0.7 * kl_divergence(ps, teachers[0]) + 0.3 * kl_divergence(ps, teachers[1])
        self.assertAlmostEqual(total, direct, places=12)
        self.assertGreater(total, 0.0)

    def test_sft_vs_kl_worked_example(self):
        ps = [0.10, 0.70, 0.05, 0.02, 0.05, 0.08]
        pt = [0.05, 0.85, 0.03, 0.02, 0.04, 0.01]
        self.assertAlmostEqual(sum(ps), 1.0, places=12)
        self.assertAlmostEqual(sum(pt), 1.0, places=12)
        sft_ce = -math.log(ps[1])
        self.assertEqual(round(sft_ce, 2), 0.36)
        rev_kl = kl_divergence(ps, pt)
        # Exact reverse KL is 0.13646 (the moved explanation displays 0.13 by truncation).
        self.assertAlmostEqual(rev_kl, 0.13646, places=4)

    def test_logit_storage_order_of_magnitude(self):
        vocab = 100_000
        bytes_per_float32 = 4
        per_token_kb = (vocab * bytes_per_float32) // 1000
        self.assertEqual(per_token_kb, 400)
        per_sample_gb_decimal = (10 * 32_000 * vocab * bytes_per_float32) / 1e9
        self.assertEqual(per_sample_gb_decimal, 128.0)


class EvidenceParity(unittest.TestCase):
    def test_readme_and_explanation_share_all_headline_metrics(self):
        en = (ROOT / "README.md").read_text(encoding="utf-8")
        cn = (ROOT / "README-CN.md").read_text(encoding="utf-8")
        exp_en = (ROOT / "docs/EXPLANATION.md").read_text(encoding="utf-8")
        exp_cn = (ROOT / "docs/EXPLANATION_CN.md").read_text(encoding="utf-8")
        key_numbers = [
            "19.0%", "18.0%", "0.5165",
            "66.00%", "65.00%",
            "22.56%", "23.78%", "26.22%",
            "18.72%", "23.48%",
            "49.39%", "55.49%",
            "34.15%", "36.59%", "56.71%", "61.59%",
            "28.66%", "53.66%",
            "738", "151936", "152064",
        ]
        for token in key_numbers:
            self.assertIn(token, en, f"{token} missing from README.md")
            self.assertIn(token, cn, f"{token} missing from README-CN.md")
            self.assertIn(token, exp_en, f"{token} missing from docs/EXPLANATION.md")
            self.assertIn(token, exp_cn, f"{token} missing from docs/EXPLANATION_CN.md")

    def test_gbb_share_html_matches_run11_numbers(self):
        for rel in ("gbb_share_opd_en.html", "gbb_share_opd_cn.html"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            for token in ("22.56%", "26.22%", "+3.66", "18.72%", "23.48%", "+4.76", "49.39%", "55.49%", "+6.10", "5.49"):
                self.assertIn(token, text, f"{token} missing from {rel}")

    def test_readme_relative_links_exist(self):
        link_re = re.compile(r'\]\(\s*<?([^)\s>]+)>?|src="([^"]+)"')
        for rel in ("README.md", "README-CN.md"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            for m in link_re.finditer(text):
                raw = (m.group(1) or m.group(2) or "").strip()
                if not raw or raw.startswith("#") or re.match(r"^[a-z][a-z0-9+.-]*:", raw, re.I):
                    continue
                target_path = raw.split("#", 1)[0].split("?", 1)[0]
                resolved = (ROOT / target_path).resolve()
                self.assertTrue(resolved.exists(), f"Broken link in {rel}: {raw}")

    def test_cli_scripts_help_runs_without_gpu(self):
        for script in (
            "scripts/run_opd.py",
            "scripts/eval_opd.py",
            "scripts/generate_diagrams.py",
            "scripts/generate_loss_curve.py",
        ):
            proc = subprocess.run(
                [sys.executable, str(ROOT / script), "--help"],
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(proc.returncode, 0, f"{script} --help failed: {proc.stderr}")
            self.assertIn("usage:", proc.stdout.lower())


if __name__ == "__main__":
    unittest.main()
