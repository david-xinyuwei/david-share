"""Offline standard-library unit tests for Code-of-Book-Edge-AI/Chapter5-Inference-and-Training-Optimization.

Runs with Python 3 standard library only (no GPU, no network, no third-party packages).
Verifies script syntax, isolated snippet and helper logic, JSON configs (including Git LFS
pointer handling), YAML config formatting, memory estimation formulas, project snapshot
records, and README evidence parity.
"""

from __future__ import annotations

import ast
import json
import re
import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DPO_DIR = ROOT / "5.2.4_distributed_dpo"
NOTES_FILE = ROOT / "notes" / "5_memory_estimation_formulas.txt"
SNAPSHOT_DIR = ROOT / "projects" / "LLM-Fine-Tuning-and-Alignment"

EXPECTED_PYTHON_SCRIPTS = [
    ROOT / "5.2.3_peft_lora_rank_stepping.py",
    ROOT / "5.2.3_activation_checkpointing.py",
    DPO_DIR / "deepspeed_dpo.py",
    DPO_DIR / "fsdp_qlora_dpo.py",
]

EXPECTED_LISTING_RELPATHS = [
    "notes/5_memory_estimation_formulas.txt",
    "5.2.3_peft_lora_rank_stepping.py",
    "5.2.3_activation_checkpointing.py",
    "5.2.3_deepspeed_zero3_offload.json",
    "5.2.4_distributed_dpo/deepspeed_config.json",
    "5.2.4_distributed_dpo/deepspeed_dpo.py",
    "5.2.4_distributed_dpo/config_fsdp.yaml",
    "5.2.4_distributed_dpo/fsdp_qlora_dpo.py",
    "5.2.4_distributed_dpo/run.sh",
]

LFS_HEADER = "version https://git-lfs.github.com/spec/v1"


def _read_json_or_lfs(path: Path) -> tuple[str, dict]:
    """Parse a JSON file or validate a Git LFS pointer if the file is not hydrated."""
    text = path.read_text(encoding="utf-8")
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if lines and lines[0] == LFS_HEADER:
        meta: dict[str, str] = {}
        for line in lines[1:]:
            key, _, value = line.partition(" ")
            meta[key] = value.strip()
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", meta.get("oid", "")):
            raise AssertionError(f"Invalid Git LFS oid in {path.name}: {meta.get('oid')}")
        if not meta.get("size", "").isdigit() or int(meta["size"]) <= 0:
            raise AssertionError(f"Invalid Git LFS size in {path.name}: {meta.get('size')}")
        return "lfs", meta
    return "json", json.loads(text)


def _extract_top_level_function(script_path: Path, func_name: str, extra_globals: dict | None = None):
    """Compile and return one top-level function from a script without importing heavy deps."""
    source = script_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(script_path))
    func_node = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == func_name
    )
    mod = ast.Module(body=[func_node], type_ignores=[])
    ast.fix_missing_locations(mod)
    ns: dict = {}
    if extra_globals:
        ns.update(extra_globals)
    exec(compile(mod, str(script_path), "exec"), ns)
    return ns[func_name]


class TestScriptSyntaxAndPureLogic(unittest.TestCase):
    """AST validation and isolated execution of chapter scripts without GPU or network."""

    def test_all_python_scripts_exist_and_parse(self):
        found = sorted(
            p.relative_to(ROOT).as_posix()
            for p in ROOT.rglob("*.py")
            if not p.relative_to(ROOT).as_posix().startswith("tests/")
        )
        expected = sorted(p.relative_to(ROOT).as_posix() for p in EXPECTED_PYTHON_SCRIPTS)
        self.assertEqual(found, expected)
        for path in EXPECTED_PYTHON_SCRIPTS:
            source = path.read_text(encoding="utf-8")
            tree = ast.parse(source, filename=str(path))
            self.assertIsInstance(tree, ast.Module)

        run_sh = (DPO_DIR / "run.sh").read_text(encoding="utf-8")
        non_comment_lines = [
            line.strip()
            for line in run_sh.splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
        self.assertEqual(
            non_comment_lines,
            [
                "deepspeed deepspeed_dpo.py",
                "accelerate launch --config_file config_fsdp.yaml fsdp_qlora_dpo.py",
            ],
        )

    def test_peft_lora_rank_stepping_isolated_execution(self):
        script = ROOT / "5.2.3_peft_lora_rank_stepping.py"
        source = script.read_text(encoding="utf-8")

        created_configs: list[dict] = []
        peft_calls: list[tuple[object, dict]] = []

        class FakeTaskType:
            CAUSAL_LM = "CAUSAL_LM"

        def fake_lora_config(**kwargs):
            created_configs.append(kwargs)
            return kwargs

        def fake_get_peft_model(model, cfg):
            peft_calls.append((model, cfg))
            return {"model": model, "cfg": cfg}

        fake_peft = types.ModuleType("peft")
        fake_peft.LoraConfig = fake_lora_config
        fake_peft.get_peft_model = fake_get_peft_model
        fake_peft.TaskType = FakeTaskType

        saved_peft = sys.modules.get("peft")
        sys.modules["peft"] = fake_peft
        try:
            sentinel_model = object()
            ns = {"model": sentinel_model}
            exec(compile(source, str(script), "exec"), ns)
        finally:
            if saved_peft is None:
                sys.modules.pop("peft", None)
            else:
                sys.modules["peft"] = saved_peft

        self.assertEqual(len(created_configs), 2)
        self.assertEqual([cfg["r"] for cfg in created_configs], [8, 16])
        for cfg in created_configs:
            self.assertEqual(cfg["task_type"], "CAUSAL_LM")
            self.assertFalse(cfg["inference_mode"])
            self.assertEqual(cfg["lora_alpha"], 32)
            self.assertEqual(cfg["target_modules"], ["q_proj", "v_proj"])
        self.assertEqual(len(peft_calls), 2)
        self.assertIs(peft_calls[0][0], sentinel_model)
        self.assertIs(peft_calls[1][0], sentinel_model)

    def test_activation_checkpointing_isolated_execution(self):
        script = ROOT / "5.2.3_activation_checkpointing.py"
        source = script.read_text(encoding="utf-8")
        called: list[bool] = []

        class FakeModel:
            def gradient_checkpointing_enable(self):
                called.append(True)

        ns = {"model": FakeModel()}
        exec(compile(source, str(script), "exec"), ns)
        self.assertEqual(called, [True])

    def test_deepspeed_dpo_ast_and_process_function(self):
        script = DPO_DIR / "deepspeed_dpo.py"
        source = script.read_text(encoding="utf-8")
        for needle in (
            'set_seed(1234)',
            'model_name = "Qwen/Qwen2.5-72B-Instruct"',
            'sft_adapter = "./adapter/"',
            "compute_dtype = torch.bfloat16",
            "attn_implementation = 'flash_attention_2'",
            "bs = 1",
            "gas = 16",
            "mseqlen = 512",
            "lr = 1e-5",
            'output_dir = "./DPO"',
            'tokenizer.pad_token = "<|image_pad|>"',
            "tokenizer.pad_token_id = 151655",
            '"mlabonne/orpo-dpo-mix-40k"',
            "test_size=0.01",
            'bnb_4bit_quant_type="nf4"',
            "bnb_4bit_use_double_quant=True",
            "use_reentrant",
            'adapter_name="DPO"',
            'adapter_name="reference"',
            'optim="adamw_torch"',
            "beta=0.1",
            "max_steps=10",
            'deepspeed="deepspeed_config.json"',
            "trainer.save_model(output_dir)",
        ):
            self.assertIn(needle, source)

        class FakeTokenizer:
            eos_token = "<|im_end|>"

            def apply_chat_template(self, messages, tokenize=False):
                assert tokenize is False
                return "|".join(f"{m['role']}:{m['content']}" for m in messages)

        process_fn = _extract_top_level_function(script, "process", {"tokenizer": FakeTokenizer()})
        row = {
            "chosen": [
                {"role": "user", "content": "Explain KV cache."},
                {"role": "assistant", "content": "It caches keys and values."},
            ],
            "rejected": [
                {"role": "user", "content": "Explain KV cache."},
                {"role": "assistant", "content": "Not sure."},
            ],
        }
        out = process_fn(dict(row))
        self.assertEqual(out["prompt"], "user:Explain KV cache.")
        self.assertEqual(out["chosen"], "assistant:It caches keys and values.<|im_end|>")
        self.assertEqual(out["rejected"], "assistant:Not sure.<|im_end|>")

    def test_fsdp_qlora_dpo_ast_and_process_function(self):
        script = DPO_DIR / "fsdp_qlora_dpo.py"
        source = script.read_text(encoding="utf-8")
        for needle in (
            'set_seed(1234)',
            'sharding_strategy="FULL_SHARD"',
            'backward_prefetch="BACKWARD_PRE"',
            "use_orig_params=True",
            'auto_wrap_policy="TRANSFORMER_BASED_WRAP"',
            'model_name = "Qwen/Qwen2.5-72B-Instruct"',
            'sft_adapter = "./SFT_LoRA/"',
            "compute_dtype = torch.float16",
            "attn_implementation = 'eager'",
            "bs = 1",
            "gas = 1",
            "mseqlen = 32",
            "lr = 1e-6",
            "lora_alpha = 16",
            "lora_dropout = 0.0",
            "lora_r = 4",
            'output_dir = "/workspace/DPO_LoRA"',
            "tokenizer.pad_token_id = 151655",
            '"mlabonne/orpo-dpo-mix-40k"',
            "test_size=0.01",
            'optim="adamw_hf"',
            "bf16=True",
            "fp16=False",
            "max_grad_norm=1.0",
            "processing_class=tokenizer",
        ):
            self.assertIn(needle, source)
        self.assertNotIn("trainer.save_model", source)

        class FakeTokenizer:
            eos_token = "<|im_end|>"

            def apply_chat_template(self, messages, tokenize=False):
                assert tokenize is False
                return "|".join(f"{m['role']}:{m['content']}" for m in messages)

        process_fn = _extract_top_level_function(script, "process", {"tokenizer": FakeTokenizer()})
        row = {
            "chosen": [
                {"role": "user", "content": "What is ZeRO-3?"},
                {"role": "assistant", "content": "It shards parameters, gradients, and optimizer states."},
            ],
            "rejected": [
                {"role": "user", "content": "What is ZeRO-3?"},
                {"role": "assistant", "content": "A tokenizer."},
            ],
        }
        out = process_fn(dict(row))
        self.assertEqual(out["prompt"], "user:What is ZeRO-3?")
        self.assertTrue(out["chosen"].endswith("<|im_end|>"))
        self.assertTrue(out["rejected"].endswith("<|im_end|>"))


class TestConfigsAndFormulas(unittest.TestCase):
    """Validate JSON configs (or Git LFS pointers), YAML syntax, formulas, and requirements."""

    def test_deepspeed_zero3_offload_json(self):
        kind, payload = _read_json_or_lfs(ROOT / "5.2.3_deepspeed_zero3_offload.json")
        self.assertIn(kind, ("json", "lfs"))
        if kind == "json":
            zero = payload["zero_optimization"]
            self.assertEqual(zero["stage"], 3)
            self.assertEqual(zero["offload_param"], {"device": "cpu", "pin_memory": True})
            self.assertEqual(zero["offload_optimizer"], {"device": "cpu", "pin_memory": True})

    def test_distributed_dpo_deepspeed_config_json(self):
        kind, payload = _read_json_or_lfs(DPO_DIR / "deepspeed_config.json")
        self.assertIn(kind, ("json", "lfs"))
        if kind == "json":
            zero = payload["zero_optimization"]
            self.assertEqual(zero["stage"], 3)
            self.assertTrue(zero["overlap_comm"])
            self.assertTrue(zero["contiguous_gradients"])
            self.assertEqual(zero["reduce_bucket_size"], 104857600)
            self.assertEqual(zero["stage3_prefetch_bucket_size"], 104857600)
            self.assertEqual(zero["stage3_param_persistence_threshold"], 1048576)
            self.assertTrue(payload["bf16"]["enabled"])
            self.assertEqual(payload["train_micro_batch_size_per_gpu"], 1)
            self.assertEqual(payload["gradient_accumulation_steps"], 16)
            self.assertEqual(payload["steps_per_print"], 10)
            self.assertFalse(payload["wall_clock_breakdown"])

    def test_config_fsdp_yaml_structure(self):
        text = (DPO_DIR / "config_fsdp.yaml").read_text(encoding="utf-8")
        # Confirm every non-comment key:value line has valid YAML spacing after ":" (book fix: num_processes: 2)
        parsed: dict[str, str] = {}
        for lineno, raw in enumerate(text.splitlines(), 1):
            stripped = raw.split("#", 1)[0].strip()
            if not stripped:
                continue
            self.assertNotIn("num_processes:2", stripped)
            self.assertIn(":", stripped, f"Line {lineno} missing ':'")
            key, _, val = stripped.partition(":")
            if val:
                self.assertTrue(
                    val.startswith(" "),
                    f"Line {lineno} missing space after ':' in {raw!r}",
                )
            parsed[key.strip()] = val.strip()

        self.assertEqual(parsed["compute_environment"], "LOCAL_MACHINE")
        self.assertEqual(parsed["distributed_type"], "FSDP")
        self.assertEqual(parsed["fsdp_auto_wrap_policy"], "TRANSFORMER_BASED_WRAP")
        self.assertEqual(parsed["fsdp_backward_prefetch"], "BACKWARD_PRE")
        self.assertEqual(parsed["fsdp_cpu_ram_efficient_loading"], "true")
        self.assertEqual(parsed["fsdp_sharding_strategy"], "FULL_SHARD")
        self.assertEqual(parsed["fsdp_state_dict_type"], "SHARDED_STATE_DICT")
        self.assertEqual(parsed["fsdp_use_orig_params"], "False")
        self.assertEqual(parsed["mixed_precision"], "fp16")
        self.assertEqual(parsed["num_machines"], "1")
        self.assertEqual(parsed["num_processes"], "2")

    def test_memory_estimation_formulas_and_arithmetic(self):
        text = NOTES_FILE.read_text(encoding="utf-8")
        formula_lines = [line.strip() for line in text.splitlines() if "=" in line]
        self.assertEqual(len(formula_lines), 10)
        self.assertIn("§5.1 激活值内存", text)
        self.assertIn("§5.3 推理显存估算", text)
        for token in (
            "34×序列长度×批大小×隐藏层维度",
            "5 ×注意力头数量 × 序列长度 × 批大小",
            "C_LoRA = L × r × (in_features + out_features)",
            "706亿(70.6B)×2字节(BF16)= 141.2B 字节≈ 122.5GiB",
            "32 ×序列长度 ×批大小 ×模型隐藏维度 +4 ×注意力头数量 ×序列长度× 批大小",
            "2 × L × B × H × S × D × bytes_per_element",
            "参数量 × 位宽 (bit) ÷ 8",
            "参数量 (十亿) × 32 ÷ group_size ÷ 8",
        ):
            self.assertIn(token, text)

        # Arithmetic check on the printed 70.6B BF16 example:
        # 70.6e9 * 2 = 141.2e9 bytes = 131.50 GiB (printed text says ~122.5 GiB).
        bytes_70_6b = 70.6e9 * 2
        gib_70_6b = bytes_70_6b / (1024 ** 3)
        self.assertAlmostEqual(bytes_70_6b, 141.2e9, places=0)
        self.assertAlmostEqual(gib_70_6b, 131.50, places=2)

    def test_requirements_txt_packages(self):
        pkgs = [
            line.strip()
            for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()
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
                "accelerate",
                "deepspeed",
                "flash-attn",
            ],
        )


class TestProjectSnapshotIntegrity(unittest.TestCase):
    """Verify the bundled LLM-Fine-Tuning-and-Alignment snapshot and its Part 5 & Part 8 records."""

    def test_snapshot_files_exist_and_nonempty(self):
        for name in ("README.md", "README-CN.md"):
            path = SNAPSHOT_DIR / name
            self.assertTrue(path.is_file(), f"Missing snapshot file: {path}")
            content = path.read_text(encoding="utf-8")
            self.assertGreater(len(content), 100_000)
            self.assertIn("2026-09", content[:400])
            self.assertIn("Deep-Learning/LLM-Fine-Tuning-and-Alignment", content[:400])

    def test_snapshot_part8_distributed_dpo_records(self):
        text = (SNAPSHOT_DIR / "README.md").read_text(encoding="utf-8")
        for marker in (
            "# Part 8: Large Model DPO Distributed Training (DeepSpeed & FSDP)",
            "8 H100 GPUs (totaling 640 GB of VRAM)",
            "140 GB",
            "280 GB",
            "43.75%",
            "560 GB",
            "80 GB",
            '"base_model_name_or_path": "Qwen/Qwen2.5-72B-Instruct"',
            "842289128",
            "root@h1002gpu:~# deepspeed fsdp+QLoRA_deepspeed.py",
            "'loss': 0.6914",
            "'grad_norm': 3.3615094645372428",
            "'logps/chosen': -536.0",
            "'logps/rejected': -532.0",
            "Num examples = 43,802",
            "Number of trainable parameters = 210,534,400",
            "'loss': 0.6931",
            "'logits/rejected': nan",
            "3.37s/it",
        ):
            self.assertIn(marker, text)

    def test_snapshot_part5_lora_merge_and_galore_records(self):
        text = (SNAPSHOT_DIR / "README.md").read_text(encoding="utf-8")
        for marker in (
            "3.55",
            "3.60",
            "3.88",
            "4.33",
            "7,241,732,096",
            "~22.5 GB",
            "~35 GB (rank=512), ~30 GB (rank=128)",
            "87 GB",
            "0.825400",
            "0.71",
            "weight_decay=0.05",
            "warmup_ratio=0.2",
        ):
            self.assertIn(marker, text)


class TestEvidenceParity(unittest.TestCase):
    """Ensure README.md, README-CN.md, and docs/TESTING*.md match source facts and test count."""

    def test_readme_key_numbers_match_source_files(self):
        en = (ROOT / "README.md").read_text(encoding="utf-8")
        cn = (ROOT / "README-CN.md").read_text(encoding="utf-8")
        required_tokens = [
            "2026-09-18",
            "5.1",
            "5.3",
            "5.2.3",
            "5.2.4",
            "10",
            "34",
            "32",
            "70.6B",
            "141.2B",
            "122.5",
            "131.50",
            "104857600",
            "1048576",
            "151655",
            "512",
            "1234",
            "0.01",
            "0.1",
            "640",
            "140",
            "280",
            "43.75",
            "560",
            "80",
            "842,289,128",
            "0.6914",
            "43,802",
            "210,534,400",
            "0.6931",
            "3.37",
            "3.55",
            "3.60",
            "3.88",
            "4.33",
            "87",
            "0.825400",
            "0.71",
        ]
        for token in required_tokens:
            self.assertIn(token, en, f"{token} missing in README.md")
            self.assertIn(token, cn, f"{token} missing in README-CN.md")

    def test_readme_test_count_matches_discovered_tests(self):
        tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
        discovered = sum(
            1
            for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")
        )
        en = (ROOT / "README.md").read_text(encoding="utf-8")
        cn = (ROOT / "README-CN.md").read_text(encoding="utf-8")
        t_en = (ROOT / "docs" / "TESTING.md").read_text(encoding="utf-8")
        t_cn = (ROOT / "docs" / "TESTING_CN.md").read_text(encoding="utf-8")

        self.assertIn(f"{discovered}%20unittest", en)
        self.assertIn(f"{discovered}%20%E9%A1%B9%20unittest", cn)
        for name, text in (
            ("README.md", en),
            ("README-CN.md", cn),
            ("docs/TESTING.md", t_en),
            ("docs/TESTING_CN.md", t_cn),
        ):
            self.assertIn(f"Ran {discovered} tests", text, f"Test count mismatch in {name}")

    def test_all_book_listing_files_linked_in_both_readmes(self):
        en = (ROOT / "README.md").read_text(encoding="utf-8")
        cn = (ROOT / "README-CN.md").read_text(encoding="utf-8")
        targets = EXPECTED_LISTING_RELPATHS + [
            "requirements.txt",
            "projects/LLM-Fine-Tuning-and-Alignment/",
        ]
        for rel in targets:
            disk_path = ROOT / rel.rstrip("/")
            self.assertTrue(disk_path.exists(), f"Missing path on disk: {rel}")
            self.assertIn(f"]({rel})", en, f"Missing link to {rel} in README.md")
            self.assertIn(f"]({rel})", cn, f"Missing link to {rel} in README-CN.md")


if __name__ == "__main__":
    unittest.main()
