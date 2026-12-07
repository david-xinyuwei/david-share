"""Offline standard-library unit tests for Code-of-Book-Edge-AI/Chapter7-Vision-Language-Models.

Runs with the Python 3 standard library only (no GPU, no network, no third-party packages).
Verifies AST syntax of all chapter and snapshot Python scripts, isolated pure-Python logic,
JSON and Git LFS pointer handling, prompt/ground-truth alignment, sample templates,
project snapshot integrity, Dice arithmetic, and README evidence parity.
"""

from __future__ import annotations

import ast
import json
import math
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SAMPLES_DIR = ROOT / "samples"
PROJECTS_DIR = ROOT / "projects"

INFERENCE_DIR = PROJECTS_DIR / "Phi3-vision-Inference-on-Edge"
FINETUNING_DIR = PROJECTS_DIR / "Phi3-vision-Fine-tuning"
BIOMEDPARSE_DIR = PROJECTS_DIR / "BiomedParse-Fine-Tuning"

EXPECTED_ROOT_PYTHON_SCRIPTS = [
    ROOT / "7.1.2_burberry_download_dataset.py",
    ROOT / "7.1.2_phi35_vision_train_config.py",
    ROOT / "7.3.3_biomedparse_2d_key_snippets.py",
    ROOT / "7.3.4_prepare_3d_data.py",
    ROOT / "7.3.4_finetune_3d_core.py",
]

EXPECTED_PROJECT_PYTHON_SCRIPTS = [
    INFERENCE_DIR / "1phi3v.py",
    INFERENCE_DIR / "scripts" / "test_phi4mm.py",
    INFERENCE_DIR / "scripts" / "test_qwen2vl_2b.py",
    INFERENCE_DIR / "scripts" / "test_qwen2vl_7b.py",
    INFERENCE_DIR / "scripts" / "test_qwen2vl_7b_awq.py",
    BIOMEDPARSE_DIR / "finetune_2d.py",
    BIOMEDPARSE_DIR / "finetune_3d.py",
    BIOMEDPARSE_DIR / "visualize_2d.py",
    BIOMEDPARSE_DIR / "visualize_3d.py",
]

EXPECTED_LISTING_RELPATHS = [
    "7.1.1_passport_ocr_prompt.txt",
    "7.1.1_passport_ground_truth.json",
    "7.1.2_burberry_download_dataset.py",
    "samples/7.1.2_phi3_vision_training_sample_format.txt",
    "7.1.2_phi35_vision_train_config.py",
    "samples/7.3.3_biomedparse_2d_data_layout.txt",
    "7.3.3_biomedparse_2d_key_snippets.py",
    "7.3.4_prepare_3d_data.py",
    "7.3.4_finetune_3d_core.py",
]

EXPECTED_SNAPSHOT_DIRS = [
    "projects/Phi3-vision-Inference-on-Edge/",
    "projects/Phi3-vision-Fine-tuning/",
    "projects/BiomedParse-Fine-Tuning/",
]

EXPECTED_PASSPORT_FIELDS = [
    "Type",
    "Code",
    "Passport_No",
    "Surname",
    "Given_Names",
    "Nationality",
    "Date_of_birth",
    "Place_of_birth",
    "Date_of_issue",
    "Date_of_expiration",
    "Sex",
    "Authority",
    "Endorsements",
]

LFS_HEADER = "version https://git-lfs.github.com/spec/v1"


def _read_json_or_lfs(path: Path) -> tuple[str, dict]:
    """Parse a JSON file or validate a Git LFS pointer if the file is not hydrated."""
    text = path.read_text(encoding="utf-8")
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if lines and lines[0] == LFS_HEADER:
        meta: dict[str, str] = {}
        for line in lines[1:]:
            key, _, value = line.partition(" ")
            meta[key] = value.strip()
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", meta.get("oid", "")):
            raise AssertionError(f"Invalid Git LFS oid in {path.name}: {meta.get('oid')}")
        if not meta.get("size", "").isdigit() or int(meta["size"]) <= 0:
            raise AssertionError(f"Invalid Git LFS size in {path.name}: {meta.get('size')}")
        return "lfs", meta
    return "json", json.loads(text)


def _extract_top_level_function(
    script_path: Path, func_name: str, extra_globals: dict | None = None
):
    """Compile and return one top-level function from a script without importing heavy deps."""
    source = script_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(script_path))
    func_node = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == func_name
    )
    mod = ast.Module(body=[func_node], type_ignores=[])
    ast.fix_missing_locations(mod)
    ns: dict = {}
    if extra_globals:
        ns.update(extra_globals)
    exec(compile(mod, str(script_path), "exec"), ns)
    return ns[func_name]


class _FakeTensor:
    """Minimal numeric list wrapper so extracted dice_loss runs without torch."""

    def __init__(self, values: list[float]):
        self.values = [float(v) for v in values]

    def __mul__(self, other: "_FakeTensor") -> "_FakeTensor":
        return _FakeTensor([a * b for a, b in zip(self.values, other.values)])

    def sum(self) -> float:
        return sum(self.values)


class _FakeTorch:
    @staticmethod
    def sigmoid(tensor: _FakeTensor) -> _FakeTensor:
        return _FakeTensor([1.0 / (1.0 + math.exp(-v)) for v in tensor.values])


class TestScriptSyntaxAndPureLogic(unittest.TestCase):
    """AST validation and isolated execution of chapter and snapshot Python logic."""

    def test_all_python_scripts_exist_and_parse(self):
        expected = sorted(
            p.relative_to(ROOT).as_posix()
            for p in EXPECTED_ROOT_PYTHON_SCRIPTS + EXPECTED_PROJECT_PYTHON_SCRIPTS
        )
        found = sorted(
            p.relative_to(ROOT).as_posix()
            for p in ROOT.rglob("*.py")
            if not p.relative_to(ROOT).as_posix().startswith("tests/")
        )
        self.assertEqual(found, expected)
        self.assertEqual(len(found), 14)

        for rel in found:
            path = ROOT / rel
            source = path.read_text(encoding="utf-8")
            tree = ast.parse(source, filename=str(path))
            self.assertIsInstance(tree, ast.Module)

    def test_root_scripts_keep_book_hyperparameters_and_structure(self):
        burberry_dl = (ROOT / "7.1.2_burberry_download_dataset.py").read_text(encoding="utf-8")
        for needle in (
            "import pandas as pd",
            'os.makedirs("./data/burberry_dataset/images", exist_ok=True)',
            "DBQ/Burberry.Product.prices.United.States",
            "./data/burberry_dataset/burberry_dataset.csv",
        ):
            self.assertIn(needle, burberry_dl)

        phi35_cfg = (ROOT / "7.1.2_phi35_vision_train_config.py").read_text(encoding="utf-8")
        for needle in (
            '"microsoft/Phi-3.5-vision-instruct"',
            'device_map="cuda"',
            "torch_dtype=torch.float16",
            'attn_implementation="flash_attention_2"',
            "lr=5e-5",
            "gradient_accumulation_steps = 64",
            "eval_steps = 150",
            'wandb.init(project="davidwei-phi35-v")',
        ):
            self.assertIn(needle, phi35_cfg)

        biomed_2d = (ROOT / "7.3.3_biomedparse_2d_key_snippets.py").read_text(encoding="utf-8")
        for needle in (
            "NUM_EPOCHS = 100",
            "LEARNING_RATE = 1e-5",
            "BATCH_SIZE = 1",
            "img.astype(np.float32)",
            'fname.split("_")[1:]',
            "def dice_loss(pred, target):",
        ):
            self.assertIn(needle, biomed_2d)

        prep_3d = (ROOT / "7.3.4_prepare_3d_data.py").read_text(encoding="utf-8")
        for needle in (
            "def prepare_3d_data(nii_path, label_path, output_npz):",
            "(label_data == 1).astype(np.uint8)",
            "(label_data == 2).astype(np.uint8)",
            "['left adrenal gland', 'right adrenal gland']",
            '"train_adrenal.npz"',
        ):
            self.assertIn(needle, prep_3d)

        ft_3d = (ROOT / "7.3.4_finetune_3d_core.py").read_text(encoding="utf-8")
        for needle in (
            "def finetune_3d(model, train_npz_path, test_npz_path):",
            "lr=1e-5",
            "for epoch in range(100):",
            "loss = dice_loss(pred, mask_t)",
            '"output/finetune_3d/final.pth"',
        ):
            self.assertIn(needle, ft_3d)

    def test_isolated_organ_prompt_extraction_and_dice_loss(self):
        get_organ_prompt = _extract_top_level_function(
            BIOMEDPARSE_DIR / "visualize_2d.py", "get_organ_prompt"
        )
        self.assertEqual(get_organ_prompt("slice025_left_kidney.png"), "left kidney")
        self.assertEqual(get_organ_prompt("slice025_right_kidney.png"), "right kidney")
        self.assertEqual(get_organ_prompt("slice030_liver.png"), "liver")

        dice_loss_fn = _extract_top_level_function(
            ROOT / "7.3.3_biomedparse_2d_key_snippets.py",
            "dice_loss",
            {"torch": _FakeTorch},
        )
        # Strong positive logits on target pixels -> low Dice loss (~0)
        low_loss = dice_loss_fn(_FakeTensor([20.0, 20.0, -20.0]), _FakeTensor([1.0, 1.0, 0.0]))
        self.assertLess(low_loss, 0.001)
        # Inverted logits -> high Dice loss (near 1 - 1/(2+1) = 2/3 for 2 pixels with smooth=1)
        high_loss = dice_loss_fn(_FakeTensor([-20.0, -20.0, 20.0]), _FakeTensor([1.0, 1.0, 0.0]))
        self.assertAlmostEqual(high_loss, 1.0 - (1.0 / 4.0), places=5)

    def test_requirements_files_list_expected_packages(self):
        root_pkgs = [
            line.strip().lower()
            for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
        self.assertEqual(
            root_pkgs,
            [
                "torch",
                "transformers",
                "datasets",
                "pandas",
                "requests",
                "pillow",
                "wandb",
                "numpy",
                "nibabel",
            ],
        )

        inf_pkgs = [
            line.strip()
            for line in (INFERENCE_DIR / "requirements.txt").read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
        self.assertEqual(len(inf_pkgs), 9)
        self.assertIn("onnxruntime_genai", inf_pkgs)
        self.assertIn("vllm", inf_pkgs)

        bio_pkgs = [
            line.strip()
            for line in (BIOMEDPARSE_DIR / "requirements.txt").read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
        self.assertEqual(len(bio_pkgs), 5)
        self.assertIn("hydra", bio_pkgs)


class TestDataPromptsAndSamples(unittest.TestCase):
    """Validate chapter JSON/LFS data, prompt templates, and sample layouts."""

    def test_passport_ground_truth_json_or_lfs(self):
        gt_path = ROOT / "7.1.1_passport_ground_truth.json"
        self.assertTrue(gt_path.is_file())
        kind, payload = _read_json_or_lfs(gt_path)
        self.assertIn(kind, ("json", "lfs"))
        if kind == "json":
            self.assertEqual(list(payload.keys()), EXPECTED_PASSPORT_FIELDS)
            self.assertEqual(len(payload), 13)
            self.assertEqual(payload["Type"], "P")
            self.assertEqual(payload["Code"], "USA")
            self.assertEqual(payload["Passport_No"], "31195855")
            self.assertEqual(payload["Surname"], "GUPTA")
            self.assertEqual(payload["Given_Names"], "RAHUL RAM")
            self.assertEqual(payload["Nationality"], "UNITED STATES OF AMERICA")
            self.assertEqual(payload["Date_of_birth"], "22 JAN 1974")
            self.assertEqual(payload["Place_of_birth"], "MUMBAI, INDIA")
            self.assertEqual(payload["Date_of_issue"], "18 SEP 2005")
            self.assertEqual(payload["Date_of_expiration"], "17 SEP 2014")
            self.assertEqual(payload["Sex"], "M")
            self.assertEqual(payload["Authority"], "United States Department of State")
            self.assertEqual(payload["Endorsements"], "SEE PAGE 51")

    def test_passport_ocr_prompt_matches_ground_truth_fields(self):
        prompt_text = (ROOT / "7.1.1_passport_ocr_prompt.txt").read_text(encoding="utf-8")
        self.assertIn("13 fields", prompt_text)
        m = re.search(r"\{.*\}", prompt_text, re.DOTALL)
        self.assertIsNotNone(m, "JSON template not found in 7.1.1_passport_ocr_prompt.txt")
        template = json.loads(m.group(0))
        self.assertEqual(list(template.keys()), EXPECTED_PASSPORT_FIELDS)
        self.assertTrue(all(v == "" for v in template.values()))

    def test_burberry_training_sample_format(self):
        sample_path = SAMPLES_DIR / "7.1.2_phi3_vision_training_sample_format.txt"
        text = sample_path.read_text(encoding="utf-8")
        for needle in (
            "<|user|>",
            "<|image_1|>",
            "What is shown in this image?",
            "<|assistant|>",
            "Product: {title}",
            "Category: {category3_code}",
            "Full Price: {full_price}",
            "<|end|>",
        ):
            self.assertIn(needle, text)

    def test_biomedparse_2d_data_layout_sample(self):
        layout_path = SAMPLES_DIR / "7.3.3_biomedparse_2d_data_layout.txt"
        text = layout_path.read_text(encoding="utf-8")
        for needle in (
            "data_dir/",
            "train/",
            "train_mask/",
            "test/",
            "test_mask/",
            "slice001_left_kidney.png",
            '"left kidney"',
            "slice002_liver.png",
            '"liver"',
            "18",
            "6",
        ):
            self.assertIn(needle, text)


class TestProjectSnapshotsIntegrity(unittest.TestCase):
    """Verify the three bundled project snapshots and their recorded benchmark figures."""

    def test_three_project_snapshot_directories_and_headers(self):
        expected_docs = [
            (INFERENCE_DIR / "README.MD", "Multimodal-Models/Phi3-vision-Inference-on-Edge"),
            (INFERENCE_DIR / "README-CN.md", "Multimodal-Models/Phi3-vision-Inference-on-Edge"),
            (FINETUNING_DIR / "README.MD", "Multimodal-Models/Phi3-vision-Fine-tuning"),
            (FINETUNING_DIR / "README-CN.md", "Multimodal-Models/Phi3-vision-Fine-tuning"),
            (BIOMEDPARSE_DIR / "README.md", "Multimodal-Models/BiomedParse-Fine-Tuning"),
            (BIOMEDPARSE_DIR / "README-CN.md", "Multimodal-Models/BiomedParse-Fine-Tuning"),
        ]
        for path, origin_fragment in expected_docs:
            self.assertTrue(path.is_file(), f"Missing snapshot README: {path}")
            head = path.read_text(encoding="utf-8")[:400]
            self.assertIn("2026-09", head)
            self.assertIn(origin_fragment, head)

    def test_phi3_inference_snapshot_and_notebook_records(self):
        readme = (INFERENCE_DIR / "README.MD").read_text(encoding="utf-8")
        for needle in (
            "NC40ads_H100_v5",
            "NVIDIA H100 NVL 94GB",
            "NVIDIA A100 80GB GPU",
            "January 2026",
            "15.49GB",
            "32.94s",
            "13/13 (100%)",
            "6.49GB",
            "1.27s",
            "11/13 (85%)",
            "6.36s",
            "11.34s",
            "2.96 seconds",
            "8.5 seconds",
            "USAGUPTA",
            "fix_mrz_country_code",
        ):
            self.assertIn(needle, readme)

        nb_path = INFERENCE_DIR / "Phi3-vision-Inference-on-Edge.ipynb"
        self.assertTrue(nb_path.is_file())
        kind, nb = _read_json_or_lfs(nb_path)
        self.assertIn(kind, ("json", "lfs"))
        if kind == "json":
            cells = nb.get("cells", [])
            self.assertEqual(len(cells), 14)
            joined_outputs = "\n".join(
                "".join(o.get("text") or o.get("data", {}).get("text/plain", []))
                for c in cells
                for o in c.get("outputs", [])
            )
            for needle in (
                "NVIDIA A100 80GB PCIe",
                "8.578864812850952",
                "v0.5.0.post1",
                "7.7732 GB",
                "Inference time: 2.96 seconds",
            ):
                self.assertIn(needle, joined_outputs)

    def test_phi3_finetuning_snapshot_records(self):
        readme = (FINETUNING_DIR / "README.MD").read_text(encoding="utf-8")
        for needle in (
            "NC40ads_H100_v5",
            "NVIDIA H100 NVL 94GB",
            "DBQ/Burberry.Product.prices.United.States",
            "microsoft/Phi-3.5-vision-instruct",
            "lr=5e-5",
            "accumulation_steps = 64",
            "eval_interval = 150",
            "max_length=512",
            "$115.00",
            "Nike Dunk Low DD1503-101",
            "preprocessor_config.json",
        ):
            self.assertIn(needle, readme)

    def test_biomedparse_snapshot_records_and_dice_arithmetic(self):
        readme = (BIOMEDPARSE_DIR / "README.md").read_text(encoding="utf-8")
        for needle in (
            "Standard_NV36ads_A10_v5",
            "NVIDIA A10 24GB",
            "December 2024",
            "371M",
            "4.4GB",
            "42.5%",
            "91.0%",
            "+48.5%",
            "73.9%",
            "90.2%",
            "+16.3%",
            "1247 voxels",
            "892 voxels",
        ):
            self.assertIn(needle, readme)

        # Cross-check 2D 6-slice averages printed in BiomedParse README
        before_2d = [34.9, 47.6, 41.7, 53.2, 39.8, 37.9]
        after_2d = [97.7, 97.5, 95.9, 92.0, 94.2, 68.7]
        self.assertAlmostEqual(sum(before_2d) / len(before_2d), 42.5, delta=0.05)
        self.assertAlmostEqual(sum(after_2d) / len(after_2d), 91.0, delta=0.05)
        self.assertAlmostEqual(91.0 - 42.5, 48.5, places=1)

        # Cross-check 3D adrenal averages printed in BiomedParse README
        before_3d = [70.8, 76.9]
        after_3d = [87.7, 92.6]
        self.assertAlmostEqual(sum(before_3d) / len(before_3d), 73.9, delta=0.06)
        self.assertAlmostEqual(sum(after_3d) / len(after_3d), 90.2, delta=0.06)
        self.assertAlmostEqual(90.2 - 73.9, 16.3, places=1)


class TestEvidenceParity(unittest.TestCase):
    """Ensure bilingual READMEs and testing docs match the files and test count."""

    def test_key_numbers_present_in_both_readmes(self):
        en = (ROOT / "README.md").read_text(encoding="utf-8")
        cn = (ROOT / "README-CN.md").read_text(encoding="utf-8")
        key_tokens = [
            "2026-09-18",
            "13/13",
            "100%",
            "15.49",
            "32.94",
            "6.49",
            "1.27",
            "11/13",
            "85%",
            "2.96",
            "8.5",
            "5e-5",
            "64",
            "150",
            "$115.00",
            "371M",
            "42.5%",
            "91.0%",
            "+48.5%",
            "73.9%",
            "90.2%",
            "+16.3%",
            "1247",
            "892",
        ]
        for token in key_tokens:
            self.assertIn(token, en, f"Missing {token!r} in README.md")
            self.assertIn(token, cn, f"Missing {token!r} in README-CN.md")

    def test_all_listings_and_snapshots_linked_in_both_readmes(self):
        en = (ROOT / "README.md").read_text(encoding="utf-8")
        cn = (ROOT / "README-CN.md").read_text(encoding="utf-8")
        for rel in EXPECTED_LISTING_RELPATHS + ["requirements.txt"]:
            self.assertTrue((ROOT / rel).is_file(), f"Missing file: {rel}")
            self.assertIn(f"({rel})", en, f"README.md does not link {rel}")
            self.assertIn(f"({rel})", cn, f"README-CN.md does not link {rel}")
        for rel_dir in EXPECTED_SNAPSHOT_DIRS:
            self.assertTrue((ROOT / rel_dir).is_dir(), f"Missing snapshot dir: {rel_dir}")
            self.assertIn(f"({rel_dir})", en, f"README.md does not link {rel_dir}")
            self.assertIn(f"({rel_dir})", cn, f"README-CN.md does not link {rel_dir}")

    def test_test_count_matches_readmes_and_testing_docs(self):
        suite = unittest.defaultTestLoader.discover(start_dir=str(ROOT / "tests"))
        total = suite.countTestCases()
        self.assertGreaterEqual(total, 15)

        en = (ROOT / "README.md").read_text(encoding="utf-8")
        cn = (ROOT / "README-CN.md").read_text(encoding="utf-8")
        doc_en = (ROOT / "docs" / "TESTING.md").read_text(encoding="utf-8")
        doc_cn = (ROOT / "docs" / "TESTING_CN.md").read_text(encoding="utf-8")

        self.assertIn(f"Ran {total} tests", en)
        self.assertIn(f"Ran {total} tests", cn)
        self.assertIn(f"Ran {total} tests", doc_en)
        self.assertIn(f"Ran {total} tests", doc_cn)
        self.assertIn(f"-{total}%20unittest-", en)
        self.assertIn(f"-{total}%20%E9%A1%B9%20unittest-", cn)


if __name__ == "__main__":
    unittest.main()
