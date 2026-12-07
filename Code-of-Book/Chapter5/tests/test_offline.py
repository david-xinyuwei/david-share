"""Offline unit tests for Code-of-Book/Chapter5 companion files.

Standard library only; requires no Azure OpenAI account, network access, or third-party packages.
"""
from __future__ import annotations

import ast
import json
import logging
import os
import pathlib
import re
import tempfile
import unittest

CHAPTER_DIR = pathlib.Path(__file__).resolve().parent.parent
RAG_DIR = CHAPTER_DIR / "5.2.4-RAG-Example"
RAG_DOC_DIR = RAG_DIR / "doc"
RAG_NOTEBOOK = RAG_DOC_DIR / "rag-langchain.ipynb"
RAG_ENV_EXAMPLE = RAG_DOC_DIR / ".env.example"
RAG_PDF = RAG_DOC_DIR / "故宫简介.pdf"

LISTING_DIR = CHAPTER_DIR / "5.3.2-Listing-Example"
LISTING_NOTEBOOK = LISTING_DIR / "listing.ipynb"

REQUIREMENTS_PATH = CHAPTER_DIR / "requirements.txt"
README_EN_PATH = CHAPTER_DIR / "README.md"
README_CN_PATH = CHAPTER_DIR / "README-CN.md"

EXPECTED_PDF_OID = "sha256:07171936a236d394f1b42bbdd02a65d84926f9233b2a836cf77c88806ee44fa5"
EXPECTED_PDF_SIZE = 397166

EXPECTED_ENV_KEYS = {
    "AZURE_OPENAI_API_KEY": "xxx",
    "AZURE_OPENAI_API_VERSION": "2024-02-01",
    "AZURE_OPENAI_ENDPOINT": "https://<your-resource>.openai.azure.com/",
    "AZURE_OPENAI_DEPLOYMENT": "gpt4-turbo",
    "AZURE_EMBEDDING_DEPLOYMENT": "text-embedding-3-small",
    "AZURE_EMBEDDING_MODEL": "text-embedding-3-small",
}

EXPECTED_LISTING_DATA_FILES = [
    "data/customer_feedback.txt",
    "data/key_words.txt",
    "data/search_words.txt",
    "data/prohibited_words.txt",
    "data/title.txt",
    "data/bullet_points.txt",
]

EXPECTED_REQUIREMENTS = [
    "datasets",
    "langchain",
    "openai",
    "python-dotenv",
    "ragas",
]


def load_notebook(path: pathlib.Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def cell_source(cell: dict) -> str:
    src = cell.get("source", [])
    return "".join(src) if isinstance(src, list) else str(src)


def parse_env_file(path: pathlib.Path) -> dict[str, str]:
    pairs: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        pairs[key.strip()] = value.strip().strip('"').strip("'")
    return pairs


def parse_lfs_pointer(data: bytes) -> dict[str, str] | None:
    if not data.startswith(b"version https://git-lfs.github.com/spec/v1"):
        return None
    fields: dict[str, str] = {}
    for line in data.decode("utf-8").splitlines():
        if " " in line:
            key, value = line.split(" ", 1)
            fields[key.strip()] = value.strip()
    return fields


def load_function_from_cell(source: str, func_name: str, extra_globals: dict | None = None):
    """Compile and return a single pure function definition from a notebook cell via AST."""
    tree = ast.parse(source)
    func_nodes = [
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == func_name
    ]
    if len(func_nodes) != 1:
        raise AssertionError(f"Expected 1 definition of {func_name}, found {len(func_nodes)}")
    module = ast.Module(body=func_nodes, type_ignores=[])
    ast.fix_missing_locations(module)
    namespace: dict = dict(extra_globals or {})
    exec(compile(module, f"<{func_name}>", "exec"), namespace)
    return namespace[func_name]


class RagNotebookAndConfig(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.nb = load_notebook(RAG_NOTEBOOK)
        cls.cells = cls.nb["cells"]

    def test_rag_notebook_structure_and_ast(self) -> None:
        self.assertEqual(self.nb.get("nbformat"), 4)
        self.assertEqual(len(self.cells), 10)
        self.assertTrue(all(c.get("cell_type") == "code" for c in self.cells))
        self.assertTrue(all(len(c.get("outputs", [])) == 0 for c in self.cells))
        self.assertTrue(all(c.get("execution_count") is None for c in self.cells))
        self.assertEqual(self.nb.get("metadata", {}).get("language_info", {}).get("version"), "3.11.9")
        for idx, cell in enumerate(self.cells, 1):
            try:
                ast.parse(cell_source(cell))
            except SyntaxError as exc:
                self.fail(f"rag-langchain.ipynb cell {idx} failed ast.parse: {exc}")

    def test_rag_pipeline_constants_and_evaluation_setup(self) -> None:
        full_src = "\n".join(cell_source(c) for c in self.cells)
        self.assertIn("one_page_size = 300", full_src)
        self.assertIn("docPath = './doc/故宫简介.pdf'", full_src)
        self.assertIn("CharacterTextSplitter(chunk_size=500, chunk_overlap=50)", full_src)
        self.assertIn("# vector_store = Chroma.from_documents(documents=chunks, embedding=azure_embeddings", full_src)
        self.assertIn("Chroma.from_documents(documents=chunks, embedding=FastEmbedEmbeddings())", full_src)
        self.assertIn('"k": 3', full_src)
        self.assertIn('"score_threshold": 0.5', full_src)
        for q in ("故宫的长宽和面积是多少?", "故宫的三大殿是什么?", "御花园原名叫什么?"):
            self.assertIn(q, full_src)
        for metric in ("context_precision", "context_recall", "faithfulness", "answer_relevancy"):
            self.assertIn(metric, full_src)

    def test_pure_helper_get_document_extension(self) -> None:
        get_ext = load_function_from_cell(
            cell_source(self.cells[3]),
            "getDocumentExtension",
            {"os": os, "logging": logging},
        )
        self.assertEqual(get_ext("./doc/故宫简介.pdf"), "pdf")
        self.assertEqual(get_ext("sample.report.docx"), "docx")
        self.assertEqual(get_ext("archive/notes.DOC"), "DOC")
        with self.assertLogs(level="ERROR"):
            self.assertIsNone(get_ext(None))

    def test_env_example_has_six_required_keys(self) -> None:
        self.assertTrue(RAG_ENV_EXAMPLE.is_file())
        parsed = parse_env_file(RAG_ENV_EXAMPLE)
        self.assertEqual(len(parsed), 6)
        self.assertEqual(parsed, EXPECTED_ENV_KEYS)


class ListingNotebookStructure(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.nb = load_notebook(LISTING_NOTEBOOK)
        cls.cells = cls.nb["cells"]

    def test_listing_notebook_structure_and_ast(self) -> None:
        self.assertEqual(self.nb.get("nbformat"), 4)
        self.assertEqual(len(self.cells), 16)
        self.assertTrue(all(c.get("cell_type") == "code" for c in self.cells))
        self.assertTrue(all(len(c.get("outputs", [])) == 0 for c in self.cells))
        self.assertTrue(all(c.get("execution_count") is None for c in self.cells))
        self.assertEqual(self.nb.get("metadata", {}).get("language_info", {}).get("version"), "3.11.8")
        for idx, cell in enumerate(self.cells, 1):
            try:
                ast.parse(cell_source(cell))
            except SyntaxError as exc:
                self.fail(f"listing.ipynb cell {idx} failed ast.parse: {exc}")

    def test_listing_api_and_generation_parameters(self) -> None:
        full_src = "\n".join(cell_source(c) for c in self.cells)
        self.assertIn('load_dotenv("azure.env")', full_src)
        for env_key in ("OPENAI_API_BASE", "OPENAI_API_KEY", "AZURE_OPENAI_DEPLOYMENT"):
            self.assertIn(env_key, full_src)
        self.assertIn('api_version="2024-02-15-preview"', full_src)
        self.assertIn("temperature=0.7", full_src)
        self.assertIn("max_tokens=2048", full_src)
        self.assertIn("top_p=0.95", full_src)
        self.assertIn("frequency_penalty=0", full_src)
        self.assertIn("presence_penalty=0", full_src)
        self.assertIn("up to 200 characters", full_src)
        self.assertIn("between 80-120", full_src)
        self.assertIn("600 to 700", full_src)

    def test_listing_prompt_functions_and_expected_data_files(self) -> None:
        full_src = "\n".join(cell_source(c) for c in self.cells)
        tree = ast.parse(full_src)
        func_names = [n.name for n in tree.body if isinstance(n, ast.FunctionDef)]
        self.assertEqual(
            func_names,
            [
                "generate_response",
                "load_file",
                "customer_feedback_keywords",
                "product_highlight",
                "keywords_from_search",
                "generate_title",
                "customer_feedback_summary",
                "generate_bulletin_points",
            ],
        )
        referenced_files = []
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "load_file"
                and node.args
                and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)
            ):
                if node.args[0].value not in referenced_files:
                    referenced_files.append(node.args[0].value)
        self.assertEqual(referenced_files, EXPECTED_LISTING_DATA_FILES)
        self.assertFalse((LISTING_DIR / "data").exists())

    def test_listing_missing_returns_and_load_file_helper(self) -> None:
        for cell_idx, func_name in (
            (4, "customer_feedback_keywords"),
            (8, "keywords_from_search"),
            (12, "customer_feedback_summary"),
        ):
            tree = ast.parse(cell_source(self.cells[cell_idx]))
            func_def = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == func_name)
            has_return = any(isinstance(n, ast.Return) for n in ast.walk(func_def))
            self.assertFalse(has_return, f"{func_name} unexpectedly has a return statement")

        load_file_fn = load_function_from_cell(cell_source(self.cells[3]), "load_file")
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".txt", delete=False) as handle:
            handle.write("sample-line-1\n故宫测试")
            tmp_path = pathlib.Path(handle.name)
        try:
            self.assertEqual(load_file_fn(str(tmp_path)), "sample-line-1\n故宫测试")
        finally:
            tmp_path.unlink(missing_ok=True)


class CompanionAssetsAndRequirements(unittest.TestCase):
    def test_palace_museum_pdf_or_lfs_pointer(self) -> None:
        self.assertTrue(RAG_PDF.is_file(), "missing 5.2.4-RAG-Example/doc/故宫简介.pdf")
        data = RAG_PDF.read_bytes()
        pointer = parse_lfs_pointer(data)
        if pointer is not None:
            self.assertEqual(len(data), 131)
            self.assertEqual(pointer.get("oid"), EXPECTED_PDF_OID)
            self.assertEqual(int(pointer.get("size", "0")), EXPECTED_PDF_SIZE)
        else:
            self.assertTrue(data.startswith(b"%PDF-"), "故宫简介.pdf is neither an LFS pointer nor a PDF")
            self.assertEqual(len(data), EXPECTED_PDF_SIZE)

    def test_requirements_txt_packages_and_runtime_gaps(self) -> None:
        packages = [
            line.strip()
            for line in REQUIREMENTS_PATH.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        ]
        self.assertEqual(packages, EXPECTED_REQUIREMENTS)
        for missing_runtime_pkg in ("pypdf", "unstructured", "chromadb", "fastembed", "pandas"):
            self.assertNotIn(missing_runtime_pkg, packages)

    def test_original_companion_files_present(self) -> None:
        for rel in (
            "5.2.4-RAG-Example/doc/rag-langchain.ipynb",
            "5.2.4-RAG-Example/doc/.env.example",
            "5.2.4-RAG-Example/doc/故宫简介.pdf",
            "5.3.2-Listing-Example/listing.ipynb",
            "requirements.txt",
            "README.md",
            "README-CN.md",
        ):
            self.assertTrue((CHAPTER_DIR / rel).is_file(), f"missing {rel}")


class EvidenceParity(unittest.TestCase):
    def test_readme_rag_numbers_match_sources(self) -> None:
        rag_nb = load_notebook(RAG_NOTEBOOK)
        rag_cells = len(rag_nb["cells"])
        env_keys = parse_env_file(RAG_ENV_EXAMPLE)
        pdf_bytes = RAG_PDF.read_bytes()
        pointer = parse_lfs_pointer(pdf_bytes)
        pdf_size = int(pointer["size"]) if pointer is not None else len(pdf_bytes)
        expected_tokens = [
            str(rag_cells),
            "500",
            "50",
            "300",
            "0.5",
            str(len(env_keys)),
            env_keys["AZURE_OPENAI_API_VERSION"],
            "131",
            f"{pdf_size:,}",
            "3.11.9",
        ]
        for path in (README_EN_PATH, README_CN_PATH):
            text = path.read_text(encoding="utf-8")
            for token in expected_tokens:
                self.assertIn(token, text, f"{token!r} missing from {path.name}")

    def test_readme_listing_numbers_match_sources(self) -> None:
        rag_nb = load_notebook(RAG_NOTEBOOK)
        listing_nb = load_notebook(LISTING_NOTEBOOK)
        listing_cells = len(listing_nb["cells"])
        total_cells = len(rag_nb["cells"]) + listing_cells
        expected_tokens = [
            str(listing_cells),
            str(total_cells),
            "2024-02-15-preview",
            "0.7",
            "2048",
            "0.95",
            "200",
            "80",
            "120",
            "600",
            "700",
            "20",
            "3.11.8",
        ]
        for path in (README_EN_PATH, README_CN_PATH):
            text = path.read_text(encoding="utf-8")
            for token in expected_tokens:
                self.assertIn(token, text, f"{token!r} missing from {path.name}")

    def test_readme_badge_test_count_matches_suite(self) -> None:
        suite = unittest.defaultTestLoader.loadTestsFromModule(__import__(__name__))
        total_tests = suite.countTestCases()
        self.assertEqual(total_tests, 14)
        en_text = README_EN_PATH.read_text(encoding="utf-8")
        cn_text = README_CN_PATH.read_text(encoding="utf-8")
        self.assertIn(f"{total_tests}%20unittest", en_text)
        self.assertIn(f"{total_tests}%20%E9%A1%B9%20unittest", cn_text)
        self.assertRegex(en_text, rf"Ran {total_tests} tests in")
        self.assertRegex(cn_text, rf"Ran {total_tests} tests in")


if __name__ == "__main__":
    unittest.main()
