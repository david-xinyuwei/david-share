#!/usr/bin/env python3
"""Offline unit tests for Agents/Fireworks-on-Azure-Foundry.

Standard-library unittest only. Makes no Azure, network, or model calls.
Handles both materialized JSON files and Git LFS pointers under data/.
"""

from __future__ import annotations

import argparse
import ast
import importlib.util
import json
import math
import pathlib
import re
import sys
import unittest


ROOT = pathlib.Path(__file__).resolve().parent.parent
CHAPTER = ROOT / "Fireworks-GLM51-Prompt-Cache-on-Azure"

ROOT_DATA_FILES = [
    "benchmark_results_v3.json",
    "deepseek_benchmark_v3.json",
    "glm5_benchmark_v3.json",
    "gptoss_benchmark_v3.json",
    "gptoss_native_benchmark_v3.json",
    "minimax_benchmark_v3.json",
]

CHAPTER_DATA_FILES = [
    "cache_lift_recommendations.json",
    "cache_probe_results.json",
    "companion_multiturn_summary.json",
    "custom_paygo_boundary.json",
    "hf_ultrachat_prompt_sample_metadata.json",
    "hf_ultrachat_streaming_summary.json",
    "loadtest_summary.json",
]

CHAPTER_SCRIPT_FILES = [
    "cache_friendly_request_example.py",
    "cache_probe.py",
    "companion_multiturn_loadtest.py",
    "loadtest_fireworks.py",
    "streaming_ttft_loadtest.py",
    "verify_glm51_request_parameters.py",
]

LFS_HEADER = "version https://git-lfs.github.com/spec/v1"
LFS_OID_RE = re.compile(r"^oid sha256:[0-9a-f]{64}$")
LFS_SIZE_RE = re.compile(r"^size ([1-9]\d*)$")


def read_text(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def parse_ast(path: pathlib.Path) -> ast.Module:
    return ast.parse(read_text(path), filename=str(path))


def extract_function(path: pathlib.Path, func_name: str, extra_globals: dict | None = None):
    """Extract and compile one top-level function from a script without importing heavy dependencies."""
    tree = parse_ast(path)
    target = None
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == func_name:
            target = node
            break
    if target is None:
        raise AssertionError(f"Function {func_name!r} not found in {path}")
    module = ast.Module(body=[target], type_ignores=[])
    ast.fix_missing_locations(module)
    ns: dict = {"__builtins__": __builtins__}
    if extra_globals:
        ns.update(extra_globals)
    exec(compile(module, str(path), "exec"), ns)
    return ns[func_name]


def extract_assignment(path: pathlib.Path, name: str):
    """Safely evaluate a top-level literal assignment via ast.literal_eval."""
    tree = parse_ast(path)
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for tgt in node.targets:
                if isinstance(tgt, ast.Name) and tgt.id == name:
                    return ast.literal_eval(node.value)
    raise AssertionError(f"Constant {name!r} not found in {path}")


def load_stdlib_module(path: pathlib.Path, module_name: str):
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise AssertionError(f"Could not create module spec for {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def inspect_json_or_lfs(path: pathlib.Path) -> tuple[str, object]:
    """Return ('lfs', declared_size) for a valid Git LFS pointer, or ('json', parsed_obj) for JSON."""
    raw = read_text(path).strip()
    lines = [line.strip() for line in raw.splitlines() if line.strip()]
    if lines and lines[0] == LFS_HEADER:
        if len(lines) < 3:
            raise AssertionError(f"Truncated Git LFS pointer in {path}")
        if not LFS_OID_RE.match(lines[1]):
            raise AssertionError(f"Invalid Git LFS oid line in {path}: {lines[1]!r}")
        m_size = LFS_SIZE_RE.match(lines[2])
        if not m_size:
            raise AssertionError(f"Invalid Git LFS size line in {path}: {lines[2]!r}")
        return "lfs", int(m_size.group(1))
    return "json", json.loads(raw)


class ProjectStructureTests(unittest.TestCase):
    def test_root_readme_pair_uses_exact_filenames(self) -> None:
        en_path = ROOT / "README.md"
        cn_path = ROOT / "README-CN.md"
        self.assertTrue(en_path.is_file(), "Root README.md missing")
        self.assertTrue(cn_path.is_file(), "Root README-CN.md missing")
        self.assertFalse((ROOT / "README_CN.md").exists(), "Must keep README-CN.md, not create README_CN.md")
        self.assertIn("(README-CN.md)", read_text(en_path))
        self.assertIn("(README.md)", read_text(cn_path))

    def test_docs_pages_exist_and_link_back_to_readmes(self) -> None:
        for name in ("RESULTS.md", "RESULTS_CN.md", "TESTING.md", "TESTING_CN.md"):
            path = ROOT / "docs" / name
            self.assertTrue(path.is_file(), f"Missing docs/{name}")
            text = read_text(path)
            self.assertIn("](../README.md)", text, f"docs/{name} must link back to ../README.md")
            if name.endswith("_CN.md"):
                self.assertIn("](../README-CN.md)", text, f"docs/{name} must link back to ../README-CN.md")

    def test_chapter_folder_structure_is_intact(self) -> None:
        self.assertTrue(CHAPTER.is_dir(), "Chapter folder missing")
        self.assertTrue((CHAPTER / "README.md").is_file())
        self.assertTrue((CHAPTER / "README-CN.md").is_file())
        self.assertTrue((CHAPTER / "requirements.txt").is_file())
        for script in CHAPTER_SCRIPT_FILES:
            self.assertTrue((CHAPTER / "scripts" / script).is_file(), f"Missing chapter script {script}")
        for data_file in CHAPTER_DATA_FILES:
            self.assertTrue((CHAPTER / "data" / data_file).is_file(), f"Missing chapter data {data_file}")

    def test_images_exist_with_png_header(self) -> None:
        png_sig = b"\x89PNG\r\n\x1a\n"
        expected_images = [
            ROOT / "images" / "fireworks_optimizer_mechanism.png",
            ROOT / "images" / "tps_comparison.png",
            ROOT / "images" / "ttft_comparison.png",
            CHAPTER / "images" / "companion-multiturn-cache-ttft.png",
            CHAPTER / "images" / "cache-latency-summary.png",
        ]
        for img in expected_images:
            self.assertTrue(img.is_file(), f"Missing image {img}")
            with img.open("rb") as handle:
                self.assertEqual(handle.read(8), png_sig, f"Invalid PNG header in {img}")

    def test_requirements_files_list_expected_packages(self) -> None:
        root_reqs = read_text(ROOT / "requirements.txt").lower()
        self.assertIn("openai", root_reqs)
        chapter_reqs = read_text(CHAPTER / "requirements.txt").lower()
        for pkg in ("aiohttp", "datasets", "huggingface_hub"):
            self.assertIn(pkg, chapter_reqs)


class ScriptSyntaxAndContractTests(unittest.TestCase):
    def test_all_python_scripts_parse_cleanly(self) -> None:
        all_scripts = sorted((ROOT / "scripts").glob("*.py")) + sorted((CHAPTER / "scripts").glob("*.py"))
        self.assertEqual(len(all_scripts), 8, "Expected 2 root scripts + 6 chapter scripts")
        for script in all_scripts:
            tree = parse_ast(script)
            self.assertIsInstance(tree, ast.Module)

    def test_root_benchmark_scripts_pin_api_version_2024_10_21(self) -> None:
        for name in ("fw_vs_native_benchmark.py", "fw_vs_native_benchmark_v2.py"):
            tree = parse_ast(ROOT / "scripts" / name)
            api_versions = []
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "AzureOpenAI":
                    for kw in node.keywords:
                        if kw.arg == "api_version" and isinstance(kw.value, ast.Constant):
                            api_versions.append(kw.value.value)
            self.assertEqual(api_versions, ["2024-10-21"], f"{name} must pin api_version='2024-10-21'")

    def test_root_benchmark_constants_match_documented_models(self) -> None:
        expected_deployments = {
            "fw-kimi-k25",
            "fw-deepseek-v32",
            "fw-gpt-oss-120b",
            "fw-glm-5",
            "fw-minimax-m25",
            "kimi-k25-native",
            "deepseek-v32-native",
            "gpt-oss-120b-native",
        }
        for name in ("fw_vs_native_benchmark.py", "fw_vs_native_benchmark_v2.py"):
            path = ROOT / "scripts" / name
            prompts = extract_assignment(path, "TEST_PROMPTS")
            deployments = extract_assignment(path, "DEPLOYMENTS")
            self.assertEqual(len(prompts), 5, f"{name} should define 5 TEST_PROMPTS")
            for p in prompts:
                self.assertEqual(p["role"], "user")
                self.assertTrue(p["content"].strip())
            self.assertEqual(set(deployments.keys()), expected_deployments)

    def test_v2_benchmark_defines_denoising_pipeline(self) -> None:
        path = ROOT / "scripts" / "fw_vs_native_benchmark_v2.py"
        tree = parse_ast(path)
        func_names = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
        self.assertTrue({"benchmark_single", "remove_outliers_iqr", "warmup", "run_benchmark", "main"} <= func_names)
        source = read_text(path)
        self.assertIn("reasoning_content", source)
        self.assertIn("IQR outlier removal + warmup + reasoning_content capture", source)

    def test_offline_suite_uses_stdlib_only(self) -> None:
        tree = parse_ast(pathlib.Path(__file__))
        stdlib = set(sys.stdlib_module_names)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    self.assertIn(top, stdlib, f"Non-stdlib import {top!r} in offline test")
            elif isinstance(node, ast.ImportFrom) and node.module:
                top = node.module.split(".")[0]
                self.assertIn(top, stdlib, f"Non-stdlib import {top!r} in offline test")


class PureLogicExecutionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.v2_path = ROOT / "scripts" / "fw_vs_native_benchmark_v2.py"
        self.remove_outliers_iqr = extract_function(self.v2_path, "remove_outliers_iqr")

    def test_remove_outliers_iqr_keeps_short_lists_unchanged(self) -> None:
        for sample in ([], [1.0], [1.0, 99.0], [1.0, 2.0, 99.0]):
            self.assertEqual(self.remove_outliers_iqr(sample), sample)

    def test_remove_outliers_iqr_drops_extreme_spike_and_preserves_normal_samples(self) -> None:
        normal = [1.01, 1.03, 1.05, 1.06, 1.08, 1.10, 1.12]
        cleaned = self.remove_outliers_iqr(normal + [9.50])
        self.assertEqual(cleaned, normal)
        self.assertEqual(self.remove_outliers_iqr([2.0, 2.0, 2.0, 2.0, 2.0]), [2.0, 2.0, 2.0, 2.0, 2.0])

    def test_chapter_percentile_interpolation(self) -> None:
        pct = extract_function(CHAPTER / "scripts" / "loadtest_fireworks.py", "percentile", {"math": math})
        self.assertIsNone(pct([], 50))
        self.assertAlmostEqual(pct([10.0, 20.0, 30.0, 40.0], 50), 25.0)
        self.assertAlmostEqual(pct([10.0, 20.0, 30.0, 40.0], 0), 10.0)
        self.assertAlmostEqual(pct([10.0, 20.0, 30.0, 40.0], 100), 40.0)
        self.assertAlmostEqual(pct([0.1, 0.2, 0.3, 0.4, 0.5], 95), 0.48)

    def test_chapter_cache_friendly_request_builder_layout_and_headers(self) -> None:
        mod = load_stdlib_module(
            CHAPTER / "scripts" / "cache_friendly_request_example.py",
            "cache_friendly_request_example_test",
        )
        args = argparse.Namespace(
            endpoint="https://example.cognitiveservices.azure.com/",
            deployment="fw-glm-51",
            api_version="2025-04-01-preview",
            bearer_token="tok-demo",
            api_key=None,
            user_id="user-123",
            conversation_id="chat-456",
            request_id="req-999",
            max_tokens=32,
        )
        url, headers, payload = mod.build_request(args)
        self.assertEqual(
            url,
            "https://example.cognitiveservices.azure.com/openai/deployments/fw-glm-51/chat/completions?api-version=2025-04-01-preview",
        )
        self.assertEqual(headers["x-session-affinity"], "user-123:chat-456")
        self.assertEqual(headers["Authorization"], "Bearer tok-demo")
        self.assertEqual(payload["prompt_cache_key"], "user-123:chat-456")
        self.assertTrue(payload["perf_metrics_in_response"])
        messages = payload["messages"]
        self.assertEqual(messages[0]["role"], "system")
        self.assertNotIn("req-999", messages[0]["content"])
        self.assertEqual(messages[1]["role"], "user")
        self.assertTrue(messages[1]["content"].endswith("request_id=req-999"))

    def test_chapter_cache_friendly_request_builder_rejects_missing_args(self) -> None:
        mod = load_stdlib_module(
            CHAPTER / "scripts" / "cache_friendly_request_example.py",
            "cache_friendly_request_example_err_test",
        )
        missing_ep = argparse.Namespace(
            endpoint=None,
            deployment="fw-glm-51",
            api_version="2025-04-01-preview",
            bearer_token="tok",
            api_key=None,
            user_id="u",
            conversation_id="c",
            request_id="r",
            max_tokens=8,
        )
        with self.assertRaises(SystemExit):
            mod.build_request(missing_ep)

        missing_auth = argparse.Namespace(
            endpoint="https://example.cognitiveservices.azure.com/",
            deployment="fw-glm-51",
            api_version="2025-04-01-preview",
            bearer_token=None,
            api_key=None,
            user_id="u",
            conversation_id="c",
            request_id="r",
            max_tokens=8,
        )
        with self.assertRaises(SystemExit):
            mod.build_request(missing_auth)

    def test_chapter_probe_and_verifier_helpers(self) -> None:
        probe = load_stdlib_module(CHAPTER / "scripts" / "cache_probe.py", "cache_probe_test")
        headers = probe.build_headers(
            argparse.Namespace(bearer_token=None, api_key="key-demo"),
            {"x-session-affinity": "sess-1"},
        )
        self.assertEqual(headers["api-key"], "key-demo")
        self.assertEqual(headers["x-session-affinity"], "sess-1")
        with self.assertRaises(SystemExit):
            probe.build_headers(argparse.Namespace(bearer_token=None, api_key=None))

        verifier = load_stdlib_module(
            CHAPTER / "scripts" / "verify_glm51_request_parameters.py",
            "verify_glm51_test",
        )
        case_list = verifier.cases("run-01")
        case_names = {c["name"] for c in case_list}
        self.assertTrue({"baseline_no_extra_cache_param", "x_session_affinity_header"} <= case_names)
        prompt = verifier.stable_prompt("run-01", "x_session_affinity_header")
        self.assertIn("This prompt prefix is intentionally stable across repeated calls.", prompt)


class DataAndLfsGracefulTests(unittest.TestCase):
    def test_root_data_files_are_valid_json_or_lfs_pointers(self) -> None:
        for fname in ROOT_DATA_FILES:
            path = ROOT / "data" / fname
            self.assertTrue(path.is_file(), f"Missing data/{fname}")
            kind, value = inspect_json_or_lfs(path)
            if kind == "lfs":
                self.assertGreater(value, 0)
            else:
                self.assertIsInstance(value, dict)
                self.assertIn("test_config", value)
                self.assertIn("results", value)

    def test_chapter_data_files_are_valid_json_or_lfs_pointers(self) -> None:
        for fname in CHAPTER_DATA_FILES:
            path = CHAPTER / "data" / fname
            self.assertTrue(path.is_file(), f"Missing chapter data/{fname}")
            kind, value = inspect_json_or_lfs(path)
            if kind == "lfs":
                self.assertGreater(value, 0)
            else:
                self.assertIsInstance(value, (dict, list))

    def test_lfs_pointer_sizes_are_nonzero(self) -> None:
        all_data = [ROOT / "data" / f for f in ROOT_DATA_FILES] + [CHAPTER / "data" / f for f in CHAPTER_DATA_FILES]
        for path in all_data:
            kind, value = inspect_json_or_lfs(path)
            if kind == "lfs":
                self.assertGreater(value, 100, f"Unexpectedly small LFS payload declared in {path}")
            else:
                self.assertGreater(path.stat().st_size, 0)


class EvidenceParityTests(unittest.TestCase):
    def test_root_readme_benchmark_and_byow_numbers_match_docs_results(self) -> None:
        en_readme = read_text(ROOT / "README.md")
        cn_readme = read_text(ROOT / "README-CN.md")
        en_results = read_text(ROOT / "docs" / "RESULTS.md")
        cn_results = read_text(ROOT / "docs" / "RESULTS_CN.md")

        tokens = [
            "135.5", "46.3", "2.9", "1.454", "1.025",
            "133.0", "58.4", "2.3", "1.211", "1.018",
            "86.3", "22.2", "3.9", "1.547", "1.490",
            "97.5", "53.1", "1.404",
            "82.4", "13.4", "1.818", "512",
            "27.5", "150", "80", "1,200",
            "0.17", "0.66", "0.15", "0.60", "260", "2,652",
            "2024-10-21", "2025-06-01",
        ]
        for tok in tokens:
            self.assertIn(tok, en_readme, f"{tok!r} missing from README.md")
            self.assertIn(tok, cn_readme, f"{tok!r} missing from README-CN.md")
            self.assertIn(tok, en_results, f"{tok!r} missing from docs/RESULTS.md")
            self.assertIn(tok, cn_results, f"{tok!r} missing from docs/RESULTS_CN.md")

    def test_root_readme_chapter_numbers_match_chapter_readme(self) -> None:
        en_readme = read_text(ROOT / "README.md")
        cn_readme = read_text(ROOT / "README-CN.md")
        ch_en = read_text(CHAPTER / "README.md")
        ch_cn = read_text(CHAPTER / "README-CN.md")

        tokens = [
            "384", "99.64%", "1.30%", "26.67%", "99.63%", "97.99%", "98.63%",
            "0.1210", "0.1689", "0.9690", "0.9995", "1.2434",
            "87.5%", "86.4%", "76.65", "14.84%", "44.07%", "71.53%", "89.17%", "99.05%", "4.72%",
        ]
        for tok in tokens:
            self.assertIn(tok, en_readme, f"Chapter figure {tok!r} missing from README.md")
            self.assertIn(tok, cn_readme, f"Chapter figure {tok!r} missing from README-CN.md")
            self.assertIn(tok, ch_en, f"Chapter figure {tok!r} missing from chapter README.md")
            self.assertIn(tok, ch_cn, f"Chapter figure {tok!r} missing from chapter README-CN.md")

    def test_moved_results_docs_preserve_all_original_tables_and_sections(self) -> None:
        en_results = read_text(ROOT / "docs" / "RESULTS.md")
        cn_results = read_text(ROOT / "docs" / "RESULTS_CN.md")
        for img in ("../images/fireworks_optimizer_mechanism.png", "../images/tps_comparison.png", "../images/ttft_comparison.png"):
            self.assertIn(img, en_results)
            self.assertIn(img, cn_results)
        for heading in ("## Executive Summary", "## 1. Background", "## 4. BYOW", "## 7. FW vs Azure Native", "## Appendix"):
            self.assertIn(heading, en_results)
        for heading in ("## Executive Summary", "## 1. Background", "## 4. BYOW", "## 7. FW vs Azure Native", "## Appendix"):
            self.assertIn(heading, cn_results)

    def test_offline_test_count_matches_docs_and_readmes(self) -> None:
        loader = unittest.TestLoader()
        suite = loader.loadTestsFromModule(sys.modules[__name__])
        total = suite.countTestCases()
        self.assertEqual(total, 23, "Update docs/README badges if test count intentionally changes")
        for rel, pattern in (
            ("README.md", f"Ran {total} tests"),
            ("README.md", f"{total}%20unittest"),
            ("README-CN.md", f"Ran {total} tests"),
            ("README-CN.md", f"{total}%20%E9%A1%B9%20unittest"),
            ("docs/TESTING.md", f"Ran {total} tests"),
            ("docs/TESTING_CN.md", f"Ran {total} tests"),
        ):
            self.assertIn(pattern, read_text(ROOT / rel), f"{rel} should declare {total} offline tests")


if __name__ == "__main__":
    unittest.main()
