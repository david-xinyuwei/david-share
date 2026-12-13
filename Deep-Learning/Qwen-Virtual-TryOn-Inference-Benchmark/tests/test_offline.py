#!/usr/bin/env python3
"""Offline verification tests for Qwen-Virtual-TryOn-Inference-Benchmark.

Standard library only (no GPU, CUDA, Hugging Face downloads, or network calls).
Verifies:
  1. All 7 Python benchmark scripts across benchmarks/ and torch-compile-tryon/ parse cleanly
     and retain their documented models, step counts, seeds, and safe compile settings.
  2. All saved benchmark images exist and start with valid PNG or JPEG magic bytes.
  3. Root README.md, README-CN.md, and docs/*.md have no missing image alt text and no broken
     relative links.
  4. Key benchmark latency, speedup, SSIM, PSNR, and throughput numbers in README.md /
     README-CN.md match the archived docs/RESULTS.md and torch-compile-tryon/README.md
     evidence and satisfy their arithmetic relations.
"""

from __future__ import annotations

import ast
import base64
import pathlib
import re
import tempfile
import unittest
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parent.parent
BENCHMARKS_DIR = ROOT / "benchmarks"
CHAPTER_DIR = ROOT / "torch-compile-tryon"
IMAGES_DIR = ROOT / "images"
DOCS_DIR = ROOT / "docs"

ROOT_SCRIPTS = [
    "diffusers_baseline.py",
    "diffusers_compile.py",
    "sglang_test.py",
    "vllm_omni_baseline.py",
]
CHAPTER_SCRIPTS = [
    "benchmark_eager.py",
    "benchmark_compile.py",
    "benchmark_dynamic_test.py",
]
DELIVERED_PAGES = [
    ROOT / "README.md",
    ROOT / "README-CN.md",
    DOCS_DIR / "RESULTS.md",
    DOCS_DIR / "RESULTS_CN.md",
    DOCS_DIR / "TESTING.md",
    DOCS_DIR / "TESTING_CN.md",
]


def _parse_module(path: pathlib.Path) -> ast.Module:
    source = path.read_text(encoding="utf-8")
    return ast.parse(source, filename=str(path))


def _top_level_literals(tree: ast.Module) -> dict[str, object]:
    values: dict[str, object] = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name):
                try:
                    values[target.id] = ast.literal_eval(node.value)
                except (ValueError, TypeError):
                    pass
    return values


def _function_literals(tree: ast.Module, func_name: str) -> dict[str, object]:
    values: dict[str, object] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == func_name:
            for sub in ast.walk(node):
                if isinstance(sub, ast.Assign) and len(sub.targets) == 1:
                    target = sub.targets[0]
                    if isinstance(target, ast.Name):
                        try:
                            values[target.id] = ast.literal_eval(sub.value)
                        except (ValueError, TypeError):
                            pass
    return values


def _find_calls(tree: ast.Module, attr_name: str) -> list[ast.Call]:
    calls: list[ast.Call] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            fn = node.func
            if isinstance(fn, ast.Attribute) and fn.attr == attr_name:
                calls.append(node)
            elif isinstance(fn, ast.Name) and fn.id == attr_name:
                calls.append(node)
    return calls


def _prose_lines(text: str) -> list[tuple[int, str]]:
    out: list[tuple[int, str]] = []
    fence: str | None = None
    for lineno, raw in enumerate(text.splitlines(), 1):
        m = re.match(r"^\s*(`{3,}|~{3,})", raw)
        if fence is None and m:
            fence = m.group(1)[0] * 3
            continue
        if fence is not None:
            if raw.strip().startswith(fence) and raw.strip().strip(fence[0]) == "":
                fence = None
            continue
        out.append((lineno, raw))
    return out


class TestBenchmarkScripts(unittest.TestCase):
    """AST and pure-logic checks for root scripts under benchmarks/."""

    def test_all_root_benchmark_scripts_exist_and_parse(self):
        for name in ROOT_SCRIPTS:
            path = BENCHMARKS_DIR / name
            self.assertTrue(path.is_file(), f"Missing benchmark script: {path}")
            tree = _parse_module(path)
            self.assertIsInstance(tree, ast.Module)

    def test_diffusers_baseline_config_constants(self):
        tree = _parse_module(BENCHMARKS_DIR / "diffusers_baseline.py")
        consts = _top_level_literals(tree)
        self.assertEqual(consts.get("MODEL_PATH"), "Qwen/Qwen-Image-Edit-2511")
        self.assertEqual(consts.get("STEPS"), 40)
        self.assertEqual(consts.get("SEED"), 1)
        self.assertEqual(consts.get("WARMUP_RUNS"), 2)
        self.assertEqual(consts.get("TIMED_RUNS"), 3)
        imported = {
            alias.name
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom) and node.module == "diffusers"
            for alias in node.names
        }
        self.assertIn("QwenImageEditPlusPipeline", imported)

    def test_vllm_omni_baseline_config_constants(self):
        tree = _parse_module(BENCHMARKS_DIR / "vllm_omni_baseline.py")
        consts = _function_literals(tree, "main")
        self.assertEqual(consts.get("MODEL_ID"), "Qwen/Qwen-Image-Edit-2511")
        self.assertEqual(consts.get("NUM_STEPS"), 40)
        self.assertEqual(consts.get("SEED"), 1)
        omni_calls = _find_calls(tree, "Omni")
        self.assertEqual(len(omni_calls), 1)
        kw = {k.arg: ast.literal_eval(k.value) for k in omni_calls[0].keywords if isinstance(k.value, ast.Constant)}
        self.assertEqual(kw.get("dtype"), "bfloat16")
        self.assertEqual(kw.get("device"), "cuda")

    def test_diffusers_compile_uses_safe_mode(self):
        tree = _parse_module(BENCHMARKS_DIR / "diffusers_compile.py")
        consts = _top_level_literals(tree)
        self.assertEqual(consts.get("MODEL_PATH"), "Qwen/Qwen-Image-Edit-2511")
        self.assertEqual(consts.get("STEPS"), 40)
        self.assertEqual(consts.get("CFG_SCALE"), 4.0)
        self.assertEqual(consts.get("SEED"), 42)
        compile_calls = _find_calls(tree, "compile")
        self.assertEqual(len(compile_calls), 1)
        kw = {k.arg: ast.literal_eval(k.value) for k in compile_calls[0].keywords if isinstance(k.value, ast.Constant)}
        self.assertEqual(kw.get("mode"), "default")
        self.assertIsNone(kw.get("dynamic"))

    def test_sglang_test_config_and_encode_image(self):
        path = BENCHMARKS_DIR / "sglang_test.py"
        tree = _parse_module(path)
        consts = _top_level_literals(tree)
        self.assertEqual(consts.get("SERVER_URL"), "http://localhost:30000")
        self.assertEqual(consts.get("STEPS"), 40)
        self.assertEqual(consts.get("CFG_SCALE"), 4.0)
        self.assertEqual(consts.get("SEED"), 42)

        # Compile and execute only the pure-stdlib encode_image function from the AST
        fn_nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "encode_image"]
        self.assertEqual(len(fn_nodes), 1)
        ns = {"base64": base64}
        mod = ast.Module(body=fn_nodes, type_ignores=[])
        exec(compile(mod, str(path), "exec"), ns)
        sample_bytes = b"tryon-benchmark-sample-payload"
        with tempfile.TemporaryDirectory() as td:
            sample_file = pathlib.Path(td) / "sample.bin"
            sample_file.write_bytes(sample_bytes)
            encoded = ns["encode_image"](str(sample_file))
        self.assertEqual(base64.b64decode(encoded), sample_bytes)

    def test_benchmark_script_image_path_gaps_documented(self):
        # Verify the real filenames in images/ and confirm docs disclose the script mismatch
        self.assertTrue((IMAGES_DIR / "model_input.jpg").is_file())
        self.assertTrue((IMAGES_DIR / "00736_00.jpg").is_file())
        self.assertFalse((IMAGES_DIR / "garment.jpg").exists())
        self.assertFalse((IMAGES_DIR / "model.jpg").exists())
        self.assertFalse((IMAGES_DIR / "garment_input.jpg").exists())
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        testing = (DOCS_DIR / "TESTING.md").read_text(encoding="utf-8")
        self.assertIn("model.jpg", readme)
        self.assertIn("garment_input.jpg", readme)
        self.assertIn("FluxFillPipeline", testing)

    def test_requirements_files_valid(self):
        root_req = (ROOT / "requirements.txt").read_text(encoding="utf-8")
        chap_req = (CHAPTER_DIR / "requirements.txt").read_text(encoding="utf-8")
        for pkg in ("torch", "diffusers", "transformers", "accelerate", "Pillow"):
            self.assertIn(pkg, root_req)
            self.assertIn(pkg, chap_req)


class TestTorchCompileTryonChapter(unittest.TestCase):
    """AST and structure checks for the merged torch-compile-tryon/ chapter."""

    def test_chapter_structure_and_scripts_parse(self):
        for rel in ("README.md", "README-CN.md", "requirements.txt", "LICENSE"):
            self.assertTrue((CHAPTER_DIR / rel).is_file(), f"Missing chapter file: {rel}")
        for name in CHAPTER_SCRIPTS:
            path = CHAPTER_DIR / name
            self.assertTrue(path.is_file(), f"Missing chapter script: {path}")
            tree = _parse_module(path)
            self.assertIsInstance(tree, ast.Module)

    def test_eager_and_compile_config_dict(self):
        for name in ("benchmark_eager.py", "benchmark_compile.py"):
            tree = _parse_module(CHAPTER_DIR / name)
            consts = _top_level_literals(tree)
            cfg = consts.get("CONFIG")
            self.assertIsInstance(cfg, dict, f"CONFIG missing in {name}")
            self.assertEqual(cfg["model_id"], "Qwen/Qwen-Image-Edit-2511")
            self.assertEqual(cfg["input_resolution"], (768, 1024))
            self.assertEqual(cfg["output_resolution"], (768, 1024))
            self.assertEqual(cfg["num_inference_steps"], 40)
            self.assertEqual(cfg["guidance_scale"], 1.0)

    def test_compile_script_sets_suppress_errors_and_default_mode(self):
        tree = _parse_module(CHAPTER_DIR / "benchmark_compile.py")
        suppress_found = False
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Attribute) and target.attr == "suppress_errors":
                        self.assertEqual(ast.literal_eval(node.value), True)
                        suppress_found = True
        self.assertTrue(suppress_found, "dynamo.config.suppress_errors = True not found")

        add_arg_calls = _find_calls(tree, "add_argument")
        compile_mode_call = None
        for call in add_arg_calls:
            if call.args and isinstance(call.args[0], ast.Constant) and call.args[0].value == "--compile_mode":
                compile_mode_call = call
                break
        self.assertIsNotNone(compile_mode_call)
        kw = {}
        for k in compile_mode_call.keywords:
            if k.arg in ("default", "choices"):
                kw[k.arg] = ast.literal_eval(k.value)
        self.assertEqual(kw.get("default"), "default")
        self.assertEqual(kw.get("choices"), ["default", "reduce-overhead", "max-autotune"])

    def test_dynamic_test_config_and_cli_flags(self):
        tree = _parse_module(CHAPTER_DIR / "benchmark_dynamic_test.py")
        consts = _top_level_literals(tree)
        cfg = consts.get("CONFIG")
        self.assertIsInstance(cfg, dict)
        self.assertEqual(cfg["model_id"], "Qwen/Qwen-Image-Edit-2511")
        self.assertEqual(cfg["num_inference_steps"], 50)
        self.assertEqual(cfg["guidance_scale"], 6.0)
        self.assertEqual(cfg["true_cfg_scale"], 4.0)
        flags = {
            call.args[0].value
            for call in _find_calls(tree, "add_argument")
            if call.args and isinstance(call.args[0], ast.Constant)
        }
        self.assertTrue({"--skip_eager", "--skip_compile_none", "--skip_compile_true"} <= flags)

    def test_chapter_images_exist(self):
        chap_images = CHAPTER_DIR / "images"
        required = [
            "model_input.jpg",
            "garment_input.jpg",
            "output_bf16.png",
            "output_compiled.png",
            "comparison1_result.png",
            "tryon_comparison_v3_8buttons.png",
        ]
        for fname in required:
            p = chap_images / fname
            self.assertTrue(p.is_file(), f"Missing chapter image: {p}")
            self.assertGreater(p.stat().st_size, 1024)


class TestImageAssetsAndLinks(unittest.TestCase):
    """Asset integrity, image alt-text, and relative link resolution checks."""

    def test_root_output_and_comparison_images_nonempty(self):
        imgs = sorted(p for p in IMAGES_DIR.iterdir() if p.is_file())
        self.assertGreaterEqual(len(imgs), 7)
        for p in imgs:
            head = p.read_bytes()[:8]
            if p.suffix.lower() == ".png":
                self.assertTrue(head.startswith(b"\x89PNG\r\n\x1a\n"), f"Invalid PNG magic: {p.name}")
            elif p.suffix.lower() in (".jpg", ".jpeg"):
                self.assertTrue(head.startswith(b"\xff\xd8\xff"), f"Invalid JPEG magic: {p.name}")

    def test_no_img_without_alt_in_root_and_docs(self):
        img_re = re.compile(r"<img\b[^>]*>", re.IGNORECASE)
        alt_re = re.compile(r'\balt="([^"]+)"', re.IGNORECASE)
        inline_code = re.compile(r"`[^`]*`")
        for page in DELIVERED_PAGES:
            text = page.read_text(encoding="utf-8")
            for lineno, line in _prose_lines(text):
                clean = inline_code.sub("", line)
                for m in img_re.finditer(clean):
                    alt = alt_re.search(m.group(0))
                    self.assertIsNotNone(alt, f"{page.name}:{lineno} <img> missing alt attribute")
                    self.assertTrue(alt.group(1).strip(), f"{page.name}:{lineno} <img> has empty alt text")

    def test_all_relative_links_resolve_in_root_and_docs(self):
        link_re = re.compile(r'\]\(\s*<?([^)\s>]+)>?(?:\s+"[^"]*")?\s*\)|<img\s[^>]*?src="([^"]+)"', re.IGNORECASE)
        inline_code = re.compile(r"`[^`]*`")
        for page in DELIVERED_PAGES:
            text = page.read_text(encoding="utf-8")
            for lineno, line in _prose_lines(text):
                clean = inline_code.sub("", line)
                for m in link_re.finditer(clean):
                    raw = (m.group(1) or m.group(2) or "").strip()
                    if not raw or raw.startswith("#") or re.match(r"^[a-z][a-z0-9+.-]*:", raw, re.IGNORECASE):
                        continue
                    rel_part = urllib.parse.unquote(raw.split("#", 1)[0].split("?", 1)[0])
                    target = (page.parent / rel_part).resolve()
                    self.assertTrue(target.exists(), f"{page.name}:{lineno} broken relative link: {raw}")


class TestEvidenceNumberParity(unittest.TestCase):
    """Cross-check README headline figures against archived RESULTS.md and arithmetic."""

    @classmethod
    def setUpClass(cls):
        cls.readme_en = (ROOT / "README.md").read_text(encoding="utf-8")
        cls.readme_cn = (ROOT / "README-CN.md").read_text(encoding="utf-8")
        cls.results_en = (DOCS_DIR / "RESULTS.md").read_text(encoding="utf-8")
        cls.chapter_en = (CHAPTER_DIR / "README.md").read_text(encoding="utf-8")

    def _assert_in_docs(self, tokens: list[str], source_text: str):
        for tok in tokens:
            self.assertIn(tok, source_text, f"{tok} missing from evidence source")
            self.assertIn(tok, self.readme_en, f"{tok} missing from README.md")
            self.assertIn(tok, self.readme_cn, f"{tok} missing from README-CN.md")

    def test_engine_latency_and_speedup_math(self):
        self._assert_in_docs(
            ["88.67", "73.74", "67.81", "28.96", "12.99", "115.11", "70.31", "142.47", "28.98", "28.89", "58.90", "58.66"],
            self.results_en,
        )
        self.assertAlmostEqual(88.67 / 28.96, 3.06, places=2)
        self.assertAlmostEqual(88.67 / 12.99, 6.83, places=2)
        self.assertAlmostEqual((88.67 - 73.74) / 88.67 * 100, 16.8, places=1)
        self.assertAlmostEqual((88.67 - 67.81) / 88.67 * 100, 23.5, places=1)
        self.assertAlmostEqual(70.31 / 28.98, 2.43, places=2)
        self.assertAlmostEqual((142.47 - 70.31) / 70.31 * 100, 102.6, places=1)

    def test_fa3_and_tp2_numbers_parity(self):
        self._assert_in_docs(
            ["29.68", "37.65", "45.38", "17.85", "35.59", "1.62x", "3.94x", "1.65x", "4.00x"],
            self.results_en,
        )
        tp2_runs = [17.63, 17.74, 17.82, 17.98, 18.11]
        trimmed = sorted(tp2_runs)[1:-1]
        self.assertAlmostEqual(sum(trimmed) / len(trimmed), 17.85, places=2)
        self.assertAlmostEqual(28.98 / 17.85, 1.62, places=2)
        self.assertAlmostEqual(70.31 / 17.85, 3.94, places=2)
        self.assertAlmostEqual(58.90 / 35.59, 1.65, places=2)
        self.assertAlmostEqual(142.47 / 35.59, 4.00, places=2)
        self.assertAlmostEqual((37.65 - 29.68) / 29.68 * 100, 26.85, places=1)

    def test_stage12_cfg_matrix_and_batch_parity(self):
        self._assert_in_docs(
            [
                "0.662", "0.670", "0.008", "4.28", "8.08", "1.89",
                "0.788", "0.804", "0.016", "7.97", "15.44", "1.94",
                "0.859", "0.913", "0.054", "19.01", "37.58", "1.98",
                "0.902", "1.000", "0.098", "37.46", "74.47", "1.99",
                "15.75", "15.93", "31.90", "0.1254", "0.1256",
            ],
            self.results_en,
        )
        step_gain = 0.788 - 0.662
        cfg_gain = 0.670 - 0.662
        self.assertAlmostEqual(step_gain / cfg_gain, 15.75, places=2)
        self.assertAlmostEqual(1 / 7.97, 0.1255, places=3)
        self.assertAlmostEqual(2 / 15.93, 0.1255, places=3)
        self.assertAlmostEqual(4 / 31.90, 0.1254, places=4)

    def test_prompt_and_detail_numbers_parity(self):
        self._assert_in_docs(["28.34", "28.22", "28.96", "55%"], self.results_en)

    def test_torch_compile_chapter_numbers_parity(self):
        self._assert_in_docs(
            ["65.61", "55.48", "1.18x", "15.4%", "50.00", "1.32x", "24.5%", "11.58", "12.86", "7.08", "142", "16.2%", "8/8"],
            self.chapter_en,
        )
        self.assertAlmostEqual(65.61 / 55.48, 1.18, places=2)
        self.assertAlmostEqual((65.61 - 55.48) / 65.61 * 100, 15.4, places=1)


if __name__ == "__main__":
    unittest.main()
