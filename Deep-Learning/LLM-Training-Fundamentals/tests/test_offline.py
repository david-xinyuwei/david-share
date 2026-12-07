"""Offline verification tests for Deep-Learning/LLM-Training-Fundamentals.

Uses Python standard library only (no GPU, Azure account, or network access).
Checks chapter layout, hub-to-chapter evidence parity, WARC sample data and
notebooks, and Python syntax/structure of chapter scripts.
"""

from __future__ import annotations

import ast
import gzip
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent

CHAPTERS = [
    ("Distributed-Training-Parallelism-Guide", "README.md", "README-CN.md"),
    ("DeepEP", "readme.md", "README-CN.md"),
    ("Automatic-Mixed-Precision-in-AI", "readme.md", "README-CN.md"),
    ("Optimizers", "readme.md", "README-CN.md"),
    ("Padding-Free", "readme.md", "README-CN.md"),
    ("Pre-Training-Methods-Explained", "readme.md", "README-CN.md"),
    ("Pretraining-Frameworks-Megatron-Nanotron", "README.MD", "README-CN.md"),
    ("Make-High-Quality-Dataset-From-WARC", "readme.md", "README-CN.md"),
    ("Azure-CycleCloud-for-AI-Training", "README.md", "README-CN.md"),
]


def read_text(rel_path: str) -> str:
    return (ROOT / rel_path).read_text(encoding="utf-8-sig")


class ChapterStructureTests(unittest.TestCase):
    """Verify all 9 chapter folders, bilingual READMEs, and hub docs exist."""

    def test_all_nine_chapters_and_readmes_exist(self) -> None:
        self.assertEqual(len(CHAPTERS), 9)
        for folder, en_name, cn_name in CHAPTERS:
            ch_dir = ROOT / folder
            self.assertTrue(ch_dir.is_dir(), f"Missing chapter folder: {folder}")
            names = {p.name for p in ch_dir.iterdir() if p.is_file()}
            self.assertIn(en_name, names, f"Missing exact EN README {en_name} in {folder}")
            self.assertIn(cn_name, names, f"Missing exact CN README {cn_name} in {folder}")
            self.assertGreater(len(read_text(f"{folder}/{en_name}")), 100)
            self.assertGreater(len(read_text(f"{folder}/{cn_name}")), 100)

    def test_hub_readmes_and_testing_docs_exist(self) -> None:
        for rel in ("README.md", "README_CN.md", "docs/TESTING.md", "docs/TESTING_CN.md"):
            path = ROOT / rel
            self.assertTrue(path.is_file(), f"Missing hub file: {rel}")
            self.assertGreater(len(read_text(rel)), 200)

    def test_hub_readmes_link_every_chapter_folder(self) -> None:
        en_hub = read_text("README.md")
        cn_hub = read_text("README_CN.md")
        for folder, _, _ in CHAPTERS:
            target = f"({folder}/)"
            self.assertIn(target, en_hub, f"README.md does not link {folder}/")
            self.assertIn(target, cn_hub, f"README_CN.md does not link {folder}/")


class EvidenceParityTests(unittest.TestCase):
    """Verify every quantitative claim quoted in the hub README exists in its chapter."""

    def _assert_tokens_in_both(self, chapter_rel: str, tokens: list[str]) -> None:
        ch_text = read_text(chapter_rel)
        hub_en = read_text("README.md")
        hub_cn = read_text("README_CN.md")
        for tok in tokens:
            self.assertIn(tok, ch_text, f"{tok!r} missing from {chapter_rel}")
            self.assertIn(tok, hub_en, f"{tok!r} missing from hub README.md")
            self.assertIn(tok, hub_cn, f"{tok!r} missing from hub README_CN.md")

    def test_chapter1_parallelism_evidence(self) -> None:
        self._assert_tokens_in_both(
            "Distributed-Training-Parallelism-Guide/README.md",
            ["16 bytes", "56%", "66%", "75%", "3P", "188", "16,384", "405B"],
        )

    def test_chapter2_deepep_evidence(self) -> None:
        self._assert_tokens_in_both(
            "DeepEP/readme.md",
            ["190 k", "300 k", "1.58", "1.46 M", "2.33 M", "1.60", "0.78", "0.38", "1.23", "0.45", "39 %", "4 %"],
        )

    def test_chapter3_amp_evidence(self) -> None:
        self._assert_tokens_in_both(
            "Automatic-Mixed-Precision-in-AI/readme.md",
            ["0.4.0", "2024-09-23", "9879/10000", "0.0343", "55 %", "50 %", "32768", "16384"],
        )

    def test_chapter4_optimizers_evidence(self) -> None:
        ch_rel = "Optimizers/readme.md"
        self._assert_tokens_in_both(
            ch_rel,
            ["8.03B", "16.06B", "64.24 GB", "16 GB", "40 GB", "Standard_NC24ads_A100_v4"],
        )
        # Recompute the specifiable optimizer count directly from chapter text.
        ch_text = read_text(ch_rel)
        m = re.search(r"(\['adamw_hf',[^\n]+\])", ch_text)
        self.assertIsNotNone(m, "Optimizer list not found in Optimizers/readme.md")
        opt_list = ast.literal_eval(m.group(1))
        self.assertEqual(len(opt_list), 30)
        self.assertIn("adamw_torch", opt_list)
        self.assertIn("paged_adamw_8bit", opt_list)

    def test_chapter5_padding_free_evidence(self) -> None:
        self._assert_tokens_in_both(
            "Padding-Free/readme.md",
            ["NC40ads_H100_v5", "93.115 GB", "17.074 GB", "120,000", "65,934", "235", "129", "22m41s", "2h46m7s", "5h4m00s", "4h2m20s", "cu_seqlens"],
        )

    def test_chapter6_pretraining_methods_evidence(self) -> None:
        self._assert_tokens_in_both(
            "Pre-Training-Methods-Explained/readme.md",
            ["wikitext-2-raw-v1", "checkpoint-2870", "1.28B", "sample-10BT", "128", "200M", "200B", "Mistral-7B"],
        )

    def test_chapter7_frameworks_evidence(self) -> None:
        self._assert_tokens_in_both(
            "Pretraining-Frameworks-Megatron-Nanotron/README.MD",
            ["345M", "5000", "5.879755E+00", "5.667873E+00", "5.806615E+00", "6.159", "4.94", "12.4K", "5.32", "5.22", "58.7K", "2024-08-31"],
        )

    def test_chapter8_warc_evidence_and_funnel_math(self) -> None:
        self._assert_tokens_in_both(
            "Make-High-Quality-Dataset-From-WARC/readme.md",
            ["CC-MAIN-2023-23", "34019", "33834", "27384", "10884", "8161", "5728", "5548", "180", "3989039", "3943328", "2024-08-14"],
        )
        funnel = [34019, 33834, 27384, 10884, 8161, 5728, 5548]
        for prev, nxt in zip(funnel, funnel[1:]):
            self.assertGreater(prev, nxt)
        self.assertEqual(5728 - 180, 5548)

    def test_chapter9_cyclecloud_evidence(self) -> None:
        self._assert_tokens_in_both(
            "Azure-CycleCloud-for-AI-Training/README.md",
            ["2026-03-11", "72 GPUs", "ND96isr_H200_v5", "141GB", "400Gb/s", "3.2 Tb/s", "4.0.6", "25.05.5", "4.2.9", "8.8+"],
        )


class WarcDataAndNotebooksTests(unittest.TestCase):
    """Validate tracked WARC sample JSONL, LFS/gzip paths file, and notebooks."""

    WARC_DIR = ROOT / "Make-High-Quality-Dataset-From-WARC"

    def test_after_jsonl_schema_and_totals_match_chapter_log(self) -> None:
        lines = [l for l in (self.WARC_DIR / "after.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
        self.assertEqual(len(lines), 4)
        total_chars = 0
        total_tokens = 0
        for line in lines:
            row = json.loads(line)
            self.assertIn("text", row)
            self.assertIn("id", row)
            self.assertIn("metadata", row)
            self.assertTrue(isinstance(row["text"], str) and len(row["text"]) > 0)
            md = row["metadata"]
            self.assertEqual(md.get("dump"), "CC-MAIN-2023-23")
            self.assertEqual(md.get("language"), "en")
            self.assertGreater(md.get("token_count", 0), 0)
            total_chars += len(row["text"])
            total_tokens += md["token_count"]
        # Matches chapter 8 sentence-deduplication output log (doc_len=40103, doc_len_tokens=10228).
        self.assertEqual(total_chars, 40103)
        self.assertEqual(total_tokens, 10228)

    def test_warc_paths_gz_is_gzip_or_lfs_pointer(self) -> None:
        raw = (self.WARC_DIR / "warc.paths.gz").read_bytes()
        if raw.startswith(b"version https://git-lfs.github.com/spec/v1"):
            self.assertIn(b"oid sha256:", raw)
        else:
            with gzip.open(self.WARC_DIR / "warc.paths.gz", "rt", encoding="utf-8") as fh:
                first_line = fh.readline().strip()
            self.assertIn("CC-MAIN-2023-23", first_line)

    def test_warc_notebooks_are_valid_json(self) -> None:
        expected = [
            "corpus-suggestions.ipynb",
            "generate-QA.ipynb",
            "数据清洗步骤-dataclean.ipynb",
        ]
        for nb_name in expected:
            nb_path = self.WARC_DIR / nb_name
            self.assertTrue(nb_path.is_file(), f"Missing notebook: {nb_name}")
            data = json.loads(nb_path.read_text(encoding="utf-8"))
            self.assertIsInstance(data.get("cells"), list)
            self.assertGreater(len(data["cells"]), 0)


class ChapterScriptsSyntaxTests(unittest.TestCase):
    """Parse all chapter .py scripts with ast without importing GPU/cloud dependencies."""

    PY_FILES = [
        "Distributed-Training-Parallelism-Guide/generate_diagrams.py",
        "Make-High-Quality-Dataset-From-WARC/download_warc_file.py",
        "Make-High-Quality-Dataset-From-WARC/process_common_crawl_dump.py",
        "Make-High-Quality-Dataset-From-WARC/minhash_deduplication.py",
    ]

    def test_all_chapter_python_scripts_parse(self) -> None:
        found = sorted(
            str(p.relative_to(ROOT)).replace("\\", "/")
            for p in ROOT.rglob("*.py")
            if not str(p.relative_to(ROOT)).replace("\\", "/").startswith("tests/")
        )
        self.assertEqual(found, sorted(self.PY_FILES))
        for rel in self.PY_FILES:
            tree = ast.parse(read_text(rel), filename=rel)
            self.assertIsInstance(tree, ast.Module)

    def test_generate_diagrams_functions_and_outputs(self) -> None:
        tree = ast.parse(read_text("Distributed-Training-Parallelism-Guide/generate_diagrams.py"))
        fn_names = {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
        expected_fns = {
            "generate_parallelism_overview",
            "generate_zero_stages",
            "generate_tp_vs_zero",
            "generate_3d_parallelism",
        }
        self.assertTrue(expected_fns <= fn_names)
        img_dir = ROOT / "Distributed-Training-Parallelism-Guide/images"
        for png in ("parallelism_overview.png", "zero_stages.png", "tp_vs_zero.png", "3d_parallelism.png"):
            self.assertTrue((img_dir / png).is_file(), f"Missing generated diagram: {png}")

    def test_warc_pipeline_scripts_define_expected_stages(self) -> None:
        proc_src = read_text("Make-High-Quality-Dataset-From-WARC/process_common_crawl_dump.py")
        proc_tree = ast.parse(proc_src)
        proc_names = {node.id for node in ast.walk(proc_tree) if isinstance(node, ast.Name)}
        for stage in ("WarcReader", "URLFilter", "Trafilatura", "LanguageFilter", "GopherRepetitionFilter", "GopherQualityFilter", "JsonlWriter"):
            self.assertIn(stage, proc_names)
        self.assertIn("Argument required: dump name", proc_src)

        mh_src = read_text("Make-High-Quality-Dataset-From-WARC/minhash_deduplication.py")
        mh_tree = ast.parse(mh_src)
        mh_names = {node.id for node in ast.walk(mh_tree) if isinstance(node, ast.Name)}
        for stage in ("MinhashDedupSignature", "MinhashDedupBuckets", "MinhashDedupCluster", "MinhashDedupFilter", "TokensCounter"):
            self.assertIn(stage, mh_names)

        dl_src = read_text("Make-High-Quality-Dataset-From-WARC/download_warc_file.py")
        dl_tree = ast.parse(dl_src)
        dl_fns = {node.name for node in ast.walk(dl_tree) if isinstance(node, ast.FunctionDef)}
        self.assertIn("download_warc_file", dl_fns)
        self.assertIn("CC-MAIN-2023-23", dl_src)


if __name__ == "__main__":
    unittest.main()
