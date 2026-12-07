"""Offline verification suite for Deep-Learning/KV-Cache-Deep-Dive.

Runs with the Python standard library only (no GPU, no network, no external packages).
Verifies:
  1. Topic-hub structure, bilingual README pair, docs twins, chapter folders, and local links.
  2. Python script syntax via ast.parse and pure-function math in scripts/kv_cache_calculator.py.
  3. Notebook JSON validity and chapter script/data asset presence.
  4. Evidence-number parity between the hub Results and the moved docs / chapter READMEs.
"""

from __future__ import annotations

import ast
import importlib.util
import json
import pathlib
import re
import sys
import types
import unittest
import urllib.parse


PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
HUB_EN = PROJECT_ROOT / "README.md"
HUB_CN = PROJECT_ROOT / "README-CN.md"
EXPL_EN = PROJECT_ROOT / "docs" / "EXPLANATION.md"
EXPL_CN = PROJECT_ROOT / "docs" / "EXPLANATION_CN.md"
TEST_EN = PROJECT_ROOT / "docs" / "TESTING.md"
TEST_CN = PROJECT_ROOT / "docs" / "TESTING_CN.md"
CALC_PATH = PROJECT_ROOT / "scripts" / "kv_cache_calculator.py"

CH1_DIR = PROJECT_ROOT / "KV-Cache-Quantization"
CH2_DIR = PROJECT_ROOT / "Network-Attached-KV-Cache"
CH3_DIR = PROJECT_ROOT / "TurboQuant-Sub4bit-KV-Cache-Quantization"

FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")
LINK_RE = re.compile(
    r"!?\[([^\]]*)\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)|<img\s[^>]*?src=\"([^\"]+)\"[^>]*>",
    re.IGNORECASE,
)


def read_text(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


def prose_lines(text: str) -> list[tuple[int, str]]:
    out: list[tuple[int, str]] = []
    fence: str | None = None
    for idx, line in enumerate(text.splitlines(), 1):
        m = FENCE_RE.match(line)
        if fence is None and m:
            fence = m.group(1)[0] * 3
            continue
        if fence is not None:
            if line.strip().startswith(fence) and line.strip().strip(fence[0]) == "":
                fence = None
            continue
        out.append((idx, line))
    return out


def section_lines(text: str, heading: str) -> list[str]:
    lines = [line for _, line in prose_lines(text)]
    start = None
    for i, line in enumerate(lines):
        if line.strip() == f"## {heading}":
            start = i + 1
            break
    if start is None:
        return []
    out: list[str] = []
    for line in lines[start:]:
        if line.startswith("## ") and not line.startswith("###"):
            break
        out.append(line)
    return out


def first_numbered_list(lines: list[str]) -> list[str]:
    items: list[str] = []
    started = False
    for line in lines:
        if re.match(r"^\d+\.\s", line):
            items.append(line)
            started = True
        elif started and line.strip() and not line.startswith((" ", "\t")):
            break
    return items


def load_calculator_offline() -> types.ModuleType:
    """Import scripts/kv_cache_calculator.py without requiring requests installed."""
    injected = False
    if "requests" not in sys.modules:
        stub = types.ModuleType("requests")
        stub.get = lambda *args, **kwargs: (_ for _ in ()).throw(
            RuntimeError("offline test stub: network disabled")
        )
        sys.modules["requests"] = stub
        injected = True
    try:
        spec = importlib.util.spec_from_file_location("kv_cache_calculator_offline", CALC_PATH)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        if injected:
            sys.modules.pop("requests", None)


class TopicStructureTests(unittest.TestCase):
    def test_root_and_docs_pages_exist(self) -> None:
        for path in (HUB_EN, HUB_CN, EXPL_EN, EXPL_CN, TEST_EN, TEST_CN):
            self.assertTrue(path.is_file(), f"Missing required page: {path}")
            self.assertGreater(path.stat().st_size, 200, f"Page unexpectedly small: {path}")

        self.assertEqual(HUB_EN.name, "README.md")
        self.assertEqual(HUB_CN.name, "README-CN.md")

        for doc in (EXPL_EN, TEST_EN):
            self.assertIn("(../README.md)", read_text(doc))
        for doc in (EXPL_CN, TEST_CN):
            text = read_text(doc)
            self.assertIn("(../README-CN.md)", text)
            self.assertIn("(../README.md)", text)

    def test_three_chapter_folders_and_bilingual_readmes_exist(self) -> None:
        expected = [
            CH1_DIR / "README.MD",
            CH1_DIR / "README-CN.md",
            CH1_DIR / "Quantize_the_KV_Cache.ipynb",
            CH2_DIR / "readme.md",
            CH2_DIR / "README-CN.md",
            CH3_DIR / "README.md",
            CH3_DIR / "README-CN.md",
            CH3_DIR / "scripts" / "turboquant_accuracy_test.py",
        ]
        for path in expected:
            self.assertTrue(path.is_file(), f"Missing chapter file: {path}")

    def test_root_readmes_have_four_questions_and_four_results(self) -> None:
        for page, p_h2, r_h2 in (
            (HUB_EN, "Purpose", "Results"),
            (HUB_CN, "目的", "实现效果"),
        ):
            text = read_text(page)
            questions = first_numbered_list(section_lines(text, p_h2))
            results = first_numbered_list(section_lines(text, r_h2))
            self.assertEqual(len(questions), 4, f"{page.name} should have 4 questions")
            self.assertEqual(len(results), 4, f"{page.name} should have 4 results")
            for idx, item in enumerate(results, 1):
                self.assertIn("](#", item, f"{page.name} result {idx} missing internal anchor")

    def test_relative_links_and_images_resolve(self) -> None:
        pages = (HUB_EN, HUB_CN, EXPL_EN, EXPL_CN, TEST_EN, TEST_CN)
        for page in pages:
            base = page.parent
            for lineno, line in prose_lines(read_text(page)):
                for m in LINK_RE.finditer(line):
                    raw = (m.group(2) or m.group(3) or "").strip()
                    if not raw or re.match(r"^[a-z][a-z0-9+.-]*:", raw, re.I) or raw.startswith("#"):
                        continue
                    rel = urllib.parse.unquote(raw.split("#", 1)[0].split("?", 1)[0])
                    if not rel:
                        continue
                    target = (base / rel).resolve()
                    self.assertTrue(
                        target.exists(),
                        f"{page.name}:{lineno} relative target does not exist: {raw}",
                    )


class ScriptSyntaxAndCalculatorTests(unittest.TestCase):
    def test_all_python_scripts_parse_with_ast(self) -> None:
        py_files = sorted(PROJECT_ROOT.rglob("*.py"))
        self.assertGreaterEqual(len(py_files), 3)
        for py_file in py_files:
            source = read_text(py_file)
            tree = ast.parse(source, filename=str(py_file))
            self.assertIsInstance(tree, ast.Module)

    def test_calculator_detect_architecture(self) -> None:
        calc = load_calculator_offline()
        self.assertEqual(
            calc.detect_architecture({"num_hidden_layers": 36, "num_key_value_heads": 8, "head_dim": 128}),
            "gqa",
        )
        self.assertEqual(
            calc.detect_architecture({"num_hidden_layers": 47, "kv_lora_rank": 512, "qk_rope_head_dim": 64}),
            "mla",
        )
        self.assertEqual(
            calc.detect_architecture(
                {
                    "text_config": {
                        "num_hidden_layers": 40,
                        "layer_types": ["full_attention"] * 10 + ["linear_attention"] * 30,
                        "num_key_value_heads": 2,
                        "head_dim": 256,
                    }
                }
            ),
            "hybrid_attention",
        )
        self.assertEqual(
            calc.detect_architecture(
                {
                    "num_hidden_layers": 52,
                    "hybrid_override_pattern": "MEMEM*EMEMEM*EMEMEM*EMEMEM*EMEMEM*EMEMEMEM*EMEMEMEME",
                    "num_key_value_heads": 2,
                    "head_dim": 128,
                }
            ),
            "hybrid_mamba",
        )

    def test_calculator_qwen3_8b_and_vllm_capacity(self) -> None:
        calc = load_calculator_offline()
        qwen3_8b = {"num_hidden_layers": 36, "num_key_value_heads": 8, "head_dim": 128}
        res_32k = calc.compute_kv_cache(qwen3_8b, context_length=32768, batch_size=1, dtype_bytes=2)
        self.assertEqual(res_32k["per_token_bytes"], 147456)
        self.assertAlmostEqual(res_32k["per_token_kib"], 144.0, places=6)
        self.assertAlmostEqual(res_32k["total_gib"], 4.5, places=6)
        self.assertAlmostEqual(res_32k["total_gb"], 4.831838208, places=4)

        res_128k = calc.compute_kv_cache(qwen3_8b, context_length=131072, batch_size=1, dtype_bytes=2)
        self.assertAlmostEqual(res_128k["total_gib"], 18.0, places=6)

        res_fp8 = calc.compute_kv_cache(qwen3_8b, context_length=32768, batch_size=1, dtype_bytes=1)
        self.assertAlmostEqual(res_fp8["total_gib"], 2.25, places=6)

        # Cross-check live Azure H100 vLLM 0.19.0 capacity reported in docs/EXPLANATION.md L5.2
        res_vllm_cap = calc.compute_kv_cache(qwen3_8b, context_length=514944, batch_size=1, dtype_bytes=2)
        self.assertAlmostEqual(res_vllm_cap["total_gib"], 70.72, places=2)

    def test_calculator_four_moe_architectures_32k(self) -> None:
        calc = load_calculator_offline()
        qwen3_30b = {"num_hidden_layers": 48, "num_key_value_heads": 4, "head_dim": 128}
        glm47 = {"num_hidden_layers": 47, "kv_lora_rank": 512, "qk_rope_head_dim": 64}
        qwen35 = {
            "text_config": {
                "num_hidden_layers": 40,
                "layer_types": ["full_attention"] * 10 + ["linear_attention"] * 30,
                "num_key_value_heads": 2,
                "head_dim": 256,
            }
        }
        nemotron = {
            "num_hidden_layers": 52,
            "hybrid_override_pattern": "MEMEM*EMEMEM*EMEMEM*EMEMEM*EMEMEM*EMEMEMEM*EMEMEMEME",
            "num_key_value_heads": 2,
            "head_dim": 128,
        }

        r_q3 = calc.compute_kv_cache(qwen3_30b, context_length=32768, batch_size=1, dtype_bytes=2)
        r_glm = calc.compute_kv_cache(glm47, context_length=32768, batch_size=1, dtype_bytes=2)
        r_q35 = calc.compute_kv_cache(qwen35, context_length=32768, batch_size=1, dtype_bytes=2)
        r_nem = calc.compute_kv_cache(nemotron, context_length=32768, batch_size=1, dtype_bytes=2)

        self.assertAlmostEqual(r_q3["total_gib"], 3.00, places=2)
        self.assertAlmostEqual(r_glm["total_gib"], 1.65, places=2)
        self.assertAlmostEqual(r_q35["total_gib"], 0.625, places=3)
        self.assertAlmostEqual(r_nem["total_gib"], 0.1875, places=4)
        self.assertEqual(round(r_nem["total_gib"], 2), 0.19)

        self.assertEqual(round((1 - r_glm["total_gib"] / r_q3["total_gib"]) * 100), 45)
        self.assertEqual(round((1 - r_q35["total_gib"] / r_q3["total_gib"]) * 100), 79)
        self.assertEqual(round((1 - r_nem["total_gib"] / r_q3["total_gib"]) * 100), 94)

    def test_calculator_hybrid_mamba_missing_pattern_raises(self) -> None:
        calc = load_calculator_offline()
        with self.assertRaisesRegex(ValueError, "No hybrid_override_pattern found"):
            calc.count_attention_layers_hybrid_mamba({})


class NotebookAndChapterAssetTests(unittest.TestCase):
    def test_quantization_notebook_is_valid_json_with_expected_backends(self) -> None:
        nb = json.loads(read_text(CH1_DIR / "Quantize_the_KV_Cache.ipynb"))
        self.assertIn("cells", nb)
        code_src = "\n".join("".join(c.get("source", [])) for c in nb["cells"] if c.get("cell_type") == "code")
        for token in (
            "gradientai/Llama-3-8B-Instruct-Gradient-1048k",
            "base_prompts * 20",
            "max_new_tokens=1000",
            '"backend": "HQQ"',
            '"backend": "quanto"',
            '"nbits": 4',
        ):
            self.assertIn(token, code_src)

    def test_turboquant_scripts_and_data_files_present(self) -> None:
        src = read_text(CH3_DIR / "scripts" / "turboquant_accuracy_test.py")
        tree = ast.parse(src)
        assignments = {
            node.targets[0].id: node.value
            for node in tree.body
            if isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)
        }
        self.assertIsInstance(assignments["MMLU_QUESTIONS"], ast.List)
        self.assertEqual(len(assignments["MMLU_QUESTIONS"].elts), 30)
        self.assertIsInstance(assignments["GSM8K_QUESTIONS"], ast.List)
        self.assertEqual(len(assignments["GSM8K_QUESTIONS"].elts), 20)
        for dtype in ("auto", "fp8_e4m3", "turboquant_3bit_nc", "turboquant_4bit_nc"):
            self.assertIn(dtype, src)

        data_files = sorted((CH3_DIR / "data").glob("*.json"))
        self.assertEqual(len(data_files), 19)


class EvidenceNumberParityTests(unittest.TestCase):
    def _assert_tokens_in(self, tokens: tuple[str, ...], *paths: pathlib.Path) -> None:
        for path in paths:
            text = read_text(path)
            for token in tokens:
                self.assertIn(token, text, f"Expected {token!r} in {path.relative_to(PROJECT_ROOT)}")

    def test_result1_sizing_numbers_match_explanation(self) -> None:
        tokens = ("3.00", "1.65", "0.625", "0.19", "144", "70.72", "514,944", "4.5", "18.0")
        self._assert_tokens_in(tokens, HUB_EN, HUB_CN, EXPL_EN, EXPL_CN)

    def test_result2_quantization_numbers_match_chapter1(self) -> None:
        tokens = ("55.99", "29.34", "18.94", "5.31", "5.40", "200")
        self._assert_tokens_in(tokens, HUB_EN, HUB_CN, CH1_DIR / "README.MD", CH1_DIR / "README-CN.md")
        self._assert_tokens_in(("4.5",), HUB_EN, HUB_CN, EXPL_EN, EXPL_CN)
        self._assert_tokens_in(("2.25",), HUB_EN, HUB_CN, EXPL_CN, CH3_DIR / "README.md")

    def test_result3_network_kv_numbers_match_chapter2(self) -> None:
        tokens = ("1.0x", "2.0x", "2.5", "4.0x", "4090")
        self._assert_tokens_in(tokens, HUB_EN, HUB_CN, CH2_DIR / "readme.md", CH2_DIR / "README-CN.md")

    def test_result4_turboquant_numbers_match_chapter3(self) -> None:
        tokens = (
            "3.5",
            "4.57",
            "0.997",
            "72.91%",
            "72.82%",
            "88.0%",
            "86.3%",
            "84.5%",
            "75.1",
            "45.0",
            "84.37%",
            "84.32%",
            "29,070",
            "14,042",
            "1,319",
            "5.3",
        )
        self._assert_tokens_in(tokens, HUB_EN, HUB_CN, CH3_DIR / "README.md", CH3_DIR / "README-CN.md")


if __name__ == "__main__":
    unittest.main()
