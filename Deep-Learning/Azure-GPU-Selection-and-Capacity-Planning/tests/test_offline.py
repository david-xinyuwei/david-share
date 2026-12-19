"""Offline checks for the Azure-GPU-Selection-and-Capacity-Planning topic hub.

Verifies chapter folders, bilingual README pairs, Python script syntax across all
five chapters, and parity between the headline numbers in the hub README and the
underlying chapter files. Uses the Python standard library only.
"""
from __future__ import annotations

import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHAPTERS = [
    ("NC-RTX-Pro-6000V6-BSE-Benchmark", "README.md", "README-CN.md"),
    ("OSS-Model-Capacity-Planning-on-NVIDIA-GPUs", "README.md", "README-CN.md"),
    ("LLM-Memory-Estimation", "readme.md", "README-CN.md"),
    ("Isaac-Sim-Real-Time-Simulation-on-NCv6", "README.md", "README-CN.md"),
    ("Driving-Model-Training-Memory-Bandwidth-and-DDP", "README.md", "README-CN.md"),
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
    def test_chapter1_blackwell_fp8_numbers_match_source(self) -> None:
        src = (ROOT / "NC-RTX-Pro-6000V6-BSE-Benchmark" / "README.md").read_text(encoding="utf-8")
        for token in ("9,860", "16,309", "+65.4%", "12,250", "19,461", "+58.9%", "1,777", "2,235", "+25.8%", "96GB", "94GB"):
            self.assertIn(token, src, f"Chapter 1 missing expected benchmark token {token}")

    def test_chapter2_aiconfigurator_numbers_match_source(self) -> None:
        src = (ROOT / "OSS-Model-Capacity-Planning-on-NVIDIA-GPUs" / "README.md").read_text(encoding="utf-8")
        for token in ("0.11.0", "4.75x", "614b9c8c8725332533616786e2eb049df48935f0", "Qwen3-235B", "Qwen3-32B"):
            self.assertIn(token, src, f"Chapter 2 missing expected capacity token {token}")

    def test_chapter3_memory_estimator_entrypoints_exist(self) -> None:
        ch = ROOT / "LLM-Memory-Estimation"
        src = (ch / "readme.md").read_text(encoding="utf-8")
        for token in ("src/cli_estimator.py", "streamlit>=1.28.0", "FP32", "FP16", "INT8", "INT4"):
            self.assertIn(token, src, f"Chapter 3 missing expected token {token}")
        for rel in ("src/cli_estimator.py", "test_setup.py", "azure.yaml"):
            self.assertTrue((ch / rel).is_file(), f"Chapter 3 missing {rel}")

    def test_chapter4_isaac_sim_numbers_match_source(self) -> None:
        ch = ROOT / "Isaac-Sim-Real-Time-Simulation-on-NCv6"
        src = (ch / "README.md").read_text(encoding="utf-8")
        for token in ("33.3 ms", "37.30 FPS", "4 or 8 GPUs", "Standard_NC144lds_xl_RTXPRO6000BSE_v6", "7.15", "7.70",
                      "0.42", "2.4 steps"):
            self.assertIn(token, src, f"Chapter 4 missing expected token {token}")
        for rel in ("frame_budget.py", "tests/test_frame_budget.py", "evidence/summary.json"):
            self.assertTrue((ch / rel).is_file(), f"Chapter 4 missing {rel}")

    def test_chapter5_driving_numbers_match_source(self) -> None:
        ch = ROOT / "Driving-Model-Training-Memory-Bandwidth-and-DDP"
        src = (ch / "README.md").read_text(encoding="utf-8")
        for token in ("3.2 times", "1.6 times", "100,064,714", "1.6 GB", "about 50 GB", "128", "170", "153", "295",
                      "206", "[20.0, 0.0, -10.0, 0.0]", "[0.0, 10.0, 0.0, -20.0]", "[10.0, 5.0, -5.0, -10.0]"):
            self.assertIn(token, src, f"Chapter 5 missing expected token {token}")
        for rel in ("roofline.py", "tests/test_chapter.py", "evidence/summary.json", "evidence/sources.json",
                    "example/run_all.sh"):
            self.assertTrue((ch / rel).is_file(), f"Chapter 5 missing {rel}")


class ChapterPythonSyntaxTests(unittest.TestCase):
    def test_all_chapter_python_files_parse(self) -> None:
        py_files = [
            p for p in ROOT.rglob("*.py")
            if "__pycache__" not in p.parts and ".venv" not in p.parts
        ]
        self.assertGreaterEqual(len(py_files), 10)
        for p in py_files:
            ast.parse(p.read_text(encoding="utf-8", errors="replace"), filename=str(p))


if __name__ == "__main__":
    unittest.main()
