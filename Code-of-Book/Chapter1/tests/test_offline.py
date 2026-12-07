"""Offline tests for Chapter 1 companion asset inspection and README evidence parity."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

CHAPTER_ROOT = Path(__file__).resolve().parents[1]
EXAMPLES_DIR = CHAPTER_ROOT / "examples"
if str(EXAMPLES_DIR) not in sys.path:
    sys.path.insert(0, str(EXAMPLES_DIR))

import inspect_companion_asset as inspector


class ParseLfsPointerTests(unittest.TestCase):
    def test_parses_valid_pointer(self) -> None:
        raw = (
            f"version {inspector.EXPECTED_LFS_SPEC}\n"
            f"oid sha256:{inspector.EXPECTED_VIDEO_OID}\n"
            f"size {inspector.EXPECTED_VIDEO_BYTES}\n"
        ).encode("utf-8")
        parsed = inspector.parse_lfs_pointer(raw)
        self.assertIsNotNone(parsed)
        assert parsed is not None
        self.assertEqual(parsed["spec_version"], inspector.EXPECTED_LFS_SPEC)
        self.assertEqual(parsed["target_sha256"], inspector.EXPECTED_VIDEO_OID)
        self.assertEqual(parsed["target_bytes"], inspector.EXPECTED_VIDEO_BYTES)

    def test_returns_none_for_binary_mp4_bytes(self) -> None:
        raw = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom"
        self.assertIsNone(inspector.parse_lfs_pointer(raw))
        self.assertTrue(inspector.has_mp4_header(raw))

    def test_rejects_malformed_lfs_pointer(self) -> None:
        bad_oid = b"version https://git-lfs.github.com/spec/v1\noid sha256:short\nsize 10\n"
        with self.assertRaisesRegex(ValueError, "invalid Git LFS pointer oid"):
            inspector.parse_lfs_pointer(bad_oid)

        bad_size = (
            f"version {inspector.EXPECTED_LFS_SPEC}\n"
            f"oid sha256:{inspector.EXPECTED_VIDEO_OID}\n"
            "size zero\n"
        ).encode("utf-8")
        with self.assertRaisesRegex(ValueError, "invalid Git LFS pointer size"):
            inspector.parse_lfs_pointer(bad_size)


class InspectAssetTests(unittest.TestCase):
    def test_inspects_checked_in_chapter1_asset(self) -> None:
        asset_path = CHAPTER_ROOT / inspector.DEFAULT_ASSET_NAME
        info = inspector.inspect_asset(asset_path)
        self.assertEqual(info["file"], inspector.DEFAULT_ASSET_NAME)
        self.assertIn(info["status"], ("lfs_pointer", "hydrated"))
        self.assertTrue(info["matches_expected"])
        self.assertEqual(info["target_bytes"], inspector.EXPECTED_VIDEO_BYTES)
        self.assertEqual(info["target_megabytes"], 1.6)
        self.assertEqual(info["target_sha256"], inspector.EXPECTED_VIDEO_OID)
        if info["status"] == "lfs_pointer":
            self.assertEqual(info["disk_bytes"], inspector.EXPECTED_POINTER_BYTES)
            self.assertEqual(info["disk_sha256"], inspector.EXPECTED_POINTER_SHA256)
            self.assertEqual(info["spec_version"], inspector.EXPECTED_LFS_SPEC)
        else:
            self.assertEqual(info["disk_bytes"], inspector.EXPECTED_VIDEO_BYTES)
            self.assertEqual(info["disk_sha256"], inspector.EXPECTED_VIDEO_OID)
            self.assertTrue(info["has_mp4_ftyp"])

    def test_inspects_simulated_hydrated_mp4(self) -> None:
        payload = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00" + b"0" * 2048
        expected_oid = hashlib.sha256(payload).hexdigest()
        with tempfile.TemporaryDirectory() as tmp:
            sample = Path(tmp) / "sample.mp4"
            sample.write_bytes(payload)
            info = inspector.inspect_asset(sample, expected_oid=expected_oid, expected_size=len(payload))
        self.assertEqual(info["status"], "hydrated")
        self.assertTrue(info["matches_expected"])
        self.assertTrue(info["has_mp4_ftyp"])
        self.assertEqual(info["disk_bytes"], len(payload))

    def test_detects_size_mismatch(self) -> None:
        payload = b"\x00\x00\x00\x18ftypmp42" + b"1" * 64
        expected_oid = hashlib.sha256(payload).hexdigest()
        with tempfile.TemporaryDirectory() as tmp:
            sample = Path(tmp) / "sample.mp4"
            sample.write_bytes(payload)
            info = inspector.inspect_asset(sample, expected_oid=expected_oid, expected_size=len(payload) + 10)
        self.assertEqual(info["status"], "mismatch")
        self.assertFalse(info["matches_expected"])
        self.assertIn("size mismatch", str(info["mismatch_reason"]))

    def test_detects_sha256_mismatch(self) -> None:
        payload = b"\x00\x00\x00\x18ftypmp42" + b"2" * 64
        with tempfile.TemporaryDirectory() as tmp:
            sample = Path(tmp) / "sample.mp4"
            sample.write_bytes(payload)
            info = inspector.inspect_asset(sample, expected_oid="0" * 64, expected_size=len(payload))
        self.assertEqual(info["status"], "mismatch")
        self.assertFalse(info["matches_expected"])
        self.assertIn("SHA-256 mismatch", str(info["mismatch_reason"]))

    def test_missing_file_raises_clear_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "missing.mp4"
            with self.assertRaisesRegex(FileNotFoundError, "ERROR: file not found"):
                inspector.inspect_asset(missing)


class CliTests(unittest.TestCase):
    def _run_cli(self, argv: list[str]) -> tuple[int, str, str]:
        stdout_buf, stderr_buf = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(stderr_buf):
            code = inspector.main(argv)
        return code, stdout_buf.getvalue(), stderr_buf.getvalue()

    def test_cli_text_and_json_output_on_pointer(self) -> None:
        pointer_bytes = (
            f"version {inspector.EXPECTED_LFS_SPEC}\n"
            f"oid sha256:{inspector.EXPECTED_VIDEO_OID}\n"
            f"size {inspector.EXPECTED_VIDEO_BYTES}\n"
        ).encode("utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            sample = Path(tmp) / inspector.DEFAULT_ASSET_NAME
            sample.write_bytes(pointer_bytes)
            code, out, err = self._run_cli([str(sample)])
            self.assertEqual(code, 0)
            self.assertEqual(err, "")
            self.assertIn("Status: lfs_pointer", out)
            self.assertIn("1,583,080 bytes (1.6 MB)", out)

            code_json, out_json, err_json = self._run_cli([str(sample), "--json"])
            self.assertEqual(code_json, 0)
            self.assertEqual(err_json, "")
            parsed = json.loads(out_json)
            self.assertEqual(parsed["disk_bytes"], inspector.EXPECTED_POINTER_BYTES)
            self.assertEqual(parsed["target_bytes"], inspector.EXPECTED_VIDEO_BYTES)

    def test_cli_require_hydrated_fails_on_pointer(self) -> None:
        pointer_bytes = (
            f"version {inspector.EXPECTED_LFS_SPEC}\n"
            f"oid sha256:{inspector.EXPECTED_VIDEO_OID}\n"
            f"size {inspector.EXPECTED_VIDEO_BYTES}\n"
        ).encode("utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            sample = Path(tmp) / inspector.DEFAULT_ASSET_NAME
            sample.write_bytes(pointer_bytes)
            code, _, err = self._run_cli([str(sample), "--require-hydrated"])
        self.assertEqual(code, 2)
        self.assertIn("still a Git LFS pointer", err)

    def test_cli_require_hydrated_passes_on_matching_video(self) -> None:
        payload = b"\x00\x00\x00\x18ftypmp42" + b"a" * 2048
        oid = hashlib.sha256(payload).hexdigest()
        with tempfile.TemporaryDirectory() as tmp:
            sample = Path(tmp) / "video.mp4"
            sample.write_bytes(payload)
            code, out, err = self._run_cli(
                [str(sample), "--expected-oid", oid, "--expected-size", str(len(payload)), "--require-hydrated"]
            )
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertIn("Status: hydrated", out)
        self.assertIn("MP4 ftyp header: yes", out)


class EvidenceParityTests(unittest.TestCase):
    def test_chapter_asset_path_preserved(self) -> None:
        self.assertTrue((CHAPTER_ROOT / inspector.DEFAULT_ASSET_NAME).is_file())

    def test_readme_pair_records_asset_numbers(self) -> None:
        for name in ("README.md", "README-CN.md"):
            text = (CHAPTER_ROOT / name).read_text(encoding="utf-8")
            for token in (
                inspector.DEFAULT_ASSET_NAME,
                str(inspector.EXPECTED_POINTER_BYTES),
                f"{inspector.EXPECTED_VIDEO_BYTES:,}",
                "1.6",
                "2024",
                "272",
                "978-7-111-76235-5",
            ):
                self.assertIn(token, text, f"{name} missing expected token {token!r}")

    def test_docs_testing_pair_exists(self) -> None:
        en_doc = (CHAPTER_ROOT / "docs" / "TESTING.md").read_text(encoding="utf-8")
        cn_doc = (CHAPTER_ROOT / "docs" / "TESTING_CN.md").read_text(encoding="utf-8")
        self.assertIn("../README.md", en_doc)
        self.assertIn("../README-CN.md", cn_doc)
        self.assertIn("../README.md", cn_doc)


if __name__ == "__main__":
    unittest.main()
