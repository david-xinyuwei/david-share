#!/usr/bin/env python3
"""Offline checks for Multimodal-Models/Phi3-vision-Fine-tuning.

Uses the Python standard library only. Requires no GPU, Azure subscription,
network access, or downloaded model weights.
"""

from __future__ import annotations

import ast
import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

CHAPTERS = (
    ("SFT-Phi-4-mm", "readme.md", "README-CN.md"),
    ("Use-Unsloth-to-fine-tune-VLM", "readme.md", "README-CN.md"),
    ("Phi3-vision-Inference-on-Edge", "README.MD", "README-CN.md"),
)

CHAPTER_SCRIPTS = (
    "Phi3-vision-Inference-on-Edge/1phi3v.py",
    "Phi3-vision-Inference-on-Edge/scripts/test_qwen2vl_7b.py",
    "Phi3-vision-Inference-on-Edge/scripts/test_qwen2vl_7b_awq.py",
    "Phi3-vision-Inference-on-Edge/scripts/test_qwen2vl_2b.py",
    "Phi3-vision-Inference-on-Edge/scripts/test_phi4mm.py",
)

NUM_RE = re.compile(r"(?<![\w.#])\d+(?:[.,]\d+)*(?![\w])")
FENCE_RE = re.compile(r"^```([^\n]*)\n(.*?)^```", re.M | re.S)


def _extract_numbered_items(markdown_text: str, heading: str) -> list[str]:
    in_section = False
    items: list[str] = []
    for line in markdown_text.splitlines():
        if line.startswith("## "):
            if line.strip() == f"## {heading}":
                in_section = True
                continue
            if in_section:
                break
        if in_section:
            if re.match(r"^\d+\.\s", line):
                items.append(line)
            elif items and line.strip() and not line.startswith((" ", "\t")):
                break
    return items


def _significant_numbers(text: str) -> set[str]:
    cleaned = re.sub(r"\]\([^)]*\)", "]", text)
    cleaned = re.sub(r"https?://\S+", "", cleaned)
    return {
        n.replace(",", "")
        for n in NUM_RE.findall(cleaned)
        if not re.fullmatch(r"[1-9]", n)
    }


class HubStructure(unittest.TestCase):
    def test_root_and_docs_files_exist_with_exact_readme_case(self) -> None:
        top_names = {p.name for p in ROOT.iterdir()}
        self.assertIn("README.MD", top_names, "Root English README must remain uppercase README.MD")
        self.assertIn("README-CN.md", top_names, "Root Chinese README must remain README-CN.md")

        required_files = (
            "README.MD",
            "README-CN.md",
            "docs/EXPLANATION.md",
            "docs/EXPLANATION_CN.md",
            "docs/TESTING.md",
            "docs/TESTING_CN.md",
        )
        for rel in required_files:
            path = ROOT / rel
            self.assertTrue(path.is_file(), f"Missing required file: {rel}")
            self.assertGreater(path.stat().st_size, 0, f"Empty required file: {rel}")

        expected_images = (
            "1.png",
            "2.png",
            "3.png",
            "4.png",
            "5.png",
            "6.png",
            "7.jpg",
            "7.png",
            "8.png",
            "9.png",
            "10.png",
            "12.png",
            "13.png",
        )
        for img in expected_images:
            self.assertTrue((ROOT / "images" / img).is_file(), f"Missing root image: images/{img}")

    def test_three_chapter_folders_and_readmes_exist(self) -> None:
        self.assertEqual(len(CHAPTERS), 3)
        for folder, en_name, cn_name in CHAPTERS:
            chapter_dir = ROOT / folder
            self.assertTrue(chapter_dir.is_dir(), f"Missing chapter directory: {folder}")
            for filename in (en_name, cn_name):
                path = chapter_dir / filename
                self.assertTrue(path.is_file(), f"Missing chapter README: {folder}/{filename}")
                text = path.read_text(encoding="utf-8", errors="replace").strip()
                self.assertGreater(len(text), 100, f"Chapter README unexpectedly short: {folder}/{filename}")

        self.assertTrue((ROOT / "Phi3-vision-Inference-on-Edge" / "requirements.txt").is_file())
        self.assertTrue((ROOT / "Phi3-vision-Inference-on-Edge" / "Phi3-vision-Inference-on-Edge.ipynb").is_file())

    def test_docs_backlinks_present(self) -> None:
        for rel in ("docs/EXPLANATION.md", "docs/TESTING.md"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            self.assertIn("](../README.MD)", text, f"{rel} must link back to ../README.MD")
        for rel in ("docs/EXPLANATION_CN.md", "docs/TESTING_CN.md"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            self.assertIn("](../README-CN.md)", text, f"{rel} must link back to ../README-CN.md")
            self.assertIn("](../README.MD)", text, f"{rel} must also link back to ../README.MD")


class ChapterScriptsASTAndContracts(unittest.TestCase):
    def test_all_chapter_python_scripts_parse(self) -> None:
        for rel in CHAPTER_SCRIPTS:
            path = ROOT / rel
            self.assertTrue(path.is_file(), f"Missing script: {rel}")
            source = path.read_text(encoding="utf-8")
            tree = ast.parse(source, filename=rel)
            self.assertIsInstance(tree, ast.Module)

    def test_onnx_script_cli_and_error_handling(self) -> None:
        rel = "Phi3-vision-Inference-on-Edge/1phi3v.py"
        source = (ROOT / rel).read_text(encoding="utf-8")
        tree = ast.parse(source, filename=rel)
        func_names = {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
        self.assertIn("run", func_names)
        self.assertIn("_complete", func_names)
        self.assertIn('"-m", "--model_path"', source)
        self.assertIn("required=True", source)
        self.assertIn("raise FileNotFoundError", source)

    def test_passport_ocr_scripts_models_and_determinism(self) -> None:
        expected = (
            ("Phi3-vision-Inference-on-Edge/scripts/test_qwen2vl_7b.py", "Qwen/Qwen2-VL-7B-Instruct", "do_sample=False"),
            ("Phi3-vision-Inference-on-Edge/scripts/test_qwen2vl_7b_awq.py", "Qwen/Qwen2-VL-7B-Instruct-AWQ", "temperature=0"),
            ("Phi3-vision-Inference-on-Edge/scripts/test_qwen2vl_2b.py", "Qwen/Qwen2-VL-2B-Instruct", "do_sample=False"),
            ("Phi3-vision-Inference-on-Edge/scripts/test_phi4mm.py", "microsoft/Phi-4-multimodal-instruct", "do_sample=False"),
        )
        for rel, model_id, deterministic_flag in expected:
            source = (ROOT / rel).read_text(encoding="utf-8")
            self.assertIn(model_id, source, f"{rel} missing expected model id {model_id}")
            self.assertIn(deterministic_flag, source, f"{rel} missing deterministic flag {deterministic_flag}")
            self.assertIn("num_runs: int = 3", source, f"{rel} should default to 3 runs")

    def test_fix_mrz_country_code_helper_from_chapter_readme(self) -> None:
        edge_readme = (ROOT / "Phi3-vision-Inference-on-Edge" / "README.MD").read_text(encoding="utf-8")
        match = re.search(r"```python\s*\n(def fix_mrz_country_code.*?)\n```", edge_readme, re.S)
        self.assertIsNotNone(match, "fix_mrz_country_code block missing in Phi3-vision-Inference-on-Edge/README.MD")
        code = match.group(1)
        ast.parse(code)
        ns: dict[str, object] = {}
        exec(compile(code, "Phi3-vision-Inference-on-Edge/README.MD", "exec"), ns)
        fn = ns["fix_mrz_country_code"]
        assert callable(fn)
        self.assertEqual(fn("USAGUPTA"), "GUPTA")
        self.assertEqual(fn("GUPTA"), "GUPTA")
        self.assertEqual(fn("CHNWEI"), "WEI")
        self.assertEqual(fn("USA"), "USA")


class NotebookAndExplanationCodeIntegrity(unittest.TestCase):
    def test_edge_notebook_valid_json_and_recorded_outputs(self) -> None:
        nb_path = ROOT / "Phi3-vision-Inference-on-Edge" / "Phi3-vision-Inference-on-Edge.ipynb"
        nb = json.loads(nb_path.read_text(encoding="utf-8"))
        self.assertIn("cells", nb)
        self.assertEqual(len(nb["cells"]), 14)

        all_output_text = "\n".join(
            "".join(out.get("text", [])) if isinstance(out.get("text"), list) else str(out.get("text", ""))
            for cell in nb["cells"]
            for out in cell.get("outputs", [])
        )
        for token in ("Wed Jun 26", "v0.5.0.post1", "7.7732 GB", "2.96 seconds"):
            self.assertIn(token, all_output_text, f"Expected recorded output token missing in notebook: {token}")

    def test_explanation_embedded_python_blocks_parse(self) -> None:
        explanation = (ROOT / "docs" / "EXPLANATION.md").read_text(encoding="utf-8")
        blocks = [body for _, body in FENCE_RE.findall(explanation)]
        python_blocks = [b for b in blocks if "import " in b]
        self.assertEqual(len(python_blocks), 3, "Expected 3 Python code blocks (data prep, training, inference)")
        for idx, block in enumerate(python_blocks, 1):
            ast.parse(block, filename=f"docs/EXPLANATION.md#python-block-{idx}")
        joined = "\n".join(python_blocks)
        for marker in (
            "DBQ/Burberry.Product.prices.United.States",
            "microsoft/Phi-3.5-vision-instruct",
            "/root/phi35v-saved_models/best_model",
        ):
            self.assertIn(marker, joined)


class EvidenceNumberParity(unittest.TestCase):
    def test_readme_questions_and_results_counts_match(self) -> None:
        en_text = (ROOT / "README.MD").read_text(encoding="utf-8")
        cn_text = (ROOT / "README-CN.md").read_text(encoding="utf-8")
        self.assertEqual(len(_extract_numbered_items(en_text, "Purpose")), 4)
        self.assertEqual(len(_extract_numbered_items(en_text, "Results")), 4)
        self.assertEqual(len(_extract_numbered_items(cn_text, "目的")), 4)
        self.assertEqual(len(_extract_numbered_items(cn_text, "实现效果")), 4)

    def test_result1_phi35_numbers_in_explanation(self) -> None:
        src = (ROOT / "docs" / "EXPLANATION.md").read_text(encoding="utf-8")
        for literal in ("NC40ads_H100_v5", "94GB", "0.9", "512", "64", "150", "500", "6.5", "$115.00", "DD1503-101"):
            self.assertIn(literal, src, f"Result 1 literal missing in docs/EXPLANATION.md: {literal}")

    def test_result2_phi4_mm_numbers_in_chapter(self) -> None:
        src = (ROOT / "SFT-Phi-4-mm" / "readme.md").read_text(encoding="utf-8")
        for literal in (
            "50000",
            "200",
            "1170",
            "4835.1682",
            "31.023",
            "0.242",
            "0.44810804087891537",
            "5.03",
            "8000",
            "500",
            "8192",
            "0.0669",
            "0.144",
        ):
            self.assertIn(literal, src, f"Result 2 literal missing in SFT-Phi-4-mm/readme.md: {literal}")

    def test_result3_unsloth_numbers_in_chapter(self) -> None:
        src = (ROOT / "Use-Unsloth-to-fine-tune-VLM" / "readme.md").read_text(encoding="utf-8")
        for literal in ("7.62", "8.29", "670", "235", "2000", "768", "1000", "16", "200", "1024", "10"):
            self.assertIn(literal, src, f"Result 3 literal missing in Use-Unsloth-to-fine-tune-VLM/readme.md: {literal}")

    def test_result4_edge_inference_numbers_and_summary_parity(self) -> None:
        edge_src = (ROOT / "Phi3-vision-Inference-on-Edge" / "README.MD").read_text(encoding="utf-8")
        for literal in (
            "17",
            "6G",
            "13",
            "12 GB",
            "2.96",
            "22GB",
            "8.5",
            "11GB",
            "15.49GB",
            "32.94s",
            "13/13 (100%)",
            "6.49GB",
            "1.27s",
            "6.36s",
            "11.34s",
            "11/13 (85%)",
            "26x",
            "58%",
        ):
            self.assertIn(literal, edge_src, f"Result 4 literal missing in Phi3-vision-Inference-on-Edge/README.MD: {literal}")

        en_text = (ROOT / "README.MD").read_text(encoding="utf-8")
        result_items = _extract_numbered_items(en_text, "Results")
        source_corpus = "\n".join(
            (ROOT / rel).read_text(encoding="utf-8", errors="replace")
            for rel in (
                "docs/EXPLANATION.md",
                "SFT-Phi-4-mm/readme.md",
                "Use-Unsloth-to-fine-tune-VLM/readme.md",
                "Phi3-vision-Inference-on-Edge/README.MD",
                "Phi3-vision-Inference-on-Edge/Phi3-vision-Inference-on-Edge.ipynb",
            )
        )
        source_nums = {
            n.replace(",", "")
            for n in re.findall(r"(?<!\d)\d+(?:[.,]\d+)*(?!\d)", source_corpus)
        }
        for idx, item in enumerate(result_items, 1):
            missing = sorted(_significant_numbers(item) - source_nums)
            self.assertEqual(missing, [], f"Result {idx} numbers missing in source docs/chapters: {missing}")


if __name__ == "__main__":
    unittest.main()
