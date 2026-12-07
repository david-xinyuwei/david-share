"""Offline unit tests for Code-of-Book-Edge-AI/Chapter3-Training-and-Deployment.

Uses Python 3 standard library only: no GPU, network, Hugging Face, vLLM,
Unsloth, or Azure calls.
"""

from __future__ import annotations

import ast
import importlib.util
import json
import pathlib
import re
import unittest

CHAPTER_DIR = pathlib.Path(__file__).resolve().parent.parent
SAMPLES_DIR = CHAPTER_DIR / "samples"
PROJECTS_DIR = CHAPTER_DIR / "projects"

EXPECTED_PY_SCRIPTS = (
    "3.1.2_pretraining_vs_finetuning.py",
    "3.2.2_sft_phi4_reasoning.py",
    "3.2.2_grpo_phi4_reasoning.py",
    "3.3.3_lora_config.py",
    "3.3.3_qlora_config.py",
    "3.3.4_merge_lora_adapter.py",
    "3.4.2_multi_lora_vllm_offline.py",
    "3.4.2_multi_lora_openai_client.py",
    "3.6.3_flywheel_sft_train.py",
    "3.6.3_flywheel_grpo_reward_function.py",
    "3.6.3_flywheel_ast_code_validator.py",
    "3.6.3_flywheel_dpo_train.py",
)

EXPECTED_SAMPLES = (
    "3.2.2_grpo_expected_output.txt",
    "3.2.2_grpo_target_format.txt",
    "3.2.2_grpo_test_prompt.txt",
    "3.6.3_dpo_data_sample.json",
    "3.6.3_sft_data_sample.jsonl",
    "3.6.3_sft_training_log.txt",
)


def _extract_functions(script_name: str, func_names: tuple[str, ...], extra_globals: dict | None = None) -> dict:
    """Compile and execute only selected top-level function definitions from a script."""
    source = (CHAPTER_DIR / script_name).read_text(encoding="utf-8")
    tree = ast.parse(source, filename=script_name)
    selected = [
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name in func_names
    ]
    missing = set(func_names) - {node.name for node in selected}
    if missing:
        raise AssertionError(f"Functions {sorted(missing)} not found in {script_name}")
    module = ast.Module(body=selected, type_ignores=[])
    ast.fix_missing_locations(module)
    ns: dict = dict(extra_globals or {})
    exec(compile(module, filename=script_name, mode="exec"), ns)
    return ns


def _load_module(script_name: str):
    """Directly import a self-contained pure-Python script."""
    path = CHAPTER_DIR / script_name
    spec = importlib.util.spec_from_file_location(path.stem.replace(".", "_"), path)
    if spec is None or spec.loader is None:
        raise AssertionError(f"Unable to build import spec for {script_name}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestScriptSyntaxAndConfiguration(unittest.TestCase):
    """AST syntax validation and key configuration checks for all 13 root scripts."""

    def test_all_twelve_python_scripts_parse(self) -> None:
        actual = sorted(p.name for p in CHAPTER_DIR.glob("*.py"))
        self.assertEqual(actual, sorted(EXPECTED_PY_SCRIPTS))
        for name in EXPECTED_PY_SCRIPTS:
            source = (CHAPTER_DIR / name).read_text(encoding="utf-8")
            tree = ast.parse(source, filename=name)
            self.assertIsInstance(tree, ast.Module)

    def test_pretraining_vs_finetuning_script(self) -> None:
        text = (CHAPTER_DIR / "3.1.2_pretraining_vs_finetuning.py").read_text(encoding="utf-8")
        for token in (
            "GPT2Config()",
            "GPT2LMHeadModel(config)",
            'load_dataset("wikitext", "wikitext-2-raw-v1")',
            'attn_implementation="flash_attention_2"',
            "gradient_checkpointing_enable",
            "'use_reentrant': True",
        ):
            self.assertIn(token, text)

    def test_sft_phi4_process_function_and_config(self) -> None:
        ns = _extract_functions("3.2.2_sft_phi4_reasoning.py", ("process",))
        row = {
            "messages": [{"role": "user", "content": "What is 6 * 7?"}],
            "reasoning": "6 times 7 equals 42.",
            "answer": "42",
        }
        out = ns["process"](row)
        self.assertEqual(len(out["messages"]), 2)
        self.assertEqual(out["messages"][1]["role"], "assistant")
        self.assertEqual(
            out["messages"][1]["content"],
            "<think>6 times 7 equals 42.</think>\n\n42",
        )
        self.assertEqual(
            out["text"],
            "user: What is 6 * 7?\nassistant: <think>6 times 7 equals 42.</think>\n\n42",
        )

        text = (CHAPTER_DIR / "3.2.2_sft_phi4_reasoning.py").read_text(encoding="utf-8")
        for token in (
            '"microsoft/phi-4"',
            '"cognitivecomputations/dolphin-r1"',
            "split='train[:30000]'",
            "test_size=0.1",
            "lora_alpha=16",
            "lora_dropout=0.05",
            "r=16",
            'modules_to_save=["lm_head", "embed_tokens"]',
            "per_device_train_batch_size=16",
            "gradient_accumulation_steps=4",
            "learning_rate=1e-5",
            "max_seq_length=1024",
        ):
            self.assertIn(token, text)

    def test_grpo_phi4_reward_functions(self) -> None:
        ns = _extract_functions(
            "3.2.2_grpo_phi4_reasoning.py",
            ("very_loose_format_reward_func", "strict_format_reward_func", "aha_reward_func"),
            extra_globals={"re": re},
        )
        very_loose = ns["very_loose_format_reward_func"]
        strict = ns["strict_format_reward_func"]
        aha = ns["aha_reward_func"]

        full_hit = "<reasoning>\nstep 1\n</reasoning>\n<answer>\n42\n</answer>\n<aha>\nAha! Real answer: 42\n</aha>"
        sample_output = (SAMPLES_DIR / "3.2.2_grpo_expected_output.txt").read_text(encoding="utf-8").strip()
        plain = "Just an unstructured answer."

        completions = [
            [{"content": full_hit}],
            [{"content": sample_output}],
            [{"content": plain}],
        ]
        self.assertEqual(very_loose(completions), [0.5, 0.5, 0.0])
        self.assertEqual(strict(completions), [0.5, 0.5, 0.0])
        # sample_output contains <aha> and </aha> (2 matches), while aha_reward_func requires 3.
        self.assertEqual(aha(completions), [0.5, 0.0, 0.0])

        text = (CHAPTER_DIR / "3.2.2_grpo_phi4_reasoning.py").read_text(encoding="utf-8")
        for token in (
            'model_name = "microsoft/phi-4"',
            "max_seq_length = 1024",
            "lora_rank = 16",
            'split="train[:10000]"',
            "num_generations = 6",
            "max_prompt_length = 256",
            "max_completion_length = 512",
            "max_steps = 250",
            "learning_rate = 1e-6",
        ):
            self.assertIn(token, text)

    def test_lora_qlora_and_merge_scripts(self) -> None:
        lora_text = (CHAPTER_DIR / "3.3.3_lora_config.py").read_text(encoding="utf-8")
        qlora_text = (CHAPTER_DIR / "3.3.3_qlora_config.py").read_text(encoding="utf-8")
        merge_text = (CHAPTER_DIR / "3.3.4_merge_lora_adapter.py").read_text(encoding="utf-8")

        modules = ('"q_proj"', '"k_proj"', '"v_proj"', '"o_proj"', '"gate_proj"', '"up_proj"', '"down_proj"')
        for src in (lora_text, qlora_text):
            self.assertIn("r=128", src)
            self.assertIn("lora_alpha=32", src)
            self.assertIn("lora_dropout=0.0", src)
            self.assertIn('bias="none"', src)
            for mod in modules:
                self.assertIn(mod, src)

        for token in (
            "load_in_4bit=True",
            "bnb_4bit_use_double_quant=True",
            'bnb_4bit_quant_type="nf4"',
            "bnb_4bit_compute_dtype=torch.bfloat16",
            "get_peft_model(model, lora_config)",
        ):
            self.assertIn(token, qlora_text)

        self.assertIn('device_map="auto"', merge_text)
        self.assertIn("torch_dtype=torch.bfloat16", merge_text)
        self.assertIn("model.merge_and_unload()", merge_text)
        self.assertIn('merged_model.save_pretrained("merged_model_path")', merge_text)
        # Ensure typos from the printed text do not appear in executable statements.
        code_only = "\n".join(line for line in merge_text.splitlines() if not line.lstrip().startswith("#"))
        self.assertNotIn("dvice_map", code_only)
        self.assertNotIn("bfloat10", code_only)

    def test_multi_lora_vllm_scripts_and_shell(self) -> None:
        sh_path = CHAPTER_DIR / "3.4.2_vllm_serve_multi_lora.sh"
        self.assertTrue(sh_path.is_file())
        sh_text = sh_path.read_text(encoding="utf-8")
        for token in (
            "vllm serve meta-llama/Meta-Llama-3-8B",
            "--enable-lora",
            "--lora-modules",
            "oasst={oasst_lora_path}",
            "xlam={xlam_lora_path}",
        ):
            self.assertIn(token, sh_text)

        offline_text = (CHAPTER_DIR / "3.4.2_multi_lora_vllm_offline.py").read_text(encoding="utf-8")
        for token in (
            'model="meta-llama/Meta-Llama-3-8B"',
            "enable_lora=True",
            "max_lora_rank=16",
            'LoRARequest("oasst", 1, oasst_lora_path)',
            'LoRARequest("xlam", 2, xlam_lora_path)',
            "temperature=0.7, top_p=0.9, max_tokens=500",
            "temperature=0.0, max_tokens=500",
        ):
            self.assertIn(token, offline_text)

        client_text = (CHAPTER_DIR / "3.4.2_multi_lora_openai_client.py").read_text(encoding="utf-8")
        for token in (
            'base_url="http://localhost:8000/v1"',
            'model="oasst"',
            'model="xlam"',
            "max_tokens=500",
        ):
            self.assertIn(token, client_text)

    def test_flywheel_sft_and_dpo_configs(self) -> None:
        sft_text = (CHAPTER_DIR / "3.6.3_flywheel_sft_train.py").read_text(encoding="utf-8")
        for token in (
            '"microsoft/Phi-3-mini-4k-instruct"',
            'output_dir="./checkpoints/aipc_sft_v1"',
            "num_train_epochs=3",
            "per_device_train_batch_size=4",
            "gradient_accumulation_steps=4",
            "learning_rate=2e-5",
            "warmup_ratio=0.1",
            "logging_steps=50",
        ):
            self.assertIn(token, sft_text)

        dpo_text = (CHAPTER_DIR / "3.6.3_flywheel_dpo_train.py").read_text(encoding="utf-8")
        for token in (
            'output_dir="./checkpoints/aipc_dpo_v1.2"',
            "learning_rate=1e-7",
            "beta=0.1",
            "num_train_epochs=5",
            "per_device_train_batch_size=2",
            "gradient_accumulation_steps=4",
            "logging_steps=10",
        ):
            self.assertIn(token, dpo_text)


class TestFlywheelPureFunctions(unittest.TestCase):
    """Behavior tests for Section 3.6.3 GRPO reward function and AST code validator."""

    def test_grpo_reward_function_direct_import_and_boundaries(self) -> None:
        mod = _load_module("3.6.3_flywheel_grpo_reward_function.py")
        reward_fn = mod.reward_function

        # 6+ keywords (capped at 0.3) + 100..500 chars (0.2) + structure (0.2) + no hallucination (0.3) = 1.0
        ideal = (
            "1. AI PC 配备 NPU，结合 Intel Core Ultra 与 Snapdragon X 平台，"
            "可通过 DirectML、ONNX、OpenVINO 和 Copilot 在本地运行 AIPC 推理任务，兼具低功耗与响应速度。"
        )
        self.assertGreaterEqual(len(ideal), 100)
        self.assertLessEqual(len(ideal), 500)

        # Hallucination word + short (<50) + no keywords + no structure = 0.0
        worst = "请部署到服务器 GPU集群 或数据中心。"
        self.assertLess(len(worst), 50)

        # Case-insensitive 2 keywords (0.1) + medium length 55 (0.1) + no structure (0.0) + no hallucination (0.3) = 0.5
        mid_len = "npu and directml accelerate local inference cleanly." + ("x" * 3)
        self.assertEqual(len(mid_len), 55)

        # Over-length (>800) gets 0.0 length score; 1 keyword (0.05) + structure (0.2) + no hallucination (0.3) = 0.55
        too_long = "1. OpenVINO " + ("a" * 800)
        self.assertGreater(len(too_long), 800)

        scores = reward_fn([ideal, worst, mid_len, too_long])
        self.assertAlmostEqual(scores[0], 1.0, places=6)
        self.assertAlmostEqual(scores[1], 0.0, places=6)
        self.assertAlmostEqual(scores[2], 0.5, places=6)
        self.assertAlmostEqual(scores[3], 0.55, places=6)

        # Keyword score caps at 0.3 even when all 9 keywords appear.
        all_nine = "NPU Intel Core Ultra Snapdragon X AI PC AIPC Copilot DirectML ONNX OpenVINO"
        self.assertAlmostEqual(reward_fn([all_nine])[0], 0.3 + 0.1 + 0.0 + 0.3, places=6)

    def test_ast_code_validator_valid_invalid_and_mixed_blocks(self) -> None:
        ns = _extract_functions(
            "3.6.3_flywheel_ast_code_validator.py",
            ("has_valid_python",),
            extra_globals={"ast": ast, "re": re},
        )
        has_valid_python = ns["has_valid_python"]

        self.assertEqual(has_valid_python("No code block here."), (False, 0))
        self.assertEqual(
            has_valid_python("```python\ndef add(a, b):\n    return a + b\n```"),
            (True, 1),
        )
        self.assertEqual(
            has_valid_python("```python\ndef broken(:\n    pass\n```"),
            (False, 0),
        )
        self.assertEqual(
            has_valid_python(
                "```python\nx = 1 + 2\n```\ntext\n```python\nif True\n    print(x)\n```"
            ),
            (True, 1),
        )
        self.assertEqual(
            has_valid_python(
                "```python\na = 1\n```\n```python\nb = a + 2\n```"
            ),
            (True, 2),
        )

    def test_ast_code_validator_top_level_routing(self) -> None:
        source = (CHAPTER_DIR / "3.6.3_flywheel_ast_code_validator.py").read_text(encoding="utf-8")
        chosen: list[str] = []
        rejected: list[str] = []

        valid_resp = "Example:\n```python\nprint('ok')\n```"
        exec(compile(source, "3.6.3_flywheel_ast_code_validator.py", "exec"), {
            "response": valid_resp,
            "chosen_responses": chosen,
            "rejected_responses": rejected,
        })
        self.assertEqual(chosen, [valid_resp])
        self.assertEqual(rejected, [])

        invalid_resp = "Broken:\n```python\nfor i in range(:\n```"
        exec(compile(source, "3.6.3_flywheel_ast_code_validator.py", "exec"), {
            "response": invalid_resp,
            "chosen_responses": chosen,
            "rejected_responses": rejected,
        })
        self.assertEqual(len(chosen), 1)
        self.assertEqual(rejected, [invalid_resp])


class TestSamplesAndRequirements(unittest.TestCase):
    """Validation of all 6 sample files under samples/ and requirements.txt."""

    def test_samples_inventory_complete(self) -> None:
        actual = sorted(p.name for p in SAMPLES_DIR.iterdir() if p.is_file())
        self.assertEqual(actual, sorted(EXPECTED_SAMPLES))

    def test_grpo_sample_files(self) -> None:
        target_fmt = (SAMPLES_DIR / "3.2.2_grpo_target_format.txt").read_text(encoding="utf-8")
        for tag in ("<reasoning>", "</reasoning>", "<answer>", "</answer>", "<aha>", "</aha>"):
            self.assertIn(tag, target_fmt)

        prompt = (SAMPLES_DIR / "3.2.2_grpo_test_prompt.txt").read_text(encoding="utf-8").strip()
        self.assertIn("10", prompt)
        self.assertIn("pandas", prompt.lower())

        expected_out = (SAMPLES_DIR / "3.2.2_grpo_expected_output.txt").read_text(encoding="utf-8")
        for tag in ("<reasoning>", "</reasoning>", "<answer>", "</answer>", "<aha>", "</aha>"):
            self.assertIn(tag, expected_out)
        for idx in range(1, 11):
            self.assertRegex(expected_out, rf"(?m)^{idx}\.")

    def test_flywheel_sft_jsonl_and_log(self) -> None:
        lines = [
            line for line in (SAMPLES_DIR / "3.6.3_sft_data_sample.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        self.assertEqual(len(lines), 2)
        for line in lines:
            obj = json.loads(line)
            self.assertIn("prompt", obj)
            self.assertIn("completion", obj)
            self.assertTrue(obj["prompt"].strip())
            self.assertTrue(obj["completion"].strip())

        log_text = (SAMPLES_DIR / "3.6.3_sft_training_log.txt").read_text(encoding="utf-8")
        for token in (
            "[Epoch 1/3] Loss: 1.234 | Eval Loss: 1.156",
            "[Epoch 2/3] Loss: 0.876 | Eval Loss: 0.823",
            "[Epoch 3/3] Loss: 0.654 | Eval Loss: 0.612",
            "checkpoints/aipc_sft_v1",
        ):
            self.assertIn(token, log_text)

    def test_flywheel_dpo_sample_json(self) -> None:
        obj = json.loads((SAMPLES_DIR / "3.6.3_dpo_data_sample.json").read_text(encoding="utf-8"))
        self.assertEqual(set(obj.keys()), {"prompt", "chosen", "rejected"})
        for branch in ("chosen", "rejected"):
            self.assertEqual(len(obj[branch]), 2)
            self.assertEqual([m["role"] for m in obj[branch]], ["user", "assistant"])
            self.assertTrue(obj[branch][1]["content"].strip())

    def test_requirements_txt_packages(self) -> None:
        pkgs = [
            line.strip()
            for line in (CHAPTER_DIR / "requirements.txt").read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
        self.assertEqual(
            pkgs,
            [
                "torch",
                "transformers",
                "datasets",
                "peft",
                "trl",
                "bitsandbytes",
                "vllm",
                "unsloth",
                "openai",
                "huggingface_hub",
            ],
        )


class TestProjectSnapshots(unittest.TestCase):
    """Integrity checks for the 4 bundled project snapshots under projects/."""

    def test_four_snapshot_folders_and_readmes(self) -> None:
        expected = {
            "SmolLM-Full-Fine-Tuning": ("readme.md", "README-CN.md"),
            "LLM-RL-Training-and-Reasoning": ("README.md", "README-CN.md"),
            "Multi-LoRA-adapter": ("readme.md", "README-CN.md"),
            "AIPC-Agent-Training": ("README.md", "README-CN.md"),
        }
        actual = sorted(p.name for p in PROJECTS_DIR.iterdir() if p.is_dir())
        self.assertEqual(actual, sorted(expected.keys()))
        for folder, readmes in expected.items():
            for name in readmes:
                path = PROJECTS_DIR / folder / name
                self.assertTrue(path.is_file(), f"Missing {path}")
                self.assertGreater(path.stat().st_size, 0)

        img = PROJECTS_DIR / "SmolLM-Full-Fine-Tuning" / "images" / "wx-f028292c052b.webp"
        self.assertTrue(img.is_file())
        self.assertGreater(img.stat().st_size, 0)

        rl_scripts = PROJECTS_DIR / "LLM-RL-Training-and-Reasoning" / "scripts"
        self.assertTrue((rl_scripts / "run_train.sh").is_file())
        for py_name in ("embedded_grpo_train.py", "embedded_infer.py"):
            source = (rl_scripts / py_name).read_text(encoding="utf-8")
            ast.parse(source, filename=py_name)

    def test_aipc_snapshot_jsonl_datasets_and_report(self) -> None:
        data_dir = PROJECTS_DIR / "AIPC-Agent-Training" / "data"
        expected_counts = {
            "aipc_sft_train.jsonl": (850, {"prompt", "completion"}),
            "aipc_sft_val.jsonl": (50, {"prompt", "completion"}),
            "aipc_style_dpo.jsonl": (33, {"prompt", "chosen", "rejected"}),
            "aipc_feedback_v1.3.jsonl": (33, {"prompt", "chosen", "rejected"}),
            "aipc_code_feedback_v1.4.jsonl": (34, {"prompt", "chosen", "rejected"}),
        }
        dpo_total = 0
        for filename, (count, required_keys) in expected_counts.items():
            lines = [
                line for line in (data_dir / filename).read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            self.assertEqual(len(lines), count, f"Row count mismatch for {filename}")
            for line in lines:
                obj = json.loads(line)
                self.assertTrue(required_keys <= set(obj.keys()), f"Missing keys in {filename}")
            if "dpo" in filename or "feedback" in filename:
                dpo_total += len(lines)
        self.assertEqual(dpo_total, 100)

        report = (PROJECTS_DIR / "AIPC-Agent-Training" / "EXPERIMENT-REPORT.md").read_text(encoding="utf-8")
        for token in (
            "2026-03-13",
            "Standard_NC24ads_A100_v4",
            "meta-llama/Llama-3.2-3B-Instruct",
            "2.8/10",
            "5.0/10",
            "4.0",
            "+25%",
            "~80 min",
        ):
            self.assertIn(token, report)


class TestEvidenceParity(unittest.TestCase):
    """Cross-checks key numbers and test counts in README.md and README-CN.md."""

    def test_readme_numbers_match_source_files(self) -> None:
        en = (CHAPTER_DIR / "README.md").read_text(encoding="utf-8")
        cn = (CHAPTER_DIR / "README-CN.md").read_text(encoding="utf-8")
        required_tokens = (
            "19", "12", "10", "6", "4",
            "49,152", "2048", "252", "4000",
            "30,000", "10,000", "72149", "250",
            "128", "32", "16", "500",
            "850", "50", "33", "34", "100",
            "1.234", "0.654", "2.8", "4.0", "5.0", "25%", "80",
        )
        for token in required_tokens:
            self.assertIn(token, en, f"Missing {token!r} in README.md")
            self.assertIn(token, cn, f"Missing {token!r} in README-CN.md")

    def test_readme_test_count_matches_discovered_suite(self) -> None:
        suite = unittest.defaultTestLoader.discover(str(CHAPTER_DIR / "tests"))
        count = suite.countTestCases()
        self.assertGreater(count, 0)

        for name in ("README.md", "README-CN.md", "docs/TESTING.md", "docs/TESTING_CN.md"):
            text = (CHAPTER_DIR / name).read_text(encoding="utf-8")
            self.assertIn(f"Ran {count} tests", text, f"Expected 'Ran {count} tests' in {name}")


if __name__ == "__main__":
    unittest.main()
