"""Offline tests for Chapter 6 BikeBee companion asset inspection and README evidence parity."""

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

import inspect_companion_assets as inspector


def _make_pointer(oid: str, size: int) -> bytes:
    return (
        f"version {inspector.EXPECTED_LFS_SPEC}\n"
        f"oid sha256:{oid}\n"
        f"size {size}\n"
    ).encode("utf-8")


class ParseLfsPointerTests(unittest.TestCase):
    def test_parses_valid_pointer(self) -> None:
        docx_spec = inspector.COMPANION_ASSETS[0]
        raw = _make_pointer(str(docx_spec["expected_oid"]), int(docx_spec["expected_size"]))
        parsed = inspector.parse_lfs_pointer(raw)
        self.assertIsNotNone(parsed)
        assert parsed is not None
        self.assertEqual(parsed["spec_version"], inspector.EXPECTED_LFS_SPEC)
        self.assertEqual(parsed["target_sha256"], docx_spec["expected_oid"])
        self.assertEqual(parsed["target_bytes"], docx_spec["expected_size"])

    def test_returns_none_for_ooxml_zip_bytes(self) -> None:
        raw = b"PK\x03\x04\x14\x00\x06\x00\x08\x00\x00\x00!\x00[Content_Types].xml"
        self.assertIsNone(inspector.parse_lfs_pointer(raw))
        self.assertTrue(inspector.has_zip_header(raw))

    def test_rejects_malformed_oid_and_size(self) -> None:
        bad_oid = b"version https://git-lfs.github.com/spec/v1\noid sha256:short\nsize 10\n"
        with self.assertRaisesRegex(ValueError, "invalid Git LFS pointer oid"):
            inspector.parse_lfs_pointer(bad_oid)

        bad_size = _make_pointer("a" * 64, 10).replace(b"size 10", b"size zero")
        with self.assertRaisesRegex(ValueError, "invalid Git LFS pointer size"):
            inspector.parse_lfs_pointer(bad_size)

    def test_rejects_unknown_spec_version(self) -> None:
        bad_ver = (
            "version https://git-lfs.github.com/spec/v99\n"
            f"oid sha256:{'b' * 64}\n"
            "size 100\n"
        ).encode("utf-8")
        with self.assertRaisesRegex(ValueError, "invalid Git LFS pointer version"):
            inspector.parse_lfs_pointer(bad_ver)


class InspectAssetTests(unittest.TestCase):
    def test_inspects_checked_in_chapter6_assets(self) -> None:
        summary = inspector.inspect_chapter(CHAPTER_ROOT)
        self.assertEqual(summary["total_files"], 2)
        self.assertTrue(summary["all_metadata_match"])
        self.assertEqual(summary["mismatch_count"], 0)
        self.assertEqual(summary["total_target_bytes"], inspector.TOTAL_EXPECTED_BYTES)
        self.assertEqual(summary["total_target_size_label"], "3.7 MB")

        assets = summary["assets"]
        assert isinstance(assets, list)
        for info, spec in zip(assets, inspector.COMPANION_ASSETS):
            self.assertEqual(info["file"], spec["file"])
            self.assertIn(info["status"], ("lfs_pointer", "hydrated"))
            self.assertTrue(info["matches_expected"])
            self.assertEqual(info["target_bytes"], spec["expected_size"])
            self.assertEqual(info["target_sha256"], spec["expected_oid"])
            if info["status"] == "lfs_pointer":
                self.assertEqual(info["disk_bytes"], spec["expected_pointer_bytes"])
                self.assertEqual(info["disk_sha256"], spec["expected_pointer_sha256"])
                self.assertEqual(info["spec_version"], inspector.EXPECTED_LFS_SPEC)
            else:
                self.assertEqual(info["disk_bytes"], spec["expected_size"])
                self.assertEqual(info["disk_sha256"], spec["expected_oid"])
                self.assertTrue(info["has_zip_header"])

    def test_format_megabytes_matches_chapter_labels(self) -> None:
        self.assertEqual(inspector.format_megabytes(153088), "0.15 MB")
        self.assertEqual(inspector.format_megabytes(3554816), "3.6 MB")
        self.assertEqual(inspector.format_megabytes(3707904), "3.7 MB")

    def test_inspects_simulated_hydrated_ooxml(self) -> None:
        payload = b"PK\x03\x04" + b"\x14\x00\x06\x00" + b"0" * 2048
        expected_oid = hashlib.sha256(payload).hexdigest()
        with tempfile.TemporaryDirectory() as tmp:
            sample = Path(tmp) / "sample.docx"
            sample.write_bytes(payload)
            info = inspector.inspect_asset(sample, expected_oid=expected_oid, expected_size=len(payload))
        self.assertEqual(info["status"], "hydrated")
        self.assertTrue(info["matches_expected"])
        self.assertTrue(info["has_zip_header"])
        self.assertEqual(info["disk_bytes"], len(payload))

    def test_detects_size_mismatch(self) -> None:
        payload = b"PK\x03\x04" + b"1" * 128
        expected_oid = hashlib.sha256(payload).hexdigest()
        with tempfile.TemporaryDirectory() as tmp:
            sample = Path(tmp) / "sample.pptx"
            sample.write_bytes(payload)
            info = inspector.inspect_asset(sample, expected_oid=expected_oid, expected_size=len(payload) + 10)
        self.assertEqual(info["status"], "mismatch")
        self.assertFalse(info["matches_expected"])
        self.assertIn("size mismatch", str(info["mismatch_reason"]))

    def test_detects_sha256_mismatch(self) -> None:
        payload = b"PK\x03\x04" + b"2" * 128
        with tempfile.TemporaryDirectory() as tmp:
            sample = Path(tmp) / "sample.docx"
            sample.write_bytes(payload)
            info = inspector.inspect_asset(sample, expected_oid="0" * 64, expected_size=len(payload))
        self.assertEqual(info["status"], "mismatch")
        self.assertFalse(info["matches_expected"])
        self.assertIn("SHA-256 mismatch", str(info["mismatch_reason"]))

    def test_missing_file_raises_clear_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "missing.docx"
            with self.assertRaisesRegex(FileNotFoundError, "ERROR: file not found"):
                inspector.inspect_asset(missing, expected_oid="0" * 64, expected_size=100)


class CliTests(unittest.TestCase):
    def _run_cli(self, argv: list[str]) -> tuple[int, str, str]:
        stdout_buf, stderr_buf = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(stderr_buf):
            code = inspector.main(argv)
        return code, stdout_buf.getvalue(), stderr_buf.getvalue()

    def _write_pointer_dir(self, directory: Path) -> None:
        for spec in inspector.COMPANION_ASSETS:
            target = directory / str(spec["file"])
            target.write_bytes(_make_pointer(str(spec["expected_oid"]), int(spec["expected_size"])))

    def test_cli_text_and_json_output_on_pointers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            self._write_pointer_dir(tmp_dir)
            code, out, err = self._run_cli([str(tmp_dir)])
            self.assertEqual(code, 0)
            self.assertEqual(err, "")
            self.assertIn("153,088 bytes (0.15 MB)", out)
            self.assertIn("3,554,816 bytes (3.6 MB)", out)
            self.assertIn("Total disk size: 263 bytes", out)
            self.assertIn("Total target size: 3,707,904 bytes (3.7 MB)", out)

            code_json, out_json, err_json = self._run_cli([str(tmp_dir), "--json"])
            self.assertEqual(code_json, 0)
            self.assertEqual(err_json, "")
            parsed = json.loads(out_json)
            self.assertEqual(parsed["total_files"], 2)
            self.assertEqual(parsed["total_disk_bytes"], inspector.TOTAL_EXPECTED_POINTER_BYTES)
            self.assertEqual(parsed["total_target_bytes"], inspector.TOTAL_EXPECTED_BYTES)

    def test_cli_require_hydrated_fails_on_pointers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            self._write_pointer_dir(tmp_dir)
            code, _, err = self._run_cli([str(tmp_dir), "--require-hydrated"])
        self.assertEqual(code, 2)
        self.assertIn("still Git LFS pointers", err)
        self.assertIn('git lfs pull --include "Code-of-Book/Chapter6/**"', err)

    def test_cli_require_hydrated_passes_on_matching_files(self) -> None:
        payload_docx = b"PK\x03\x04docx-body" + b"a" * 1024
        payload_pptx = b"PK\x03\x04pptx-body" + b"b" * 2048
        custom_specs = (
            {
                "file": "a.docx",
                "kind": "Word document",
                "expected_oid": hashlib.sha256(payload_docx).hexdigest(),
                "expected_size": len(payload_docx),
            },
            {
                "file": "b.pptx",
                "kind": "PowerPoint presentation",
                "expected_oid": hashlib.sha256(payload_pptx).hexdigest(),
                "expected_size": len(payload_pptx),
            },
        )
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            (tmp_dir / "a.docx").write_bytes(payload_docx)
            (tmp_dir / "b.pptx").write_bytes(payload_pptx)
            summary = inspector.inspect_chapter(tmp_dir, specs=custom_specs)
            report = inspector.format_report(summary)
        self.assertEqual(summary["hydrated_count"], 2)
        self.assertEqual(summary["pointer_count"], 0)
        self.assertTrue(summary["all_metadata_match"])
        self.assertIn("OOXML ZIP header: yes", report)
        self.assertNotIn("git lfs pull", report)


class EvidenceParityTests(unittest.TestCase):
    def test_chapter_asset_paths_preserved(self) -> None:
        for spec in inspector.COMPANION_ASSETS:
            self.assertTrue((CHAPTER_ROOT / str(spec["file"])).is_file())

    def test_readme_pair_records_asset_numbers(self) -> None:
        for name in ("README.md", "README-CN.md"):
            text = (CHAPTER_ROOT / name).read_text(encoding="utf-8")
            for token in (
                "BikeBee - The Ultimate Bike Locking Solution.docx",
                "BikeBee - The Ultimate Bike Locking Solution.pptx",
                "131",
                "132",
                "263",
                "153,088",
                "0.15",
                "3,554,816",
                "3.6",
                "3,707,904",
                "3.7",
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
