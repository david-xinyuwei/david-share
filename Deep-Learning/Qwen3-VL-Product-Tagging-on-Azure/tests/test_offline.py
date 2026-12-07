#!/usr/bin/env python3
"""Offline unit tests for Deep-Learning/Qwen3-VL-Product-Tagging-on-Azure.

Uses Python standard library only (no GPU, no network, no third-party packages).
Run from the project root:
    python -m unittest discover -s tests -v
"""

from __future__ import annotations

import ast
import base64
import importlib.util
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "scripts"
CONFIGS_DIR = ROOT / "configs"
DATA_DIR = ROOT / "data"
SCHEMAS_DIR = ROOT / "schemas"
IMAGES_DIR = ROOT / "images"
DOCS_DIR = ROOT / "docs"

LFS_PREFIX = "version https://git-lfs.github.com/spec/v1"
LFS_OID_RE = re.compile(r"^oid sha256:[0-9a-f]{64}$")
LFS_SIZE_RE = re.compile(r"^size [1-9][0-9]*$")

# Constructed via concatenation so this test file never triggers validate_public_repo.py.
SENSITIVE_PATTERNS = [
    "cloudapp" + r"\.azure\.com",
    re.escape("ssh" + "pass"),
    re.escape("root" + "@"),
    re.escape("/mnt/" + "g/"),
    re.escape("/mnt/" + "c/"),
    re.escape("Backend-" + "of-david-share"),
    re.escape("AI-" + "Super-Agent"),
    r"sk-[A-Za-z0-9]{20,}",
    r"hf_[A-Za-z0-9]{20,}",
    r"Bearer\s+[A-Za-z0-9_\-.]{20,}",
    re.escape("client_" + "secret"),
    re.escape("refresh_" + "token"),
]


def load_module(script_name: str):
    """Load a stdlib-only script from scripts/ by file path."""
    path = SCRIPTS_DIR / script_name
    spec = importlib.util.spec_from_file_location(f"qwen3vl_script_{path.stem}", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def parse_simple_yaml(text: str) -> dict[str, str]:
    """Parse flat key: value YAML training configs without requiring PyYAML."""
    parsed: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        parsed[key.strip()] = value.strip().strip('"').strip("'")
    return parsed


def is_git_lfs_pointer(text: str) -> bool:
    return text.startswith(LFS_PREFIX)


def validate_lfs_pointer(text: str) -> None:
    lines = [line.strip() for line in text.strip().splitlines() if line.strip()]
    if len(lines) != 3:
        raise AssertionError(f"Expected 3 lines in Git LFS pointer, got {len(lines)}")
    if lines[0] != LFS_PREFIX:
        raise AssertionError(f"Unexpected LFS header: {lines[0]}")
    if not LFS_OID_RE.match(lines[1]):
        raise AssertionError(f"Invalid LFS oid line: {lines[1]}")
    if not LFS_SIZE_RE.match(lines[2]):
        raise AssertionError(f"Invalid LFS size line: {lines[2]}")


def numbers_in(text: str) -> set[str]:
    text = re.sub(r"\]\([^)]*\)", "]", text)
    text = re.sub(r"https?://\S+", "", text)
    return {
        n.replace(",", "")
        for n in re.findall(r"(?<![\w.#])\d+(?:[.,]\d+)*(?![\w])", text)
        if not re.fullmatch(r"[1-9]", n)
    }


class ScriptsSyntaxAndCli(unittest.TestCase):
    """Syntax, shell headers, and public-repo hygiene across scripts and docs."""

    def test_all_python_scripts_parse_with_ast(self) -> None:
        scripts = sorted(SCRIPTS_DIR.glob("*.py"))
        self.assertEqual(len(scripts), 13, f"Expected 13 Python scripts, found {len(scripts)}")
        for script in scripts:
            source = script.read_text(encoding="utf-8")
            tree = ast.parse(source, filename=str(script))
            funcs = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
            self.assertGreater(len(funcs), 0, f"{script.name} defines no top-level functions")

    def test_shell_scripts_exist_and_have_shebang(self) -> None:
        for rel in ("configs/vllm_qwen3vl.example.sh", "scripts/monitor_vllm.sh"):
            path = ROOT / rel
            self.assertTrue(path.is_file(), f"Missing shell script: {rel}")
            first_line = path.read_text(encoding="utf-8").splitlines()[0].strip()
            self.assertTrue(first_line.startswith("#!/"), f"{rel} missing shebang: {first_line!r}")

    def test_no_sensitive_markers_in_repo_text(self) -> None:
        pattern = re.compile("|".join(SENSITIVE_PATTERNS), re.IGNORECASE)
        checked = 0
        for path in ROOT.rglob("*"):
            if path.is_dir() or ".git" in path.parts:
                continue
            if path.suffix.lower() not in {".md", ".py", ".json", ".jsonl", ".yaml", ".yml", ".sh", ".txt"}:
                continue
            checked += 1
            text = path.read_text(encoding="utf-8", errors="ignore")
            match = pattern.search(text)
            self.assertIsNone(
                match,
                f"Sensitive pattern {match.group(0)!r} found in {path.relative_to(ROOT)}" if match else "",
            )
        self.assertGreater(checked, 40)


class ConfigsAndSchemas(unittest.TestCase):
    """Validate YAML training configs, JSON/LFS artifacts, and JSONL sample files."""

    def test_training_yaml_configs_have_required_keys(self) -> None:
        yamls = sorted(CONFIGS_DIR.glob("*.yaml"))
        self.assertEqual(len(yamls), 9, f"Expected 9 YAML configs, found {len(yamls)}")
        required = {
            "model_name_or_path",
            "stage",
            "do_train",
            "finetuning_type",
            "cutoff_len",
            "learning_rate",
            "num_train_epochs",
        }
        for path in yamls:
            cfg = parse_simple_yaml(path.read_text(encoding="utf-8"))
            missing = required - cfg.keys()
            self.assertEqual(missing, set(), f"{path.name} missing keys: {sorted(missing)}")
            self.assertEqual(cfg["stage"], "sft", f"{path.name} stage should be sft")
            self.assertEqual(cfg["do_train"], "true", f"{path.name} do_train should be true")
            self.assertIn(cfg["finetuning_type"], {"lora", "full"}, f"{path.name} unexpected finetuning_type")
            if path.name.startswith("qwen3vl_controlled_"):
                self.assertEqual(cfg.get("freeze_vision_tower"), "true", path.name)
                self.assertEqual(cfg.get("freeze_multi_modal_projector"), "true", path.name)
                self.assertEqual(cfg.get("max_samples"), "200", path.name)

    def test_json_files_valid_json_or_git_lfs_pointer(self) -> None:
        json_files = sorted(
            [SCHEMAS_DIR / "product_tag.schema.json", CONFIGS_DIR / "dataset_info_fashionpedia.json"]
            + list(DATA_DIR.rglob("*.json"))
        )
        self.assertGreaterEqual(len(json_files), 35)
        for path in json_files:
            self.assertTrue(path.is_file(), f"Missing JSON file: {path}")
            text = path.read_text(encoding="utf-8")
            if is_git_lfs_pointer(text):
                validate_lfs_pointer(text)
            else:
                parsed = json.loads(text)
                self.assertIsInstance(parsed, (dict, list), f"{path.name} did not parse to dict/list")

    def test_sample_products_jsonl_and_image_exist(self) -> None:
        sample_path = DATA_DIR / "sample_products.jsonl"
        lines = [line for line in sample_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        self.assertEqual(len(lines), 1)
        record = json.loads(lines[0])
        for key in ("image", "title", "description", "expected"):
            self.assertIn(key, record)
        self.assertTrue((ROOT / record["image"]).is_file(), f"Missing image {record['image']}")
        expected = record["expected"]
        for key in ("category", "colors", "materials", "patterns", "style_tags", "attributes", "confidence"):
            self.assertIn(key, expected)
        self.assertGreaterEqual(expected["confidence"], 0.0)
        self.assertLessEqual(expected["confidence"], 1.0)

    def test_gpt_vs_qwen_example_jsonl_files(self) -> None:
        expected_counts = {
            "gpt-5-mini.examples10.jsonl": 7,
            "gpt-5.4.examples10.jsonl": 8,
            "qwen3vl-t1.examples10.jsonl": 10,
        }
        for filename, expected_rows in expected_counts.items():
            path = DATA_DIR / "gpt-vs-qwen" / filename
            rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
            self.assertEqual(len(rows), expected_rows, f"{filename} row count changed")
            for row in rows:
                self.assertIn("output_text", row)
                self.assertIn("sample_id", row)
                parsed = json.loads(row["output_text"])
                for key in ("category", "detail_tags", "co_garments", "confidence"):
                    self.assertIn(key, parsed, f"{filename} {row['sample_id']} missing {key}")


class EvaluationAndParsingHelpers(unittest.TestCase):
    """Test pure parsing, F1 scoring, data-URL encoding, and latency summarization helpers."""

    def test_evaluate_tagging_parse_prediction(self) -> None:
        mod = load_module("evaluate_tagging.py")
        self.assertEqual(mod.parse_prediction('{"category": "jacket"}'), {"category": "jacket"})
        self.assertEqual(
            mod.parse_prediction('```json\n{"category": "dress", "colors": ["red"]}\n```'),
            {"category": "dress", "colors": ["red"]},
        )
        self.assertEqual(
            mod.parse_prediction('Result: {"category": "shirt"} end'),
            {"category": "shirt"},
        )
        self.assertIsNone(mod.parse_prediction("no json here"))
        self.assertIsNone(mod.parse_prediction(None))

    def test_evaluate_tagging_normalize_and_prf(self) -> None:
        mod = load_module("evaluate_tagging.py")
        self.assertEqual(mod.normalize_list(None), set())
        self.assertEqual(mod.normalize_list(" Navy "), {"navy"})
        self.assertEqual(mod.normalize_list(["Collar", " sleeve ", ""]), {"collar", "sleeve"})
        score = mod.prf({"collar", "sleeve"}, {"sleeve", "pocket"})
        self.assertAlmostEqual(score["precision"], 0.5)
        self.assertAlmostEqual(score["recall"], 0.5)
        self.assertAlmostEqual(score["f1"], 0.5)
        empty = mod.prf(set(), set())
        self.assertEqual(empty, {"precision": 0.0, "recall": 0.0, "f1": 0.0})

    def test_evaluate_predictions_v2_extract_and_prf(self) -> None:
        mod = load_module("evaluate_predictions_v2.py")
        self.assertEqual(
            mod.extract_json('Here: {"category": "top", "detail_tags": ["sleeve"]}'),
            {"category": "top", "detail_tags": ["sleeve"]},
        )
        self.assertIsNone(mod.extract_json(None))
        self.assertIsNone(mod.extract_json("plain text"))
        self.assertEqual(mod.prf(set(), set()), (1.0, 1.0, 1.0))
        self.assertEqual(mod.prf(set(), {"sleeve"}), (0.0, 0.0, 0.0))
        self.assertEqual(mod.prf({"sleeve"}, set()), (0.0, 1.0, 0.0))
        p, r, f = mod.prf({"collar", "sleeve"}, {"collar", "sleeve", "pocket"})
        self.assertAlmostEqual(p, 1.0)
        self.assertAlmostEqual(r, 2.0 / 3.0)
        self.assertAlmostEqual(f, 0.8)

    def test_q0_smoke_data_url_and_extract_json(self) -> None:
        mod = load_module("q0_openai_vlm_smoke.py")
        img = DATA_DIR / "sample_images" / "synthetic_jacket.png"
        url = mod.image_to_data_url(img)
        self.assertTrue(url.startswith("data:image/png;base64,"))
        decoded = base64.b64decode(url.split(",", 1)[1])
        self.assertEqual(decoded, img.read_bytes())
        self.assertEqual(
            mod.extract_json('prefix {"image_observed": true, "category": "jacket"} suffix'),
            {"image_observed": True, "category": "jacket"},
        )
        self.assertIsNone(mod.extract_json("no braces"))

    def test_run_openai_vlm_bench_percentile_and_summarize(self) -> None:
        mod = load_module("run_openai_vlm_bench.py")
        self.assertIsNone(mod.percentile([], 50))
        self.assertEqual(mod.percentile([42.0], 95), 42.0)
        self.assertAlmostEqual(mod.percentile([100.0, 200.0, 300.0, 400.0], 50), 250.0)
        results = [
            {"ok": True, "latency_ms": 200.0, "usage": {"prompt_tokens": 300, "completion_tokens": 40}},
            {"ok": True, "latency_ms": 400.0, "usage": {"prompt_tokens": 320, "completion_tokens": 60}},
            {"ok": False, "latency_ms": 1000.0, "usage": None},
        ]
        summary = mod.summarize(results, total_wall_s=2.0)
        self.assertEqual(summary["requests"], 3)
        self.assertEqual(summary["success"], 2)
        self.assertEqual(summary["errors"], 1)
        self.assertAlmostEqual(summary["request_throughput_rps"], 1.0)
        self.assertAlmostEqual(summary["completion_tokens_per_s"], 50.0)
        self.assertAlmostEqual(summary["latency_ms_p50"], 300.0)

    def test_gpt_vs_qwen_examples_parse_with_v2_evaluator(self) -> None:
        mod = load_module("evaluate_predictions_v2.py")
        total = 0
        for path in sorted((DATA_DIR / "gpt-vs-qwen").glob("*.examples10.jsonl")):
            for line in path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                row = json.loads(line)
                parsed = mod.extract_json(row.get("output_text"))
                self.assertIsNotNone(parsed, f"Failed to extract JSON in {path.name}: {row.get('sample_id')}")
                self.assertIn("category", parsed)
                total += 1
        self.assertEqual(total, 25)


class EvidenceParityAndAssets(unittest.TestCase):
    """Verify README numbers map to docs/RESULTS.md and all local assets exist."""

    def test_readme_result_numbers_exist_in_docs_results(self) -> None:
        readme_text = (ROOT / "README.md").read_text(encoding="utf-8")
        docs_text = (DOCS_DIR / "RESULTS.md").read_text(encoding="utf-8")
        m = re.search(r"^## Results\n(.*?)(?=^## |\Z)", readme_text, re.M | re.S)
        self.assertIsNotNone(m, "README.md missing ## Results section")
        results_body = m.group(1)
        numbered_items = []
        started = False
        for line in results_body.splitlines():
            if re.match(r"^\d+\.\s", line):
                numbered_items.append(line)
                started = True
            elif started and line.strip() and not line.startswith((" ", "\t")):
                break
        self.assertEqual(len(numbered_items), 5, f"Expected 5 numbered results, got {len(numbered_items)}")
        evidence_nums = numbers_in(docs_text)
        for idx, item in enumerate(numbered_items, 1):
            missing = sorted(numbers_in(item) - evidence_nums)
            self.assertEqual(
                missing,
                [],
                f"Result {idx} has numbers not found in docs/RESULTS.md: {missing}",
            )

    def test_bilingual_readme_and_docs_pair_exist(self) -> None:
        for rel in (
            "README.md",
            "README-CN.md",
            "docs/RESULTS.md",
            "docs/RESULTS_CN.md",
            "docs/TESTING.md",
            "docs/TESTING_CN.md",
        ):
            self.assertTrue((ROOT / rel).is_file(), f"Missing required doc: {rel}")
        for cn_doc in ("docs/RESULTS_CN.md", "docs/TESTING_CN.md"):
            text = (ROOT / cn_doc).read_text(encoding="utf-8")
            self.assertIn("../README-CN.md", text, f"{cn_doc} missing link to ../README-CN.md")
            self.assertIn("../README.md", text, f"{cn_doc} missing link to ../README.md")

    def test_images_referenced_by_readme_exist(self) -> None:
        img_pat = re.compile(r"!\[[^\]]*\]\((images/[^)\s]+)\)|<img\s[^>]*src=\"(images/[^\"]+)\"", re.I)
        referenced: set[str] = set()
        for name in ("README.md", "README-CN.md"):
            text = (ROOT / name).read_text(encoding="utf-8")
            for a, b in img_pat.findall(text):
                referenced.add(a or b)
        self.assertGreaterEqual(len(referenced), 4)
        for rel in sorted(referenced):
            path = ROOT / rel
            self.assertTrue(path.is_file(), f"Missing image referenced by README: {rel}")
            header = path.read_bytes()[:8]
            is_png = header.startswith(b"\x89PNG\r\n\x1a\n")
            is_jpg = header.startswith(b"\xff\xd8\xff")
            self.assertTrue(is_png or is_jpg, f"Image {rel} does not have a valid PNG/JPEG header")


if __name__ == "__main__":
    unittest.main()
