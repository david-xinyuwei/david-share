"""Offline standard-library unit tests for Code-of-Book-Edge-AI/Chapter4-Fine-Tuning.

Runs with Python 3 standard library only (no GPU, no network, no third-party packages).
Verifies script syntax, pure dataset formatting and inference error-guard logic,
notes/ and samples/ assets, project snapshot integrity (including saved notebook
metrics), and README evidence-number parity.
"""

from __future__ import annotations

import ast
import contextlib
import io
import json
import re
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NOTES = ROOT / "notes"
SAMPLES = ROOT / "samples"
PROJECTS = ROOT / "projects"

EXPECTED_SCRIPTS = [
    "4.1.10_lora_config.py",
    "4.1.2_training_arguments_full_example.py",
    "4.1_training_arguments_snippets.py",
    "4.2.7_phi35_dataset_formatting.py",
    "4.3.3_florence2_download_dataset.py",
    "4.3.3_florence2_lora_inference.py",
    "4.3.3_florence2_lora_train.py",
]

EXPECTED_SAMPLES = [
    "4.2.2_first_attempt_data_sample.txt",
    "4.2.4_cot_english_data_sample.txt",
    "4.2.5_random_swapping_augmentation_sample.txt",
    "4.2.7_special_tokens_map_eos_fragment.txt",
    "4.3.3_florence2_adapter_files.txt",
    "4.3.3_florence2_annotations_sample.jsonl",
    "4.3.3_florence2_inference_output.txt",
]

EXPECTED_REQUIREMENTS = [
    "torch",
    "transformers",
    "datasets",
    "peft",
    "pandas",
    "roboflow",
    "supervision",
    "pillow",
    "tqdm",
]


def _extract_function(script_path: Path, func_name: str, extra_globals: dict | None = None):
    """Compile one top-level function from a script without executing top-level imports."""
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


def _extract_literal_assign(script_path: Path, var_name: str):
    """Evaluate a simple constant assignment from a script's AST without importing deps."""
    source = script_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(script_path))
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == var_name:
                    return ast.literal_eval(node.value)
    raise AssertionError(f"Assignment to {var_name!r} not found in {script_path.name}")


def _keyword_literals(call_node: ast.Call) -> dict[str, object]:
    """Return literal keyword arguments from an ast.Call node."""
    out: dict[str, object] = {}
    for kw in call_node.keywords:
        if kw.arg is None:
            continue
        try:
            out[kw.arg] = ast.literal_eval(kw.value)
        except (ValueError, SyntaxError):
            out[kw.arg] = ast.unparse(kw.value)
    return out


class TestScriptSyntaxAndConfigs(unittest.TestCase):
    """AST checks for all 7 Python listings and pure logic isolation tests."""

    def test_all_seven_scripts_exist_and_parse(self):
        found = sorted(p.name for p in ROOT.glob("*.py"))
        self.assertEqual(found, EXPECTED_SCRIPTS)
        for name in EXPECTED_SCRIPTS:
            source = (ROOT / name).read_text(encoding="utf-8")
            tree = ast.parse(source, filename=name)
            self.assertIsInstance(tree, ast.Module)

    def test_section_4_1_training_arguments_and_lora_config(self):
        full_tree = ast.parse(
            (ROOT / "4.1.2_training_arguments_full_example.py").read_text(encoding="utf-8")
        )
        calls = [
            node
            for node in ast.walk(full_tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "TrainingArguments"
        ]
        self.assertEqual(len(calls), 1)
        kwargs = _keyword_literals(calls[0])
        self.assertEqual(len(kwargs), 18)
        self.assertEqual(kwargs["per_device_train_batch_size"], 4)
        self.assertEqual(kwargs["per_device_eval_batch_size"], 4)
        self.assertEqual(kwargs["gradient_accumulation_steps"], 2)
        self.assertEqual(
            kwargs["per_device_train_batch_size"] * kwargs["gradient_accumulation_steps"],
            8,
        )
        self.assertEqual(kwargs["optim"], "adamw_8bit")
        self.assertEqual(kwargs["learning_rate"], 1e-4)
        self.assertEqual(kwargs["logging_steps"], 50)
        self.assertEqual(kwargs["eval_steps"], 50)
        self.assertEqual(kwargs["save_steps"], 100)
        self.assertEqual(kwargs["num_train_epochs"], 3)
        self.assertEqual(kwargs["warmup_ratio"], 0.1)
        self.assertEqual(kwargs["lr_scheduler_type"], "linear")
        self.assertTrue(kwargs["gradient_checkpointing"])

        snippets_tree = ast.parse(
            (ROOT / "4.1_training_arguments_snippets.py").read_text(encoding="utf-8")
        )
        snippet_calls = [
            node
            for node in ast.walk(snippets_tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "TrainingArguments"
        ]
        self.assertEqual(len(snippet_calls), 5)
        merged = {}
        for call in snippet_calls:
            merged.update(_keyword_literals(call))
        self.assertEqual(merged["per_device_train_batch_size"], 8)
        self.assertEqual(merged["warmup_steps"], 500)
        self.assertEqual(merged["eval_steps"], 500)
        self.assertEqual(merged["save_steps"], 500)
        self.assertEqual(merged["save_total_limit"], 3)
        self.assertTrue(merged["bf16"])

        lora_tree = ast.parse((ROOT / "4.1.10_lora_config.py").read_text(encoding="utf-8"))
        lora_calls = [
            node
            for node in ast.walk(lora_tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "LoraConfig"
        ]
        self.assertEqual(len(lora_calls), 1)
        lora_kwargs = _keyword_literals(lora_calls[0])
        self.assertEqual(lora_kwargs["r"], 16)
        self.assertEqual(lora_kwargs["lora_alpha"], 16)
        self.assertEqual(lora_kwargs["bias"], "none")
        self.assertEqual(lora_kwargs["task_type"], "CAUSAL_LM")
        self.assertEqual(
            lora_kwargs["target_modules"],
            ["k_proj", "q_proj", "v_proj", "o_proj", "gate_proj", "down_proj", "up_proj"],
        )

    def test_phi35_dataset_formatting_pure_logic(self):
        script = ROOT / "4.2.7_phi35_dataset_formatting.py"
        source = script.read_text(encoding="utf-8")
        self.assertEqual(_extract_literal_assign(script, "model_name"), "microsoft/Phi-3.5-mini-instruct")
        system_prompt = _extract_literal_assign(script, "system_prompt")
        special_tokens = _extract_literal_assign(script, "special_tokens")
        self.assertTrue(system_prompt.startswith("<|system|>\n"))
        self.assertIn("NEBULA SDK", system_prompt)
        self.assertEqual(
            special_tokens["additional_special_tokens"],
            ["<|system|>", "<|user|>", "<|assistant|>", "<|endoftext|>"],
        )
        self.assertIn("add_eos_token=True", source)
        self.assertIn("tokenizer.padding_side = 'left'", source)

        fake_tokenizer = types.SimpleNamespace(eos_token="<|endoftext|>")
        format_dataset = _extract_function(
            script,
            "format_dataset",
            {"system_prompt": system_prompt, "tokenizer": fake_tokenizer},
        )
        rendered = format_dataset(
            {
                "Question": "How to query user English name?",
                "Answer": "var name = User.Identity.GetCampEnglishName();",
            }
        )
        self.assertIsInstance(rendered, str)
        self.assertTrue(rendered.startswith(system_prompt + "<|user|>\n"))
        self.assertIn("\n<|assistant|>\nvar name = User.Identity.GetCampEnglishName();", rendered)
        self.assertTrue(rendered.endswith("<|endoftext|>\n"))

    def test_florence2_scripts_config_and_missing_image_guard(self):
        dl_src = (ROOT / "4.3.3_florence2_download_dataset.py").read_text(encoding="utf-8")
        self.assertIn('rf.workspace("marcelo-rovai-riila")', dl_src)
        self.assertIn('project("box-versus-wheel-auto-dataset")', dl_src)
        self.assertIn("project.version(5)", dl_src)
        self.assertIn('version.download("florence2-od")', dl_src)

        train_script = ROOT / "4.3.3_florence2_lora_train.py"
        self.assertEqual(_extract_literal_assign(train_script, "EPOCHS"), 30)
        self.assertEqual(_extract_literal_assign(train_script, "LR"), 5e-6)
        train_src = train_script.read_text(encoding="utf-8")
        self.assertIn('peft_model.save_pretrained("/content/florence2-lora")', train_src)

        infer_script = ROOT / "4.3.3_florence2_lora_inference.py"
        self.assertEqual(
            _extract_literal_assign(infer_script, "BASE_MODEL_NAME"),
            "microsoft/Florence-2-base-ft",
        )
        self.assertEqual(_extract_literal_assign(infer_script, "REVISION"), "refs/pr/6")
        self.assertEqual(
            _extract_literal_assign(infer_script, "ADAPTER_PATH"),
            "/content/florence2-lora",
        )
        infer_src = infer_script.read_text(encoding="utf-8")
        self.assertIn('vlm="florence_2"', infer_src)
        self.assertIn("max_new_tokens=1024", infer_src)
        self.assertIn("num_beams=3", infer_src)

        import os as std_os

        run_inference = _extract_function(
            infer_script,
            "run_inference",
            {"os": std_os},
        )
        missing_path = str(ROOT / "does_not_exist_image.png")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            result = run_inference(missing_path)
        self.assertIsNone(result)
        self.assertIn(f"Error: 图像路径不存在 -> {missing_path}", buf.getvalue())


class TestNotesAndSamples(unittest.TestCase):
    """Validate notes/ formulas and all 7 sample files under samples/."""

    def test_notes_training_time_and_batch_size_formulas(self):
        note_path = NOTES / "4.1_training_time_and_batch_size_formulas.txt"
        self.assertTrue(note_path.is_file())
        lines = [l.strip() for l in note_path.read_text(encoding="utf-8").splitlines() if l.strip()]
        self.assertEqual(len(lines), 3)
        self.assertTrue(lines[0].startswith("总训练时间 ="))
        self.assertTrue(lines[1].startswith("全局批大小 ="))
        self.assertEqual(lines[2], "批大小 = 微批次大小 × 梯度累积步数")

    def test_sample_inventory_matches_seven_files(self):
        found = sorted(p.name for p in SAMPLES.iterdir() if p.is_file())
        self.assertEqual(found, sorted(EXPECTED_SAMPLES))
        self.assertEqual(len(found), 7)

    def test_phi35_samples_and_eos_fragment(self):
        first = (SAMPLES / "4.2.2_first_attempt_data_sample.txt").read_text(encoding="utf-8")
        self.assertIn("ABC.SDK", first)
        self.assertIn("范围。上下文", first)

        cot = (SAMPLES / "4.2.4_cot_english_data_sample.txt").read_text(encoding="utf-8")
        self.assertIn("**Step-by-Step Analysis:**", cot)
        self.assertIn("GetCampEnglishName()", cot)

        swap = (SAMPLES / "4.2.5_random_swapping_augmentation_sample.txt").read_text(encoding="utf-8")
        self.assertIn("Random Swapping", swap)
        self.assertIn("public ActionResult Index()", swap)

        eos = (SAMPLES / "4.2.7_special_tokens_map_eos_fragment.txt").read_text(encoding="utf-8")
        self.assertIn('"eos_token"', eos)
        self.assertIn('"<|endoftext|>"', eos)

    def test_florence2_annotations_adapter_and_inference_samples(self):
        ann_lines = [
            line
            for line in (SAMPLES / "4.3.3_florence2_annotations_sample.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
            if line.strip()
        ]
        self.assertEqual(len(ann_lines), 1)
        rec = json.loads(ann_lines[0])
        self.assertEqual(set(rec.keys()), {"image", "prefix", "suffix"})
        self.assertEqual(rec["prefix"], "<OD>")
        self.assertEqual(rec["suffix"].count("wheel<loc_"), 2)
        self.assertEqual(rec["suffix"].count("box<loc_"), 1)

        adapter_txt = (SAMPLES / "4.3.3_florence2_adapter_files.txt").read_text(encoding="utf-8")
        self.assertIn("total 12848", adapter_txt)
        self.assertIn("7747264", adapter_txt)
        self.assertIn("adapter_model.safetensors", adapter_txt)
        self.assertIn("817", adapter_txt)
        self.assertIn("adapter_config.json", adapter_txt)
        file_rows = [l for l in adapter_txt.splitlines() if l.startswith("-rw-")]
        self.assertEqual(len(file_rows), 10)

        infer_txt = (SAMPLES / "4.3.3_florence2_inference_output.txt").read_text(encoding="utf-8")
        self.assertIn("Loading LoRA adapter from: /content/florence2-lora", infer_txt)
        self.assertIn('"<OD>"', infer_txt)
        self.assertIn('"bboxes"', infer_txt)
        self.assertIn("result.jpg", infer_txt)


class TestSnapshotsAndRequirements(unittest.TestCase):
    """Validate requirements.txt and both bundled project snapshots under projects/."""

    def test_requirements_lists_nine_packages(self):
        pkgs = [
            line.strip()
            for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
        self.assertEqual(pkgs, EXPECTED_REQUIREMENTS)
        self.assertEqual(len(pkgs), 9)

    def test_phi_model_family_snapshot_integrity(self):
        snap = PROJECTS / "Phi-Model-Family"
        self.assertTrue((snap / "readme.md").is_file())
        self.assertTrue((snap / "README-CN.md").is_file())
        self.assertTrue((snap / "images" / "wx-c70a2cccdf05.webp").is_file())
        self.assertTrue((snap / "images" / "wx-7e259c30c48f.webp").is_file())
        text = (snap / "readme.md").read_text(encoding="utf-8")
        self.assertIn("Loading model weights took 8.5107 GB", text)
        self.assertIn("Total time: 4.4306 seconds", text)
        self.assertIn("Throughput: 1.58 requests/sec", text)
        self.assertIn("Total tokens: 1152", text)
        self.assertIn("Tokens per second: 260.01 tokens/sec", text)
        self.assertIn("Phi-3.5-MoE-instruct", text)
        self.assertIn("41.9 billion", text)

    def test_florence2_snapshot_and_notebook_metrics(self):
        snap = PROJECTS / "Florence-2"
        for name in (
            "README.MD",
            "README-CN.md",
            "intro.md",
            "train-task.md",
            "requirements.txt",
            "Florence2_LoRA_ObjectDetection.ipynb",
            "Florence_2_Full_Fine_tunning.ipynb",
        ):
            self.assertTrue((snap / name).is_file(), f"Missing {name}")
        self.assertTrue((snap / "images" / "wx-3114cde0f93a.png").is_file())

        lora_nb = json.loads(
            (snap / "Florence2_LoRA_ObjectDetection.ipynb").read_text(encoding="utf-8")
        )
        lora_stream = "\n".join(
            "".join(o.get("text", []))
            for cell in lora_nb["cells"]
            for o in cell.get("outputs", [])
            if o.get("output_type") == "stream"
        )
        self.assertIn("NVIDIA A100 80GB PCIe", lora_stream)
        self.assertIn("Mon Mar 17 14:41:25 UTC 2025", lora_stream)
        self.assertIn(
            "trainable params: 1,929,928 || all params: 272,733,896 || trainable%: 0.7076",
            lora_stream,
        )
        self.assertIn("Average Training Loss: 6.3805049237082985", lora_stream)
        self.assertIn("Average Validation Loss: 4.9282846848169966", lora_stream)
        self.assertIn("Average Validation Loss: 1.8690208594004314", lora_stream)
        self.assertIn("Average Training Loss: 1.4797345303437288", lora_stream)
        self.assertIn("Average Validation Loss: 1.8783089121182759", lora_stream)
        self.assertIn("map50_95: 0.88", lora_stream)
        self.assertIn("map50: 0.95", lora_stream)
        self.assertIn("map75: 0.93", lora_stream)

        full_nb = json.loads(
            (snap / "Florence_2_Full_Fine_tunning.ipynb").read_text(encoding="utf-8")
        )
        full_stream = "\n".join(
            "".join(o.get("text", []))
            for cell in full_nb["cells"]
            for o in cell.get("outputs", [])
            if o.get("output_type") == "stream"
        )
        self.assertIn("NVIDIA H100 NVL", full_stream)
        self.assertIn("Tue Mar 11 09:23:45 2025", full_stream)
        self.assertIn("3947/3947 [2:42:15", full_stream)
        self.assertIn("Average Training Loss: 0.8966494457891071", full_stream)
        self.assertIn("535/535 [11:39", full_stream)
        self.assertIn("0.7105821662417082", full_stream)

        train_task = (snap / "train-task.md").read_text(encoding="utf-8")
        self.assertIn("[Epoch 1] Train Loss: 3.4285", train_task)
        self.assertIn("[Epoch 1] Val Loss: 2.6094", train_task)
        self.assertIn("[Epoch 7] Train Loss: 2.1209", train_task)
        self.assertIn("[Epoch 7] Val Loss: 2.3098", train_task)


class TestEvidenceParity(unittest.TestCase):
    """Ensure key figures and test counts in README.md and README-CN.md match the source files."""

    def test_key_numbers_appear_in_both_readmes(self):
        en = (ROOT / "README.md").read_text(encoding="utf-8")
        cn = (ROOT / "README-CN.md").read_text(encoding="utf-8")
        required_tokens = [
            "15",
            "18",
            "16",
            "500",
            "41.9",
            "52,565",
            "8.51",
            "4.4306",
            "1,152",
            "260.01",
            "1,929,928",
            "272,733,896",
            "0.7076",
            "30",
            "6.3805",
            "1.4797",
            "4.9283",
            "1.8690",
            "1.8783",
            "0.88",
            "0.95",
            "0.93",
            "7,747,264",
            "3,947",
            "0.8966",
            "0.7106",
            "1,974",
            "1.8126",
            "0.7708",
            "3.4285",
            "2.1209",
            "2.6094",
            "2.3098",
        ]
        for token in required_tokens:
            self.assertIn(token, en, f"Missing {token!r} in README.md")
            self.assertIn(token, cn, f"Missing {token!r} in README-CN.md")

    def test_readme_offline_test_count_matches_discovered_suite(self):
        suite = unittest.defaultTestLoader.loadTestsFromModule(
            __import__(__name__)
        )
        discovered = suite.countTestCases()
        self.assertGreaterEqual(discovered, 10)
        for name in ("README.md", "README-CN.md", "docs/TESTING.md", "docs/TESTING_CN.md"):
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertRegex(
                text,
                rf"\b{discovered}\b",
                f"{name} does not mention the {discovered} offline tests",
            )
            self.assertIn(
                f"Ran {discovered} tests",
                text,
                f"{name} does not include 'Ran {discovered} tests'",
            )


if __name__ == "__main__":
    unittest.main()
