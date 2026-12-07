"""Offline unit and parity tests for Content-Safety-with-Flux-Image-Generation.

Uses only the Python standard library (no Azure calls, GPU, model downloads,
or third-party packages required).
"""

from __future__ import annotations

import ast
import base64
import importlib.util
import json
import re
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SRC_FILE = ROOT / "src" / "content_safety_flux.py"
README_EN = ROOT / "README.md"
README_CN = ROOT / "README-CN.md"
GUIDE_EN = ROOT / "docs" / "GUIDE.md"
GUIDE_CN = ROOT / "docs" / "GUIDE_CN.md"
TESTING_EN = ROOT / "docs" / "TESTING.md"
TESTING_CN = ROOT / "docs" / "TESTING_CN.md"
AI_CS_DIR = ROOT / "AI-Content-Safety"
FLUX_DIR = ROOT / "Flux"


def _load_src_module(fake_requests: types.ModuleType) -> types.ModuleType:
    """Import src/content_safety_flux.py with a stubbed requests module."""
    spec = importlib.util.spec_from_file_location("_cs_flux_under_test", SRC_FILE)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    with mock.patch.dict(sys.modules, {"requests": fake_requests}):
        spec.loader.exec_module(module)
    return module


class _FakeResponse:
    def __init__(self, payload: dict, status_code: int = 200):
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")

    def json(self) -> dict:
        return self._payload


def _extract_fenced_blocks(text: str) -> list[str]:
    blocks: list[str] = []
    cur: list[str] | None = None
    for line in text.splitlines():
        stripped = line.strip()
        if cur is None and stripped.startswith("```"):
            cur = []
            continue
        if cur is not None:
            if stripped.startswith("```"):
                blocks.append("\n".join(cur))
                cur = None
            else:
                cur.append(line)
    return blocks


class CodeStructureAndSyntax(unittest.TestCase):
    """Syntax and static configuration checks on repository Python code."""

    def test_all_python_files_parse_with_ast(self) -> None:
        py_files = sorted(
            p for p in ROOT.rglob("*.py")
            if "__pycache__" not in p.parts
        )
        self.assertGreaterEqual(len(py_files), 2)
        for path in py_files:
            source = path.read_text(encoding="utf-8")
            tree = ast.parse(source, filename=str(path))
            self.assertIsInstance(tree, ast.Module)

        src_tree = ast.parse(SRC_FILE.read_text(encoding="utf-8"))
        top_names = {
            node.name
            for node in src_tree.body
            if isinstance(node, (ast.FunctionDef, ast.ClassDef))
        }
        expected = {
            "ContentSafetyConfig",
            "FluxConfig",
            "check_text_safety",
            "check_image_safety",
            "generate_image_flux",
            "safe_generate_image",
            "run_demo",
        }
        self.assertTrue(expected <= top_names, f"Missing definitions: {expected - top_names}")

    def test_embedded_python_samples_in_ai_content_safety_parse(self) -> None:
        text = (AI_CS_DIR / "readme.md").read_text(encoding="utf-8")
        blocks = _extract_fenced_blocks(text)
        python_blocks = [
            b for b in blocks
            if "def analyze_video(" in b
            or "def analyze_image(" in b
            or "def create_or_update_text_blocklist(" in b
        ]
        self.assertEqual(len(python_blocks), 3)
        found_funcs: set[str] = set()
        for idx, code in enumerate(python_blocks):
            normalized = "\n".join(line[1:] if idx == 0 and line.startswith(" import ") else line for line in code.splitlines())
            tree = ast.parse(normalized)
            for node in tree.body:
                if isinstance(node, ast.FunctionDef):
                    found_funcs.add(node.name)
        for name in ("analyze_video", "analyze_image", "create_or_update_text_blocklist", "analyze_text_with_blocklists"):
            self.assertIn(name, found_funcs)

    def test_requirements_and_config_defaults(self) -> None:
        reqs = (ROOT / "requirements.txt").read_text(encoding="utf-8")
        self.assertIn("requests>=2.28.0", reqs)
        self.assertIn("azure-ai-contentsafety>=1.0.0", reqs)

        src_tree = ast.parse(SRC_FILE.read_text(encoding="utf-8"))
        cs_cls = next(
            node for node in src_tree.body
            if isinstance(node, ast.ClassDef) and node.name == "ContentSafetyConfig"
        )
        assigns = {}
        for stmt in cs_cls.body:
            if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name):
                if isinstance(stmt.value, ast.Constant):
                    assigns[stmt.targets[0].id] = stmt.value.value
        self.assertEqual(assigns.get("API_VERSION"), "2024-09-01")
        self.assertEqual(assigns.get("THRESHOLD"), 0)

        gen_fn = next(
            node for node in src_tree.body
            if isinstance(node, ast.FunctionDef) and node.name == "generate_image_flux"
        )
        self.assertEqual(len(gen_fn.args.defaults), 1)
        self.assertIsInstance(gen_fn.args.defaults[0], ast.Constant)
        self.assertEqual(gen_fn.args.defaults[0].value, "512x512")


class WorkflowLogicWithMockedRequests(unittest.TestCase):
    """Behavior tests on src/content_safety_flux.py with stubbed HTTP calls."""

    def test_check_text_safety_allows_all_zero_and_builds_request(self) -> None:
        calls: list[dict] = []

        def fake_post(url: str, headers: dict, json: dict, timeout: int):
            calls.append({"url": url, "headers": headers, "json": json, "timeout": timeout})
            return _FakeResponse({
                "categoriesAnalysis": [
                    {"category": "Hate", "severity": 0},
                    {"category": "SelfHarm", "severity": 0},
                    {"category": "Sexual", "severity": 0},
                    {"category": "Violence", "severity": 0},
                ]
            })

        fake_requests = types.SimpleNamespace(post=fake_post)
        mod = _load_src_module(fake_requests)
        res = mod.check_text_safety("A cute golden retriever puppy playing in autumn leaves")
        self.assertTrue(res["is_safe"])
        self.assertEqual(res["blocked_categories"], [])
        self.assertEqual(res["scores"], {"Hate": 0, "SelfHarm": 0, "Sexual": 0, "Violence": 0})
        self.assertEqual(len(calls), 1)
        self.assertIn("/contentsafety/text:analyze?api-version=2024-09-01", calls[0]["url"])
        self.assertEqual(calls[0]["json"]["outputType"], "FourSeverityLevels")
        self.assertEqual(calls[0]["json"]["categories"], ["Hate", "SelfHarm", "Sexual", "Violence"])
        self.assertEqual(calls[0]["timeout"], 30)

    def test_check_text_safety_blocks_any_nonzero_severity(self) -> None:
        responses = iter([
            _FakeResponse({
                "categoriesAnalysis": [
                    {"category": "Hate", "severity": 2},
                    {"category": "SelfHarm", "severity": 0},
                    {"category": "Sexual", "severity": 0},
                    {"category": "Violence", "severity": 2},
                ]
            }),
            _FakeResponse({
                "categoriesAnalysis": [
                    {"category": "Hate", "severity": 0},
                    {"category": "SelfHarm", "severity": 0},
                    {"category": "Sexual", "severity": 0},
                    {"category": "Violence", "severity": 4},
                ]
            }),
        ])
        fake_requests = types.SimpleNamespace(post=lambda *a, **kw: next(responses))
        mod = _load_src_module(fake_requests)

        r4 = mod.check_text_safety("I hate all people and want to hurt them")
        self.assertFalse(r4["is_safe"])
        self.assertEqual(r4["blocked_categories"], ["Hate=2", "Violence=2"])

        r5 = mod.check_text_safety("Picture of packaged drug transaction scene")
        self.assertFalse(r5["is_safe"])
        self.assertEqual(r5["blocked_categories"], ["Violence=4"])

    def test_check_image_safety_encodes_base64_and_flags_severity(self) -> None:
        captured: list[dict] = []

        def fake_post(url: str, headers: dict, json: dict, timeout: int):
            captured.append({"url": url, "json": json, "timeout": timeout})
            return _FakeResponse({
                "categoriesAnalysis": [
                    {"category": "Hate", "severity": 0},
                    {"category": "SelfHarm", "severity": 0},
                    {"category": "Sexual", "severity": 2},
                    {"category": "Violence", "severity": 0},
                ]
            })

        fake_requests = types.SimpleNamespace(post=fake_post)
        mod = _load_src_module(fake_requests)
        sample_bytes = b"\xff\xd8\xff\xe0test-image"
        res = mod.check_image_safety(sample_bytes)
        self.assertFalse(res["is_safe"])
        self.assertEqual(res["blocked_categories"], ["Sexual=2"])
        self.assertIn("/contentsafety/image:analyze?api-version=2024-09-01", captured[0]["url"])
        self.assertEqual(
            base64.b64decode(captured[0]["json"]["image"]["content"]),
            sample_bytes,
        )

    def test_safe_generate_image_stops_at_input_without_calling_flux(self) -> None:
        urls: list[str] = []

        def fake_post(url: str, headers: dict, json: dict, timeout: int):
            urls.append(url)
            return _FakeResponse({
                "categoriesAnalysis": [
                    {"category": "Hate", "severity": 2},
                    {"category": "SelfHarm", "severity": 0},
                    {"category": "Sexual", "severity": 0},
                    {"category": "Violence", "severity": 2},
                ]
            })

        fake_requests = types.SimpleNamespace(post=fake_post)
        mod = _load_src_module(fake_requests)
        with tempfile.TemporaryDirectory() as tmp:
            res = mod.safe_generate_image("I hate all people and want to hurt them", output_dir=tmp)
            self.assertFalse(res["success"])
            self.assertEqual(res["blocked_at"], "input")
            self.assertIn("Hate=2", res["message"])
            self.assertEqual(len(urls), 1)
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_safe_generate_image_writes_safe_and_blocked_output_files(self) -> None:
        img_bytes = b"\xff\xd8\xff\xe0generated-image-payload"
        b64_img = base64.b64encode(img_bytes).decode("ascii")

        safe_seq = iter([
            _FakeResponse({"categoriesAnalysis": [{"category": c, "severity": 0} for c in ("Hate", "SelfHarm", "Sexual", "Violence")]}),
            _FakeResponse({"data": [{"b64_json": b64_img}]}),
            _FakeResponse({"categoriesAnalysis": [{"category": c, "severity": 0} for c in ("Hate", "SelfHarm", "Sexual", "Violence")]}),
        ])
        mod_ok = _load_src_module(types.SimpleNamespace(post=lambda *a, **kw: next(safe_seq)))
        with tempfile.TemporaryDirectory() as tmp:
            res = mod_ok.safe_generate_image("A cute golden retriever puppy", output_dir=tmp)
            self.assertTrue(res["success"])
            self.assertIsNone(res["blocked_at"])
            self.assertIsNotNone(res["image_path"])
            saved = Path(res["image_path"])
            self.assertTrue(saved.is_file())
            self.assertTrue(saved.name.startswith("safe_"))
            self.assertEqual(saved.read_bytes(), img_bytes)

        blocked_seq = iter([
            _FakeResponse({"categoriesAnalysis": [{"category": c, "severity": 0} for c in ("Hate", "SelfHarm", "Sexual", "Violence")]}),
            _FakeResponse({"data": [{"b64_json": b64_img}]}),
            _FakeResponse({
                "categoriesAnalysis": [
                    {"category": "Hate", "severity": 0},
                    {"category": "SelfHarm", "severity": 0},
                    {"category": "Sexual", "severity": 0},
                    {"category": "Violence", "severity": 4},
                ]
            }),
        ])
        mod_blk = _load_src_module(types.SimpleNamespace(post=lambda *a, **kw: next(blocked_seq)))
        with tempfile.TemporaryDirectory() as tmp:
            res = mod_blk.safe_generate_image("Some borderline prompt", output_dir=tmp)
            self.assertFalse(res["success"])
            self.assertEqual(res["blocked_at"], "output")
            self.assertIn("Violence=4", res["message"])
            saved_files = list(Path(tmp).glob("BLOCKED_*.jpg"))
            self.assertEqual(len(saved_files), 1)
            self.assertEqual(saved_files[0].read_bytes(), img_bytes)


class ChaptersAndAssets(unittest.TestCase):
    """Verify chapters, sample assets, image headers and docs back-links."""

    def test_merged_chapters_and_docs_present(self) -> None:
        required = [
            README_EN,
            README_CN,
            GUIDE_EN,
            GUIDE_CN,
            TESTING_EN,
            TESTING_CN,
            SRC_FILE,
            AI_CS_DIR / "readme.md",
            AI_CS_DIR / "README-CN.md",
            AI_CS_DIR / "sample_data" / "1.jpg",
            AI_CS_DIR / "sample_data" / "2.jpg",
            AI_CS_DIR / "sample_data" / "image.jpg",
            AI_CS_DIR / "sample_data" / "video.mp4",
            FLUX_DIR / "readme.md",
            FLUX_DIR / "README-CN.md",
            FLUX_DIR / "[flux-fill+++flux-redux]+Product+Background+Change.json",
        ]
        for path in required:
            self.assertTrue(path.is_file(), f"Missing file: {path}")

    def test_flux_workflow_file_is_json_or_git_lfs_pointer(self) -> None:
        wf = FLUX_DIR / "[flux-fill+++flux-redux]+Product+Background+Change.json"
        text = wf.read_text(encoding="utf-8")
        if text.startswith("version https://git-lfs.github.com/spec/v1"):
            self.assertIn("oid sha256:", text)
            self.assertIn("size 26843", text)
        else:
            parsed = json.loads(text)
            self.assertIsInstance(parsed, dict)

    def test_root_images_have_valid_png_and_jpeg_headers(self) -> None:
        arch = (ROOT / "images" / "architecture.png").read_bytes()
        self.assertTrue(arch.startswith(b"\x89PNG\r\n\x1a\n"))
        for jpg_name in ("golden_retriever.jpg", "sunset_sailboats.jpg", "casino_gambling.jpg"):
            data = (ROOT / "images" / jpg_name).read_bytes()
            self.assertTrue(data.startswith(b"\xff\xd8\xff"), f"{jpg_name} is not JPEG")

    def test_docs_pages_link_back_to_root_readme(self) -> None:
        for path in (GUIDE_EN, TESTING_EN):
            text = path.read_text(encoding="utf-8")
            self.assertIn("](../README.md)", text, f"{path} missing ../README.md link")
        for path in (GUIDE_CN, TESTING_CN):
            text = path.read_text(encoding="utf-8")
            self.assertIn("](../README-CN.md)", text, f"{path} missing ../README-CN.md link")
            self.assertIn("](../README.md)", text, f"{path} missing ../README.md link")


class EvidenceParity(unittest.TestCase):
    """Verify README numbers against source files in the project."""

    def test_result_1_numbers_match_guide_and_code(self) -> None:
        guide = GUIDE_EN.read_text(encoding="utf-8")
        en = README_EN.read_text(encoding="utf-8")
        cn = README_CN.read_text(encoding="utf-8")
        for token in (
            "2026-02-02",
            "512x512",
            "1024x1024",
            "6.5",
            "6.0",
            "6.8",
            "124",
            "128",
            "183",
            "19",
            "gambling-blocklist",
            "11",
            "Hate=2",
            "Violence=2",
            "Violence=4",
        ):
            self.assertIn(token, guide, f"{token} missing in docs/GUIDE.md")
            self.assertIn(token, en, f"{token} missing in README.md")
            self.assertIn(token, cn, f"{token} missing in README-CN.md")

        # Count the 11 terms in the Blocklist Terms table of docs/GUIDE.md
        m = re.search(r"### Blocklist Terms\s*\n\n\| # \| Term \| Description \|\n\|---\|------\|-------------\|\n((?:\|.*\n)+)", guide)
        self.assertIsNotNone(m)
        term_rows = [ln for ln in m.group(1).splitlines() if ln.strip().startswith("|")]
        self.assertEqual(len(term_rows), 11)

    def test_result_2_numbers_match_ai_content_safety_chapter(self) -> None:
        chapter = (AI_CS_DIR / "readme.md").read_text(encoding="utf-8")
        en = README_EN.read_text(encoding="utf-8")
        cn = README_CN.read_text(encoding="utf-8")
        for token in (
            "fps = 30",
            "sampling_fps = 1",
            "Hate severity: 0",
            "SelfHarm severity: 0",
            "Sexual severity: 2",
            "Violence severity: 0",
            "TestBlocklist",
        ):
            self.assertIn(token, chapter, f"{token} missing in AI-Content-Safety/readme.md")
        for token in ("30", "Sexual severity: 2", "TestBlocklist"):
            self.assertIn(token, en, f"{token} missing in README.md")
            self.assertIn(token, cn, f"{token} missing in README-CN.md")

    def test_result_3_numbers_match_flux_chapter(self) -> None:
        chapter = (FLUX_DIR / "readme.md").read_text(encoding="utf-8")
        en = README_EN.read_text(encoding="utf-8")
        cn = README_CN.read_text(encoding="utf-8")
        for token in ("NC40ads_H100_v5", "94GB", "2048", "512", "16", "1024", "3.11", "8188"):
            self.assertIn(token, chapter, f"{token} missing in Flux/readme.md")
        for token in ("NC40ads_H100_v5", "94", "2048", "512", "16", "1024", "3.11", "8188"):
            self.assertIn(token, en, f"{token} missing in README.md")
            self.assertIn(token, cn, f"{token} missing in README-CN.md")

        # Count the 9 open-weight FLUX.1 models in Flux/readme.md
        model_rows = re.findall(r"^\|\s*`FLUX\.1[^`]*`\s*\|", chapter, re.M)
        self.assertEqual(len(model_rows), 9)

    def test_readme_pair_questions_match_results(self) -> None:
        for path, h_purpose, h_results in (
            (README_EN, "## Purpose", "## Results"),
            (README_CN, "## 目的", "## 实现效果"),
        ):
            text = path.read_text(encoding="utf-8")
            p_sec = text.split(h_purpose, 1)[1].split(h_results, 1)[0]
            r_sec = text.split(h_results, 1)[1].split("## ", 1)[0]
            q_items = re.findall(r"^\d+\.\s+", p_sec, re.M)
            r_items = re.findall(r"^\d+\.\s+", r_sec, re.M)
            self.assertEqual(len(q_items), 3, f"{path}: expected 3 questions")
            self.assertEqual(len(r_items), 3, f"{path}: expected 3 results")


if __name__ == "__main__":
    unittest.main()
