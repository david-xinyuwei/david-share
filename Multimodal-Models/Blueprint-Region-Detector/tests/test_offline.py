"""Offline unit tests for Blueprint-Region-Detector (standard library only).

Validates script syntax, CLI contracts, pure-Python filtering/NMS/scaling logic
extracted safely from detect_v13.py and detect_v11.py without importing cv2,
numpy, torch, or SAM, image asset integrity/dimensions, and README/docs parity.
"""

from __future__ import annotations

import ast
import pathlib
import re
import struct
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
V13_PATH = ROOT / "detect_v13.py"
V11_PATH = ROOT / "detect_v11.py"
IMAGES_DIR = ROOT / "images"
DOCS_DIR = ROOT / "docs"
README_EN = ROOT / "README.md"
README_CN = ROOT / "README-CN.md"
EXPLANATION_EN = DOCS_DIR / "EXPLANATION.md"
EXPLANATION_CN = DOCS_DIR / "EXPLANATION_CN.md"
TESTING_EN = DOCS_DIR / "TESTING.md"
TESTING_CN = DOCS_DIR / "TESTING_CN.md"


def _parse_ast(path: pathlib.Path) -> tuple[str, ast.Module]:
    src = path.read_text(encoding="utf-8")
    return src, ast.parse(src, filename=str(path))


def _load_pure_function(path: pathlib.Path, func_name: str):
    """Extract a single top-level pure-Python function via AST and exec it."""
    src, tree = _parse_ast(path)
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == func_name:
            segment = ast.get_source_segment(src, node)
            if not segment:
                raise AssertionError(f"Could not extract source for {func_name}")
            ns: dict = {}
            exec(compile(segment, str(path), "exec"), ns)
            return ns[func_name]
    raise AssertionError(f"Function {func_name} not found in {path.name}")


def _extract_add_argument_calls(path: pathlib.Path) -> dict[str, dict]:
    """Read argparse add_argument calls inside parse_args() via AST."""
    _, tree = _parse_ast(path)
    parse_fn = next(
        n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "parse_args"
    )
    found: dict[str, dict] = {}
    for node in ast.walk(parse_fn):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "add_argument"
        ):
            flags = [
                a.value
                for a in node.args
                if isinstance(a, ast.Constant) and isinstance(a.value, str)
            ]
            kwargs: dict = {}
            for kw in node.keywords:
                if kw.arg is None:
                    continue
                if isinstance(kw.value, ast.Constant):
                    kwargs[kw.arg] = kw.value.value
                elif isinstance(kw.value, ast.Name):
                    kwargs[kw.arg] = kw.value.id
                elif isinstance(kw.value, ast.List):
                    kwargs[kw.arg] = [
                        e.value for e in kw.value.elts if isinstance(e, ast.Constant)
                    ]
            key = flags[-1] if flags else ""
            found[key] = {"flags": flags, "kwargs": kwargs}
    return found


def _read_png_dimensions(path: pathlib.Path) -> tuple[int, int]:
    header = path.read_bytes()[:24]
    if header[:8] != b"\x89PNG\r\n\x1a\n":
        raise AssertionError(f"{path.name} is not a valid PNG file")
    width, height = struct.unpack(">II", header[16:24])
    return width, height


class TestScriptSyntaxAndStructure(unittest.TestCase):
    def test_scripts_parse_with_ast(self):
        for script in (V13_PATH, V11_PATH):
            self.assertTrue(script.is_file(), f"Missing {script.name}")
            _, tree = _parse_ast(script)
            self.assertIsInstance(tree, ast.Module)

    def test_v13_expected_functions(self):
        _, tree = _parse_ast(V13_PATH)
        names = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
        expected = {
            "parse_args",
            "detect_style",
            "get_params",
            "find_building_outline",
            "sam_detect",
            "cc_whitespace_detect",
            "merge_and_nms",
            "draw_results",
            "main",
        }
        self.assertEqual(expected, names)

    def test_v11_expected_functions(self):
        _, tree = _parse_ast(V11_PATH)
        names = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
        expected = {
            "parse_args",
            "load_and_resize",
            "find_best_gray_region",
            "stage1_sam",
            "stage2_cc",
            "nms",
            "scale_entities",
            "draw_results",
            "main",
        }
        self.assertEqual(expected, names)

    def test_v13_cli_flags_and_defaults(self):
        cli = _extract_add_argument_calls(V13_PATH)
        self.assertIn("input", cli)
        self.assertEqual(cli["--output"]["kwargs"]["default"], ".")
        self.assertEqual(cli["--output"]["flags"], ["-o", "--output"])
        self.assertEqual(
            cli["--model"]["kwargs"]["default"], "checkpoints/sam2.1_hiera_large.pt"
        )
        self.assertEqual(cli["--model"]["flags"], ["-m", "--model"])
        self.assertEqual(
            cli["--config"]["kwargs"]["default"], "configs/sam2.1/sam2.1_hiera_l.yaml"
        )
        self.assertEqual(cli["--max-size"]["kwargs"]["default"], 2000)
        self.assertEqual(cli["--sam-points"]["kwargs"]["default"], 64)
        self.assertEqual(cli["--show-style"]["kwargs"]["action"], "store_true")

    def test_v11_cli_flags_and_defaults(self):
        cli = _extract_add_argument_calls(V11_PATH)
        self.assertIn("input", cli)
        self.assertEqual(cli["--model"]["kwargs"]["default"], "sam_vit_b.pth")
        self.assertEqual(cli["--model-type"]["kwargs"]["default"], "vit_b")
        self.assertEqual(
            cli["--model-type"]["kwargs"]["choices"], ["vit_b", "vit_h", "vit_l"]
        )
        self.assertEqual(cli["--max-size"]["kwargs"]["default"], 4000)
        self.assertEqual(cli["--sam-points"]["kwargs"]["default"], 48)
        self.assertAlmostEqual(cli["--nms-thresh"]["kwargs"]["default"], 0.3)


class TestPureAlgorithmLogic(unittest.TestCase):
    def test_v13_get_params_gray_fill_vs_line_enclosed(self):
        get_params = _load_pure_function(V13_PATH, "get_params")
        gray_p = get_params({"style": "gray_fill"})
        line_p = get_params({"style": "line_enclosed"})

        self.assertEqual(len(gray_p), 9)
        self.assertEqual(set(gray_p.keys()), set(line_p.keys()))
        self.assertAlmostEqual(gray_p["sam_min_ratio"], 0.0005)
        self.assertAlmostEqual(gray_p["sam_max_ratio"], 0.15)
        self.assertAlmostEqual(gray_p["sam_inside_thresh"], 0.5)
        self.assertAlmostEqual(gray_p["flood_min_ratio"], 0.003)
        self.assertAlmostEqual(gray_p["nms_iou"], 0.30)
        self.assertAlmostEqual(gray_p["nms_contain"], 0.55)

        self.assertAlmostEqual(line_p["sam_min_ratio"], 0.001)
        self.assertAlmostEqual(line_p["sam_max_ratio"], 0.10)
        self.assertAlmostEqual(line_p["sam_inside_thresh"], 0.7)
        self.assertAlmostEqual(line_p["flood_min_ratio"], 0.005)
        self.assertAlmostEqual(line_p["nms_iou"], 0.25)
        self.assertAlmostEqual(line_p["nms_contain"], 0.50)

    def test_v13_merge_and_nms_iou_containment_and_boundary(self):
        get_params = _load_pure_function(V13_PATH, "get_params")
        merge_and_nms = _load_pure_function(V13_PATH, "merge_and_nms")
        params = get_params({"style": "line_enclosed"})
        building_bbox = (100, 100, 500, 500)  # x in [80, 620], y in [80, 620] with margin=20

        large_room = (120, 120, 200, 200, 40000)
        high_iou_dup = (130, 130, 190, 190, 36100)  # high IoU with large_room -> dropped
        contained_box = (150, 150, 60, 60, 3600)  # 100% contained in large_room -> dropped
        distinct_cc_room = (360, 140, 160, 160, 25600)  # separate room inside building -> kept
        outside_noise = (700, 700, 50, 50, 2500)  # center (725, 725) outside margin -> dropped

        kept = merge_and_nms(
            [large_room, high_iou_dup, outside_noise],
            [contained_box, distinct_cc_room],
            params,
            building_bbox,
        )
        self.assertEqual(kept, [large_room, distinct_cc_room])

    def test_v13_cc_search_grid_has_36_combos_and_connected_components(self):
        src, tree = _parse_ast(V13_PATH)
        fn = next(
            n
            for n in tree.body
            if isinstance(n, ast.FunctionDef) and n.name == "cc_whitespace_detect"
        )
        loop_lists: dict[str, list[int]] = {}
        for node in ast.walk(fn):
            if (
                isinstance(node, ast.For)
                and isinstance(node.target, ast.Name)
                and isinstance(node.iter, ast.List)
            ):
                loop_lists[node.target.id] = [
                    e.value for e in node.iter.elts if isinstance(e, ast.Constant)
                ]
        self.assertEqual(loop_lists["dk"], [3, 5, 7])
        self.assertEqual(loop_lists["di"], [1, 2, 3])
        self.assertEqual(loop_lists["ci"], [2, 3, 4, 5])
        self.assertEqual(
            len(loop_lists["dk"]) * len(loop_lists["di"]) * len(loop_lists["ci"]), 36
        )
        segment = ast.get_source_segment(src, fn) or ""
        self.assertIn("connectedComponentsWithStats", segment)
        self.assertNotIn("floodFill", segment)

    def test_v11_nms_prefers_sam_and_scales_coordinates(self):
        nms = _load_pure_function(V11_PATH, "nms")
        scale_entities = _load_pure_function(V11_PATH, "scale_entities")

        sam_box = {
            "x": 100, "y": 100, "w": 80, "h": 80,
            "cx": 140, "cy": 140, "area": 6400, "rect": 0.9, "gray": 140, "source": "SAM",
        }
        cc_overlapping_larger = {
            "x": 105, "y": 105, "w": 90, "h": 90,
            "cx": 150, "cy": 150, "area": 8100, "rect": 0.4, "gray": 135, "source": "CC",
        }
        cc_separate = {
            "x": 300, "y": 300, "w": 60, "h": 50,
            "cx": 330, "cy": 325, "area": 2400, "rect": 0.45, "gray": 130, "source": "CC",
        }

        kept = nms([cc_overlapping_larger, sam_box, cc_separate], iou_thresh=0.3)
        self.assertEqual([e["source"] for e in kept], ["SAM", "CC"])
        self.assertEqual(kept[0]["x"], 100)
        self.assertEqual(kept[1]["x"], 300)

        scaled = scale_entities(kept, scale=0.5)
        self.assertEqual(scaled[0]["x"], 200)
        self.assertEqual(scaled[0]["w"], 160)
        self.assertEqual(scaled[0]["cx"], 280)
        self.assertEqual(scaled[0]["area"], 25600)


class TestImageAssetsAndDimensions(unittest.TestCase):
    EXPECTED_IMAGES = (
        "v13_4in1_comparison.png",
        "HQA_1579_comparison.png",
        "HQA_3883_comparison.png",
        "HQ_8507_comparison.png",
        "HQA1579_v13.png",
        "HQA3883_v13.png",
        "HQ8507_v13.png",
    )

    def test_all_seven_png_assets_exist_and_have_valid_png_signature(self):
        for name in self.EXPECTED_IMAGES:
            path = IMAGES_DIR / name
            self.assertTrue(path.is_file(), f"Missing image {name}")
            w, h = _read_png_dimensions(path)
            self.assertGreater(w, 0)
            self.assertGreater(h, 0)

    def test_full_resolution_v13_png_dimensions_match_documented_sizes(self):
        self.assertEqual(_read_png_dimensions(IMAGES_DIR / "HQA1579_v13.png"), (4344, 3266))
        self.assertEqual(_read_png_dimensions(IMAGES_DIR / "HQA3883_v13.png"), (1592, 1316))
        self.assertEqual(_read_png_dimensions(IMAGES_DIR / "HQ8507_v13.png"), (4000, 3000))

    def test_comparison_pngs_are_landscape_panels(self):
        for name in (
            "v13_4in1_comparison.png",
            "HQA_1579_comparison.png",
            "HQA_3883_comparison.png",
            "HQ_8507_comparison.png",
        ):
            w, h = _read_png_dimensions(IMAGES_DIR / name)
            self.assertGreater(w, h, f"Expected landscape comparison panel for {name}")


class TestDocumentationAndEvidenceParity(unittest.TestCase):
    def test_exact_root_and_docs_filenames_present(self):
        for path in (
            README_EN,
            README_CN,
            EXPLANATION_EN,
            EXPLANATION_CN,
            TESTING_EN,
            TESTING_CN,
            ROOT / "LICENSE",
            ROOT / "requirements.txt",
        ):
            self.assertTrue(path.is_file(), f"Missing expected file {path}")

        for cn_doc in (EXPLANATION_CN, TESTING_CN):
            text = cn_doc.read_text(encoding="utf-8")
            self.assertIn("../README-CN.md", text)
            self.assertIn("../README.md", text)

    def test_cubicasa_summary_numbers_match_explanation_and_readmes(self):
        required_tokens = (
            "HQA 1579", "4344×3266", "31", "16",
            "HQA 3883", "1592×1316", "22", "14",
            "HQ 8507", "4000×3000", "12", "20",
            "36", "224M", "636M", "70", "2000",
        )
        for doc in (README_EN, README_CN, EXPLANATION_EN):
            text = doc.read_text(encoding="utf-8")
            for token in required_tokens:
                self.assertIn(token, text, f"Missing {token!r} in {doc.name}")

    def test_evaluation_averages_arithmetic_matches_reported_table(self):
        precisions = (73, 85, 90)
        recalls = (94, 90, 90)
        scores = (8.5, 9.0, 8.0)
        self.assertEqual(round(sum(precisions) / len(precisions)), 83)
        self.assertEqual(round(sum(recalls) / len(recalls)), 91)
        self.assertAlmostEqual(sum(scores) / len(scores), 8.5)

        for doc in (README_EN, README_CN, EXPLANATION_EN):
            text = doc.read_text(encoding="utf-8")
            for marker in ("73%", "85%", "90%", "94%", "83%", "91%", "8.5/10"):
                self.assertIn(marker, text, f"Missing evaluation figure {marker} in {doc.name}")

    def test_v13_json_output_schema_keys_match_docs(self):
        src = V13_PATH.read_text(encoding="utf-8")
        for key in ('"style"', '"entities"', '"stats"', '"total"', '"sam"', '"cc"', '"time_sec"'):
            self.assertIn(key, src)
        for entity_key in ('"x"', '"y"', '"w"', '"h"', '"cx"', '"cy"', '"area"'):
            self.assertIn(entity_key, src)
        self.assertIsNotNone(re.search(r"raise FileNotFoundError\(f\"Cannot read:", src))


if __name__ == "__main__":
    unittest.main()
