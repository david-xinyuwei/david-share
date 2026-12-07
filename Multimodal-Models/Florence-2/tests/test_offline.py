import ast
import json
import os
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FULL_FT_NB = ROOT / "Florence_2_Full_Fine_tunning.ipynb"
LORA_NB = ROOT / "Florence2_LoRA_ObjectDetection.ipynb"
INTRO_MD = ROOT / "intro.md"
TRAIN_TASK_MD = ROOT / "train-task.md"
REQUIREMENTS_TXT = ROOT / "requirements.txt"
EXPLANATION_EN = ROOT / "docs" / "EXPLANATION.md"
EXPLANATION_CN = ROOT / "docs" / "EXPLANATION_CN.md"
TESTING_EN = ROOT / "docs" / "TESTING.md"
TESTING_CN = ROOT / "docs" / "TESTING_CN.md"
README_EN = ROOT / "README.MD"
README_CN = ROOT / "README-CN.md"


def load_notebook(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def cell_source(cell: dict) -> str:
    return "".join(cell.get("source", []))


def cell_text_outputs(cell: dict) -> str:
    parts = []
    for out in cell.get("outputs", []):
        if "text" in out:
            parts.append("".join(out["text"]))
        elif "data" in out and "text/plain" in out["data"]:
            parts.append("".join(out["data"]["text/plain"]))
        elif out.get("output_type") == "error":
            parts.append(f"{out.get('ename', '')}: {out.get('evalue', '')}")
    return "\n".join(parts)


def strip_jupyter_magics(src: str) -> str:
    cleaned = []
    for line in src.splitlines():
        stripped = line.lstrip()
        if stripped.startswith(("!", "%")):
            cleaned.append("# " + line)
        else:
            cleaned.append(line)
    return "\n".join(cleaned)


def extract_fenced_blocks(text: str) -> list[str]:
    blocks = []
    cur = None
    for line in text.splitlines():
        if line.strip().startswith("```"):
            if cur is None:
                cur = []
            else:
                blocks.append("\n".join(cur))
                cur = None
        elif cur is not None:
            cur.append(line)
    return blocks


class TestNotebookStructureAndSyntax(unittest.TestCase):
    def test_full_finetune_notebook_structure(self):
        nb = load_notebook(FULL_FT_NB)
        self.assertGreaterEqual(nb.get("nbformat", 0), 4)
        cells = nb["cells"]
        self.assertEqual(len(cells), 8)
        code_cells = [c for c in cells if c.get("cell_type") == "code"]
        self.assertEqual(len(code_cells), 7)
        for c in code_cells:
            self.assertTrue(cell_source(c).strip())
        joined = "\n".join(cell_source(c) for c in code_cells)
        self.assertIn("HuggingFaceM4/DocumentVQA", joined)
        self.assertIn("microsoft/Florence-2-large-ft", joined)
        self.assertIn("DocVQADataset", joined)

    def test_lora_notebook_structure(self):
        nb = load_notebook(LORA_NB)
        self.assertGreaterEqual(nb.get("nbformat", 0), 4)
        cells = nb["cells"]
        self.assertEqual(len(cells), 41)
        code_cells = [c for c in cells if c.get("cell_type") == "code"]
        self.assertEqual(len(code_cells), 27)
        joined = "\n".join(cell_source(c) for c in code_cells)
        for token in (
            "microsoft/Florence-2-base-ft",
            "box-versus-wheel-auto-dataset",
            "LoraConfig",
            "get_peft_model",
            "MeanAveragePrecision",
            "PeftModel",
        ):
            self.assertIn(token, joined)

    def test_all_notebook_code_cells_parse_with_ast(self):
        for nb_path in (FULL_FT_NB, LORA_NB):
            nb = load_notebook(nb_path)
            for idx, cell in enumerate(nb["cells"]):
                if cell.get("cell_type") != "code":
                    continue
                cleaned = strip_jupyter_magics(cell_source(cell))
                try:
                    ast.parse(cleaned, filename=f"{nb_path.name}#cell-{idx}")
                except SyntaxError as exc:
                    self.fail(f"SyntaxError in {nb_path.name} cell {idx}: {exc}")

    def test_train_task_python_blocks_parse_with_ast(self):
        blocks = extract_fenced_blocks(TRAIN_TASK_MD.read_text(encoding="utf-8"))
        # Blocks 0 (Train Code) and 2 (Inference code) are Python scripts; blocks 1 and 3 are output logs.
        self.assertEqual(len(blocks), 4)
        for idx in (0, 2):
            try:
                ast.parse(blocks[idx], filename=f"train-task.md#block-{idx}")
            except SyntaxError as exc:
                self.fail(f"SyntaxError in train-task.md block {idx}: {exc}")


class TestSavedOutputsAndEvidenceParity(unittest.TestCase):
    def test_full_finetune_saved_outputs_and_metrics(self):
        nb = load_notebook(FULL_FT_NB)
        gpu_out = cell_text_outputs(nb["cells"][1])
        self.assertIn("NVIDIA H100 NVL", gpu_out)
        self.assertIn("95830MiB", gpu_out)
        self.assertIn("Mar 11", gpu_out)
        self.assertIn("2025", gpu_out)

        train_out = cell_text_outputs(nb["cells"][6])
        self.assertIn("3947/3947", train_out)
        self.assertIn("2:42:15", train_out)
        self.assertIn("535/535", train_out)
        self.assertIn("11:39", train_out)
        self.assertIn("NameError: name 'shutil' is not defined", train_out)

        m_tr = re.search(r"Average Training Loss:\s*([0-9.]+)", train_out)
        self.assertIsNotNone(m_tr)
        self.assertAlmostEqual(float(m_tr.group(1)), 0.8966, places=4)

        m_val = re.search(r"\n(0\.71058\d+)\nCheckpoint saved", train_out)
        self.assertIsNotNone(m_val)
        self.assertAlmostEqual(float(m_val.group(1)), 0.7106, places=4)

        infer_out = cell_text_outputs(nb["cells"][7])
        self.assertIn("Question: <DocVQA>The component on the far right in the picture.", infer_out)
        self.assertIn("Answer: LLM", infer_out)

    def test_lora_trainable_params_and_loss_trajectory(self):
        nb = load_notebook(LORA_NB)
        gpu_out = cell_text_outputs(nb["cells"][2])
        self.assertIn("NVIDIA A100 80GB PCIe", gpu_out)
        self.assertIn("81920MiB", gpu_out)
        self.assertIn("Mar 17", gpu_out)
        self.assertIn("2025", gpu_out)

        param_out = cell_text_outputs(nb["cells"][27])
        m = re.search(
            r"trainable params:\s*([\d,]+)\s*\|\|\s*all params:\s*([\d,]+)\s*\|\|\s*trainable%:\s*([0-9.]+)",
            param_out,
        )
        self.assertIsNotNone(m)
        trainable = int(m.group(1).replace(",", ""))
        total = int(m.group(2).replace(",", ""))
        pct = float(m.group(3))
        self.assertEqual(trainable, 1929928)
        self.assertEqual(total, 272733896)
        self.assertAlmostEqual(trainable / total * 100.0, pct, places=4)
        self.assertAlmostEqual(pct, 0.7076, places=4)

        loop_out = cell_text_outputs(nb["cells"][30])
        train_losses = [float(x) for x in re.findall(r"Average Training Loss:\s*([0-9.]+)", loop_out)]
        val_losses = [float(x) for x in re.findall(r"Average Validation Loss:\s*([0-9.]+)", loop_out)]
        self.assertEqual(len(train_losses), 30)
        self.assertEqual(len(val_losses), 30)
        self.assertAlmostEqual(train_losses[0], 6.3805, places=4)
        self.assertAlmostEqual(train_losses[-1], 1.4797, places=4)
        self.assertAlmostEqual(min(train_losses), 1.4554, places=4)
        self.assertAlmostEqual(val_losses[0], 4.9283, places=4)
        self.assertAlmostEqual(min(val_losses), 1.8690, places=4)
        self.assertEqual(val_losses.index(min(val_losses)) + 1, 16)
        self.assertAlmostEqual(val_losses[-1], 1.8783, places=4)
        self.assertEqual(len(re.findall(r"68/68", loop_out)), 30)
        self.assertEqual(len(re.findall(r"6/6", loop_out)), 30)

    def test_lora_evaluation_and_saved_adapter(self):
        nb = load_notebook(LORA_NB)
        zeroshot_od = cell_text_outputs(nb["cells"][13])
        for cls_name in ("backpack", "dog", "hat", "person"):
            self.assertIn(cls_name, zeroshot_od)

        map_out = cell_text_outputs(nb["cells"][35])
        self.assertIn("map50_95: 0.88", map_out)
        self.assertIn("map50: 0.95", map_out)
        self.assertIn("map75: 0.93", map_out)

        save_out = cell_text_outputs(nb["cells"][38])
        self.assertIn("adapter_model.safetensors", save_out)
        self.assertIn("7747264", save_out)

        date_out = cell_text_outputs(nb["cells"][39])
        self.assertIn("Mon Mar 17 14:41:25 UTC 2025", date_out)

        infer_out = cell_text_outputs(nb["cells"][40])
        m = re.search(r"\[推理结果 JSON\]\s*=\s*(\{.*\})", infer_out, re.S)
        self.assertIsNotNone(m)
        payload = json.loads(m.group(1))
        od = payload["<OD>"]
        self.assertEqual(len(od["bboxes"]), 8)
        self.assertEqual(len(od["labels"]), 8)
        self.assertEqual(od["labels"].count("box"), 5)
        self.assertEqual(od["labels"].count("wheel"), 2)
        self.assertEqual(od["labels"].count("dog"), 1)

    def test_train_task_saved_run_outputs(self):
        text = TRAIN_TASK_MD.read_text(encoding="utf-8")
        tr = [float(x) for x in re.findall(r"\[Epoch \d+\] Train Loss:\s*([0-9.]+)", text)]
        va = [float(x) for x in re.findall(r"\[Epoch \d+\] Val Loss:\s*([0-9.]+)", text)]
        self.assertEqual(len(tr), 7)
        self.assertEqual(len(va), 7)
        self.assertAlmostEqual(tr[0], 3.4285, places=4)
        self.assertAlmostEqual(tr[-1], 2.1209, places=4)
        self.assertAlmostEqual(va[0], 2.6094, places=4)
        self.assertAlmostEqual(va[-1], 2.3098, places=4)
        self.assertEqual(len(re.findall(r"144/144", text)), 7)
        self.assertEqual(len(re.findall(r"35/35", text)), 7)
        self.assertIn("Blue Jay <loc 753 557 1237 875>", text)
        self.assertIn("Blue Jay <loc 0 547 746 1079>", text)

    def test_explanation_archive_docvqa_run_metrics(self):
        for page in (EXPLANATION_EN, EXPLANATION_CN):
            text = page.read_text(encoding="utf-8")
            for needle in (
                "1974/1974",
                "2:49:29",
                "1.8126093233277853",
                "268/268",
                "12:55",
                "0.7707678641178715",
                "'human face', 'person', 'suit', 'tie'",
                "26th May, 2010Dear Evie.",
            ):
                self.assertIn(needle, text, f"Missing {needle!r} in {page.name}")


class TestPureLogicHelpers(unittest.TestCase):
    def _load_annotation_to_od_style(self):
        blocks = extract_fenced_blocks(TRAIN_TASK_MD.read_text(encoding="utf-8"))
        tree = ast.parse(blocks[0])
        func_node = next(
            n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "annotation_to_od_style"
        )
        mod = ast.Module(body=[func_node], type_ignores=[])
        ns = {"ast": ast}
        exec(compile(mod, filename="train-task.md", mode="exec"), ns)
        return ns["annotation_to_od_style"]

    def test_annotation_to_od_style_from_train_task(self):
        fn = self._load_annotation_to_od_style()
        single = "{'bboxes': [[10, 20, 30, 40]], 'labels': ['Blue Jay']}"
        self.assertEqual(fn(single), "Blue Jay <loc 10 20 40 60>")

        multi = "{'bboxes': [[0, 5, 10, 15], [100, 200, 50, 60]], 'labels': ['bird']}"
        self.assertEqual(fn(multi), "bird <loc 0 5 10 20> object <loc 100 200 150 260>")

        self.assertEqual(fn("{'bboxes': [], 'labels': []}"), "no_bbox")
        self.assertEqual(fn("not valid python"), "no_bbox")

    def test_roboflow_florence2_od_jsonl_samples(self):
        nb = load_notebook(LORA_NB)
        stdout = cell_text_outputs(nb["cells"][23])
        json_lines = [ln.strip() for ln in stdout.splitlines() if ln.strip().startswith("{")]
        self.assertEqual(len(json_lines), 5)
        loc_pat = re.compile(r"(box|wheel)<loc_(\d+)><loc_(\d+)><loc_(\d+)><loc_(\d+)>")
        for line in json_lines:
            row = json.loads(line)
            self.assertEqual(row["prefix"], "<OD>")
            self.assertTrue(row["image"].endswith(".jpg"))
            matches = loc_pat.findall(row["suffix"])
            self.assertGreaterEqual(len(matches), 1)
            for _cls, x1, y1, x2, y2 in matches:
                coords = [int(x1), int(y1), int(x2), int(y2)]
                for v in coords:
                    self.assertGreaterEqual(v, 0)
                    self.assertLessEqual(v, 999)
                self.assertLess(coords[0], coords[2])
                self.assertLess(coords[1], coords[3])

    def test_config_vision_model_type_patch_logic(self):
        full_src = cell_source(load_notebook(FULL_FT_NB)["cells"][7])
        self.assertIn("config.vision_config.model_type != 'davit'", full_src)
        self.assertIn("config.vision_config.model_type = 'davit'", full_src)

        task_src = TRAIN_TASK_MD.read_text(encoding="utf-8")
        self.assertIn('config_data["vision_config"].get("model_type") != "davit"', task_src)
        self.assertIn('config_data["vision_config"]["model_type"] = "davit"', task_src)


class TestBookReferencedFilesAndAssets(unittest.TestCase):
    def test_keep_book_files_exist_with_exact_names(self):
        root_entries = set(os.listdir(ROOT))
        for exact_name in (
            "README.MD",
            "README-CN.md",
            "Florence_2_Full_Fine_tunning.ipynb",
            "Florence2_LoRA_ObjectDetection.ipynb",
            "intro.md",
            "train-task.md",
            "requirements.txt",
            "images",
            "docs",
            "tests",
        ):
            self.assertIn(exact_name, root_entries, f"Missing exact entry {exact_name}")

        for p in (
            README_EN,
            README_CN,
            FULL_FT_NB,
            LORA_NB,
            INTRO_MD,
            TRAIN_TASK_MD,
            REQUIREMENTS_TXT,
            EXPLANATION_EN,
            EXPLANATION_CN,
            TESTING_EN,
            TESTING_CN,
        ):
            self.assertTrue(p.is_file(), f"Missing file {p}")
            self.assertGreater(p.stat().st_size, 0, f"Empty file {p}")

    def test_intro_and_requirements_content(self):
        intro = INTRO_MD.read_text(encoding="utf-8")
        for token in ("232", "771", "FLD-5B", "DaViT"):
            self.assertIn(token, intro)
        for img_rel in re.findall(r"!\[[^\]]*\]\((images/[^)]+)\)", intro):
            self.assertTrue((ROOT / img_rel).is_file(), f"Missing intro image {img_rel}")

        reqs = {ln.strip().lower() for ln in REQUIREMENTS_TXT.read_text(encoding="utf-8").splitlines() if ln.strip()}
        for pkg in ("torch", "transformers", "peft", "roboflow", "supervision", "datasets"):
            self.assertIn(pkg, reqs)

    def test_readme_referenced_images_exist(self):
        img_pat = re.compile(r'!\[[^\]]*\]\((images/[^)]+)\)|<img\s[^>]*src="(images/[^"]+)"', re.I)
        for page in (README_EN, README_CN):
            text = page.read_text(encoding="utf-8")
            refs = [m.group(1) or m.group(2) for m in img_pat.finditer(text)]
            self.assertGreaterEqual(len(refs), 1, f"No local images found in {page.name}")
            for rel in refs:
                target = ROOT / rel
                self.assertTrue(target.is_file(), f"Missing image {rel} referenced by {page.name}")
                self.assertGreater(target.stat().st_size, 0)


if __name__ == "__main__":
    unittest.main()
