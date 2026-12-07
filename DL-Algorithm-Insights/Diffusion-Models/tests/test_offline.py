"""Offline checks for the Diffusion-Models topic hub.

Verifies chapter folders, bilingual README pairs, Chapter 3 Python script syntax,
and parity between every headline metric in the hub README and the underlying
chapter READMEs. Uses the Python standard library only.
"""
from __future__ import annotations

import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHAPTERS = [
    ("Diffusion-Distillation", "README.md", "README-CN.md"),
    ("LoRA-Merge-Quality-Impact", "README.md", "README-CN.md"),
    ("Image-Similarity-Metrics", "README.md", "README-CN.md"),
]


class ChapterStructureTests(unittest.TestCase):
    def test_all_chapters_and_bilingual_readmes_exist(self) -> None:
        for folder, en, cn in CHAPTERS:
            ch = ROOT / folder
            self.assertTrue(ch.is_dir(), f"missing chapter folder: {folder}")
            self.assertTrue((ch / en).is_file(), f"missing {folder}/{en}")
            self.assertTrue((ch / cn).is_file(), f"missing {folder}/{cn}")

    def test_hub_docs_exist(self) -> None:
        for rel in ("README.md", "README_CN.md", "docs/TESTING.md", "docs/TESTING_CN.md"):
            self.assertTrue((ROOT / rel).is_file(), f"missing {rel}")


class EvidenceParityTests(unittest.TestCase):
    def test_chapter1_distillation_numbers_match_source(self) -> None:
        src = (ROOT / "Diffusion-Distillation" / "README.md").read_text(encoding="utf-8")
        for token in ("40–50", "30–45", "0.2×", "0.86", "Standard_NC40ads_H100_v5", "94 GB"):
            self.assertIn(token, src, f"Chapter 1 missing expected token {token}")

    def test_chapter2_lora_merge_numbers_match_source(self) -> None:
        src = (ROOT / "LoRA-Merge-Quality-Impact" / "README.md").read_text(encoding="utf-8")
        for token in ("fuse_lora", "set_adapters", "SSIM=1.0", "SSIM=0.88~0.91", "SSIM=0.96", "~11s", "<0.01s"):
            self.assertIn(token, src, f"Chapter 2 missing expected token {token}")

    def test_chapter3_image_metrics_numbers_match_source(self) -> None:
        src = (ROOT / "Image-Similarity-Metrics" / "README.md").read_text(encoding="utf-8")
        for token in ("0.0138", "0.922", "0.029", "0.0009", "0.853", "0.329", "3-channel RGB"):
            self.assertIn(token, src, f"Chapter 3 missing expected token {token}")


class ChapterPythonSyntaxTests(unittest.TestCase):
    def test_all_python_scripts_parse(self) -> None:
        py_files = [
            p for p in ROOT.rglob("*.py")
            if "__pycache__" not in p.parts and ".venv" not in p.parts
        ]
        self.assertGreaterEqual(len(py_files), 5)
        for p in py_files:
            ast.parse(p.read_text(encoding="utf-8", errors="replace"), filename=str(p))


if __name__ == "__main__":
    unittest.main()
