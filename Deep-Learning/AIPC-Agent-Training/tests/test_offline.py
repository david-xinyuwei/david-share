"""Offline unit tests for Deep-Learning/AIPC-Agent-Training.

Runs with the Python standard library only (no GPU, CUDA, Azure OpenAI, or network).
"""
from __future__ import annotations

import ast
import json
import pathlib
import re
import unittest

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
LOGS_DIR = PROJECT_ROOT / "logs"
CHAPTER_DIR = PROJECT_ROOT / "Agent-Lighting"
FLYWHEEL_DIR = CHAPTER_DIR / "aipc_flywheel"

LFS_PREFIX = b"version https://git-lfs.github.com/spec/v1"


def is_lfs_pointer(path: pathlib.Path) -> bool:
    return path.read_bytes()[:64].startswith(LFS_PREFIX)


def assert_valid_lfs_pointer(tc: unittest.TestCase, path: pathlib.Path) -> None:
    text = path.read_text(encoding="utf-8")
    tc.assertIn("oid sha256:", text, f"Malformed LFS pointer: {path}")
    tc.assertIn("size ", text, f"Malformed LFS pointer: {path}")


def load_ast_definitions(
    script_path: pathlib.Path,
    names: list[str],
    extra_globals: dict | None = None,
) -> dict:
    """Extract selected pure functions and constants from a script via AST without heavy imports."""
    source = script_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(script_path))
    wanted = set(names)
    selected = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in wanted:
            selected.append(node)
        elif isinstance(node, ast.Assign):
            targets = [t.id for t in node.targets if isinstance(t, ast.Name)]
            if any(t in wanted for t in targets):
                selected.append(node)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            if node.target.id in wanted:
                selected.append(node)
    mod = ast.Module(body=selected, type_ignores=[])
    ast.fix_missing_locations(mod)
    ns: dict = {}
    if extra_globals:
        ns.update(extra_globals)
    exec(compile(mod, str(script_path), "exec"), ns)
    return ns


def extract_numbered_items(text: str, heading: str) -> list[str]:
    in_fence = False
    in_sec = False
    items: list[str] = []
    started = False
    for raw in text.splitlines():
        if re.match(r"^\s*(?:```|~~~)", raw):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = re.match(r"^##\s+(.+?)\s*$", raw)
        if m and not raw.startswith("###"):
            if in_sec:
                break
            if m.group(1).strip() == heading:
                in_sec = True
            continue
        if not in_sec:
            continue
        if re.match(r"^\d+\.\s", raw):
            items.append(raw)
            started = True
        elif started and raw.strip() and not raw.startswith((" ", "\t")):
            break
    return items


class RepositoryStructureTests(unittest.TestCase):
    def test_required_root_and_docs_files_exist(self) -> None:
        required = [
            "README.md",
            "README-CN.md",
            "EXPERIMENT-REPORT.md",
            "requirements.txt",
            "docs/RESULTS.md",
            "docs/RESULTS_CN.md",
            "docs/TESTING.md",
            "docs/TESTING_CN.md",
        ]
        for rel in required:
            p = PROJECT_ROOT / rel
            self.assertTrue(p.is_file(), f"Missing file: {rel}")
            self.assertGreater(p.stat().st_size, 0, f"Empty file: {rel}")
        for cn_doc in ("docs/RESULTS_CN.md", "docs/TESTING_CN.md"):
            text = (PROJECT_ROOT / cn_doc).read_text(encoding="utf-8")
            self.assertIn("../README-CN.md", text)
            self.assertIn("../README.md", text)

    def test_agent_lighting_chapter_intact(self) -> None:
        expected = [
            "README.md",
            "README-CN.md",
            "requirements.txt",
            "agentL_h100.yml",
            "train_math_agent_vllm.py",
            "generate_training_data_gpt5_agl.py",
            "judge_with_llm_agl.py",
            "convert_checkpoint.py",
            "prepare_gsm8k.py",
            "prepare_math.py",
            "run_full_evaluation_v5.sh",
            "aipc_flywheel/ARCHITECTURE.md",
            "aipc_flywheel/EXPERIMENT-REPORT.md",
            "aipc_flywheel/reward_functions.py",
            "aipc_flywheel/run_flywheel.sh",
        ]
        for rel in expected:
            self.assertTrue((CHAPTER_DIR / rel).is_file(), f"Missing Agent-Lighting/{rel}")

    def test_expected_root_scripts_exist(self) -> None:
        expected = [
            "download_and_prepare_data.py",
            "generate_aipc_new_data.py",
            "generate_style_dpo_data.py",
            "generate_feedback_v1.3.py",
            "generate_feedback_v1.4.py",
            "train_sft_aipc.py",
            "train_grpo_aipc.py",
            "grpo_gpt_judge_pipeline.py",
            "l5_hybrid_pipeline.py",
            "train_dpo_style.py",
            "train_dpo_v1.3.py",
            "train_dpo_v1.4.py",
            "inference_aipc_sft.py",
            "inference_compare.py",
            "compare_v1.2_v1.3.py",
            "compare_v1.3_v1.4.py",
            "convert_checkpoint.py",
        ]
        for name in expected:
            self.assertTrue((PROJECT_ROOT / name).is_file(), f"Missing root script: {name}")


class ScriptSyntaxAndAstTests(unittest.TestCase):
    def test_all_python_scripts_parse_with_ast(self) -> None:
        py_files = sorted(PROJECT_ROOT.rglob("*.py"))
        self.assertGreaterEqual(len(py_files), 32)
        for py_file in py_files:
            source = py_file.read_text(encoding="utf-8")
            try:
                ast.parse(source, filename=str(py_file.relative_to(PROJECT_ROOT)))
            except SyntaxError as exc:
                self.fail(f"SyntaxError in {py_file.relative_to(PROJECT_ROOT)}: {exc}")

    def test_root_training_and_pipeline_ast_definitions(self) -> None:
        l5_tree = ast.parse((PROJECT_ROOT / "l5_hybrid_pipeline.py").read_text(encoding="utf-8"))
        l5_funcs = {n.name for n in ast.walk(l5_tree) if isinstance(n, ast.FunctionDef)}
        self.assertTrue({"rule_reward", "gpt_judge", "hybrid_reward", "gen", "score"} <= l5_funcs)

        grpo_tree = ast.parse((PROJECT_ROOT / "train_grpo_aipc.py").read_text(encoding="utf-8"))
        grpo_funcs = {n.name for n in ast.walk(grpo_tree) if isinstance(n, ast.FunctionDef)}
        self.assertTrue({"load_training_data", "reward_function", "main"} <= grpo_funcs)

        v14_tree = ast.parse((PROJECT_ROOT / "generate_feedback_v1.4.py").read_text(encoding="utf-8"))
        v14_funcs = {n.name for n in ast.walk(v14_tree) if isinstance(n, ast.FunctionDef)}
        self.assertTrue({"has_valid_python", "generate_response"} <= v14_funcs)

    def test_chapter_scripts_ast_definitions(self) -> None:
        math_tree = ast.parse((CHAPTER_DIR / "train_math_agent_vllm.py").read_text(encoding="utf-8"))
        math_funcs = {
            n.name for n in ast.walk(math_tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
        }
        self.assertTrue({"math_agent", "compute_reward", "get_config"} <= math_funcs)

        rew_tree = ast.parse((FLYWHEEL_DIR / "reward_functions.py").read_text(encoding="utf-8"))
        rew_funcs = {n.name for n in ast.walk(rew_tree) if isinstance(n, ast.FunctionDef)}
        self.assertTrue(
            {
                "compute_keyword_coverage",
                "compute_structure_score",
                "compute_hallucination_penalty",
                "compute_length_bonus",
                "compute_aipc_reward",
            }
            <= rew_funcs
        )

    def test_requirements_and_env_specs(self) -> None:
        root_req = (PROJECT_ROOT / "requirements.txt").read_text(encoding="utf-8")
        for pkg in ("torch", "transformers", "trl", "datasets", "accelerate"):
            self.assertIn(pkg, root_req)
        al_req = (CHAPTER_DIR / "requirements.txt").read_text(encoding="utf-8")
        for pkg in ("verl", "vllm", "agentlightning", "ray"):
            self.assertIn(pkg, al_req)


class PureFunctionBehaviorTests(unittest.TestCase):
    def test_l5_hybrid_rule_reward(self) -> None:
        ns = load_ast_definitions(
            PROJECT_ROOT / "l5_hybrid_pipeline.py",
            ["KEYWORDS", "rule_reward"],
        )
        rule_reward = ns["rule_reward"]
        good = (
            "To resolve your VPN connection issue:\n"
            "1. Check your network settings\n"
            "2. Restart the VPN client\n"
            "3. Verify your credentials\n"
            "4. Contact IT support if the issue persists."
        )
        bad = "I don't know."
        good_score = rule_reward(good)
        bad_score = rule_reward(bad)
        self.assertGreaterEqual(good_score, 0.4)
        self.assertLessEqual(good_score, 0.5)
        self.assertEqual(bad_score, 0.0)

    def test_train_grpo_reward_function(self) -> None:
        ns = load_ast_definitions(
            PROJECT_ROOT / "train_grpo_aipc.py",
            ["reward_function"],
        )
        reward_function = ns["reward_function"]
        good = (
            "1. AI PC 集成了专用 NPU（如 Intel Core Ultra 与 Snapdragon X），支持本地推理并降低功耗。\n"
            "2. 可通过 DirectML、ONNX 或 OpenVINO 部署 Copilot 相关离线模型，兼顾低功耗与隐私保护。"
        )
        hallucinated = "需要在数据中心使用 A100 和 H100 GPU集群做云端训练。"
        scores = reward_function([good, hallucinated])
        self.assertEqual(len(scores), 2)
        self.assertGreater(scores[0], scores[1])
        self.assertLessEqual(scores[0], 1.0)
        self.assertGreaterEqual(scores[1], 0.0)

    def test_v14_has_valid_python_ast_validator(self) -> None:
        ns = load_ast_definitions(
            PROJECT_ROOT / "generate_feedback_v1.4.py",
            ["has_valid_python"],
            extra_globals={"ast": ast, "re": re},
        )
        has_valid_python = ns["has_valid_python"]
        valid_text = "Example:\n```python\ndef add(a, b):\n    return a + b\n```\n"
        invalid_text = "Broken:\n```python\ndef add(a, b)\n    return a + b\n```\n"
        plain_text = "Use ONNX Runtime on NPU."
        self.assertEqual(has_valid_python(valid_text), (True, 1))
        self.assertEqual(has_valid_python(invalid_text), (False, 0))
        self.assertEqual(has_valid_python(plain_text), (False, 0))

    def test_agent_lighting_math_compute_reward(self) -> None:
        ns = load_ast_definitions(
            CHAPTER_DIR / "train_math_agent_vllm.py",
            ["compute_reward"],
            extra_globals={"re": re},
        )
        compute_reward = ns["compute_reward"]
        good = (
            "<think>Analyze the given problem: prime factorization of 9 is 3^2. "
            "Apply the method for a perfect cube, calculate 3^3 = 27, and verify 27 / 9 = 3.</think>"
            "<answer>27</answer>"
        )
        wrong = "<think>guess</think><answer>19683</answer>"
        missing_tags = "27"
        r_good = compute_reward(good, "27")
        r_wrong = compute_reward(wrong, "27")
        r_missing = compute_reward(missing_tags, "27")
        self.assertGreater(r_good, 3.0)
        self.assertGreater(r_good, r_missing)
        self.assertLess(r_wrong, 0.5)

    def test_aipc_flywheel_reward_functions_pure(self) -> None:
        from typing import Dict, List, Tuple

        ns = load_ast_definitions(
            FLYWHEEL_DIR / "reward_functions.py",
            [
                "AIPC_KEYWORDS",
                "STRUCTURE_PATTERNS",
                "HALLUCINATION_INDICATORS",
                "compute_keyword_coverage",
                "compute_structure_score",
                "compute_hallucination_penalty",
                "compute_length_bonus",
                "compute_aipc_reward",
            ],
            extra_globals={"re": re, "Dict": Dict, "List": List, "Tuple": Tuple},
        )
        compute_aipc_reward = ns["compute_aipc_reward"]
        good = (
            "# Intel Core Ultra NPU 推理优化\n\n"
            "- 支持 `INT8` / `INT4` 量化与 OpenVINO、DirectML、ONNX Runtime 部署。\n"
            "- 通过本地部署与 KV Cache 缓存降低延迟并保护隐私。\n\n"
            "```python\nimport openvino as ov\ncore = ov.Core()\n```\n"
            + "在 AI PC 上进行边缘推理可以平衡功耗、散热与吞吐量。" * 10
        )
        bad = "NPU 是神经处理单元。"
        hallucinated = "Intel Core Ultra 99999 发布于 2030 年，NPU 性能达到 10000 TOPS，支持 GPT-10。"
        r_good = compute_aipc_reward(good)
        r_bad = compute_aipc_reward(bad)
        r_hal = compute_aipc_reward(hallucinated)
        self.assertGreater(r_good, r_bad)
        self.assertGreater(r_good, r_hal)
        for val in (r_good, r_bad, r_hal):
            self.assertGreaterEqual(val, 0.0)
            self.assertLessEqual(val, 1.0)


class DataAndLogFormatTests(unittest.TestCase):
    def test_sft_jsonl_datasets_schema_and_counts(self) -> None:
        expected = {
            "aipc_sft_train.jsonl": 850,
            "aipc_sft_val.jsonl": 50,
            "sample_sft.jsonl": 850,
        }
        for name, expected_rows in expected.items():
            path = DATA_DIR / name
            self.assertTrue(path.is_file(), f"Missing data/{name}")
            if is_lfs_pointer(path):
                assert_valid_lfs_pointer(self, path)
                continue
            rows = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
            self.assertEqual(len(rows), expected_rows, f"Row count mismatch in data/{name}")
            for idx, line in enumerate(rows[:20], 1):
                obj = json.loads(line)
                self.assertIn("prompt", obj, f"{name}:{idx} missing prompt")
                self.assertIn("completion", obj, f"{name}:{idx} missing completion")
                self.assertIsInstance(obj["prompt"], str)
                self.assertIsInstance(obj["completion"], str)

    def test_dpo_jsonl_datasets_schema_and_counts(self) -> None:
        expected = {
            "aipc_style_dpo.jsonl": 33,
            "aipc_feedback_v1.3.jsonl": 33,
            "aipc_code_feedback_v1.4.jsonl": 34,
            "sample_style_dpo.jsonl": 33,
            "sample_feedback_v1.3.jsonl": 33,
            "sample_code_feedback_v1.4.jsonl": 34,
        }
        for name, expected_rows in expected.items():
            path = DATA_DIR / name
            self.assertTrue(path.is_file(), f"Missing data/{name}")
            if is_lfs_pointer(path):
                assert_valid_lfs_pointer(self, path)
                continue
            rows = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
            self.assertEqual(len(rows), expected_rows, f"Row count mismatch in data/{name}")
            for idx, line in enumerate(rows, 1):
                obj = json.loads(line)
                self.assertIn("prompt", obj, f"{name}:{idx} missing prompt")
                for field in ("chosen", "rejected"):
                    self.assertIn(field, obj, f"{name}:{idx} missing {field}")
                    self.assertIsInstance(obj[field], list)
                    self.assertEqual(len(obj[field]), 2)
                    self.assertEqual(obj[field][0]["role"], "user")
                    self.assertEqual(obj[field][1]["role"], "assistant")

    def test_logs_nonempty_and_key_stages_present(self) -> None:
        expected_markers = {
            "data_download.log": "=== Data preparation complete ===",
            "sft_train_v2.log": "Training complete. Model saved to checkpoints/aipc_sft_v1",
            "full_pipeline.log": "=== ALL TRAINING COMPLETE ===",
            "l5_pipeline.log": "ALL COMPLETE",
            "l5_hybrid.log": "=== L5 PIPELINE COMPLETE ===",
            "inference_compare.log": "AIPC SFT Model Inference Test",
        }
        self.assertGreaterEqual(len(list(LOGS_DIR.glob("*.log"))), 14)
        for name, marker in expected_markers.items():
            path = LOGS_DIR / name
            self.assertTrue(path.is_file(), f"Missing logs/{name}")
            if is_lfs_pointer(path):
                assert_valid_lfs_pointer(self, path)
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            self.assertIn(marker, text, f"Expected marker not found in logs/{name}")

    def test_hybrid_reward_log_statistics(self) -> None:
        path = LOGS_DIR / "l5_hybrid.log"
        if is_lfs_pointer(path):
            assert_valid_lfs_pointer(self, path)
            return
        text = path.read_text(encoding="utf-8", errors="replace")
        entries = re.findall(
            r"'rewards/hybrid_reward/mean':\s*([-\d.]+).*?'frac_reward_zero_std':\s*([-\d.]+)",
            text,
        )
        self.assertEqual(len(entries), 20)
        means = [float(m) for m, _ in entries]
        zeros = [float(z) for _, z in entries]
        self.assertAlmostEqual(means[0], 0.2299, places=3)
        self.assertAlmostEqual(means[-1], 0.2658, places=3)
        self.assertAlmostEqual(max(means), 0.2658, places=3)
        self.assertAlmostEqual(sum(means) / len(means), 0.2191, places=3)
        self.assertEqual(sum(1 for z in zeros if z == 0.0), 18)
        self.assertIn("4.5/10  5.0/10", text)
        self.assertIn("Improvement: +11.1%", text)


class EvidenceParityTests(unittest.TestCase):
    def test_experiment_report_and_log_metrics_present(self) -> None:
        report = (PROJECT_ROOT / "EXPERIMENT-REPORT.md").read_text(encoding="utf-8")
        for token in ("2026-03-13", "850", "2.22", "0.05", "2.8/10", "-12.5%", "5.0/10", "+25%", "0.230", "0.254", "0.266"):
            self.assertIn(token, report, f"Missing token {token} in EXPERIMENT-REPORT.md")

        sft_log_path = LOGS_DIR / "sft_train_v2.log"
        if not is_lfs_pointer(sft_log_path):
            sft_log = sft_log_path.read_text(encoding="utf-8", errors="replace")
            for token in ("2.2245", "0.0537", "867.1941"):
                self.assertIn(token, sft_log)

        r2_log_path = LOGS_DIR / "l5_pipeline.log"
        if not is_lfs_pointer(r2_log_path):
            r2_log = r2_log_path.read_text(encoding="utf-8", errors="replace")
            for token in ("3.2/10", "2.8/10", "-12.5%", "1780s"):
                self.assertIn(token, r2_log)

    def test_agent_lighting_metrics_present(self) -> None:
        al_readme = (CHAPTER_DIR / "README.md").read_text(encoding="utf-8")
        for token in ("81.0%", "84.0%", "+3.0%", "69.0%", "73.0%", "+4.0%", "2.88", "395.9", "0.108"):
            self.assertIn(token, al_readme, f"Missing token {token} in Agent-Lighting/README.md")

        fw_report = (FLYWHEEL_DIR / "EXPERIMENT-REPORT.md").read_text(encoding="utf-8")
        for token in ("2/10 (20%)", "1/10 (10%)", "-0.54", "Phi-3.5-mini-instruct"):
            self.assertIn(token, fw_report, f"Missing token {token} in aipc_flywheel/EXPERIMENT-REPORT.md")

    def test_readme_questions_and_results_counts_match(self) -> None:
        en_text = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
        cn_text = (PROJECT_ROOT / "README-CN.md").read_text(encoding="utf-8")
        en_q = extract_numbered_items(en_text, "Purpose")
        en_r = extract_numbered_items(en_text, "Results")
        cn_q = extract_numbered_items(cn_text, "目的")
        cn_r = extract_numbered_items(cn_text, "实现效果")
        self.assertEqual(len(en_q), 5)
        self.assertEqual(len(en_r), 5)
        self.assertEqual(len(cn_q), 5)
        self.assertEqual(len(cn_r), 5)

    def test_readme_results_numbers_appear_in_project_sources(self) -> None:
        en_text = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
        items = extract_numbered_items(en_text, "Results")
        self.assertEqual(len(items), 5)

        def numbers_in(text: str) -> set[str]:
            text = re.sub(r"\]\([^)]*\)", "]", text)
            text = re.sub(r"https?://\S+", "", text)
            return {
                n.replace(",", "")
                for n in re.findall(r"(?<![\w.#])\d+(?:[.,]\d+)*(?![\w])", text)
                if not re.fullmatch(r"[1-9]", n)
            }

        corpus_parts = []
        for path in PROJECT_ROOT.rglob("*"):
            if not path.is_file():
                continue
            rel = path.relative_to(PROJECT_ROOT).as_posix()
            if rel in ("README.md", "README-CN.md") or rel.startswith("tests/"):
                continue
            if path.suffix.lower() not in {".md", ".log", ".py", ".jsonl", ".txt", ".yml", ".yaml"}:
                continue
            if is_lfs_pointer(path):
                continue
            corpus_parts.append(path.read_text(encoding="utf-8", errors="replace")[:500_000])
        rest = en_text
        for item in items:
            rest = rest.replace(item, "")
        source_nums = numbers_in("\n".join(corpus_parts)) | numbers_in(rest)
        for idx, item in enumerate(items, 1):
            missing = sorted(numbers_in(item) - source_nums)
            self.assertEqual(missing, [], f"Result {idx} has numbers absent from sources: {missing}")


if __name__ == "__main__":
    unittest.main()
