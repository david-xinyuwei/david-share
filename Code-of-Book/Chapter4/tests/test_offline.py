"""Offline unit tests for Code-of-Book/Chapter4 companion files.

Standard library only; requires no GPU, Ollama server, network access, or Azure account.
"""
from __future__ import annotations

import ast
import json
import pathlib
import re
import unittest

CHAPTER_DIR = pathlib.Path(__file__).resolve().parent.parent
NOTEBOOK_PATH = CHAPTER_DIR / "phi2rag.ipynb"
TRAINING_PATH = CHAPTER_DIR / "training.jsonl"
VALIDATION_PATH = CHAPTER_DIR / "validation.jsonl"
REQUIREMENTS_PATH = CHAPTER_DIR / "requirements.txt"
README_EN_PATH = CHAPTER_DIR / "README.md"
README_CN_PATH = CHAPTER_DIR / "README-CN.md"

EXPECTED_PDFS = {
    "2401.08500.pdf": (
        "sha256:b7e6422424c482e7002c19a6d7ba18220b7610a16047aeb46f1c235d836d96f0",
        475308,
    ),
    "4 days Beijing City Highlights Tour.pdf": (
        "sha256:8c8c120435b0a90174c7a3ec63020ad8b2099b9d337895392d00b3c6c703c202",
        272989,
    ),
}

EXPECTED_SYSTEM_PROMPT = "You are an AI assistant help user find answer"
EXPECTED_REQUIREMENTS = [
    "IPython",
    "chromadb",
    "llama-index",
    "llama-index-llms-ollama",
    "llama-index-embeddings-huggingface",
    "llama-index-vector-stores-chroma",
    "pandas",
]

SHELL_ASSIGN_RE = re.compile(r"^(\s*[A-Za-z_]\w*\s*=\s*)!.*$")


def load_notebook() -> dict:
    return json.loads(NOTEBOOK_PATH.read_text(encoding="utf-8"))


def strip_ipython_magics(source: str) -> str:
    """Replace IPython line/shell magics so standard Python lines can be AST-parsed."""
    cleaned = []
    for line in source.splitlines():
        stripped = line.lstrip()
        if stripped.startswith(("!", "%")):
            cleaned.append("")
            continue
        match = SHELL_ASSIGN_RE.match(line)
        if match:
            cleaned.append(f'{match.group(1)}""')
            continue
        cleaned.append(line)
    return "\n".join(cleaned)


def cell_output_text(cell: dict) -> str:
    parts = []
    for out in cell.get("outputs", []):
        otype = out.get("output_type")
        if otype == "stream":
            parts.append("".join(out.get("text", [])))
        elif otype in ("execute_result", "display_data"):
            for val in out.get("data", {}).values():
                if isinstance(val, list):
                    parts.append("".join(val))
                elif isinstance(val, str):
                    parts.append(val)
        elif otype == "error":
            parts.append(f"{out.get('ename', '')}: {out.get('evalue', '')}")
    return "\n".join(parts)


def load_jsonl(path: pathlib.Path) -> list[dict]:
    raw_lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [json.loads(line) for line in raw_lines]


def parse_lfs_pointer(data: bytes) -> dict[str, str] | None:
    if not data.startswith(b"version https://git-lfs.github.com/spec/v1"):
        return None
    fields: dict[str, str] = {}
    for line in data.decode("utf-8").splitlines():
        if " " in line:
            key, value = line.split(" ", 1)
            fields[key.strip()] = value.strip()
    return fields


class NotebookStructureAndSyntax(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.nb = load_notebook()
        cls.cells = cls.nb["cells"]

    def test_notebook_cell_counts(self) -> None:
        self.assertEqual(self.nb.get("nbformat"), 4)
        self.assertEqual(len(self.cells), 38)
        md_cells = [c for c in self.cells if c.get("cell_type") == "markdown"]
        code_cells = [c for c in self.cells if c.get("cell_type") == "code"]
        nonempty_code = [c for c in code_cells if "".join(c.get("source", [])).strip()]
        executed_code = [c for c in code_cells if c.get("execution_count") is not None]
        self.assertEqual(len(md_cells), 13)
        self.assertEqual(len(code_cells), 25)
        self.assertEqual(len(nonempty_code), 24)
        self.assertEqual(len(executed_code), 24)

    def test_all_code_cells_parse_as_python(self) -> None:
        for idx, cell in enumerate(self.cells, 1):
            if cell.get("cell_type") != "code":
                continue
            source = "".join(cell.get("source", []))
            cleaned = strip_ipython_magics(source)
            try:
                ast.parse(cleaned)
            except SyntaxError as exc:
                self.fail(f"Cell {idx} failed ast.parse after stripping magics: {exc}")

    def test_notebook_environment_and_config_constants(self) -> None:
        all_source = "\n".join("".join(c.get("source", [])) for c in self.cells)
        all_output = "\n".join(cell_output_text(c) for c in self.cells)

        self.assertIn("OLLAMA_MODEL='phi:latest'", all_source)
        self.assertIn('HuggingFaceEmbedding(model_name="BAAI/bge-small-en-v1.5")', all_source)
        self.assertIn('SimpleDirectoryReader("/root/BeijingTravelGuidebook")', all_source)
        self.assertIn('db.create_collection("poc-llamaindex-ops-thaipm2")', all_source)

        self.assertIn("Sat Mar 30 09:55:58 2024", all_output)
        self.assertIn("NVIDIA A100 80GB PCIe", all_output)
        self.assertIn("Ubuntu 22.04.3 LTS x86_64", all_output)
        self.assertIn("Python 3.10.14", all_output)
        self.assertIn("ollama version is 0.1.30", all_output)

    def test_notebook_saved_outputs_and_error(self) -> None:
        generate_200_cells = 0
        chat_200_cells = 0
        error_cells = []
        for idx, cell in enumerate(self.cells, 1):
            out_txt = cell_output_text(cell)
            if 'POST http://localhost:11434/api/generate "HTTP/1.1 200 OK"' in out_txt:
                generate_200_cells += 1
            if 'POST http://localhost:11434/api/chat "HTTP/1.1 200 OK"' in out_txt:
                chat_200_cells += 1
            for out in cell.get("outputs", []):
                if out.get("output_type") == "error":
                    error_cells.append((idx, out.get("ename"), out.get("evalue")))

        self.assertEqual(generate_200_cells, 2)
        self.assertEqual(chat_200_cells, 1)
        self.assertEqual(error_cells, [(37, "NameError", "name 'query_engine' is not defined")])

        self.assertIn("Prayut Chan-o-cha", cell_output_text(self.cells[23]))
        self.assertIn("September 19, 2014", cell_output_text(self.cells[23]))
        self.assertIn("Loaded 3 docs", cell_output_text(self.cells[26]))
        self.assertIn("CN¥2,600", cell_output_text(self.cells[35]))


class FineTuningJsonlData(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.train_rows = load_jsonl(TRAINING_PATH)
        cls.val_rows = load_jsonl(VALIDATION_PATH)

    def _assert_chat_schema(self, rows: list[dict], expected_count: int) -> None:
        self.assertEqual(len(rows), expected_count)
        for idx, obj in enumerate(rows, 1):
            self.assertEqual(set(obj.keys()), {"messages"}, f"row {idx} keys")
            msgs = obj["messages"]
            self.assertIsInstance(msgs, list)
            self.assertEqual([m.get("role") for m in msgs], ["system", "user", "assistant"])
            for msg in msgs:
                self.assertEqual(set(msg.keys()), {"role", "content"})
                self.assertIsInstance(msg["content"], str)
                self.assertTrue(msg["content"].strip(), f"empty content in row {idx}")

    def test_training_jsonl_schema_and_count(self) -> None:
        self._assert_chat_schema(self.train_rows, 65)

    def test_validation_jsonl_schema_and_count(self) -> None:
        self._assert_chat_schema(self.val_rows, 15)

    def test_shared_system_prompt_and_uniqueness(self) -> None:
        all_rows = self.train_rows + self.val_rows
        self.assertEqual(len(all_rows), 80)
        for row in all_rows:
            self.assertEqual(row["messages"][0]["content"], EXPECTED_SYSTEM_PROMPT)

        train_serialized = [json.dumps(r, sort_keys=True) for r in self.train_rows]
        val_serialized = [json.dumps(r, sort_keys=True) for r in self.val_rows]
        self.assertEqual(len(set(train_serialized)), 65)
        self.assertEqual(len(set(val_serialized)), 15)

    def test_validation_overlap_with_training(self) -> None:
        train_serialized = [json.dumps(r, sort_keys=True) for r in self.train_rows]
        val_serialized = [json.dumps(r, sort_keys=True) for r in self.val_rows]
        overlap = sum(1 for row in val_serialized if row in set(train_serialized))
        self.assertEqual(overlap, 15)
        self.assertEqual(val_serialized, train_serialized[:15])


class CompanionAssetsAndRequirements(unittest.TestCase):
    def test_pdf_files_or_lfs_pointers_valid(self) -> None:
        for filename, (expected_oid, expected_size) in EXPECTED_PDFS.items():
            path = CHAPTER_DIR / filename
            self.assertTrue(path.is_file(), f"missing {filename}")
            data = path.read_bytes()
            pointer = parse_lfs_pointer(data)
            if pointer is not None:
                self.assertEqual(len(data), 131)
                self.assertEqual(pointer.get("oid"), expected_oid)
                self.assertEqual(int(pointer.get("size", "0")), expected_size)
            else:
                self.assertTrue(data.startswith(b"%PDF-"), f"{filename} is neither LFS pointer nor PDF")
                self.assertEqual(len(data), expected_size)

    def test_requirements_txt_packages(self) -> None:
        packages = [
            line.strip()
            for line in REQUIREMENTS_PATH.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        ]
        self.assertEqual(packages, EXPECTED_REQUIREMENTS)

    def test_original_companion_files_present(self) -> None:
        required = [
            "phi2rag.ipynb",
            "training.jsonl",
            "validation.jsonl",
            "2401.08500.pdf",
            "4 days Beijing City Highlights Tour.pdf",
            "requirements.txt",
            "README.md",
            "README-CN.md",
        ]
        for name in required:
            self.assertTrue((CHAPTER_DIR / name).is_file(), f"missing {name}")


class EvidenceParity(unittest.TestCase):
    def test_readme_numbers_match_jsonl_and_lfs_sources(self) -> None:
        train_count = len(load_jsonl(TRAINING_PATH))
        val_count = len(load_jsonl(VALIDATION_PATH))
        total_count = train_count + val_count

        expected_tokens = [
            str(train_count),
            str(val_count),
            str(total_count),
            "475,308",
            "272,989",
            "131",
        ]
        for readme_path in (README_EN_PATH, README_CN_PATH):
            text = readme_path.read_text(encoding="utf-8")
            for token in expected_tokens:
                self.assertIn(token, text, f"{token} missing from {readme_path.name}")

    def test_readme_numbers_match_notebook_outputs(self) -> None:
        nb = load_notebook()
        outputs = "\n".join(cell_output_text(c) for c in nb["cells"])

        tokens = [
            ("0.1.30", "ollama version is 0.1.30"),
            ("3.10.14", "Python 3.10.14"),
            ("11434", "http://localhost:11434/api/chat"),
            ("200", "HTTP/1.1 200 OK"),
            ("2,600", "CN¥2,600"),
            ("2014", "September 19, 2014"),
            ("2024", "Sat Mar 30 09:55:58 2024"),
        ]
        for token, source_phrase in tokens:
            self.assertIn(source_phrase, outputs)
            for readme_path in (README_EN_PATH, README_CN_PATH):
                text = readme_path.read_text(encoding="utf-8")
                self.assertIn(token, text, f"{token} missing from {readme_path.name}")

    def test_readme_badge_test_count_matches_suite(self) -> None:
        loader = unittest.defaultTestLoader
        suite = loader.loadTestsFromModule(
            __import__(__name__)
        )
        total_tests = suite.countTestCases()
        self.assertEqual(total_tests, 14)
        en_text = README_EN_PATH.read_text(encoding="utf-8")
        cn_text = README_CN_PATH.read_text(encoding="utf-8")
        self.assertIn(f"{total_tests}%20unittest", en_text)
        self.assertIn(f"{total_tests}%20%E9%A1%B9%20unittest", cn_text)


if __name__ == "__main__":
    unittest.main()
