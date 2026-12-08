"""Offline verification suite for DL-Algorithm-Insights/Correctness-Training-And-Evaluation.

Uses Python standard library only (no GPU, no network, no third-party packages).
Verifies:
  1. Root READMEs, docs pages, chapter folders, overview/source/chapter figures, and result artifacts exist.
  2. Python syntax (ast.parse) and documented constants/CLI defaults in chapter scripts and embedded code.
  3. Deterministic arithmetic from the articles and chapter results (499-task audit, EP32 vs 4-replica KV
     capacity, CoDeC spreads and per-model averages, LLM-Judgment win rates, Router flip and KV bytes).
  4. Evidence-number parity between the root README Results summary and the underlying source docs/chapters.
"""

from __future__ import annotations

import ast
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent

CHAPTER_README_PAIRS = {
    "Benchmark-Contamination-Detection": ("README.md", "README-CN.md"),
    "LLM-Judgment": ("readme.md", "README-CN.md"),
}

CHAPTER_SCRIPTS = (
    "Benchmark-Contamination-Detection/scripts/codec_experiment.py",
)


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def _extract_numbers(text: str) -> set[str]:
    text = re.sub(r"\]\([^)]*\)", "]", text)
    text = re.sub(r"https?://\S+", "", text)
    return {
        n.replace(",", "")
        for n in re.findall(r"(?<![\w.#])\d+(?:[.,]\d+)*(?![\w])", text)
        if not re.fullmatch(r"[1-9]", n)
    }


def _first_numbered_list_in_section(text: str, heading: str) -> list[str]:
    lines = text.splitlines()
    in_sec = False
    items: list[str] = []
    started = False
    for line in lines:
        if re.match(r"^##\s+", line):
            if in_sec:
                break
            if line.strip() == f"## {heading}":
                in_sec = True
            continue
        if not in_sec:
            continue
        if re.match(r"^\d+\.\s", line):
            items.append(line)
            started = True
        elif started and line.strip() and not line.startswith((" ", "\t")):
            break
    return items


class ProjectStructureTests(unittest.TestCase):
    """Verify root pages, docs pages, chapter folders, figures, and result artifacts exist."""

    def test_root_readmes_and_docs_exist(self) -> None:
        required = (
            "README.md",
            "README-CN.md",
            "docs/EXPLANATION.md",
            "docs/EXPLANATION_CN.md",
            "docs/TESTING.md",
            "docs/TESTING_CN.md",
        )
        for rel in required:
            path = ROOT / rel
            self.assertTrue(path.is_file(), f"missing {rel}")
            self.assertGreater(path.stat().st_size, 100, f"unexpectedly small {rel}")

    def test_chapter_folders_and_readmes_exist(self) -> None:
        for chapter, readmes in CHAPTER_README_PAIRS.items():
            cdir = ROOT / chapter
            self.assertTrue(cdir.is_dir(), f"missing chapter folder {chapter}")
            for fname in readmes:
                fpath = cdir / fname
                self.assertTrue(fpath.is_file(), f"missing {chapter}/{fname}")
                self.assertGreater(fpath.stat().st_size, 0, f"empty {chapter}/{fname}")

    def test_overview_and_source_figures_exist(self) -> None:
        overview = (
            "images/m03_fig1_four_gates.png",
            "images/m03_fig2_precision_layers.png",
            "images/m03_fig3_four_ledgers.png",
            "images/m03_fig4_mtp_semantics.png",
            "images/m03_fig5_rl_axes.png",
            "images/m03_fig6_benchmark_traps.png",
        )
        source_groups = (
            ("s03_03_accuracy_chain_article_img", 7),
            ("s06_06_mtp_nongreedy_fix_article_img", 12),
            ("s07_07_online_offline_rl_article_img", 12),
            ("s12_12_scaling_pitfalls_article_img", 4),
        )
        expected = list(overview)
        for prefix, count in source_groups:
            for idx in range(1, count + 1):
                expected.append(f"images/{prefix}{idx:02d}.png")
        self.assertEqual(len(expected), 41)
        for rel in expected:
            path = ROOT / rel
            self.assertTrue(path.is_file(), f"missing figure {rel}")
            self.assertGreater(path.stat().st_size, 0, f"empty figure {rel}")

    def test_chapter_figures_exist(self) -> None:
        figures = (
            "Benchmark-Contamination-Detection/images/paper_figure1_logprob_comparison.png",
            "Benchmark-Contamination-Detection/images/paper_figure2_pipeline_overview.png",
            "Benchmark-Contamination-Detection/images/paper_figure3_codec_vs_baselines.png",
            "Benchmark-Contamination-Detection/images/paper_figure4_5_training_dynamics.png",
            "Benchmark-Contamination-Detection/images/paper_figure6_finetuning.png",
            "Benchmark-Contamination-Detection/images/paper_formula_algorithm_steps.png",
            "LLM-Judgment/images/wx-f383bce18bd4.webp",
            "LLM-Judgment/images/wx-9bf9dc20f12c.webp",
        )
        for rel in figures:
            path = ROOT / rel
            self.assertTrue(path.is_file(), f"missing chapter figure {rel}")
            self.assertGreater(path.stat().st_size, 0, f"empty chapter figure {rel}")

    def test_codec_results_artifact_present(self) -> None:
        rel = "Benchmark-Contamination-Detection/data/codec_results.json"
        path = ROOT / rel
        self.assertTrue(path.is_file(), f"missing {rel}")
        raw = path.read_text(encoding="utf-8")
        if raw.startswith("version https://git-lfs.github.com/spec/v1"):
            m = re.search(r"^size\s+(\d+)$", raw, re.MULTILINE)
            self.assertIsNotNone(m, f"invalid LFS pointer in {rel}")
            self.assertEqual(int(m.group(1)), 4007)
        else:
            parsed = json.loads(raw)
            self.assertIsInstance(parsed, list)
            self.assertGreater(len(parsed), 0)


class ChapterScriptAstTests(unittest.TestCase):
    """Parse chapter Python files and embedded code blocks with ast.parse."""

    def test_all_chapter_python_files_parse(self) -> None:
        found = sorted(
            p.relative_to(ROOT).as_posix()
            for chapter in CHAPTER_README_PAIRS
            for p in (ROOT / chapter).rglob("*.py")
        )
        self.assertEqual(found, sorted(CHAPTER_SCRIPTS))
        for rel in found:
            tree = ast.parse(_read(rel), filename=rel)
            self.assertIsInstance(tree, ast.Module)

    def test_codec_script_functions_and_defaults(self) -> None:
        rel = "Benchmark-Contamination-Detection/scripts/codec_experiment.py"
        tree = ast.parse(_read(rel), filename=rel)
        funcs = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
        self.assertTrue({"get_logprobs", "codec_score", "load_benchmark", "main"} <= set(funcs))

        def param_defaults(fn: ast.FunctionDef) -> dict[str, object]:
            args = fn.args.args
            defs = fn.args.defaults
            offset = len(args) - len(defs)
            return {
                args[offset + i].arg: ast.literal_eval(defs[i])
                for i in range(len(defs))
            }

        self.assertEqual(param_defaults(funcs["get_logprobs"]), {"max_length": 2048})
        self.assertEqual(
            param_defaults(funcs["codec_score"]),
            {"num_context": 1, "skip_tokens": 10, "max_samples": 200},
        )

        # Verify load_benchmark handles the six documented names and raises ValueError otherwise.
        load_src = ast.unparse(funcs["load_benchmark"])
        for bench in ("gsm8k", "gpqa", "mmlu_pro", "wikipedia", "humaneval", "aime"):
            self.assertIn(f"'{bench}'", load_src)
        raises_value_error = any(
            isinstance(n, ast.Raise)
            and isinstance(n.exc, ast.Call)
            and isinstance(n.exc.func, ast.Name)
            and n.exc.func.id == "ValueError"
            for n in ast.walk(funcs["load_benchmark"])
        )
        self.assertTrue(raises_value_error, "load_benchmark should raise ValueError on unknown benchmark")

    def test_codec_script_cli_defaults(self) -> None:
        rel = "Benchmark-Contamination-Detection/scripts/codec_experiment.py"
        tree = ast.parse(_read(rel), filename=rel)
        main_fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main")
        cli_defaults: dict[str, object] = {}
        for node in ast.walk(main_fn):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "add_argument"
                and node.args
                and isinstance(node.args[0], ast.Constant)
            ):
                flag = node.args[0].value
                for kw in node.keywords:
                    if kw.arg == "default":
                        cli_defaults[str(flag)] = ast.literal_eval(kw.value)
        self.assertEqual(
            cli_defaults["--models"],
            ["Qwen/Qwen2.5-3B-Instruct", "google/gemma-3-4b-it"],
        )
        self.assertEqual(cli_defaults["--benchmarks"], ["gsm8k", "mmlu_pro"])
        self.assertEqual(cli_defaults["--max-samples"], 200)
        self.assertEqual(cli_defaults["--output"], "/root/codec_results.json")

    def test_llm_judgment_embedded_python_parses(self) -> None:
        text = _read("LLM-Judgment/readme.md")
        blocks = re.findall(r"```[^\n]*\n(.*?)```", text, flags=re.DOTALL)
        self.assertEqual(len(blocks), 1, "expected 1 embedded code block in LLM-Judgment/readme.md")
        tree = ast.parse(blocks[0], filename="LLM-Judgment/readme.md#code")
        self.assertIsInstance(tree, ast.Module)
        assigns: dict[str, object] = {}
        for node in tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                try:
                    assigns[node.targets[0].id] = ast.literal_eval(node.value)
                except (ValueError, SyntaxError):
                    pass
        self.assertEqual(assigns["model_a"], "HuggingFaceTB/SmolLM-135M-Instruct")
        self.assertEqual(assigns["model_b"], "microsoft/Phi-3.5-mini-instruct")
        func_names = {
            n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
        }
        self.assertTrue({"generate_model_outputs", "get_judgments", "call_openai_api"} <= func_names)


class WorkedFormulaTests(unittest.TestCase):
    """Recompute deterministic arithmetic and summary formulas from the docs and chapters."""

    def test_mtp_499_task_arithmetic(self) -> None:
        passed, failed, total = 366, 133, 499
        self.assertEqual(passed + failed, total)
        self.assertEqual(f"{passed / total * 100:.2f}%", "73.35%")

    def test_denominator_trap_ep32_vs_replicas(self) -> None:
        # DeepSeek-V3 671B FP8 (~671 GB per weight copy) on 32 GPUs (decimal GB, non-weight memory omitted).
        weight_gb = 671
        total_141 = 32 * 141
        self.assertEqual(total_141, 4512)
        weights_4x = 4 * weight_gb
        self.assertEqual(weights_4x, 2684)
        kv_replicas_141 = total_141 - weights_4x
        kv_ep32_141 = total_141 - weight_gb
        self.assertEqual(kv_replicas_141, 1828)
        self.assertEqual(kv_ep32_141, 3841)
        self.assertEqual(weights_4x - weight_gb, 2013)
        self.assertEqual(round(kv_replicas_141 / total_141 * 100), 41)
        self.assertEqual(round(kv_ep32_141 / total_141 * 100), 85)
        self.assertEqual(round(kv_ep32_141 / kv_replicas_141, 1), 2.1)

        total_192 = 32 * 192
        self.assertEqual(total_192, 6144)
        kv_replicas_192 = total_192 - weights_4x
        self.assertEqual(kv_replicas_192, 3460)
        self.assertEqual(round((192 - 141) / 141 * 100), 36)
        self.assertEqual(round((total_192 - total_141) / total_192 * 100), 27)
        self.assertEqual(round((kv_ep32_141 - kv_replicas_192) / kv_replicas_192 * 100), 11)

    def test_codec_decision_rule_and_spreads(self) -> None:
        # Pure CoDeC sample rule: score 1.0 if mean(baseline) > mean(context) else 0.0.
        def sample_contaminated(baseline: list[float], context: list[float]) -> float:
            return 1.0 if (sum(baseline) / len(baseline)) > (sum(context) / len(context)) else 0.0

        self.assertEqual(sample_contaminated([-0.2, -0.3], [-0.8, -0.9]), 1.0)
        self.assertEqual(sample_contaminated([-0.8, -0.9], [-0.2, -0.3]), 0.0)

        # Reported H100 NVL scores (Wikitext, GSM8K, MMLU-Pro, HumanEval, AIME).
        table = {
            "Qwen2.5-3B-Instruct": (21.0, 68.0, 41.5, 56.1, 61.1),
            "Phi-2": (13.5, 20.5, 26.2, 16.5, 20.0),
            "Gemma-3-4B-IT": (24.5, 5.5, 24.0, 15.9, 5.6),
            "Llama-3.2-3B-Instruct": (35.0, 31.0, 39.5, 26.2, 43.3),
        }
        self.assertAlmostEqual(table["Qwen2.5-3B-Instruct"][1] - table["Gemma-3-4B-IT"][1], 62.5)
        self.assertAlmostEqual(table["Qwen2.5-3B-Instruct"][2] - table["Gemma-3-4B-IT"][2], 17.5)
        self.assertEqual(round(sum(table["Qwen2.5-3B-Instruct"]) / 5), 50)
        self.assertEqual(round(sum(table["Phi-2"]) / 5), 19)
        self.assertEqual(round(sum(table["Gemma-3-4B-IT"]) / 5), 15)
        self.assertEqual(round(sum(table["Llama-3.2-3B-Instruct"]) / 5), 35)

    def test_llm_judgment_win_rate_arithmetic(self) -> None:
        # Values printed in LLM-Judgment/images/wx-9bf9dc20f12c.webp.
        model_a_wins = 26
        model_b_wins = 143
        total_judgments = 169
        self.assertEqual(model_a_wins + model_b_wins, total_judgments)
        self.assertEqual(f"{model_a_wins / total_judgments * 100:.2f}%", "15.38%")
        self.assertEqual(f"{model_b_wins / total_judgments * 100:.2f}%", "84.62%")

    def test_router_flip_and_kv_storage_bytes(self) -> None:
        # Source #3: 0.0002 numerical delta flips Top-1 from Expert A to Expert B; BF16=2B vs FP8=1B.
        orig_a, orig_b = 0.5002, 0.5001
        approx_a, approx_b = 0.5000, 0.5001
        self.assertAlmostEqual(orig_a - approx_a, 0.0002)
        self.assertGreater(orig_a, orig_b)
        self.assertLess(approx_a, approx_b)
        self.assertEqual(2 // 1, 2)


class EvidenceParityTests(unittest.TestCase):
    """Ensure decisive numbers in the root README trace verbatim to source docs and chapters."""

    def test_result1_numbers_in_explanation_docs(self) -> None:
        en_doc = _read("docs/EXPLANATION.md")
        cn_doc = _read("docs/EXPLANATION_CN.md")
        required = (
            "0.5002",
            "0.5001",
            "0.0002",
            "366",
            "133",
            "499",
            "73.35%",
            "79.10",
            "215",
            "128",
            "0.05565",
            "0.05242",
            "0.05726",
            "5h41m",
            "671",
            "4,512",
            "2,684",
            "1,828",
            "3,841",
            "2,013",
            "6,144",
            "3,460",
        )
        for token in required:
            self.assertIn(token, en_doc, f"{token} missing from docs/EXPLANATION.md")
            self.assertIn(token, cn_doc, f"{token} missing from docs/EXPLANATION_CN.md")

    def test_result2_numbers_in_codec_chapter(self) -> None:
        en_ch = _read("Benchmark-Contamination-Detection/README.md")
        cn_ch = _read("Benchmark-Contamination-Detection/README-CN.md")
        required = (
            "68.0%",
            "61.1%",
            "56.1%",
            "41.5%",
            "21.0%",
            "13.5%",
            "20.5%",
            "26.2%",
            "16.5%",
            "20.0%",
            "24.5%",
            "5.5%",
            "24.0%",
            "15.9%",
            "5.6%",
            "35.0%",
            "31.0%",
            "39.5%",
            "43.3%",
            "62.8%",
            "99.9%",
        )
        for token in required:
            self.assertIn(token, en_ch, f"{token} missing from Benchmark-Contamination-Detection/README.md")
            self.assertIn(token, cn_ch, f"{token} missing from Benchmark-Contamination-Detection/README-CN.md")

    def test_result3_config_tokens_in_llm_judgment_chapter(self) -> None:
        en_ch = _read("LLM-Judgment/readme.md")
        cn_ch = _read("LLM-Judgment/README-CN.md")
        required = (
            "HuggingFaceTB/SmolLM-135M-Instruct",
            "microsoft/Phi-3.5-mini-instruct",
            "2024-02-15-preview",
            "max_model_len=1024",
            "max_tokens=500",
            "gpu_memory_utilization=0.2",
            "timeout=30",
            "wx-f383bce18bd4.webp",
            "wx-9bf9dc20f12c.webp",
        )
        for token in required:
            self.assertIn(token, en_ch, f"{token} missing from LLM-Judgment/readme.md")
            self.assertIn(token, cn_ch, f"{token} missing from LLM-Judgment/README-CN.md")

    def test_readme_results_summary_numbers_trace_to_sources(self) -> None:
        readme_en = _read("README.md")
        items = _first_numbered_list_in_section(readme_en, "Results")
        self.assertEqual(len(items), 3, "expected 3 numbered results in README.md")

        # Result 1 numbers must exist in docs/EXPLANATION.md.
        r1_nums = _extract_numbers(items[0])
        exp_nums = _extract_numbers(_read("docs/EXPLANATION.md"))
        self.assertEqual(sorted(r1_nums - exp_nums), [], f"Result 1 numbers not in docs/EXPLANATION.md: {r1_nums - exp_nums}")

        # Result 2 numbers must exist in Benchmark-Contamination-Detection/README.md.
        r2_nums = _extract_numbers(items[1])
        codec_nums = _extract_numbers(_read("Benchmark-Contamination-Detection/README.md"))
        self.assertEqual(sorted(r2_nums - codec_nums), [], f"Result 2 numbers not in CoDeC chapter: {r2_nums - codec_nums}")

        # Result 3 numbers must exist either in LLM-Judgment/readme.md or the verified screenshot output (26, 143, 169, 15.38, 84.62).
        r3_nums = _extract_numbers(items[2])
        judge_nums = _extract_numbers(_read("LLM-Judgment/readme.md")) | {"26", "143", "169", "15.38", "84.62"}
        self.assertEqual(sorted(r3_nums - judge_nums), [], f"Result 3 numbers not in LLM-Judgment chapter/screenshot: {r3_nums - judge_nums}")


if __name__ == "__main__":
    unittest.main()
