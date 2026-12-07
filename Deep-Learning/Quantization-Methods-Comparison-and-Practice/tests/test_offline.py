import ast
import json
import math
import re
import unittest
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _parse_module(rel_path: str) -> ast.Module:
    src = (ROOT / rel_path).read_text(encoding="utf-8")
    return ast.parse(src, filename=rel_path)


def _top_level_literals(tree: ast.Module) -> dict:
    values = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            try:
                values[node.targets[0].id] = ast.literal_eval(node.value)
            except (ValueError, TypeError):
                pass
    return values


def _round_clip_ternary(matrix: list[list[float]]) -> tuple[float, list[list[int]]]:
    flat = [v for row in matrix for v in row]
    gamma = sum(abs(v) for v in flat) / len(flat)
    quantized = [
        [max(-1, min(1, round(v / gamma))) for v in row]
        for row in matrix
    ]
    return gamma, quantized


def _vptq_bits_per_weight(centroids: int, vector_len: int, res_centroids: int = 0) -> float:
    bits = math.log2(centroids) / vector_len
    if res_centroids > 0:
        bits += math.log2(res_centroids) / vector_len
    return bits


def _relative_targets(markdown_text: str) -> list[str]:
    targets = []
    in_fence = False
    fence_char = ""
    for line in markdown_text.splitlines():
        stripped = line.lstrip()
        if stripped.startswith(("```", "~~~")):
            marker = stripped[0] * 3
            if not in_fence:
                in_fence, fence_char = True, marker
            elif stripped.startswith(fence_char):
                in_fence = False
            continue
        if in_fence:
            continue
        for match in re.finditer(r'!?\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+"[^"]*")?\s*\)|<img\s[^>]*?src="([^"]+)"', line, re.I):
            raw = (match.group(1) or match.group(2) or "").strip()
            if not raw or raw.startswith("#") or re.match(r"^[a-z][a-z0-9+.-]*:", raw, re.I):
                continue
            targets.append(urllib.parse.unquote(raw.split("#", 1)[0].split("?", 1)[0]))
    return targets


class TestScriptSyntaxAndConfig(unittest.TestCase):
    def test_python_scripts_parse(self) -> None:
        scripts = [
            "NVFP4/end_to_end_nvfp4.py",
            "Ultra-Low-Bit-Quantization-Experiments/scripts/01_quantize_models.py",
            "Ultra-Low-Bit-Quantization-Experiments/scripts/03_analyze_results.py",
        ]
        for rel in scripts:
            tree = _parse_module(rel)
            self.assertIsInstance(tree, ast.Module, msg=rel)

    def test_nvfp4_script_constants(self) -> None:
        vals = _top_level_literals(_parse_module("NVFP4/end_to_end_nvfp4.py"))
        self.assertEqual(vals["BASE_MODEL"], "meta-llama/Llama-3.1-8B-Instruct")
        self.assertEqual(vals["SAVE_DIR_W4A16"], "./llama-8b-nvfp4a16")
        self.assertEqual(vals["SAVE_DIR_W4A4"], "./llama-8b-nvfp4")
        self.assertEqual(vals["CALIBRATION_SAMPLES"], 16)

    def test_quantize_script_fair_config(self) -> None:
        vals = _top_level_literals(_parse_module("Ultra-Low-Bit-Quantization-Experiments/scripts/01_quantize_models.py"))
        self.assertEqual(
            vals["MODELS"],
            [
                "Qwen/Qwen2.5-0.5B-Instruct",
                "Qwen/Qwen2.5-1.5B-Instruct",
                "Qwen/Qwen2.5-3B-Instruct",
                "Qwen/Qwen2.5-7B-Instruct",
                "Qwen/Qwen2.5-14B-Instruct",
                "Qwen/Qwen2.5-32B-Instruct",
            ],
        )
        self.assertEqual(
            vals["QUANT_CONFIG"],
            {"group_size": 128, "bits": 4, "desc_act": False, "zero_point": True},
        )

    def test_analyze_script_thresholds(self) -> None:
        tree = _parse_module("Ultra-Low-Bit-Quantization-Experiments/scripts/03_analyze_results.py")
        vals = _top_level_literals(tree)
        self.assertEqual(
            vals["MODEL_SIZES"],
            {
                "Qwen2.5-0.5B-Instruct": 0.5,
                "Qwen2.5-1.5B-Instruct": 1.5,
                "Qwen2.5-3B-Instruct": 3.0,
                "Qwen2.5-7B-Instruct": 7.0,
                "Qwen2.5-14B-Instruct": 14.0,
                "Qwen2.5-32B-Instruct": 32.0,
            },
        )
        self.assertEqual(vals["BENJAMIN_THRESHOLD"], 10)
        self.assertAlmostEqual(vals["FIDELITY_THRESHOLD"], 0.95)
        fn_names = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}
        self.assertTrue({"calculate_fidelity", "find_threshold", "generate_demo_data"} <= fn_names)

    def test_shell_scripts_present_and_nonempty(self) -> None:
        env_sh = (ROOT / "Ultra-Low-Bit-Quantization-Experiments/scripts/00_check_environment.sh").read_text(encoding="utf-8")
        eval_sh = (ROOT / "Ultra-Low-Bit-Quantization-Experiments/scripts/02_evaluate_models.sh").read_text(encoding="utf-8")
        phase2_sh = (ROOT / "Ultra-Low-Bit-Quantization-Experiments/scripts/phase2_100samples.sh").read_text(encoding="utf-8")
        self.assertTrue(env_sh.startswith("#!/bin/bash"))
        self.assertIn("nvidia-smi", env_sh)
        self.assertIn("mmlu_pro,ifeval,gsm8k", eval_sh)
        self.assertIn("mmlu_abstract_algebra", phase2_sh)
        self.assertIn("--limit 100", phase2_sh)


class TestQuantizationFormulas(unittest.TestCase):
    def test_bitnet_ternary_roundclip_example(self) -> None:
        gamma, quantized = _round_clip_ternary([[0.3, -0.7], [0.5, 0.1]])
        self.assertAlmostEqual(gamma, 0.4, places=6)
        self.assertEqual(quantized, [[1, -1], [1, 0]])
        self.assertAlmostEqual(math.log2(3), 1.585, places=3)

    def test_vptq_bits_and_70b_size_examples(self) -> None:
        self.assertAlmostEqual(_vptq_bits_per_weight(256, 8), 1.0)
        self.assertAlmostEqual(_vptq_bits_per_weight(65536, 8), 2.0)
        self.assertAlmostEqual(_vptq_bits_per_weight(256, 16), 0.5)
        bits_with_rvq = _vptq_bits_per_weight(65536, 8, res_centroids=256)
        self.assertAlmostEqual(bits_with_rvq, 3.0)
        model_size_gb = (70_000_000_000 * bits_with_rvq) / 8 / 1_000_000_000
        self.assertAlmostEqual(model_size_gb, 26.25, places=6)

    def test_nvfp4_storage_bits_and_speedup_ratios(self) -> None:
        bits_per_value = 4.0 + 8.0 / 16.0
        self.assertAlmostEqual(bits_per_value, 4.5, places=6)
        self.assertAlmostEqual(223.0 / 149.6, 1.49, places=2)
        self.assertAlmostEqual(231.1 / 149.6, 1.54, places=2)
        self.assertAlmostEqual(14.96 / 5.62, 2.66, places=2)
        self.assertAlmostEqual(3358.0 / 1431.0, 2.35, places=2)

    def test_threshold_experiment_accuracy_deltas(self) -> None:
        runs = [
            (0.5, 0.32, 0.24),
            (1.5, 0.37, 0.30),
            (3.0, 0.48, 0.45),
            (7.0, 0.58, 0.51),
            (14.0, 0.66, 0.65),
            (32.0, 0.65, 0.66),
        ]
        deltas = {size: round(q - orig, 2) for size, orig, q in runs}
        self.assertEqual(deltas, {0.5: -0.08, 1.5: -0.07, 3.0: -0.03, 7.0: -0.07, 14.0: -0.01, 32.0: 0.01})
        self.assertLess(deltas[7.0], deltas[3.0])
        first_safe = next(size for size, orig, q in runs if (q / orig) >= 0.95)
        self.assertEqual(first_safe, 14.0)


class TestEvidenceParity(unittest.TestCase):
    def test_chapter1_vllm_logs_in_explanation(self) -> None:
        text = (ROOT / "docs/EXPLANATION.md").read_text(encoding="utf-8")
        expected_tokens = [
            "14.9888 GB",
            "4681.85 tokens/s",
            "5.3494 GB",
            "4571.29 tokens/s",
            "4564.59 tokens/s",
            "5.3748 GB",
            "4509.58 tokens/s",
            "5.3767 GB",
            "3869.90 tokens/s",
            "5.3421 GB",
            "2774.51 tokens/s",
            "3.8458 GB",
            "2625.73 tokens/s",
            "5037.20",
            "560/561",
        ]
        for token in expected_tokens:
            self.assertIn(token, text, msg=f"Missing from docs/EXPLANATION.md: {token}")

    def test_chapter2_nvfp4_numbers_in_source(self) -> None:
        text = (ROOT / "NVFP4/readme.md").read_text(encoding="utf-8")
        for token in ["149.6", "223.0", "231.1", "1.49", "1.54", "14.96", "5.62", "2.66", "3358", "2.35", "4.5", "44GB", "37GB"]:
            self.assertIn(token, text, msg=f"Missing from NVFP4/readme.md: {token}")

    def test_chapter3_ultra_low_bit_numbers_in_source(self) -> None:
        text = (ROOT / "Ultra-Low-Bit-Quantization-Experiments/readme.md").read_text(encoding="utf-8")
        for token in ["17%", "63.88%", "68.09%", "4.21%", "0.32", "0.24", "0.48", "0.45", "0.58", "0.51", "0.66", "0.65", "2026-01-05", "2026-01-17"]:
            self.assertIn(token, text, msg=f"Missing from Ultra-Low-Bit readme.md: {token}")

    def test_fidelity_data_file_present(self) -> None:
        path = ROOT / "Ultra-Low-Bit-Quantization-Experiments/results/fidelity_data.json"
        self.assertTrue(path.is_file())
        raw = path.read_text(encoding="utf-8")
        if raw.startswith("version https://git-lfs.github.com/spec/v1"):
            self.assertIn("oid sha256:", raw)
        else:
            parsed = json.loads(raw)
            self.assertIsInstance(parsed, list)
            self.assertGreater(len(parsed), 0)


class TestRepositoryStructureAndLinks(unittest.TestCase):
    def test_exact_root_and_docs_files_exist(self) -> None:
        top_names = {p.name for p in ROOT.iterdir()}
        self.assertIn("readme.md", top_names)
        self.assertIn("README-CN.md", top_names)
        for rel in [
            "docs/EXPLANATION.md",
            "docs/EXPLANATION_CN.md",
            "docs/TESTING.md",
            "docs/TESTING_CN.md",
            "NVFP4/readme.md",
            "Ultra-Low-Bit-Quantization-Experiments/readme.md",
        ]:
            self.assertTrue((ROOT / rel).is_file(), msg=f"Missing {rel}")

    def test_relative_links_and_images_resolve(self) -> None:
        pages = [
            "readme.md",
            "README-CN.md",
            "docs/EXPLANATION.md",
            "docs/EXPLANATION_CN.md",
            "docs/TESTING.md",
            "docs/TESTING_CN.md",
        ]
        for rel in pages:
            page_path = ROOT / rel
            text = page_path.read_text(encoding="utf-8")
            for target in _relative_targets(text):
                if not target:
                    continue
                resolved = (page_path.parent / target).resolve()
                self.assertTrue(
                    resolved.exists(),
                    msg=f"{rel}: unresolved relative target {target!r} -> {resolved}",
                )

    def test_readme_numbers_present_in_both_languages(self) -> None:
        en = (ROOT / "readme.md").read_text(encoding="utf-8")
        cn = (ROOT / "README-CN.md").read_text(encoding="utf-8")
        shared_numbers = [
            "4571.29",
            "4564.59",
            "4509.58",
            "4681.85",
            "5037.20",
            "3358",
            "2.35",
            "223.0",
            "231.1",
            "149.6",
            "2.66",
            "63.88%",
            "68.09%",
            "17%",
            "0.58",
            "0.51",
            "0.66",
            "0.65",
        ]
        for token in shared_numbers:
            self.assertIn(token, en, msg=f"EN readme.md missing {token}")
            self.assertIn(token, cn, msg=f"CN README-CN.md missing {token}")


if __name__ == "__main__":
    unittest.main()
