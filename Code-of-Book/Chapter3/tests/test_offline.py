"""Offline unit tests for Code-of-Book/Chapter3.

Standard library only (no GPU, network access, NeMo, PyTorch, or ONNX Runtime required).
Verifies Text_Classification_Sentiment_Analysis.ipynb JSON structure, code-cell Python
syntax, extracted pure postprocessing logic, notebook parameters, requirements.txt, and
evidence-number parity with README.md and README-CN.md.
"""

from __future__ import annotations

import ast
import json
import pathlib
import re
import unittest

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
NOTEBOOK_PATH = PROJECT_ROOT / "Text_Classification_Sentiment_Analysis.ipynb"
REQUIREMENTS_PATH = PROJECT_ROOT / "requirements.txt"
README_EN_PATH = PROJECT_ROOT / "README.md"
README_CN_PATH = PROJECT_ROOT / "README-CN.md"


def load_notebook() -> dict:
    return json.loads(NOTEBOOK_PATH.read_text(encoding="utf-8"))


def cell_source(cell: dict) -> str:
    src = cell.get("source", [])
    return "".join(src) if isinstance(src, list) else str(src)


def strip_magics_for_ast(source: str) -> str:
    """Replace IPython/shell magic lines (! or %) with indented `pass` statements."""
    cleaned = []
    for line in source.splitlines():
        stripped = line.lstrip()
        if stripped.startswith(("!", "%")):
            indent = line[: len(line) - len(stripped)]
            cleaned.append(f"{indent}pass")
        else:
            cleaned.append(line)
    return "\n".join(cleaned)


def parse_requirements() -> list[str]:
    packages = []
    for raw in REQUIREMENTS_PATH.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        packages.append(line)
    return packages


def extract_section(text: str, heading: str) -> str:
    pattern = re.compile(
        rf"^##\s+{re.escape(heading)}\s*$\n(.*?)(?=^##\s+|\Z)",
        re.MULTILINE | re.DOTALL,
    )
    match = pattern.search(text)
    if not match:
        raise AssertionError(f"Section '## {heading}' not found")
    return match.group(1)


def extract_numbers(text: str) -> set[str]:
    text = re.sub(r"\]\([^)]*\)", "]", text)
    text = re.sub(r"https?://\S+", "", text)
    return {
        n.replace(",", "")
        for n in re.findall(r"(?<![\w.#])\d+(?:[.,]\d+)*(?![\w])", text)
    }


def extract_notebook_facts(nb: dict) -> dict:
    cells = nb["cells"]
    code_cells = [c for c in cells if c["cell_type"] == "code"]
    md_cells = [c for c in cells if c["cell_type"] == "markdown"]
    cells_with_outputs = sum(1 for c in cells if c.get("outputs"))

    # Parse query list lengths from cell 41 (native NeMo) and cell 48 (ONNX Runtime)
    def list_assign_len(cell_idx: int, var_name: str) -> int:
        tree = ast.parse(strip_magics_for_ast(cell_source(cells[cell_idx])))
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for tgt in node.targets:
                    if isinstance(tgt, ast.Name) and tgt.id == var_name:
                        if isinstance(node.value, ast.List):
                            return len(node.value.elts)
        raise AssertionError(f"{var_name} list not found in cell {cell_idx}")

    # Parse ONNX input dict key count from cell 48
    tree48 = ast.parse(strip_magics_for_ast(cell_source(cells[48])))
    onnx_input_count = None
    for node in ast.walk(tree48):
        if isinstance(node, ast.Assign):
            for tgt in node.targets:
                if isinstance(tgt, ast.Name) and tgt.id == "ort_inputs":
                    if isinstance(node.value, ast.Dict):
                        onnx_input_count = len(node.value.keys)

    return {
        "nbformat": f"{nb.get('nbformat')}.{nb.get('nbformat_minor')}",
        "python_version": nb["metadata"]["language_info"]["version"],
        "total_cells": len(cells),
        "code_cells": len(code_cells),
        "markdown_cells": len(md_cells),
        "cells_with_outputs": cells_with_outputs,
        "requirements_count": len(parse_requirements()),
        "native_query_count": list_assign_len(41, "queries"),
        "onnx_query_count": list_assign_len(48, "queries"),
        "onnx_input_count": onnx_input_count,
    }


class TestNotebookStructure(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.nb = load_notebook()
        cls.cells = cls.nb["cells"]

    def test_valid_nbformat_and_cell_counts(self) -> None:
        self.assertEqual(self.nb.get("nbformat"), 4)
        self.assertEqual(self.nb.get("nbformat_minor"), 4)
        self.assertEqual(len(self.cells), 49)
        code_cells = [c for c in self.cells if c["cell_type"] == "code"]
        md_cells = [c for c in self.cells if c["cell_type"] == "markdown"]
        self.assertEqual(len(code_cells), 23)
        self.assertEqual(len(md_cells), 26)

    def test_metadata_records_gpu_and_python_version(self) -> None:
        meta = self.nb["metadata"]
        self.assertEqual(meta.get("accelerator"), "GPU")
        self.assertEqual(meta["language_info"]["version"], "3.8.12")
        self.assertTrue(meta["colab"]["private_outputs"])

    def test_no_saved_outputs_or_execution_counts(self) -> None:
        for idx, cell in enumerate(self.cells):
            if cell["cell_type"] == "code":
                self.assertEqual(
                    cell.get("outputs", []),
                    [],
                    f"Cell {idx} unexpectedly contains saved outputs",
                )
                self.assertIsNone(
                    cell.get("execution_count"),
                    f"Cell {idx} unexpectedly has execution_count",
                )

    def test_expected_cell_15_is_markdown(self) -> None:
        cell15 = self.cells[15]
        self.assertEqual(cell15["cell_type"], "markdown")
        self.assertIn("print(OmegaConf.to_yaml(config))", cell_source(cell15))


class TestCodeCellsSyntaxAndPureLogic(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.nb = load_notebook()
        cls.cells = cls.nb["cells"]

    def test_all_code_cells_parse_as_python(self) -> None:
        parsed = 0
        for idx, cell in enumerate(self.cells):
            if cell["cell_type"] != "code":
                continue
            cleaned = strip_magics_for_ast(cell_source(cell))
            try:
                ast.parse(cleaned, filename=f"cell_{idx}.py")
            except SyntaxError as exc:
                self.fail(f"Code cell {idx} failed ast.parse: {exc}")
            parsed += 1
        self.assertEqual(parsed, 23)

    def test_onnx_cell_defines_helper_functions(self) -> None:
        tree = ast.parse(strip_magics_for_ast(cell_source(self.cells[48])))
        func_names = {
            node.name for node in tree.body if isinstance(node, ast.FunctionDef)
        }
        self.assertEqual(
            func_names,
            {"to_numpy", "postprocessing", "create_infer_dataloader"},
        )

    def test_postprocessing_function_behavior(self) -> None:
        tree = ast.parse(strip_magics_for_ast(cell_source(self.cells[48])))
        fn_node = next(
            node
            for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == "postprocessing"
        )
        module = ast.Module(body=[fn_node], type_ignores=[])
        ast.fix_missing_locations(module)
        ns: dict = {}
        exec(compile(module, "<cell_48_postprocessing>", "exec"), ns)
        postprocessing = ns["postprocessing"]
        labels = {"0": "negative", "1": "positive"}
        self.assertEqual(
            postprocessing([0, 1, 0, 1], labels),
            ["negative", "positive", "negative", "positive"],
        )


class TestNotebookConfigurationAndPipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.nb = load_notebook()
        cls.cells = cls.nb["cells"]

    def test_nemo_install_branch_and_config_url(self) -> None:
        src0 = cell_source(self.cells[0])
        self.assertIn("BRANCH = 'main'", src0)
        self.assertIn("https://github.com/NVIDIA/NeMo.git@$BRANCH#egg=nemo_toolkit[nlp]", src0)
        src14 = cell_source(self.cells[14])
        self.assertIn('MODEL_CONFIG = "text_classification_config.yaml"', src14)
        self.assertIn("examples/nlp/text_classification/conf/", src14)

    def test_sst2_download_and_preprocessing_commands(self) -> None:
        src7 = cell_source(self.cells[7])
        self.assertIn("https://dl.fbaipublicfiles.com/glue/data/SST-2.zip", src7)
        self.assertIn("unzip -o SST-2.zip -d {DATA_DIR}", src7)
        src10 = cell_source(self.cells[10])
        self.assertIn("sed 1d {DATA_DIR}/SST-2/train.tsv > {DATA_DIR}/SST-2/train_nemo_format.tsv", src10)
        self.assertIn("sed 1d {DATA_DIR}/SST-2/dev.tsv > {DATA_DIR}/SST-2/dev_nemo_format.tsv", src10)
        src11 = cell_source(self.cells[11])
        self.assertIn("head -n 5 {DATA_DIR}/SST-2/train_nemo_format.tsv", src11)
        self.assertIn("head -n 5 {DATA_DIR}/SST-2/test.tsv", src11)

    def test_training_model_and_trainer_settings(self) -> None:
        self.assertIn("config.model.dataset.num_classes=2", cell_source(self.cells[17]))
        src19 = cell_source(self.cells[19])
        self.assertIn("config.save_to = 'trained-model.nemo'", src19)
        self.assertIn("config.export_to = 'trained-model.onnx'", src19)
        src23 = cell_source(self.cells[23])
        self.assertIn("config.trainer.devices = 1", src23)
        self.assertIn("config.trainer.strategy = 'auto'", src23)
        self.assertIn("config.trainer.max_epochs = 1", src23)
        src29 = cell_source(self.cells[29])
        self.assertIn('pretrained_model_name = "bert-base-uncased"', src29)

    def test_evaluation_and_native_inference_settings(self) -> None:
        src37 = cell_source(self.cells[37])
        self.assertIn("'batch_size': 64", src37)
        self.assertIn("'shuffle': False", src37)
        self.assertIn("'num_samples': -1", src37)
        self.assertIn("eval_trainer_cfg.strategy = 'auto'", src37)
        src41 = cell_source(self.cells[41])
        self.assertIn("batch_size=3, max_seq_length=512", src41)
        facts = extract_notebook_facts(self.nb)
        self.assertEqual(facts["native_query_count"], 3)

    def test_cli_script_example_in_markdown(self) -> None:
        src42 = cell_source(self.cells[42])
        self.assertIn("model.dataset.num_classes=2", src42)
        self.assertIn("trainer.max_epochs=50", src42)
        self.assertIn("trainer.devices=2", src42)
        self.assertIn("trainer.accelerator='gpu'", src42)

    def test_onnx_export_and_ort_inference_settings(self) -> None:
        self.assertIn("model.export(config.export_to)", cell_source(self.cells[46]))
        src48 = cell_source(self.cells[48])
        self.assertIn("providers=['CPUExecutionProvider']", src48)
        self.assertIn("max_seq_length=512", src48)
        self.assertIn("num_workers=2", src48)
        self.assertIn('{"0": "negative", "1": "positive"}', src48)
        facts = extract_notebook_facts(self.nb)
        self.assertEqual(facts["onnx_query_count"], 4)
        self.assertEqual(facts["onnx_input_count"], 3)


class TestRequirementsFile(unittest.TestCase):
    def test_requirements_lists_expected_six_packages(self) -> None:
        pkgs = parse_requirements()
        self.assertEqual(len(pkgs), 6)
        self.assertEqual(len(set(pkgs)), 6)
        self.assertEqual(
            pkgs,
            ["numpy", "omegaconf", "onnxruntime", "pytorch_lightning", "torch", "wget"],
        )

    def test_requirements_packages_match_notebook_imports(self) -> None:
        nb = load_notebook()
        imported: set[str] = set()
        for cell in nb["cells"]:
            if cell["cell_type"] != "code":
                continue
            tree = ast.parse(strip_magics_for_ast(cell_source(cell)))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        imported.add(alias.name.split(".")[0])
                elif isinstance(node, ast.ImportFrom) and node.module:
                    imported.add(node.module.split(".")[0])
        for pkg in parse_requirements():
            self.assertIn(pkg, imported, f"Package {pkg} not imported in notebook")


class TestEvidenceNumberParity(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.facts = extract_notebook_facts(load_notebook())
        cls.expected_numbers = {
            cls.facts["nbformat"],
            cls.facts["python_version"],
            str(cls.facts["total_cells"]),
            str(cls.facts["code_cells"]),
            str(cls.facts["markdown_cells"]),
            str(cls.facts["cells_with_outputs"]),
            str(cls.facts["requirements_count"]),
            str(cls.facts["native_query_count"]),
            str(cls.facts["onnx_query_count"]),
            str(cls.facts["onnx_input_count"]),
            "2",
            "5",
            "64",
            "50",
            "512",
        }

    def test_readme_en_results_numbers_match_notebook_and_requirements(self) -> None:
        text = README_EN_PATH.read_text(encoding="utf-8")
        results_sec = extract_section(text, "Results")
        found = extract_numbers(results_sec)
        missing = sorted(self.expected_numbers - found)
        self.assertEqual(missing, [], f"Numbers missing from README.md Results: {missing}")

    def test_readme_cn_results_numbers_match_notebook_and_requirements(self) -> None:
        text = README_CN_PATH.read_text(encoding="utf-8")
        results_sec = extract_section(text, "实现效果")
        found = extract_numbers(results_sec)
        missing = sorted(self.expected_numbers - found)
        self.assertEqual(missing, [], f"Numbers missing from README-CN.md 实现效果: {missing}")

    def test_readmes_disclose_zero_saved_outputs_and_preserve_book_context(self) -> None:
        en = README_EN_PATH.read_text(encoding="utf-8")
        cn = README_CN_PATH.read_text(encoding="utf-8")
        self.assertIn("The Principles, Training and Applications of Large Language Models", en)
        self.assertIn("Chapter 3", en)
        self.assertIn("0 cells with saved outputs", en)
        self.assertIn("大语言模型原理、训练及应用——基于GPT", cn)
        self.assertIn("第 3 章", cn)
        self.assertIn("0 个单元格有已保存输出", cn)


if __name__ == "__main__":
    unittest.main()
