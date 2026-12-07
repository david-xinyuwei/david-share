"""Offline verification tests for Deep-Learning/LLM-Fine-Tuning-and-Alignment.

Uses Python standard library only (no GPU, Azure account, or network access).
Checks hub docs, all 10 merged chapter folders and READMEs, Python script ASTs,
chapter JSONL/CSV data files, and headline-number parity between the hub README
and its source files (docs/EXPLANATION.md and the 10 chapters).
"""

from __future__ import annotations

import ast
import csv
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent

CHAPTERS = [
    ("4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice", "readme.md", "README-CN.md"),
    ("DenseMixer-Better-MoE-Fine-Tuning", "readme.md", "README-CN.md"),
    ("EXAONE-Multi-LoRA-on-Azure", "README.md", "README-CN.md"),
    ("Fine-Tuning-Sentence-Embeddings", "readme.md", "README-CN.md"),
    ("Fine-Tuning-Tools-Axolotl-LLaMA-Factory", "README.MD", "README-CN.md"),
    ("GGUF-LoRA", "readme.md", "README-CN.md"),
    ("Knowledge-Distillation", "readme.md", "README-CN.md"),
    ("Multi-LoRA-adapter", "readme.md", "README-CN.md"),
    ("SmolLM-Full-Fine-Tuning", "readme.md", "README-CN.md"),
    ("Unsloth-Full-SFT", "readme.md", "README-CN.md"),
]

PYTHON_SCRIPTS = [
    "EXAONE-Multi-LoRA-on-Azure/scripts/benchmark_multi_lora.py",
    "EXAONE-Multi-LoRA-on-Azure/scripts/create_lora_adapters.py",
    "EXAONE-Multi-LoRA-on-Azure/scripts/generate_training_data.py",
    "EXAONE-Multi-LoRA-on-Azure/scripts/test_multi_lora.py",
    "EXAONE-Multi-LoRA-on-Azure/scripts/train_lora_sft.py",
    "Fine-Tuning-Sentence-Embeddings/0_build_corpus.py",
    "Fine-Tuning-Sentence-Embeddings/1_train_embedding.py",
    "Fine-Tuning-Sentence-Embeddings/2_eval_retrieval.py",
    "Fine-Tuning-Sentence-Embeddings/3-rag_batch_eval.py",
]

EXAONE_DATA_FILES = [
    "EXAONE-Multi-LoRA-on-Azure/data/code_assistant_train.jsonl",
    "EXAONE-Multi-LoRA-on-Azure/data/customer_support_train.jsonl",
    "EXAONE-Multi-LoRA-on-Azure/data/legal_korean_train.jsonl",
    "EXAONE-Multi-LoRA-on-Azure/data/medical_qa_train.jsonl",
]


def read_text(rel_path: str) -> str:
    return (ROOT / rel_path).read_text(encoding="utf-8-sig")


def extract_numbers(text: str) -> set[str]:
    text = re.sub(r"\]\([^)]*\)", "]", text)
    text = re.sub(r"https?://\S+", "", text)
    return {
        n.replace(",", "")
        for n in re.findall(r"(?<![\w.#])\d+(?:[.,]\d+)*(?![\w])", text)
        if not re.fullmatch(r"[1-9]", n)
    }


class HubAndChapterStructureTests(unittest.TestCase):
    """Verify hub READMEs, docs pairs, and all 10 merged chapter folders."""

    def test_all_ten_chapters_and_bilingual_readmes_exist(self) -> None:
        self.assertEqual(len(CHAPTERS), 10)
        for folder, en_name, cn_name in CHAPTERS:
            ch_dir = ROOT / folder
            self.assertTrue(ch_dir.is_dir(), f"Missing chapter folder: {folder}")
            names = {p.name for p in ch_dir.iterdir() if p.is_file()}
            self.assertIn(en_name, names, f"Missing exact EN README {en_name} in {folder}")
            self.assertIn(cn_name, names, f"Missing exact CN README {cn_name} in {folder}")
            self.assertGreater(len(read_text(f"{folder}/{en_name}")), 100)
            self.assertGreater(len(read_text(f"{folder}/{cn_name}")), 100)

    def test_hub_readmes_and_docs_pairs_exist(self) -> None:
        required = (
            "README.md",
            "README-CN.md",
            "docs/EXPLANATION.md",
            "docs/EXPLANATION_CN.md",
            "docs/TESTING.md",
            "docs/TESTING_CN.md",
        )
        for rel in required:
            path = ROOT / rel
            self.assertTrue(path.is_file(), f"Missing hub file: {rel}")
            self.assertGreater(len(read_text(rel)), 200)

    def test_hub_readmes_link_all_ten_chapters_and_docs(self) -> None:
        en_hub = read_text("README.md")
        cn_hub = read_text("README-CN.md")
        for folder, _, _ in CHAPTERS:
            target = f"({folder}/)"
            self.assertIn(target, en_hub, f"README.md does not link {folder}/")
            self.assertIn(target, cn_hub, f"README-CN.md does not link {folder}/")
        self.assertIn("(docs/EXPLANATION.md)", en_hub)
        self.assertIn("(docs/TESTING.md)", en_hub)
        self.assertIn("(docs/EXPLANATION_CN.md)", cn_hub)
        self.assertIn("(docs/TESTING_CN.md)", cn_hub)

    def test_docs_pages_link_back_to_readmes(self) -> None:
        for rel in ("docs/EXPLANATION.md", "docs/TESTING.md"):
            self.assertIn("(../README.md)", read_text(rel))
        for rel in ("docs/EXPLANATION_CN.md", "docs/TESTING_CN.md"):
            txt = read_text(rel)
            self.assertIn("(../README-CN.md)", txt)
            self.assertIn("(../README.md)", txt)


class ChapterScriptsSyntaxTests(unittest.TestCase):
    """Parse every chapter Python script with ast and inspect documented entry points."""

    def test_all_nine_chapter_python_scripts_parse(self) -> None:
        discovered = sorted(
            p.relative_to(ROOT).as_posix()
            for p in ROOT.rglob("*.py")
            if not p.relative_to(ROOT).as_posix().startswith("tests/")
        )
        self.assertEqual(discovered, sorted(PYTHON_SCRIPTS))
        for rel in PYTHON_SCRIPTS:
            src = read_text(rel)
            tree = ast.parse(src, filename=rel)
            self.assertIsInstance(tree, ast.Module)

    def test_exaone_scripts_define_modules_and_pipeline(self) -> None:
        src = read_text("EXAONE-Multi-LoRA-on-Azure/scripts/train_lora_sft.py")
        tree = ast.parse(src)
        funcs = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
        self.assertTrue({"load_sharegpt_data", "prepare_dataset", "load_model_with_lora", "train", "main"} <= funcs)
        assigns = {}
        for node in tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                try:
                    assigns[node.targets[0].id] = ast.literal_eval(node.value)
                except (ValueError, SyntaxError):
                    pass
        self.assertEqual(len(assigns["EXAONE_ATTENTION_MODULES"]), 4)
        self.assertEqual(len(assigns["EXAONE_FFN_MODULES"]), 3)
        shell_src = read_text("EXAONE-Multi-LoRA-on-Azure/scripts/train_all.sh")
        for domain in ("medical", "legal", "customer_support", "code"):
            self.assertIn(domain, shell_src)
        self.assertIn("train_lora_sft.py", shell_src)

    def test_sentence_embedding_scripts_define_checks_and_evaluators(self) -> None:
        build_src = read_text("Fine-Tuning-Sentence-Embeddings/0_build_corpus.py")
        self.assertIn("raise ValueError", build_src)
        self.assertIn("shawhin/ai-job-embedding-finetuning", build_src)
        for rel in (
            "Fine-Tuning-Sentence-Embeddings/2_eval_retrieval.py",
            "Fine-Tuning-Sentence-Embeddings/3-rag_batch_eval.py",
        ):
            tree = ast.parse(read_text(rel))
            funcs = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
            self.assertIn("evaluate", funcs, f"evaluate() missing in {rel}")


class ChapterDataFilesTests(unittest.TestCase):
    """Validate tracked JSONL datasets and LFS CSV pointer or CSV content."""

    def test_exaone_training_jsonl_files_have_80_valid_sharegpt_rows(self) -> None:
        for rel in EXAONE_DATA_FILES:
            rows = [l for l in read_text(rel).splitlines() if l.strip()]
            self.assertEqual(len(rows), 80, f"Expected 80 rows in {rel}, got {len(rows)}")
            for idx, line in enumerate(rows, 1):
                obj = json.loads(line)
                self.assertIn("conversations", obj, f"Row {idx} missing conversations in {rel}")
                convs = obj["conversations"]
                self.assertGreaterEqual(len(convs), 2, f"Row {idx} has <2 turns in {rel}")
                roles = {c.get("from") for c in convs}
                self.assertTrue({"human", "gpt"} <= roles, f"Row {idx} missing human/gpt turns in {rel}")

    def test_sentence_embedding_corpus_jsonl_has_800_rows(self) -> None:
        rel = "Fine-Tuning-Sentence-Embeddings/corpus.jsonl"
        rows = [l for l in read_text(rel).splitlines() if l.strip()]
        self.assertEqual(len(rows), 800)
        for idx in (0, 399, 799):
            obj = json.loads(rows[idx])
            self.assertIn("text", obj)
            self.assertTrue(obj["text"].strip())

    def test_rag_compare_report_csv_is_valid_lfs_pointer_or_csv(self) -> None:
        rel = "Fine-Tuning-Sentence-Embeddings/rag_compare_report.csv"
        raw = read_text(rel)
        if raw.startswith("version https://git-lfs.github.com/spec/v1"):
            self.assertIn("oid sha256:", raw)
            self.assertIn("size 70328", raw)
        else:
            parsed = list(csv.reader(raw.splitlines()))
            self.assertGreater(len(parsed), 5)
            joined = "\n".join(",".join(r) for r in parsed[:6])
            self.assertIn("Hit@1", joined)
            self.assertIn("MRR@10", joined)


class HeadlineEvidenceParityTests(unittest.TestCase):
    """Verify every headline number in hub README Results appears in its source files."""

    def _assert_tokens_in_sources_and_hubs(self, source_rels: list[str], tokens: list[str]) -> None:
        source_blob = "\n".join(read_text(rel) for rel in source_rels)
        hub_en = read_text("README.md")
        hub_cn = read_text("README-CN.md")
        for tok in tokens:
            self.assertIn(tok, source_blob, f"{tok!r} missing from {source_rels}")
            self.assertIn(tok, hub_en, f"{tok!r} missing from hub README.md")
            self.assertIn(tok, hub_cn, f"{tok!r} missing from hub README-CN.md")

    def test_every_number_in_hub_results_list_exists_in_sources(self) -> None:
        hub_en = read_text("README.md")
        m = re.search(r"^## Results\s*\n(.*?)(?=^## |\Z)", hub_en, re.M | re.S)
        self.assertIsNotNone(m, "## Results section missing in README.md")
        results_body = m.group(1)
        items = []
        started = False
        for line in results_body.splitlines():
            if re.match(r"^\d+\.\s", line):
                items.append(line)
                started = True
            elif started and line.strip() and not line.startswith((" ", "\t")):
                break
        self.assertEqual(len(items), 8, f"Expected 8 numbered results, got {len(items)}")

        source_files = ["docs/EXPLANATION.md"] + [f"{ch}/{en}" for ch, en, _ in CHAPTERS]
        source_nums = extract_numbers("\n".join(read_text(f) for f in source_files))
        for idx, item in enumerate(items, 1):
            item_nums = extract_numbers(item)
            self.assertTrue(item_nums, f"Result {idx} carries no multi-digit/decimal number")
            missing = sorted(item_nums - source_nums)
            self.assertEqual(missing, [], f"Result {idx} numbers not found in sources: {missing}")

    def test_result1_sft_qlora_galore_parity(self) -> None:
        self._assert_tokens_in_sources_and_hubs(
            ["docs/EXPLANATION.md"],
            ["3.55", "3.60", "3.88", "4.33", "7,241,732,096", "22.5", "87", "1024"],
        )

    def test_result2_dpo_ppo_distributed_parity(self) -> None:
        self._assert_tokens_in_sources_and_hubs(
            ["docs/EXPLANATION.md"],
            ["2.5", "1.2", "0.7", "8%", "640", "280", "43.75%", "210,534,400", "43,802", "0.6914", "0.6931", "3.37s/it"],
        )

    def test_result3_smollm_and_unsloth_parity(self) -> None:
        self._assert_tokens_in_sources_and_hubs(
            ["SmolLM-Full-Fine-Tuning/readme.md", "Unsloth-Full-SFT/readme.md"],
            ["0.693100", "0.693147", "2025.3.19", "93.016", "939,343", "14,676", "55485MiB", "58%", "24.44s/it", "14,659,507,200", "91839MiB", "96%", "58.87s/it"],
        )

    def test_result4_axolotl_llamafactory_densemixer_parity(self) -> None:
        self._assert_tokens_in_sources_and_hubs(
            ["Fine-Tuning-Tools-Axolotl-LLaMA-Factory/README.MD", "DenseMixer-Better-MoE-Fine-Tuning/readme.md"],
            ["219.90", "11.48", "43.47", "45.78", "24.93", "21.50", "20.87", "95.35", "20,971,520", "0.2605", "222", "246.2454", "0.7428", "32", "28"],
        )
        self.assertIn("trainable%: 0.2605", read_text("Fine-Tuning-Tools-Axolotl-LLaMA-Factory/README.MD"))

    def test_result5_exaone_and_multilora_parity(self) -> None:
        self._assert_tokens_in_sources_and_hubs(
            ["EXAONE-Multi-LoRA-on-Azure/README.md", "Multi-LoRA-adapter/readme.md"],
            ["0.15.1", "43.99M", "168", "142.3s", "144.8s", "0.025", "0.033", "346.3", "11.6ms", "208.5", "210.6", "12.9ms", "170.0", "180.9", "73.2%", "140"],
        )

    def test_result6_aoai_four_steps_parity(self) -> None:
        self._assert_tokens_in_sources_and_hubs(
            ["4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/readme.md"],
            ["21", "100", "500", "12", "95%", "100%", "90%", "229,000", "41"],
        )

    def test_result7_sentence_embeddings_parity(self) -> None:
        self._assert_tokens_in_sources_and_hubs(
            ["Fine-Tuning-Sentence-Embeddings/readme.md"],
            ["800", "0.275", "0.598", "0.392", "0.775", "0.529", "0.892", "0.351", "0.694", "0.34"],
        )

    def test_result8_gguf_lora_and_distillation_parity(self) -> None:
        self._assert_tokens_in_sources_and_hubs(
            ["GGUF-LoRA/readme.md", "Knowledge-Distillation/readme.md"],
            ["3%", "10.93", "34.26", "24", "28.81", "161.18", "710.04", "1.1607104539871216", "0.16305921971797943", "0.78"],
        )


if __name__ == "__main__":
    unittest.main()
