"""Offline unit tests for Multimodal-Models/Sora.

Uses the Python standard library only and makes no network or Azure calls.
Covers chapter file structure, Python syntax, SoraVideoClient HTTP request
contracts, interactive demo logic, and README-to-chapter evidence parity.
"""

from __future__ import annotations

import ast
import contextlib
import importlib.util
import io
import pathlib
import re
import sys
import tempfile
import types
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
AZURE_API = ROOT / "azure-api"
THEORY = ROOT / "theory"


def _ensure_requests_module():
    """Import requests if available, otherwise register a minimal stdlib stub."""
    try:
        import requests  # type: ignore
        return requests
    except ImportError:
        req = types.ModuleType("requests")
        exc = types.ModuleType("requests.exceptions")

        class HTTPError(Exception):
            pass

        exc.HTTPError = HTTPError
        req.exceptions = exc
        req.post = None
        req.get = None
        sys.modules["requests"] = req
        sys.modules["requests.exceptions"] = exc
        return req


def _load_azure_modules():
    """Load azure-api/sora_client.py and azure-api/demo.py without modifying sys.path globally."""
    requests_mod = _ensure_requests_module()
    if str(AZURE_API) not in sys.path:
        sys.path.insert(0, str(AZURE_API))

    spec_client = importlib.util.spec_from_file_location("sora_client", AZURE_API / "sora_client.py")
    assert spec_client and spec_client.loader
    sora_client = importlib.util.module_from_spec(spec_client)
    sys.modules["sora_client"] = sora_client
    spec_client.loader.exec_module(sora_client)

    spec_demo = importlib.util.spec_from_file_location("sora_demo", AZURE_API / "demo.py")
    assert spec_demo and spec_demo.loader
    sora_demo = importlib.util.module_from_spec(spec_demo)
    spec_demo.loader.exec_module(sora_demo)
    return requests_mod, sora_client, sora_demo


REQUESTS, SORA_CLIENT, SORA_DEMO = _load_azure_modules()


def _fake_response(status_code=200, json_data=None, text="", chunks=None, raise_http=False):
    resp = mock.MagicMock()
    resp.status_code = status_code
    resp.text = text
    if isinstance(json_data, Exception):
        resp.json.side_effect = json_data
    else:
        resp.json.return_value = json_data if json_data is not None else {}
    if raise_http:
        resp.raise_for_status.side_effect = REQUESTS.exceptions.HTTPError(f"HTTP {status_code}")
    else:
        resp.raise_for_status.return_value = None
    resp.iter_content.return_value = chunks or []
    return resp


class ChapterStructureAndSyntax(unittest.TestCase):
    def test_chapter_files_and_images_exist(self):
        expected = [
            AZURE_API / "README.md",
            AZURE_API / "sora_client.py",
            AZURE_API / "demo.py",
            AZURE_API / "requirements.txt",
            THEORY / "readme.md",
            THEORY / "images" / "1.png",
            THEORY / "images" / "2.png",
            THEORY / "images" / "3.png",
        ]
        for path in expected:
            self.assertTrue(path.is_file(), f"missing {path}")
            self.assertGreater(path.stat().st_size, 0, f"empty {path}")

        for img_name in ("1.png", "2.png", "3.png"):
            head = (THEORY / "images" / img_name).read_bytes()[:8]
            is_png = head.startswith(b"\x89PNG\r\n\x1a\n")
            is_jpg = head.startswith(b"\xff\xd8\xff")
            self.assertTrue(is_png or is_jpg, f"unexpected image header in {img_name}: {head!r}")

    def test_requirements_pins_requests(self):
        text = (AZURE_API / "requirements.txt").read_text(encoding="utf-8").strip()
        self.assertEqual(text, "requests>=2.31.0")

    def test_python_files_parse_and_define_expected_api(self):
        client_tree = ast.parse((AZURE_API / "sora_client.py").read_text(encoding="utf-8"))
        classes = {n.name: n for n in client_tree.body if isinstance(n, ast.ClassDef)}
        self.assertIn("SoraVideoClient", classes)
        methods = {
            n.name for n in classes["SoraVideoClient"].body if isinstance(n, ast.FunctionDef)
        }
        self.assertTrue(
            {"__init__", "create_video", "remix_video", "get_status", "wait_until_complete", "download_video"}
            <= methods
        )

        demo_tree = ast.parse((AZURE_API / "demo.py").read_text(encoding="utf-8"))
        funcs = {n.name for n in demo_tree.body if isinstance(n, ast.FunctionDef)}
        self.assertTrue({"get_user_input", "create_video", "remix_video"} <= funcs)

    def test_docs_testing_pair_exists_and_links_back(self):
        en_doc = ROOT / "docs" / "TESTING.md"
        cn_doc = ROOT / "docs" / "TESTING_CN.md"
        self.assertTrue(en_doc.is_file())
        self.assertTrue(cn_doc.is_file())
        self.assertIn("](../README.md)", en_doc.read_text(encoding="utf-8"))
        cn_text = cn_doc.read_text(encoding="utf-8")
        self.assertIn("](../README-CN.md)", cn_text)
        self.assertIn("](../README.md)", cn_text)


class SoraVideoClientBehavior(unittest.TestCase):
    def setUp(self):
        self.client = SORA_CLIENT.SoraVideoClient(
            api_key="test-key",
            base_url="https://example.openai.azure.com/openai/v1/",
        )

    def test_init_strips_trailing_slash_and_sets_headers(self):
        self.assertEqual(self.client.base_url, "https://example.openai.azure.com/openai/v1")
        self.assertEqual(
            self.client.headers,
            {"Content-Type": "application/json", "api-key": "test-key"},
        )

    def test_create_video_defaults_and_custom_params(self):
        resp = _fake_response(json_data={"id": "vid_123", "status": "queued"})
        with mock.patch.object(SORA_CLIENT.requests, "post", return_value=resp) as post_mock:
            out = self.client.create_video("a cat in a garden")
        self.assertEqual(out["id"], "vid_123")
        post_mock.assert_called_once_with(
            "https://example.openai.azure.com/openai/v1/videos",
            headers=self.client.headers,
            json={"model": "sora-2", "prompt": "a cat in a garden", "size": "720x1280", "seconds": "4"},
        )

        with mock.patch.object(SORA_CLIENT.requests, "post", return_value=resp) as post_mock:
            self.client.create_video("a robot", size="1280x720", seconds="8")
        post_mock.assert_called_once_with(
            "https://example.openai.azure.com/openai/v1/videos",
            headers=self.client.headers,
            json={"model": "sora-2", "prompt": "a robot", "size": "1280x720", "seconds": "8"},
        )

    def test_create_video_reraises_http_error_with_json_or_text(self):
        err_json = _fake_response(status_code=400, json_data={"error": "bad size"}, raise_http=True)
        buf = io.StringIO()
        with mock.patch.object(SORA_CLIENT.requests, "post", return_value=err_json):
            with contextlib.redirect_stdout(buf):
                with self.assertRaises(REQUESTS.exceptions.HTTPError):
                    self.client.create_video("bad")
        self.assertIn("Status Code: 400", buf.getvalue())

        err_text = _fake_response(
            status_code=500, json_data=ValueError("not json"), text="gateway error", raise_http=True
        )
        buf2 = io.StringIO()
        with mock.patch.object(SORA_CLIENT.requests, "post", return_value=err_text):
            with contextlib.redirect_stdout(buf2):
                with self.assertRaises(REQUESTS.exceptions.HTTPError):
                    self.client.create_video("bad")
        self.assertIn("gateway error", buf2.getvalue())

    def test_remix_video_posts_prompt_to_remix_endpoint(self):
        resp = _fake_response(json_data={"id": "vid_456", "remixed_from_video_id": "vid_123"})
        with mock.patch.object(SORA_CLIENT.requests, "post", return_value=resp) as post_mock:
            out = self.client.remix_video("vid_123", "sunset lighting")
        self.assertEqual(out["remixed_from_video_id"], "vid_123")
        post_mock.assert_called_once_with(
            "https://example.openai.azure.com/openai/v1/videos/vid_123/remix",
            headers=self.client.headers,
            json={"prompt": "sunset lighting"},
        )

    def test_get_status_calls_video_endpoint(self):
        resp = _fake_response(json_data={"id": "vid_123", "status": "in_progress", "progress": 50})
        with mock.patch.object(SORA_CLIENT.requests, "get", return_value=resp) as get_mock:
            out = self.client.get_status("vid_123")
        self.assertEqual(out["progress"], 50)
        get_mock.assert_called_once_with(
            "https://example.openai.azure.com/openai/v1/videos/vid_123",
            headers=self.client.headers,
        )

    def test_wait_until_complete_polls_until_completed_with_default_interval(self):
        statuses = [
            {"id": "vid_123", "status": "queued", "progress": 0},
            {"id": "vid_123", "status": "in_progress", "progress": 60},
            {"id": "vid_123", "status": "completed", "progress": 100},
        ]
        with mock.patch.object(self.client, "get_status", side_effect=statuses), \
             mock.patch.object(SORA_CLIENT.time, "sleep") as sleep_mock, \
             contextlib.redirect_stdout(io.StringIO()):
            result = self.client.wait_until_complete("vid_123")
        self.assertEqual(result["status"], "completed")
        self.assertEqual(sleep_mock.call_args_list, [mock.call(20), mock.call(20)])

    def test_wait_until_complete_returns_none_on_failed_and_cancelled(self):
        for terminal in ("failed", "cancelled"):
            with mock.patch.object(self.client, "get_status", return_value={"status": terminal, "progress": 10}), \
                 mock.patch.object(SORA_CLIENT.time, "sleep") as sleep_mock, \
                 contextlib.redirect_stdout(io.StringIO()):
                self.assertIsNone(self.client.wait_until_complete("vid_123"))
            sleep_mock.assert_not_called()

    def test_download_video_streams_chunks_to_file(self):
        resp = _fake_response(chunks=[b"abc", b"def"])
        with tempfile.TemporaryDirectory() as tmp:
            out_path = pathlib.Path(tmp) / "out.mp4"
            with mock.patch.object(SORA_CLIENT.requests, "get", return_value=resp) as get_mock, \
                 contextlib.redirect_stdout(io.StringIO()):
                ok = self.client.download_video("vid_123", str(out_path))
            self.assertTrue(ok)
            self.assertEqual(out_path.read_bytes(), b"abcdef")
        get_mock.assert_called_once_with(
            "https://example.openai.azure.com/openai/v1/videos/vid_123/content",
            headers=self.client.headers,
            stream=True,
        )
        resp.iter_content.assert_called_once_with(chunk_size=8192)


class InteractiveDemoLogic(unittest.TestCase):
    def test_get_user_input_maps_duration_choices_and_default(self):
        cases = [("1", "4"), ("2", "8"), ("3", "12"), ("", "4"), ("9", "4")]
        for choice, expected in cases:
            inputs = ["key-1", "https://res.openai.azure.com/openai/v1", "a puppy", choice]
            with mock.patch("builtins.input", side_effect=inputs), contextlib.redirect_stdout(io.StringIO()):
                api_key, base_url, prompt, seconds = SORA_DEMO.get_user_input()
            self.assertEqual((api_key, base_url, prompt, seconds), ("key-1", inputs[1], "a puppy", expected))

    def test_demo_create_video_uses_portrait_size_and_saves_original(self):
        client = mock.MagicMock()
        client.create_video.return_value = {"id": "vid_001"}
        client.wait_until_complete.return_value = {"id": "vid_001", "status": "completed"}
        with contextlib.redirect_stdout(io.StringIO()):
            vid, fname = SORA_DEMO.create_video(client, "puppy in snow", seconds="8")
        self.assertEqual((vid, fname), ("vid_001", "original_video.mp4"))
        client.create_video.assert_called_once_with(prompt="puppy in snow", size="720x1280", seconds="8")
        client.download_video.assert_called_once_with("vid_001", "original_video.mp4")

    def test_demo_create_video_returns_none_when_generation_fails(self):
        client = mock.MagicMock()
        client.create_video.return_value = {"id": "vid_002"}
        client.wait_until_complete.return_value = None
        with contextlib.redirect_stdout(io.StringIO()):
            vid, fname = SORA_DEMO.create_video(client, "puppy", seconds="4")
        self.assertEqual((vid, fname), (None, None))
        client.download_video.assert_not_called()

    def test_demo_remix_video_skips_empty_prompt_and_downloads_on_prompt(self):
        client = mock.MagicMock()
        with mock.patch("builtins.input", return_value=""), contextlib.redirect_stdout(io.StringIO()):
            out = SORA_DEMO.remix_video(client, "vid_001", "original_video.mp4")
        self.assertIsNone(out)
        client.remix_video.assert_not_called()

        client.remix_video.return_value = {"id": "vid_003", "remixed_from_video_id": "vid_001"}
        client.wait_until_complete.return_value = {"id": "vid_003", "status": "completed"}
        with mock.patch("builtins.input", return_value="sunny beach"), contextlib.redirect_stdout(io.StringIO()):
            out2 = SORA_DEMO.remix_video(client, "vid_001", "original_video.mp4")
        self.assertEqual(out2, "remixed_video.mp4")
        client.remix_video.assert_called_once_with(video_id="vid_001", prompt="sunny beach")
        client.download_video.assert_called_once_with("vid_003", "remixed_video.mp4")


class EvidenceNumberParity(unittest.TestCase):
    @staticmethod
    def _results_numbered_items(md_path: pathlib.Path, heading: str) -> list[str]:
        lines = md_path.read_text(encoding="utf-8").splitlines()
        in_sec = False
        items: list[str] = []
        started = False
        for line in lines:
            if line.strip() == f"## {heading}":
                in_sec = True
                continue
            if in_sec and line.startswith("## "):
                break
            if not in_sec:
                continue
            if re.match(r"^\d+\.\s", line):
                items.append(line)
                started = True
            elif started and line.strip() and not line.startswith((" ", "\t")):
                break
        return items

    def test_azure_api_documented_constants_present(self):
        api_readme = (AZURE_API / "README.md").read_text(encoding="utf-8")
        client_src = (AZURE_API / "sora_client.py").read_text(encoding="utf-8")
        for token in ("720x1280", "1280x720", '"4"', '"8"', '"12"', "2 concurrent", "24 hours"):
            self.assertIn(token, api_readme)
        for status in ("queued", "in_progress", "completed", "failed", "cancelled"):
            self.assertIn(f"`{status}`", api_readme)
        for token in ('"sora-2"', "check_interval=20", "chunk_size=8192"):
            self.assertIn(token, client_src)

    def test_theory_documented_architecture_constants_present(self):
        theory_text = (THEORY / "readme.md").read_text(encoding="utf-8")
        for token in (
            "1080p",
            "15 s",
            "1到4秒",
            "20～30",
            "8x8",
            "16x16",
            "2到4帧",
            "1920×1080",
            "1080×1920",
            "2048×858",
            "2020",
            "Video-VAE",
            "DiT",
            "ViT",
        ):
            self.assertIn(token, theory_text)

    def test_readme_results_numbers_exist_in_chapter_sources(self):
        chapter_corpus = "\n".join(
            p.read_text(encoding="utf-8")
            for p in (
                AZURE_API / "README.md",
                AZURE_API / "sora_client.py",
                AZURE_API / "demo.py",
                AZURE_API / "requirements.txt",
                THEORY / "readme.md",
            )
        )
        for filename, heading in (("README.md", "Results"), ("README-CN.md", "实现效果")):
            items = self._results_numbered_items(ROOT / filename, heading)
            self.assertGreaterEqual(len(items), 2, f"{filename} missing numbered results")
            for idx, item in enumerate(items, 1):
                clean = re.sub(r"\]\([^)]*\)", "]", item)
                clean = re.sub(r"^\d+\.\s*", "", clean)
                nums = re.findall(r"\d+(?:\.\d+)?", clean)
                self.assertTrue(nums, f"{filename} result {idx} has no number")
                for n in nums:
                    self.assertIn(
                        n,
                        chapter_corpus,
                        f"{filename} result {idx} number {n!r} not found verbatim in azure-api/ or theory/",
                    )


if __name__ == "__main__":
    unittest.main()
