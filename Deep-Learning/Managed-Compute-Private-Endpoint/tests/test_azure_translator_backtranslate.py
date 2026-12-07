import argparse
import hashlib
import importlib.util
import json
import pathlib
import tempfile
import unittest


MODULE_PATH = pathlib.Path(__file__).parents[1] / "scripts" / "azure_translator_backtranslate.py"
SPEC = importlib.util.spec_from_file_location("azure_translator_backtranslate", MODULE_PATH)
assert SPEC and SPEC.loader
TRANSLATOR = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(TRANSLATOR)


class AzureTranslatorBackTranslationTests(unittest.TestCase):
    def test_extracts_chinese_prose_and_skips_fenced_code(self) -> None:
        markdown = """# 标题

第一段包含 `200`。

```bash
echo 不应翻译
```

| 列 | 值 |
|---|---|
| 状态 | 通过 |
"""
        units = TRANSLATOR.extract_translation_units(markdown)
        text = "\n".join(str(unit["text"]) for unit in units)
        self.assertIn("标题", text)
        self.assertIn("第一段包含 200", text)
        self.assertIn("状态", text)
        self.assertNotIn("不应翻译", text)

    def test_batches_respect_item_and_character_limits(self) -> None:
        units = [
            {"lineStart": index, "lineEnd": index, "text": "中文" * 3}
            for index in range(5)
        ]
        batches = TRANSLATOR.batch_units(units, max_items=2, max_characters=20)
        self.assertEqual([len(batch) for batch in batches], [2, 2, 1])

    def test_numeric_drift_detects_missing_and_added_values(self) -> None:
        self.assertEqual(
            TRANSLATOR.numeric_drift("200 then 403", "200 then 403")["count"],
            0,
        )
        drift = TRANSLATOR.numeric_drift("200 then 403", "200 then 401")
        self.assertEqual(drift["missing"], {"403": 1})
        self.assertEqual(drift["added"], {"401": 1})

    def test_numeric_drift_normalizes_stage_words_and_repetition(self) -> None:
        self.assertEqual(
            TRANSLATOR.numeric_drift(
                "第 2 阶段和五阶段实测；200 重复两次：200。",
                "the second phase of the five-stage run returned 200",
            )["count"],
            0,
        )

    def test_text_hash_is_stable_across_line_endings(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "README.md"
            path.write_bytes("中文\r\n200\r\n".encode("utf-8"))
            windows_hash = TRANSLATOR.sha256_file(path)
            path.write_bytes("中文\n200\n".encode("utf-8"))
            linux_hash = TRANSLATOR.sha256_file(path)
        self.assertEqual(windows_hash, linux_hash)
        self.assertEqual(
            linux_hash,
            hashlib.sha256("中文\n200\n".encode("utf-8")).hexdigest(),
        )

    def test_checked_in_evidence_matches_current_readmes(self) -> None:
        evidence_path = TRANSLATOR.DEFAULT_OUTPUT
        if not evidence_path.is_file():
            self.skipTest("Live Azure Translator evidence has not been generated")
        document = json.loads(evidence_path.read_text(encoding="utf-8"))
        self.assertEqual(TRANSLATOR.validate_document(document), [])

    def test_baseline_snapshot_rejects_current_readme_numeric_drift(self) -> None:
        evidence_path = TRANSLATOR.DEFAULT_OUTPUT
        if not evidence_path.is_file():
            self.skipTest("Live Azure Translator evidence has not been generated")
        document = json.loads(evidence_path.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as directory:
            en_path = pathlib.Path(directory) / "README.md"
            cn_path = pathlib.Path(directory) / "README-CN.md"
            en_path.write_text("Status 200 and 403.\n", encoding="utf-8")
            cn_path.write_text("状态 200 与 404。\n", encoding="utf-8")
            old_src, old_en = TRANSLATOR.DEFAULT_SOURCE, TRANSLATOR.DEFAULT_ENGLISH
            try:
                TRANSLATOR.DEFAULT_SOURCE = cn_path
                TRANSLATOR.DEFAULT_ENGLISH = en_path
                errors = TRANSLATOR.validate_document(document, cn_path, en_path)
            finally:
                TRANSLATOR.DEFAULT_SOURCE = old_src
                TRANSLATOR.DEFAULT_ENGLISH = old_en
        self.assertTrue(
            any("numeric drift is nonzero" in error for error in errors),
            errors,
        )


if __name__ == "__main__":
    unittest.main()