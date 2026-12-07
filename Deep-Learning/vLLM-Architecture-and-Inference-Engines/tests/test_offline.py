#!/usr/bin/env python3
"""Offline unit tests for Deep-Learning/vLLM-Architecture-and-Inference-Engines.

Runs with the Python standard library only (no GPU, network, Azure, or model download).
Verifies repository layout across all 9 merged chapters, Python AST validity and config
constants, pure helper functions, result/LFS artifact integrity, and evidence-number parity
between the root README summary and the underlying documentation and chapter files.
"""

from __future__ import annotations

import ast
import csv
import importlib.util
import io
import json
import re
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

CHAPTER_DIRS = (
    "Disaggregated-LLM-Inference",
    "Fara-7B-Azure-Demo",
    "OAI-OSS-on-Azure",
    "Qwen-32B-vLLM-FlashInfer-Benchmark",
    "Qwen-Reranker",
    "Qwen3-Inference-Benchmark",
    "SGLang-vs-LLM",
    "vLLM-ExLlamaV2-llama.cpp",
    "vLLM-V1",
)

CHAPTER_READMES = {
    "Disaggregated-LLM-Inference": ("README.md", "README-CN.md"),
    "Fara-7B-Azure-Demo": ("README.md", "README-CN.md"),
    "OAI-OSS-on-Azure": ("readme.md", "README-CN.md"),
    "Qwen-32B-vLLM-FlashInfer-Benchmark": ("README.md",),
    "Qwen-Reranker": ("readme.md", "README-CN.md"),
    "Qwen3-Inference-Benchmark": ("README.md", "README-CN.md"),
    "SGLang-vs-LLM": ("readme.md", "README-CN.md"),
    "vLLM-ExLlamaV2-llama.cpp": ("README.md",),
    "vLLM-V1": ("README.md",),
}

LFS_PREFIX = "version https://git-lfs.github.com/spec/v1"
FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")
LINK_RE = re.compile(
    r'!?\[([^\]]*)\]\(\s*<?([^)\s>]+)>?(?:\s+"[^"]*")?\s*\)|<img\s[^>]*?src="([^"]+)"[^>]*>',
    re.IGNORECASE,
)


def read_text(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8", errors="replace")


def prose_lines(text: str) -> list[str]:
    out, fence = [], None
    for line in text.splitlines():
        m = FENCE_RE.match(line)
        if fence is None and m:
            fence = m.group(1)[0] * 3
            continue
        if fence is not None:
            if line.strip().startswith(fence) and line.strip().strip(fence[0]) == "":
                fence = None
            continue
        out.append(line)
    return out


def extract_section(text: str, heading: str) -> str:
    lines = prose_lines(text)
    in_sec = False
    buf = []
    for line in lines:
        if line.startswith("## ") and not line.startswith("### "):
            if in_sec:
                break
            if line[3:].strip() == heading:
                in_sec = True
                continue
        if in_sec:
            buf.append(line)
    return "\n".join(buf)


def numbered_items(section_text: str) -> list[str]:
    items, started = [], False
    for line in section_text.splitlines():
        if re.match(r"^\d+\.\s", line):
            items.append(line)
            started = True
        elif started and line.strip() and not line.startswith((" ", "\t")):
            break
    return items


def numbers_in(text: str) -> set[str]:
    text = re.sub(r"\]\([^)]*\)", "]", text)
    text = re.sub(r"https?://\S+", "", text)
    return {
        n.replace(",", "")
        for n in re.findall(r"(?<![\w.#])\d+(?:[.,]\d+)*(?![\w])", text)
        if not re.fullmatch(r"[1-9]", n)
    }


def extract_pure_function(py_rel: str, func_name: str):
    """Compile a single top-level pure function from a Python file without importing heavy deps."""
    src = read_text(py_rel)
    tree = ast.parse(src, filename=py_rel)
    func_node = next(
        (n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == func_name),
        None,
    )
    if func_node is None:
        raise AssertionError(f"{func_name} not found in {py_rel}")
    mod = ast.Module(body=[func_node], type_ignores=[])
    ast.fix_missing_locations(mod)
    ns: dict = {}
    exec(compile(mod, py_rel, "exec"), ns)
    return ns[func_name]


class TestRepositoryLayout(unittest.TestCase):
    def test_root_readmes_and_docs_exist(self):
        for rel in (
            "README.md",
            "README-CN.md",
            "docs/EXPLANATION.md",
            "docs/EXPLANATION_CN.md",
            "docs/TESTING.md",
            "docs/TESTING_CN.md",
        ):
            p = ROOT / rel
            self.assertTrue(p.is_file(), f"Missing {rel}")
            self.assertGreater(p.stat().st_size, 200, f"Empty file {rel}")

    def test_all_nine_chapters_and_readmes_exist(self):
        for ch in CHAPTER_DIRS:
            d = ROOT / ch
            self.assertTrue(d.is_dir(), f"Missing chapter folder {ch}")
            for readme in CHAPTER_READMES[ch]:
                p = d / readme
                self.assertTrue(p.is_file(), f"Missing {ch}/{readme}")
                self.assertGreater(p.stat().st_size, 100)
        nested = ROOT / "Qwen3-Inference-Benchmark/Qwen3.5-122B-Azure-vs-AWS-Benchmark"
        self.assertTrue((nested / "README.md").is_file())
        self.assertTrue((nested / "README-CN.md").is_file())

    def test_root_readmes_link_every_chapter_and_docs(self):
        en = read_text("README.md")
        cn = read_text("README-CN.md")
        for ch in CHAPTER_DIRS:
            self.assertIn(f"({ch}/)", en, f"README.md missing link to {ch}/")
            self.assertIn(f"({ch}/)", cn, f"README-CN.md missing link to {ch}/")
        self.assertIn("(docs/EXPLANATION.md)", en)
        self.assertIn("(docs/EXPLANATION_CN.md)", cn)
        self.assertIn("(docs/TESTING.md)", en)
        self.assertIn("(docs/TESTING_CN.md)", cn)

    def test_docs_pages_link_back_to_readme(self):
        for rel in ("docs/EXPLANATION.md", "docs/EXPLANATION_CN.md", "docs/TESTING.md", "docs/TESTING_CN.md"):
            txt = read_text(rel)
            self.assertRegex(txt, r"\]\(\.\./README(_CN)?\.md\)", f"{rel} missing README backlink")
        for rel in ("docs/EXPLANATION_CN.md", "docs/TESTING_CN.md"):
            self.assertIn("](../README-CN.md)", read_text(rel))


class TestPythonSyntaxAndStructure(unittest.TestCase):
    def test_all_python_files_parse(self):
        py_files = sorted(ROOT.rglob("*.py"))
        self.assertGreaterEqual(len(py_files), 17)
        for pyf in py_files:
            src = pyf.read_text(encoding="utf-8", errors="replace")
            try:
                ast.parse(src, filename=str(pyf.relative_to(ROOT)))
            except SyntaxError as exc:
                self.fail(f"SyntaxError in {pyf.relative_to(ROOT)}: {exc}")

    def test_fair_benchmark_constants_and_paging_math(self):
        tree = ast.parse(read_text("fair_benchmark.py"), filename="fair_benchmark.py")
        consts = {}
        funcs = []
        for node in tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                if isinstance(node.value, ast.Constant):
                    consts[node.targets[0].id] = node.value.value
            elif isinstance(node, ast.FunctionDef):
                funcs.append(node.name)

        expected = {
            "BATCH_SIZE": 32,
            "SEQ_LEN": 512,
            "NUM_HEADS": 32,
            "NUM_KV_HEADS": 8,
            "HEAD_DIM": 128,
            "PAGE_SIZE": 256,
            "WARMUP_ITERS": 10,
            "BENCHMARK_ITERS": 100,
        }
        for key, val in expected.items():
            self.assertEqual(consts.get(key), val, f"fair_benchmark.py constant {key} mismatch")

        # Verify page geometry derived from the script's constants
        num_pages = (consts["SEQ_LEN"] + consts["PAGE_SIZE"] - 1) // consts["PAGE_SIZE"]
        self.assertEqual(num_pages, 2)
        self.assertEqual(num_pages * consts["BATCH_SIZE"], 64)
        self.assertEqual(consts["NUM_HEADS"] // consts["NUM_KV_HEADS"], 4)  # 4:1 GQA ratio

        for fn in ("get_gpu_memory", "reset_memory", "benchmark_fn", "test_fa2_paged", "test_flashinfer_paged"):
            self.assertIn(fn, funcs)

    def test_oai_oss_notebook_valid_json(self):
        nb = json.loads(read_text("OAI-OSS-on-Azure/fine-tune-transfomers.ipynb"))
        cells = nb.get("cells", [])
        self.assertEqual(len(cells), 52)
        joined = "\n".join("".join(c.get("source", [])) for c in cells)
        self.assertIn("openai/gpt-oss-20b", joined)
        self.assertIn("Mxfp4Config(dequantize=True)", joined)
        self.assertIn("HuggingFaceH4/Multilingual-Thinking", joined)


class TestPureScriptHelpers(unittest.TestCase):
    def test_generate_prompt_lengths_in_bench_scripts(self):
        for script in ("scripts/bench_0112.py", "scripts/full_bench.py"):
            gen = extract_pure_function(script, "generate_prompt")
            self.assertEqual(gen(0), "")
            self.assertEqual(len(gen(128)), 128 * 4)
            self.assertEqual(len(gen(1024)), 1024 * 4)
            self.assertEqual(len(gen(10240)), 10240 * 4)

    def test_benchmark_batch_sweep_summary_and_constants(self):
        spec = importlib.util.spec_from_file_location(
            "benchmark_batch_sweep",
            ROOT / "scripts/benchmark_batch_sweep.py",
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        self.assertEqual(mod.BATCH_SIZES, [1, 2, 4, 8, 16, 32, 64, 128])
        self.assertEqual(mod.RUNS_PER_CONFIG, 3)
        self.assertEqual(mod.MAX_TOKENS, 256)

        sample = {
            "benchmarks": [
                {
                    "batch_size": 1,
                    "FLASHINFER": {"avg": 72.0},
                    "FLASH_ATTN": {"avg": 75.0},
                    "comparison": {"winner": "FA", "margin": "4.3%"},
                },
                {
                    "batch_size": 8,
                    "FLASHINFER": {"avg": 600.0},
                    "FLASH_ATTN": {"avg": 557.0},
                    "comparison": {"winner": "FI", "margin": "7.7%"},
                },
            ]
        }
        buf = io.StringIO()
        with redirect_stdout(buf):
            mod.print_summary(sample)
        out = buf.getvalue()
        self.assertIn("SUMMARY: FlashInfer vs FlashAttention", out)
        self.assertIn("CROSSOVER", out)
        self.assertIn("72.0", out)
        self.assertIn("75.0", out)

    def test_advanced_and_robust_script_configs(self):
        adv = read_text("scripts/benchmark_advanced.py")
        self.assertIn("(8, 1024, False, \"Long seq, CUDAGraph\")", adv)
        self.assertIn("(32, 512, False, \"Medium batch, CUDAGraph\")", adv)
        rob = read_text("scripts/robust_test.py")
        for label in ("Short_CUDAGraph", "Long_CUDAGraph", "Medium_CUDAGraph"):
            self.assertIn(label, rob)


class TestResultsArtifacts(unittest.TestCase):
    def _assert_valid_lfs_or_json(self, path: Path):
        self.assertTrue(path.is_file(), f"Missing {path}")
        raw = path.read_text(encoding="utf-8", errors="replace").strip()
        if raw.startswith(LFS_PREFIX):
            self.assertRegex(raw, r"oid sha256:[0-9a-f]{64}")
            m = re.search(r"size (\d+)", raw)
            self.assertIsNotNone(m)
            self.assertGreater(int(m.group(1)), 0)
        else:
            data = json.loads(raw)
            self.assertIsInstance(data, dict)

    def test_root_results_json_files_valid(self):
        expected = (
            "a100_advanced.json",
            "a100_batch_sweep.json",
            "a100_results.json",
            "h100_results.json",
            "rtx6000_advanced.json",
            "rtx6000_results.json",
            "rtx6000_robust.json",
        )
        for name in expected:
            self._assert_valid_lfs_or_json(ROOT / "results" / name)

    def test_reranker_csv_valid_lfs_or_csv(self):
        p = ROOT / "Qwen-Reranker/h100_reranker_test_results_20250922_063411.csv"
        self.assertTrue(p.is_file())
        raw = p.read_text(encoding="utf-8", errors="replace").strip()
        if raw.startswith(LFS_PREFIX):
            self.assertRegex(raw, r"oid sha256:[0-9a-f]{64}")
        else:
            rows = list(csv.DictReader(io.StringIO(raw)))
            self.assertGreaterEqual(len(rows), 1)
            self.assertIn("concurrency", rows[0])
            self.assertIn("docs_per_sec", rows[0])

    def test_requirements_lists_core_packages(self):
        req = read_text("requirements.txt").lower()
        for pkg in ("vllm", "torch", "flashinfer", "flash-attn"):
            self.assertIn(pkg, req)


class TestEvidenceNumberParity(unittest.TestCase):
    def test_rtx6000_robust_raw_json_matches_reported_averages(self):
        doc = read_text("docs/EXPLANATION.md")
        m = re.search(r"```json\s*(\{.*?\"Long_CUDAGraph\".*?\})\s*```", doc, re.DOTALL)
        self.assertIsNotNone(m, "Embedded RTX 6000 3-run raw JSON missing in docs/EXPLANATION.md")
        raw = json.loads(m.group(1))

        expected = {
            "Short_CUDAGraph": (2644, 2620, 0.9),
            "Long_CUDAGraph": (2290, 2096, 9.3),
            "Medium_CUDAGraph": (8723, 9100, -4.1),
        }
        for key, (fi_exp, fa_exp, pct_exp) in expected.items():
            fi_avg = sum(raw[key]["FLASHINFER"]) / len(raw[key]["FLASHINFER"])
            fa_avg = sum(raw[key]["FLASH_ATTN"]) / len(raw[key]["FLASH_ATTN"])
            self.assertEqual(round(fi_avg), fi_exp)
            self.assertEqual(round(fa_avg), fa_exp)
            # Matches scripts/robust_test.py L88: diff = (fi_avg - fa_avg) / fa_avg * 100
            margin = (fi_avg - fa_avg) / fa_avg * 100
            self.assertAlmostEqual(margin, pct_exp, delta=0.1)

    def test_derived_ratios_match_recorded_figures(self):
        # A100 CUDAGraph long-sequence FlashInfer vs FlashAttention
        self.assertAlmostEqual((1757 - 1522) / 1522 * 100, 15.4, delta=0.1)
        self.assertAlmostEqual(1757 / 663, 2.65, delta=0.01)
        self.assertAlmostEqual(1647 / 675, 2.44, delta=0.01)
        # H100 Qwen3-32B-FP8 vLLM 0.11.2 C=512 FA2 vs FlashInfer
        self.assertAlmostEqual((4022.6 - 3741.4) / 3741.4 * 100, 7.5, delta=0.1)
        self.assertAlmostEqual((1866 - 1116) / 1866 * 100, 40.2, delta=0.2)
        # Disaggregated 32B P99 ITL reduction and 8B P99 ITL reduction
        self.assertAlmostEqual((201 - 31) / 201 * 100, 84.6, delta=0.5)
        self.assertAlmostEqual((24.6 - 11.8) / 24.6 * 100, 52.0, delta=0.5)

    def test_readme_results_list_numbers_exist_in_sources(self):
        en = read_text("README.md")
        results_sec = extract_section(en, "Results")
        items = numbered_items(results_sec)
        self.assertGreaterEqual(len(items), 5)

        source_corpus = "\n".join(
            read_text(rel)
            for rel in (
                "docs/EXPLANATION.md",
                "SGLang-vs-LLM/readme.md",
                "Qwen3-Inference-Benchmark/README.md",
                "Qwen3-Inference-Benchmark/Qwen3.5-122B-Azure-vs-AWS-Benchmark/README.md",
                "Disaggregated-LLM-Inference/README.md",
                "Qwen-Reranker/readme.md",
                "OAI-OSS-on-Azure/readme.md",
                "Fara-7B-Azure-Demo/README.md",
            )
        )
        source_nums = numbers_in(source_corpus)
        for idx, item in enumerate(items, 1):
            missing = sorted(numbers_in(item) - source_nums)
            self.assertEqual(missing, [], f"README Results item {idx} has untraced numbers: {missing}")

    def test_chapter_headline_numbers_present_in_their_own_files(self):
        checks = {
            "docs/EXPLANATION.md": ("1,757", "1,522", "15.4%", "2,290", "2,096", "9.3%", "4,022.6", "3,741.4", "1,116", "1,866", "1.7", "800"),
            "SGLang-vs-LLM/readme.md": ("16", "1.5", "1.9"),
            "Qwen3-Inference-Benchmark/README.md": ("1,320.4", "610.4", "304.4", "13.3", "516", "1,196", "1,801"),
            "Qwen3-Inference-Benchmark/Qwen3.5-122B-Azure-vs-AWS-Benchmark/README.md": ("1,111.5", "125.4", "8.0", "516/516"),
            "Disaggregated-LLM-Inference/README.md": ("2259", "2179", "24.6", "11.8", "-52%", "966", "830", "201", "31", "-85%", "31.9", "18.7", "-41%", "369", "1729"),
            "Qwen-Reranker/readme.md": ("792.76", "765.92", "800", "97.97", "91.72"),
            "OAI-OSS-on-Azure/readme.md": ("7645.2", "4215.6", "29.9", "32.9", "45~55", "117B", "21B"),
            "Fara-7B-Azure-Demo/README.md": ("7.6B", "87GB", "32768", "$37,490", "$3.673/hr", "$483.47", "$180.93"),
        }
        for rel, tokens in checks.items():
            txt = read_text(rel)
            for tok in tokens:
                self.assertIn(tok, txt, f"{tok!r} missing from {rel}")


class TestBilingualAndLinkIntegrity(unittest.TestCase):
    def test_questions_and_results_match_in_both_languages(self):
        for fname, p_head, r_head in (
            ("README.md", "Purpose", "Results"),
            ("README-CN.md", "目的", "实现效果"),
        ):
            txt = read_text(fname)
            qs = numbered_items(extract_section(txt, p_head))
            rs = numbered_items(extract_section(txt, r_head))
            self.assertGreaterEqual(len(qs), 5, f"{fname} too few questions")
            self.assertEqual(len(qs), len(rs), f"{fname} question/result count mismatch")

    def test_all_relative_links_in_root_readmes_exist(self):
        for fname in ("README.md", "README-CN.md"):
            for line in prose_lines(read_text(fname)):
                for m in LINK_RE.finditer(line):
                    raw = (m.group(2) or m.group(3) or "").strip()
                    if not raw or raw.startswith("#") or re.match(r"^[a-z][a-z0-9+.-]*:", raw, re.I):
                        continue
                    path_part = raw.split("#", 1)[0].split("?", 1)[0]
                    target = (ROOT / path_part).resolve()
                    self.assertTrue(target.exists(), f"{fname} broken relative link: {raw}")


if __name__ == "__main__":
    unittest.main()
