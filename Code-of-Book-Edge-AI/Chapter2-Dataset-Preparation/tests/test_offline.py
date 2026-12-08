"""Offline standard-library unit tests for Code-of-Book-Edge-AI/Chapter2-Dataset-Preparation.

Runs with Python 3 standard library only (no GPU, no network, no third-party packages).
Verifies script syntax, isolated pure/pipeline logic in a temporary directory, all
sample JSON/JSONL/text assets, project snapshot integrity, and README evidence parity.
"""

from __future__ import annotations

import ast
import contextlib
import io
import json
import os
import re
import sys
import tempfile
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"
PROJECTS = ROOT / "projects"

EXPECTED_SCRIPTS = [
    "2.2.4_eos_token_setup.py",
    "2.3.1_persona_to_prompt.py",
    "2.3.2_generate_questions_vllm.py",
    "2.3.3_generate_answers_vllm.py",
    "2.3.4_export_dataset.py",
    "2.5.2_generate_paired_answers.py",
]

EXPECTED_SAMPLES = [
    "2.2.1_instruction_sample_format.txt",
    "2.2.2_audio_asr_sample.jsonl",
    "2.2.3_custom_multirole_template_sample.txt",
    "2.2.3_llama3_chat_template_sample.txt",
    "2.2.3_prompt_completion_sample.json",
    "2.2.4_with_eos_sample.txt",
    "2.2.4_without_eos_sample.txt",
    "2.3.1_prompt_template.txt",
    "2.3.3_answer_prompt_sample.txt",
    "2.3.3_messages_format_sample.json",
    "2.4_preference_dataset_schema.txt",
    "2.5.2_judge_prompt_leaderboard_en.txt",
    "2.5.2_judge_prompt_sample_zh.txt",
    "2.5.2_preference_record_sample.json",
]


def _extract_function(script_path: Path, func_name: str, extra_globals: dict | None = None):
    """Compile and return one top-level function from a script without importing heavy deps."""
    source = script_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(script_path))
    func_node = next(
        node for node in tree.body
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
    """AST checks and isolated execution of script functions without GPU or network."""

    def test_all_six_scripts_exist_and_parse(self):
        found = sorted(p.name for p in ROOT.glob("*.py"))
        self.assertEqual(found, EXPECTED_SCRIPTS)
        for name in EXPECTED_SCRIPTS:
            source = (ROOT / name).read_text(encoding="utf-8")
            tree = ast.parse(source, filename=name)
            self.assertIsInstance(tree, ast.Module)

    def test_eos_setup_ast_and_format_dataset(self):
        script = ROOT / "2.2.4_eos_token_setup.py"
        source = script.read_text(encoding="utf-8")
        self.assertIn('model_name = "microsoft/Phi-3.5-Mini-instruct"', source)
        self.assertIn("add_eos_token=True", source)
        self.assertIn("use_fast=True", source)
        self.assertIn("trust_remote_code=True", source)

        fake_tokenizer = types.SimpleNamespace(eos_token="<|endoftext|>")
        format_dataset = _extract_function(
            script,
            "format_dataset",
            {"system_prompt": "<|system|>\nYou are helpful.\n", "tokenizer": fake_tokenizer},
        )
        rendered = format_dataset({"Question": "What is 2+2?", "Answer": "4"})
        self.assertIsInstance(rendered, str)
        self.assertEqual(
            rendered,
            "<|system|>\nYou are helpful.\n<|user|>\nWhat is 2+2?\n<|assistant|>\n4<|endoftext|>\n",
        )

    def test_persona_to_prompt_filtering_and_template(self):
        script = ROOT / "2.3.1_persona_to_prompt.py"
        source = script.read_text(encoding="utf-8")
        self.assertIn('"argilla/FinePersonas-v0.1"', source)
        self.assertIn("max_personas = 5000", source)
        self.assertIn('"Education"', source)

        class FakeIterableDataset:
            def __init__(self, rows):
                self._rows = list(rows)

            def filter(self, fn):
                return FakeIterableDataset([r for r in self._rows if fn(r)])

            def __iter__(self):
                return iter(self._rows)

        fake_rows = [
            {"persona": "High school physics teacher", "labels": ["Education", "Science"]},
            {"persona": "Commercial airline pilot", "labels": ["Aviation"]},
            {"persona": "University calculus lecturer", "labels": ["Education"]},
        ]
        fake_datasets = types.ModuleType("datasets")
        fake_datasets.load_dataset = lambda name, split=None, streaming=None: FakeIterableDataset(fake_rows)
        fake_tqdm = types.ModuleType("tqdm")
        fake_tqdm.tqdm = lambda it: it

        saved_datasets = sys.modules.get("datasets")
        saved_tqdm = sys.modules.get("tqdm")
        sys.modules["datasets"] = fake_datasets
        sys.modules["tqdm"] = fake_tqdm
        try:
            ns: dict = {}
            with contextlib.redirect_stdout(io.StringIO()):
                exec(compile(source, str(script), "exec"), ns)
        finally:
            if saved_datasets is None:
                sys.modules.pop("datasets", None)
            else:
                sys.modules["datasets"] = saved_datasets
            if saved_tqdm is None:
                sys.modules.pop("tqdm", None)
            else:
                sys.modules["tqdm"] = saved_tqdm

        self.assertEqual(ns["max_personas"], 5000)
        self.assertEqual(len(ns["questions"]), 2)
        template = (SAMPLES / "2.3.1_prompt_template.txt").read_text(encoding="utf-8").strip().replace("\\n", "\n")
        expected_first = template.format(persona="High school physics teacher")
        self.assertEqual(ns["questions"][0], {"role": "user", "content": expected_first})
        self.assertEqual(ns["questions"][1]["role"], "user")
        self.assertIn("University calculus lecturer", ns["questions"][1]["content"])

    def test_vllm_question_and_answer_pipeline_with_deduplication(self):
        q_script = ROOT / "2.3.2_generate_questions_vllm.py"
        a_script = ROOT / "2.3.3_generate_answers_vllm.py"
        q_source = q_script.read_text(encoding="utf-8")
        a_source = a_script.read_text(encoding="utf-8")

        self.assertIn('model="Qwen/Qwen2.5-7B-Instruct"', q_source)
        self.assertIn("max_model_len=1500", q_source)
        self.assertIn("range(5)", q_source)
        self.assertIn("messages=question_prompts", a_source)
        self.assertNotIn("messages=prompt_messages", a_source)

        class FakeSamplingParams:
            def __init__(self, **kwargs):
                self.kwargs = kwargs

        class FakeLLM:
            def __init__(self, model, max_model_len):
                self.model = model
                self.max_model_len = max_model_len
                self.call_count = 0

            def chat(self, messages, sampling_params, use_tqdm=True):
                self.call_count += 1
                results = []
                for idx, msg in enumerate(messages):
                    content = msg["content"]
                    if content.startswith("Generate a question"):
                        # Emit a duplicate question on passes 2..5 to exercise deduper in 2.3.3
                        q_text = "Explain Newton's second law." if self.call_count <= 2 else f"Question {self.call_count}-{idx}"
                        prompt = f"<|im_start|>user\n{content}<|im_end|>\n<|im_start|>assistant\n"
                    else:
                        q_text = "F equals m times a."
                        prompt = f"<|im_start|>user\n{content}<|im_end|>\n<|im_start|>assistant\n"
                    results.append(
                        types.SimpleNamespace(
                            prompt=prompt,
                            outputs=[types.SimpleNamespace(text=q_text)],
                        )
                    )
                return results

        fake_vllm = types.ModuleType("vllm")
        fake_vllm.LLM = FakeLLM
        fake_vllm.SamplingParams = FakeSamplingParams

        saved_vllm = sys.modules.get("vllm")
        sys.modules["vllm"] = fake_vllm
        try:
            ns = {
                "questions": [
                    {
                        "role": "user",
                        "content": "Generate a question that this persona can answer with expertise:\n\nPhysics teacher",
                    }
                ]
            }
            with contextlib.redirect_stdout(io.StringIO()):
                exec(compile(q_source, str(q_script), "exec"), ns)
            self.assertEqual(len(ns["question_prompts"]), 5)
            self.assertIn("You are this persona: Physics teacher", ns["question_prompts"][0]["content"])

            with contextlib.redirect_stdout(io.StringIO()):
                exec(compile(a_source, str(a_script), "exec"), ns)
            # 5 passes produced 2 identical Q/A pairs (pass 1 and pass 2) + 3 distinct = 4 unique rows
            self.assertEqual(len(ns["generated_dataset"]), 4)
            first = ns["generated_dataset"][0]
            self.assertEqual(first["persona"], "Physics teacher")
            self.assertEqual(first["question"], "Explain Newton's second law.")
            self.assertEqual(first["answer"], "F equals m times a.")
            self.assertEqual(
                first["messages"],
                [
                    {"content": "Explain Newton's second law.", "role": "user"},
                    {"content": "F equals m times a.", "role": "assistant"},
                ],
            )
        finally:
            if saved_vllm is None:
                sys.modules.pop("vllm", None)
            else:
                sys.modules["vllm"] = saved_vllm

    def test_export_dataset_writes_json_and_splits_in_temp_dir(self):
        script = ROOT / "2.3.4_export_dataset.py"
        source = script.read_text(encoding="utf-8")
        self.assertIn("test_size=0.05", source)
        self.assertIn('push_to_hub("my_repo", private=True)', source)

        pushed: list[tuple[str, bool, int, int]] = []

        class FakeSplitDataset:
            def __init__(self, rows):
                self._rows = list(rows)

            def train_test_split(self, test_size):
                n_test = max(1, round(len(self._rows) * test_size))
                return {
                    "train": self._rows[:-n_test],
                    "test": self._rows[-n_test:],
                }

        class FakeDatasetDict(dict):
            def push_to_hub(self, repo, private=False):
                pushed.append((repo, private, len(self["train"]), len(self["test"])))

        def fake_load_dataset(fmt, data_files=None, split=None):
            self.assertEqual(fmt, "json")
            self.assertEqual(split, "train")
            rows = json.loads(Path(data_files["train"]).read_text(encoding="utf-8"))
            return FakeSplitDataset(rows)

        fake_datasets = types.ModuleType("datasets")
        fake_datasets.load_dataset = fake_load_dataset
        fake_datasets.DatasetDict = FakeDatasetDict

        sample_rows = [
            {
                "question": f"Q{i}",
                "answer": f"A{i}",
                "messages": [
                    {"role": "user", "content": f"Q{i}"},
                    {"role": "assistant", "content": f"A{i}"},
                ],
            }
            for i in range(20)
        ]

        saved_datasets = sys.modules.get("datasets")
        sys.modules["datasets"] = fake_datasets
        prev_cwd = os.getcwd()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                try:
                    os.chdir(tmp)
                    ns = {"generated_dataset": sample_rows}
                    exec(compile(source, str(script), "exec"), ns)
                    exported = Path(tmp) / "qa_dataset.json"
                    self.assertTrue(exported.is_file())
                    loaded = json.loads(exported.read_text(encoding="utf-8"))
                    self.assertEqual(len(loaded), 20)
                    self.assertEqual(pushed, [("my_repo", True, 19, 1)])
                finally:
                    os.chdir(prev_cwd)
        finally:
            if saved_datasets is None:
                sys.modules.pop("datasets", None)
            else:
                sys.modules["datasets"] = saved_datasets

    def test_paired_answers_ast_and_extract_generated_text(self):
        script = ROOT / "2.5.2_generate_paired_answers.py"
        source = script.read_text(encoding="utf-8")
        self.assertIn('"fka/awesome-chatgpt-prompts"', source)
        self.assertIn('split="train[:1]"', source)
        self.assertIn('model_a = "Qwen/Qwen2.5-1.5B-Instruct"', source)
        self.assertIn("batch_size = 8", source)
        self.assertIn("top_p=0.8", source)
        self.assertIn("top_p=1.0", source)
        self.assertIn("max_length=1024", source)

        extract_generated_text = _extract_function(script, "extract_generated_text")
        self.assertEqual(extract_generated_text([{"generated_text": "Answer A"}]), "Answer A")
        self.assertEqual(extract_generated_text({"generated_text": "Answer B"}), "Answer B")
        self.assertEqual(extract_generated_text({}), "")
        with self.assertRaises(ValueError) as ctx:
            extract_generated_text(12345)
        self.assertIn("未知的数据结构类型", str(ctx.exception))


class TestSampleFilesAndSchemas(unittest.TestCase):
    """Validate every sample file under samples/."""

    def test_sample_inventory_matches_fourteen_files(self):
        found = sorted(p.name for p in SAMPLES.iterdir() if p.is_file())
        self.assertEqual(found, sorted(EXPECTED_SAMPLES))
        self.assertEqual(len(found), 14)

    def test_audio_asr_jsonl(self):
        lines = [
            line for line in (SAMPLES / "2.2.2_audio_asr_sample.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        self.assertEqual(len(lines), 1)
        record = json.loads(lines[0])
        self.assertEqual(set(record.keys()), {"audio", "text"})
        self.assertTrue(record["audio"].endswith(".wav"))
        self.assertIn("<asr_text>", record["text"])

    def test_prompt_completion_json(self):
        record = json.loads((SAMPLES / "2.2.3_prompt_completion_sample.json").read_text(encoding="utf-8"))
        self.assertEqual(set(record.keys()), {"prompt", "completion"})
        self.assertTrue(record["prompt"].strip())
        self.assertTrue(record["completion"].strip())

    def test_messages_format_json(self):
        messages = json.loads((SAMPLES / "2.3.3_messages_format_sample.json").read_text(encoding="utf-8"))
        self.assertIsInstance(messages, list)
        self.assertEqual(len(messages), 2)
        self.assertEqual([m["role"] for m in messages], ["user", "assistant"])
        for m in messages:
            self.assertEqual(set(m.keys()), {"role", "content"})
            self.assertTrue(m["content"].strip())

    def test_preference_record_json(self):
        record = json.loads((SAMPLES / "2.5.2_preference_record_sample.json").read_text(encoding="utf-8"))
        self.assertEqual(set(record.keys()), {"input", "preferred_output", "non_preferred_output"})
        self.assertEqual(set(record["input"].keys()), {"messages", "tools", "parallel_tool_calls"})
        self.assertIsInstance(record["input"]["messages"], list)
        self.assertIsInstance(record["input"]["tools"], list)
        self.assertIsInstance(record["input"]["parallel_tool_calls"], bool)
        self.assertEqual(record["preferred_output"][0]["role"], "assistant")
        self.assertEqual(record["non_preferred_output"][0]["role"], "assistant")
        self.assertNotEqual(
            record["preferred_output"][0]["content"],
            record["non_preferred_output"][0]["content"],
        )

    def test_text_templates_and_boundary_markers(self):
        inst = (SAMPLES / "2.2.1_instruction_sample_format.txt").read_text(encoding="utf-8")
        for label in ("指令：", "输入：", "回答："):
            self.assertIn(label, inst)

        llama3 = (SAMPLES / "2.2.3_llama3_chat_template_sample.txt").read_text(encoding="utf-8")
        self.assertIn("<|start_header_id|>user<|end_header_id|>", llama3)
        self.assertIn("<|start_header_id|>assistant<|end_header_id|>", llama3)
        self.assertIn("<|eot_id|>", llama3)

        custom = (SAMPLES / "2.2.3_custom_multirole_template_sample.txt").read_text(encoding="utf-8")
        self.assertIn("<|start_header_id|>tech_support<|end_header_id|>", custom)

        without_eos = (SAMPLES / "2.2.4_without_eos_sample.txt").read_text(encoding="utf-8")
        with_eos = (SAMPLES / "2.2.4_with_eos_sample.txt").read_text(encoding="utf-8")
        self.assertNotIn("<|eos|>", without_eos)
        self.assertEqual(with_eos.count("<|eos|>"), 2)

        en_judge = (SAMPLES / "2.5.2_judge_prompt_leaderboard_en.txt").read_text(encoding="utf-8")
        rendered = en_judge.format(prompt="Test prompt", response0="Resp 0", response1="Resp 1")
        self.assertIn('"model_identifier": "0"', rendered)
        self.assertIn('"model_identifier": "1"', rendered)
        self.assertIn("Resp 0", rendered)
        self.assertIn("Resp 1", rendered)

        zh_judge = (SAMPLES / "2.5.2_judge_prompt_sample_zh.txt").read_text(encoding="utf-8")
        self.assertIn("回答A:", zh_judge)
        self.assertIn("回答B：", zh_judge)

        pref_schema = (SAMPLES / "2.4_preference_dataset_schema.txt").read_text(encoding="utf-8")
        for key in ("preferred_output", "non_preferred_output", "parallel_tool_calls"):
            self.assertIn(key, pref_schema)


class TestSnapshotsAndRequirements(unittest.TestCase):
    """Validate requirements.txt and both bundled project snapshots."""

    def test_requirements_lists_six_packages(self):
        pkgs = [
            line.strip()
            for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
        self.assertEqual(pkgs, ["torch", "transformers", "datasets", "vllm", "tqdm", "huggingface_hub"])

    def test_aoai_snapshot_integrity_and_embedded_training_jsonl(self):
        snap = PROJECTS / "4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice"
        readme_en = (snap / "readme.md").read_text(encoding="utf-8")
        readme_cn = (snap / "README-CN.md").read_text(encoding="utf-8")
        self.assertIn("argilla/FinePersonas-v0.1", readme_en)
        self.assertIn("Batch size: 12", readme_en)
        self.assertIn("500 Training data", readme_en)
        self.assertIn("gpt-4o-2", readme_cn)

        imgs = sorted(p.name for p in (snap / "images").iterdir() if p.is_file())
        self.assertEqual(len(imgs), 8)
        for img in imgs:
            self.assertIn(f"images/{img}", readme_en)

        # Parse the embedded AOAI JSONL training example under "### Training data"
        m = re.search(r"### Training data\s+```[\w-]*\s*(\{[^\n]+\})\s*```", readme_en)
        self.assertIsNotNone(m, "Embedded JSONL training sample not found")
        sample = json.loads(m.group(1))
        self.assertEqual(list(sample.keys()), ["messages"])
        self.assertEqual([msg["role"] for msg in sample["messages"]], ["system", "user", "assistant"])

    def test_llm_judgment_snapshot_integrity(self):
        snap = PROJECTS / "LLM-Judgment"
        readme_en = (snap / "readme.md").read_text(encoding="utf-8")
        readme_cn = (snap / "README-CN.md").read_text(encoding="utf-8")
        self.assertIn("HuggingFaceTB/SmolLM-135M-Instruct", readme_en)
        self.assertIn("microsoft/Phi-3.5-mini-instruct", readme_en)
        self.assertIn("fka/awesome-chatgpt-prompts", readme_cn)

        imgs = sorted(p.name for p in (snap / "images").iterdir() if p.is_file())
        self.assertEqual(len(imgs), 2)
        for img in imgs:
            self.assertIn(f"images/{img}", readme_en)


class TestEvidenceParity(unittest.TestCase):
    """Ensure key counts and documented metrics match both root READMEs."""

    def test_readme_numbers_match_sources(self):
        en = (ROOT / "README.md").read_text(encoding="utf-8")
        cn = (ROOT / "README-CN.md").read_text(encoding="utf-8")
        # Numbers grounded in scripts, samples and project snapshots
        required_tokens = [
            "20",
            "14",
            "6",
            "5,000",
            "25,000",
            "1500",
            "0.7",
            "0.95",
            "1024",
            "0.05",
            "0.8",
            "1.0",
            "500",
            "300",
            "100",
            "12",
            "153",
            "151",
            "13",
            "138",
            "8.61",
            "91.39",
        ]
        for token in required_tokens:
            self.assertIn(token, en, f"Token {token!r} missing from README.md")
            self.assertIn(token, cn, f"Token {token!r} missing from README-CN.md")

    def test_readme_test_count_badges_match_discovered_tests(self):
        loader = unittest.TestLoader()
        suite = loader.loadTestsFromModule(sys.modules[__name__])
        total = suite.countTestCases()
        en = (ROOT / "README.md").read_text(encoding="utf-8")
        cn = (ROOT / "README-CN.md").read_text(encoding="utf-8")
        self.assertIn(f"{total}%20unittest", en)
        self.assertIn(f"{total}%20%E9%A1%B9%20unittest", cn)
        self.assertIn(f"Ran {total} tests in", en)
        self.assertIn(f"Ran {total} tests in", cn)


if __name__ == "__main__":
    unittest.main()
