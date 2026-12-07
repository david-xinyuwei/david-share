#!/usr/bin/env python3
"""Offline checks for Multimodal-Models/Speech-Models-on-Azure.

Uses the Python standard library only. Requires no GPU, Azure subscription,
network access, or downloaded model weights.
"""

from __future__ import annotations

import ast
import importlib.util
import json
import re
import sys
import unittest
import warnings
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

CHAPTERS = (
    ("STT-SFT", "readme.md", "README-CN.md"),
    ("voice-wake-word", "README.md", "README-CN.md"),
    ("VibeVoice-TTS", "readme.md", "README-CN.md"),
    ("Chinese-PII-With-Azure-Speech-Service", "README.MD", "README-CN.md"),
    ("Meeting-Transcription-AMI-English", "README.md", "README-CN.md"),
    ("Azure-Voice-Live", "README.md", "README-CN.md"),
    ("Qwen3-ASR-Training-Inference-Validation-on-Azure", "README.md", "README-CN.md"),
)

NUM_RE = re.compile(r"(?<![\w.#])\d+(?:[.,]\d+)*(?![\w])")


def _load_eval_asr_metrics():
    mod_path = ROOT / "Qwen3-ASR-Training-Inference-Validation-on-Azure" / "scripts" / "eval_asr_metrics.py"
    spec = importlib.util.spec_from_file_location("eval_asr_metrics", mod_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _extract_results_list(readme_text: str) -> list[str]:
    in_results = False
    items: list[str] = []
    for line in readme_text.splitlines():
        if line.startswith("## "):
            if line.strip() == "## Results":
                in_results = True
                continue
            if in_results:
                break
        if in_results:
            if re.match(r"^\d+\.\s", line):
                items.append(line)
            elif items and line.strip() and not line.startswith((" ", "\t")):
                break
    return items


def _significant_numbers(text: str) -> set[str]:
    cleaned = re.sub(r"\]\([^)]*\)", "]", text)
    cleaned = re.sub(r"https?://\S+", "", cleaned)
    return {
        n.replace(",", "")
        for n in NUM_RE.findall(cleaned)
        if not re.fullmatch(r"[1-9]", n)
    }


class ChapterStructure(unittest.TestCase):
    def test_all_seven_chapter_folders_exist(self) -> None:
        self.assertEqual(len(CHAPTERS), 7)
        for folder, _, _ in CHAPTERS:
            path = ROOT / folder
            self.assertTrue(path.is_dir(), f"Missing chapter folder: {folder}")

    def test_chapter_readmes_exist_and_nonempty(self) -> None:
        for folder, en_name, cn_name in CHAPTERS:
            for filename in (en_name, cn_name):
                path = ROOT / folder / filename
                self.assertTrue(path.is_file(), f"Missing chapter README: {folder}/{filename}")
                text = path.read_text(encoding="utf-8", errors="replace").strip()
                self.assertGreater(len(text), 100, f"Chapter README unexpectedly short: {folder}/{filename}")

    def test_root_docs_and_key_chapter_artifacts_exist(self) -> None:
        required_files = [
            "README.md",
            "README_CN.md",
            "docs/TESTING.md",
            "docs/TESTING_CN.md",
            "STT-SFT/code.ipynb",
            "voice-wake-word/Wake_Word_Hard_Negative_Mining.ipynb",
            "voice-wake-word/DATA_REQUIREMENTS.md",
            "Chinese-PII-With-Azure-Speech-Service/code/presidio_streamlit.py",
            "Chinese-PII-With-Azure-Speech-Service/code/azure_ai_language_wrapper.py",
            "Meeting-Transcription-AMI-English/scores.md",
            "Azure-Voice-Live/azure-voice-live-components.html",
            "Qwen3-ASR-Training-Inference-Validation-on-Azure/results/fleurs_cer_qwen3_asr_0.6b.json",
            "Qwen3-ASR-Training-Inference-Validation-on-Azure/results/fleurs_cer_qwen3_asr_1.7b.json",
            "Qwen3-ASR-Training-Inference-Validation-on-Azure/results/cuda_graph_ab.json",
            "Qwen3-ASR-Training-Inference-Validation-on-Azure/results/h100/h100_long_audio_test.json",
            "Qwen3-ASR-Training-Inference-Validation-on-Azure/results/lora_sft_result.json",
            "Qwen3-ASR-Training-Inference-Validation-on-Azure/results/lora_sft_cer.json",
            "Qwen3-ASR-Training-Inference-Validation-on-Azure/results/supplemental_benchmark.json",
            "Qwen3-ASR-Training-Inference-Validation-on-Azure/results/concurrent_cer_benchmark.json",
            "Qwen3-ASR-Training-Inference-Validation-on-Azure/results/dataloader_profile.json",
        ]
        for rel in required_files:
            path = ROOT / rel
            self.assertTrue(path.is_file(), f"Missing required file: {rel}")
            self.assertGreater(path.stat().st_size, 0, f"Empty required file: {rel}")

        ami_transcripts = list((ROOT / "Meeting-Transcription-AMI-English" / "transcripts").glob("*.txt"))
        ami_refs = list((ROOT / "Meeting-Transcription-AMI-English" / "clips").glob("*.ref.txt"))
        self.assertEqual(len(ami_transcripts), 24)
        self.assertEqual(len(ami_refs), 4)


class PythonSyntaxAndNotebooks(unittest.TestCase):
    def test_all_chapter_python_scripts_parse(self) -> None:
        py_files: list[Path] = []
        for folder, _, _ in CHAPTERS:
            py_files.extend(sorted((ROOT / folder).rglob("*.py")))
        self.assertEqual(len(py_files), 24, f"Expected 24 chapter .py files, found {len(py_files)}")
        for path in py_files:
            source = path.read_text(encoding="utf-8")
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", SyntaxWarning)
                ast.parse(source, filename=str(path.relative_to(ROOT)))

    def test_notebooks_are_valid_json_with_code_cells(self) -> None:
        expected = [
            ("STT-SFT/code.ipynb", 24),
            ("voice-wake-word/Wake_Word_Hard_Negative_Mining.ipynb", 41),
        ]
        for rel, cell_count in expected:
            data = json.loads((ROOT / rel).read_text(encoding="utf-8"))
            cells = data.get("cells", [])
            self.assertEqual(len(cells), cell_count, f"Unexpected cell count in {rel}")
            code_cells = [c for c in cells if c.get("cell_type") == "code"]
            self.assertGreater(len(code_cells), 0)
            outputs = [o for c in code_cells for o in c.get("outputs", [])]
            self.assertGreater(len(outputs), 0, f"No saved outputs in {rel}")


class ChapterEvidenceParity(unittest.TestCase):
    def test_chapter1_stt_sft_numbers_in_notebook(self) -> None:
        nb_text = (ROOT / "STT-SFT" / "code.ipynb").read_text(encoding="utf-8")
        readme_text = (ROOT / "STT-SFT" / "readme.md").read_text(encoding="utf-8")
        for token in ("openai/whisper-medium", "5895", "381", "500", "12.575428", "16.027034", "3014.6215"):
            self.assertIn(token, nb_text, f"STT-SFT/code.ipynb missing {token}")
        for token in ("yashtiwari/PaulMooney-Medical-ASR-Data", "24GB", "16kHz"):
            self.assertIn(token, readme_text, f"STT-SFT/readme.md missing {token}")

    def test_chapter2_wake_word_numbers_in_readme_and_notebook(self) -> None:
        readme_text = (ROOT / "voice-wake-word" / "README.md").read_text(encoding="utf-8")
        nb_text = (ROOT / "voice-wake-word" / "Wake_Word_Hard_Negative_Mining.ipynb").read_text(encoding="utf-8")
        for token in ("8,024", "8,070", "46", "99.38%", "99.22%", "2.63s", "2.57s", "341.07 KB", "0.0175", "0.0905", "5.16", "49.2", "11,812", "87,137"):
            self.assertIn(token, readme_text, f"voice-wake-word/README.md missing {token}")
        for token in ("8024", "8070", "0.0175 ms/sample", "0.0905 ms/sample", "5.16x faster"):
            self.assertIn(token, nb_text, f"voice-wake-word notebook missing {token}")

    def test_chapter3_vibevoice_numbers_in_readme(self) -> None:
        readme_text = (ROOT / "VibeVoice-TTS" / "readme.md").read_text(encoding="utf-8")
        for token in ("90 minutes", "4 speakers", "24 kHz", "7.5 Hz", "3200", "65,536", "32,768", "20GB"):
            self.assertIn(token, readme_text, f"VibeVoice-TTS/readme.md missing {token}")

    def test_chapter4_chinese_pii_code_constants(self) -> None:
        app_text = (ROOT / "Chinese-PII-With-Azure-Speech-Service" / "code" / "presidio_streamlit.py").read_text(encoding="utf-8")
        readme_text = (ROOT / "Chinese-PII-With-Azure-Speech-Service" / "README.MD").read_text(encoding="utf-8")
        for token in ("value=0.35", "Azure AI Language", "redact", "replace", "synthesize", "highlight", "mask", "hash", "encrypt"):
            self.assertIn(token, app_text, f"presidio_streamlit.py missing {token}")
        self.assertIn("China 21V", readme_text)
        self.assertIn("Azure Global", readme_text)
        py_count = len(list((ROOT / "Chinese-PII-With-Azure-Speech-Service" / "code").glob("*.py")))
        self.assertEqual(py_count, 8)

    def test_chapter5_ami_scores_match_readme(self) -> None:
        scores_md = (ROOT / "Meeting-Transcription-AMI-English" / "scores.md").read_text(encoding="utf-8")
        readme_text = (ROOT / "Meeting-Transcription-AMI-English" / "README.md").read_text(encoding="utf-8")
        for token in ("15.8%", "17.7%", "20.5%", "21.3%", "22.4%", "24.8%", "147 / 930", "165 / 930", "0.789", "0.442", "6.707", "2.795", "1.255", "7.777", "7.707"):
            self.assertIn(token, scores_md, f"AMI scores.md missing {token}")
            self.assertIn(token, readme_text, f"AMI README.md missing {token}")
        self.assertIn("282 s", readme_text)
        self.assertIn("930", readme_text)

    def test_chapter6_voice_live_component_counts(self) -> None:
        readme_text = (ROOT / "Azure-Voice-Live" / "README.md").read_text(encoding="utf-8")
        stt_literals = ("azure-speech", "mai-transcribe", "whisper-1", "gpt-4o-transcribe", "gpt-4o-mini-transcribe", "gpt-4o-transcribe-diarize")
        tts_literals = ("azure-standard", "azure-custom", "azure-personal", "avatar-voice-sync", "azure-realtime-native", "openai")
        for literal in (*stt_literals, *tts_literals, "2026-01-01-preview", "30 voices", "10 voices", "5 entry points", "Five reference pipelines"):
            self.assertIn(literal, readme_text, f"Azure-Voice-Live/README.md missing {literal}")

    def test_chapter7_qwen3_asr_json_evidence_parity(self) -> None:
        qroot = ROOT / "Qwen3-ASR-Training-Inference-Validation-on-Azure" / "results"
        cer_06 = json.loads((qroot / "fleurs_cer_qwen3_asr_0.6b.json").read_text(encoding="utf-8"))
        cer_17 = json.loads((qroot / "fleurs_cer_qwen3_asr_1.7b.json").read_text(encoding="utf-8"))
        self.assertAlmostEqual(cer_06["cer_overall"], 0.0774, places=4)
        self.assertEqual(cer_06["num_samples"], 200)
        self.assertEqual(cer_06["num_perfect"], 95)
        self.assertAlmostEqual(cer_17["cer_overall"], 0.0709, places=4)
        self.assertEqual(cer_17["num_samples"], 200)
        self.assertEqual(cer_17["num_perfect"], 102)

        cg = json.loads((qroot / "cuda_graph_ab.json").read_text(encoding="utf-8"))
        self.assertAlmostEqual(cg["transformers_bf16"]["p50_ms"], 522.0, places=1)
        self.assertAlmostEqual(cg["vllm_cuda_graph_off"]["p50_ms"], 368.9, places=1)
        self.assertAlmostEqual(cg["vllm_cuda_graph_on"]["p50_ms"], 69.5, places=1)
        self.assertGreater(cg["vllm_cuda_graph_off"]["p50_ms"] / cg["vllm_cuda_graph_on"]["p50_ms"], 5.0)
        self.assertGreater(cg["transformers_bf16"]["p50_ms"] / cg["vllm_cuda_graph_on"]["p50_ms"], 7.0)

        long_audio = json.loads((qroot / "h100" / "h100_long_audio_test.json").read_text(encoding="utf-8"))
        by_label = {row["label"]: row for row in long_audio["results"]}
        self.assertEqual(by_label["30s"]["output_chars"], 98)
        self.assertEqual(by_label["60s"]["output_chars"], 196)
        self.assertEqual(by_label["180s"]["output_chars"], 16)

        lora_train = json.loads((qroot / "lora_sft_result.json").read_text(encoding="utf-8"))
        lora_cer = json.loads((qroot / "lora_sft_cer.json").read_text(encoding="utf-8"))
        self.assertAlmostEqual(lora_train["ratio"], 0.7781, places=4)
        self.assertAlmostEqual(lora_cer["cer_mean"], 0.0548, places=4)

        supp = json.loads((qroot / "supplemental_benchmark.json").read_text(encoding="utf-8"))
        c32 = next(lv for lv in supp["levels"] if lv["concurrency"] == 32)
        self.assertEqual(c32["success_rate"], 1.0)
        self.assertAlmostEqual(c32["p50_ms"], 395.4, places=1)
        self.assertAlmostEqual(c32["throughput_rps"], 74.85, places=2)

        ccer = json.loads((qroot / "concurrent_cer_benchmark.json").read_text(encoding="utf-8"))
        c128 = next(lv for lv in ccer["levels"] if lv["concurrency"] == 128)
        c256 = next(lv for lv in ccer["levels"] if lv["concurrency"] == 256)
        self.assertEqual(c128["success_rate"], 1.0)
        self.assertAlmostEqual(c128["cer_mean"], 0.0008, places=4)
        self.assertLess(c256["success_rate"], 0.90)

        dl = json.loads((qroot / "dataloader_profile.json").read_text(encoding="utf-8"))
        self.assertGreater(dl["gpu_transfer_s"], dl["audio_decode_s"])
        self.assertAlmostEqual(dl["gpu_transfer_s"], 0.31, places=2)

    def test_root_readme_results_numbers_grounded_in_chapters(self) -> None:
        readme_text = (ROOT / "README.md").read_text(encoding="utf-8")
        items = _extract_results_list(readme_text)
        self.assertEqual(len(items), 7, f"Expected 7 items in ## Results list, found {len(items)}")
        chapter_corpus = ""
        text_exts = {".md", ".json", ".jsonl", ".txt", ".ipynb", ".py", ".yaml", ".yml"}
        for folder, _, _ in CHAPTERS:
            for path in (ROOT / folder).rglob("*"):
                if path.is_file() and path.suffix.lower() in text_exts:
                    chapter_corpus += "\n" + path.read_text(encoding="utf-8", errors="replace")[:500_000]
        chapter_nums = _significant_numbers(chapter_corpus)
        # Also include numbers written directly adjacent to unit suffixes (e.g., 2.57s, 0.0175ms, 341KB).
        for m in re.finditer(r"(?<![\w.#])(\d+(?:[.,]\d+)*)(?=[a-zA-Z%×x])", chapter_corpus):
            chapter_nums.add(m.group(1).replace(",", ""))
        chapter_floats: list[float] = []
        for token in chapter_nums:
            try:
                chapter_floats.append(float(token))
            except ValueError:
                pass
        for idx, item in enumerate(items, 1):
            missing = []
            for num_str in sorted(_significant_numbers(item)):
                if num_str in chapter_nums:
                    continue
                if "." in num_str:
                    decimals = len(num_str.split(".", 1)[1])
                    try:
                        target = float(num_str)
                    except ValueError:
                        missing.append(num_str)
                        continue
                    if any(round(val, decimals) == target for val in chapter_floats):
                        continue
                missing.append(num_str)
            self.assertEqual(missing, [], f"Result {idx} quotes numbers absent from chapter files: {missing}")


class AsrMetricsPureFunctions(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.mod = _load_eval_asr_metrics()

    def test_exact_match_zero_wer_cer_and_full_hotword_recall(self) -> None:
        metrics = self.mod.evaluate("Azure Speech 测试", "Azure Speech 测试", ["Azure", "Speech"])
        self.assertEqual(metrics.wer, 0.0)
        self.assertEqual(metrics.cer, 0.0)
        self.assertEqual(metrics.hotword_recall, 1.0)
        self.assertEqual((metrics.hotwords_hit, metrics.hotwords_total), (2, 2))

    def test_chinese_punctuation_normalized_out_and_cer_computed(self) -> None:
        ref = "这并不是告别，这是一个篇章的结束。"
        hyp = "这并不是告别这是一个篇章的开始"
        metrics = self.mod.evaluate(ref, hyp, [])
        self.assertEqual(metrics.reference_chars, 15)
        self.assertAlmostEqual(metrics.cer, 2 / 15, places=6)
        self.assertIsNone(metrics.hotword_recall)

    def test_english_wer_edit_distance_and_empty_reference_handling(self) -> None:
        self.assertEqual(self.mod.edit_distance(["a", "b", "c"], ["a", "x", "c", "d"]), 2)
        self.assertAlmostEqual(self.mod.error_rate(["the", "cat", "sat"], ["the", "cat", "sat", "down"]), 1 / 3, places=6)
        self.assertEqual(self.mod.error_rate([], []), 0.0)
        self.assertEqual(self.mod.error_rate([], ["extra"]), 1.0)

    def test_hotword_recall_ignores_absent_hotwords(self) -> None:
        recall, total, hit = self.mod.hotword_recall(
            "语音转文字 ASR 测试",
            "语音转文本 ASR 测试",
            ["语音转文字", "ASR", "不在参考里的词"],
        )
        self.assertEqual((total, hit), (2, 1))
        self.assertAlmostEqual(recall, 0.5, places=6)


if __name__ == "__main__":
    unittest.main()
