"""Offline unit tests for Code-of-Book-Edge-AI/Chapter6-Multimodal-Assistant-CSharp.

Uses Python standard library only (no .NET SDK, GPU, DirectML runtime, or network).
Verifies that all 8 C# snippets and 1 shell export script are present, syntactically
balanced, carry the exact parameters documented in the chapter READMEs, match across
the Phi-4-mini export/load boundary, and agree with the numbers reported in README.md
and README-CN.md.
"""

from __future__ import annotations

import pathlib
import re
import shlex
import struct
import unittest

CHAPTER_DIR = pathlib.Path(__file__).resolve().parents[1]

CSHARP_FILES = (
    "6.6.3_AudioCapture.cs",
    "6.6.3_WhisperAsr.cs",
    "6.6.3_PhiLlmGeneration.cs",
    "6.6.3_VitsTts.cs",
    "6.6.3_WavFileWriter.cs",
    "6.6.3_BufferedPlayback.cs",
    "6.6.3_AsyncPipeline.cs",
    "6.6.3_OnnxRuntimeDirectML.cs",
)

SHELL_FILES = ("6.6.3_build_phi4_mini_onnx.sh",)
ALL_SOURCE_FILES = CSHARP_FILES + SHELL_FILES
EXPECTED_TEST_COUNT = 19


def read_text(rel_path: str) -> str:
    return (CHAPTER_DIR / rel_path).read_text(encoding="utf-8")


def strip_csharp_comments_and_literals(source: str) -> str:
    """Remove C# comments and quoted literals before delimiter balance checks."""
    out: list[str] = []
    i = 0
    n = len(source)
    while i < n:
        ch = source[i]
        nxt = source[i + 1] if i + 1 < n else ""
        if ch == "/" and nxt == "/":
            i += 2
            while i < n and source[i] != "\n":
                i += 1
            continue
        if ch == "/" and nxt == "*":
            i += 2
            while i + 1 < n and not (source[i] == "*" and source[i + 1] == "/"):
                i += 1
            i += 2
            continue
        if ch in ('"', "'"):
            quote = ch
            i += 1
            while i < n:
                if source[i] == "\\" and i + 1 < n:
                    i += 2
                    continue
                if source[i] == quote:
                    i += 1
                    break
                i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def check_balanced_delimiters(source: str) -> list[str]:
    """Return a list of delimiter mismatch descriptions (empty when balanced)."""
    cleaned = strip_csharp_comments_and_literals(source)
    pairs = {"{": "}", "(": ")", "[": "]"}
    closing = {v: k for k, v in pairs.items()}
    stack: list[str] = []
    errors: list[str] = []
    for ch in cleaned:
        if ch in pairs:
            stack.append(ch)
        elif ch in closing:
            if not stack or stack[-1] != closing[ch]:
                errors.append(f"unexpected closing {ch!r}")
            else:
                stack.pop()
    for unclosed in stack:
        errors.append(f"unclosed {unclosed!r}")
    return errors


def float_to_pcm16_le_bytes(sample: float) -> bytes:
    """Replicate the clamping and little-endian byte order in 6.6.3_WavFileWriter.cs."""
    clamped = max(min(sample * 32767, 32767), -32768)
    int_sample = int(clamped)
    low = int_sample & 0xFF
    high = (int_sample >> 8) & 0xFF
    return bytes((low, high))


class CompanionFilesInventoryTests(unittest.TestCase):
    def test_all_nine_companion_files_exist_and_carry_book_header(self) -> None:
        for name in ALL_SOURCE_FILES:
            path = CHAPTER_DIR / name
            self.assertTrue(path.is_file(), f"missing companion file: {name}")
            content = path.read_text(encoding="utf-8")
            self.assertGreater(len(content.strip()), 0, f"empty companion file: {name}")
            first_line = content.splitlines()[0]
            self.assertIn("《边缘侧AI小模型训练、优化与部署》", first_line, name)
            self.assertIn("§6.6.3", first_line, name)

    def test_expected_file_counts_and_utf8_readability(self) -> None:
        cs_on_disk = sorted(p.name for p in CHAPTER_DIR.glob("*.cs"))
        sh_on_disk = sorted(p.name for p in CHAPTER_DIR.glob("*.sh"))
        self.assertEqual(len(cs_on_disk), 8)
        self.assertEqual(len(sh_on_disk), 1)
        self.assertEqual(set(cs_on_disk), set(CSHARP_FILES))
        self.assertEqual(set(sh_on_disk), set(SHELL_FILES))


class CSharpSnippetStructureTests(unittest.TestCase):
    def test_all_csharp_files_have_balanced_delimiters(self) -> None:
        for name in CSHARP_FILES:
            errors = check_balanced_delimiters(read_text(name))
            self.assertEqual(errors, [], f"{name} has unbalanced delimiters: {errors}")

    def test_audio_capture_constants_and_event_handler(self) -> None:
        text = read_text("6.6.3_AudioCapture.cs")
        self.assertIn("new WaveInEvent()", text)
        self.assertIn("waveIn.DeviceNumber = 0;", text)
        self.assertIn("new WaveFormat(16000, 16, 1)", text)
        self.assertIn("waveIn.BufferMilliseconds = 50;", text)
        self.assertIn("waveIn.DataAvailable +=", text)
        self.assertIn("audioStream.Write(e.Buffer, 0, e.BytesRecorded);", text)

    def test_whisper_asr_model_extension_and_tensor_contract(self) -> None:
        text = read_text("6.6.3_WhisperAsr.cs")
        self.assertIn('new InferenceSession("whisper-small.onnx", sessionOptions)', text)
        self.assertIn('sessionOptions.RegisterCustomOpsLibrary("onnxruntime_extensions.dll")', text)
        self.assertIn("new DenseTensor<byte>(audioData, new int[] { 1, audioData.Length })", text)
        self.assertIn('NamedOnnxValue.CreateFromTensor("audio_stream", tensor)', text)
        self.assertIn("session.Run(inputs)", text)
        self.assertIn("results.First().AsEnumerable<string>().First()", text)

    def test_whisper_asr_documents_original_session_options_order_caveat(self) -> None:
        lines = read_text("6.6.3_WhisperAsr.cs").splitlines()
        session_line = next(i for i, l in enumerate(lines, 1) if 'new InferenceSession("whisper-small.onnx"' in l)
        options_line = next(i for i, l in enumerate(lines, 1) if "sessionOptions = new SessionOptions()" in l)
        self.assertLess(session_line, options_line)

    def test_phi_llm_generation_model_dir_tags_and_loop(self) -> None:
        text = read_text("6.6.3_PhiLlmGeneration.cs")
        self.assertIn("using Microsoft.ML.OnnxRuntimeGenAI;", text)
        self.assertIn('new Model("Phi-4-mini-int4-cpu")', text)
        self.assertNotIn('"Phi-4-mini-int4-cpu "', text)
        self.assertIn("new Tokenizer(model)", text)
        for tag in ("<|system|>", "<|user|>", "<|assistant|>", "<|end|>"):
            self.assertIn(tag, text)
        self.assertIn("new GeneratorParams(model)", text)
        self.assertIn("gParams.SetInputSequences(inputIds);", text)
        self.assertIn('gParams.SetSearchOption("max_length",1024);', text)
        self.assertIn("while (!generator.IsDone())", text)
        self.assertIn("generator.ComputeLogits();", text)
        self.assertIn("generator.GenerateNextToken();", text)
        self.assertIn("generator.GetSequence(0);", text)
        self.assertIn("tokenizer.Decode(new long[] { newToken })", text)

    def test_vits_tts_model_tensor_sample_rate_and_unk_caveat(self) -> None:
        text = read_text("6.6.3_VitsTts.cs")
        self.assertIn('File.ReadAllLines("tokens.txt")', text)
        self.assertIn("Dictionary<char,int>", text)
        self.assertIn("x.tok.Length == 1", text)
        self.assertIn("char2id['<unk>']", text)
        self.assertIn('new InferenceSession("vits.onnx")', text)
        self.assertIn("new DenseTensor<int>(textIds, new int[] { 1, textIds.Length })", text)
        self.assertIn('NamedOnnxValue.CreateFromTensor("text", inputTensor)', text)
        self.assertIn("int sampleRate = 22050;", text)

    def test_wav_file_writer_pcm_clamping_and_little_endian_bytes(self) -> None:
        text = read_text("6.6.3_WavFileWriter.cs")
        self.assertIn('new WaveFileWriter("assistant_output.wav", new WaveFormat(sampleRate, 16, 1))', text)
        self.assertIn("Math.Max(Math.Min(sample * 32767, 32767), -32768)", text)
        self.assertIn("intSample & 0xFF", text)
        self.assertIn("(intSample >> 8) & 0xFF", text)

    def test_buffered_playback_ieee_float_pipeline(self) -> None:
        text = read_text("6.6.3_BufferedPlayback.cs")
        self.assertIn("new WaveOutEvent()", text)
        self.assertIn("WaveFormat.CreateIeeeFloatWaveFormat(sampleRate, 1)", text)
        self.assertIn("new BufferedWaveProvider(waveFormat)", text)
        self.assertIn("audioFloats.Length * sizeof(float)", text)
        self.assertIn("Buffer.BlockCopy(audioFloats, 0, audioBytes, 0, audioBytes.Length);", text)
        self.assertIn("waveProvider.AddSamples(audioBytes, 0, audioBytes.Length);", text)
        self.assertIn("waveOut.Init(waveProvider);", text)
        self.assertIn("waveOut.Play();", text)

    def test_async_pipeline_stages_and_ui_status_updates(self) -> None:
        text = read_text("6.6.3_AsyncPipeline.cs")
        self.assertIn("private async void OnRecordingStopped(object sender, StoppedEventArgs e)", text)
        self.assertEqual(len(re.findall(r"\bTask\.Run\(", text)), 3)
        for stage in ("RunWhisperASR(audioStream)", "RunLLM(userText)", "RunTTS(answerText)", "PlayAudio(speech)"):
            self.assertIn(stage, text)
        statuses = re.findall(r'statusLabel\.Content\s*=\s*"([^"]+)"', text)
        self.assertEqual(statuses, ["正在识别...", "正在思考...", "正在合成语音...", "完成"])

    def test_directml_execution_provider_setup(self) -> None:
        text = read_text("6.6.3_OnnxRuntimeDirectML.cs")
        self.assertIn("new SessionOptions()", text)
        self.assertIn("options.AppendExecutionProvider_DML();", text)
        self.assertIn('new InferenceSession("model.onnx", options)', text)


class Phi4ExportScriptTests(unittest.TestCase):
    def test_build_script_commands_and_exact_flags(self) -> None:
        lines = [
            l.strip()
            for l in read_text("6.6.3_build_phi4_mini_onnx.sh").splitlines()
            if l.strip() and not l.strip().startswith("#")
        ]
        self.assertEqual(len(lines), 2)
        self.assertEqual(shlex.split(lines[0]), ["pip", "install", "onnxruntime-genai"])
        self.assertEqual(
            shlex.split(lines[1]),
            [
                "python",
                "-m",
                "onnxruntime_genai.models.builder",
                "-m",
                "microsoft/Phi-4-mini-instruct",
                "-e",
                "cpu",
                "-p",
                "int4",
                "-o",
                "./Phi-4-mini-int4-cpu",
            ],
        )

    def test_export_output_dir_matches_csharp_model_path(self) -> None:
        shell_text = read_text("6.6.3_build_phi4_mini_onnx.sh")
        cs_text = read_text("6.6.3_PhiLlmGeneration.cs")
        sh_match = re.search(r"-o\s+(\S+)", shell_text)
        cs_match = re.search(r'new\s+Model\("([^"]+)"\)', cs_text)
        self.assertIsNotNone(sh_match)
        self.assertIsNotNone(cs_match)
        export_dir = sh_match.group(1).lstrip("./")
        self.assertEqual(export_dir, cs_match.group(1))
        self.assertEqual(export_dir, "Phi-4-mini-int4-cpu")


class AudioPcmMathTests(unittest.TestCase):
    def test_pcm16_clamping_and_little_endian_encoding(self) -> None:
        cases = (
            (0.0, 0),
            (1.0, 32767),
            (-1.0, -32767),
            (1.5, 32767),
            (-1.5, -32768),
            (0.5, int(0.5 * 32767)),
        )
        for sample, expected_int16 in cases:
            self.assertEqual(float_to_pcm16_le_bytes(sample), struct.pack("<h", expected_int16))

    def test_capture_buffer_bytes_and_float_playback_stride(self) -> None:
        cap = read_text("6.6.3_AudioCapture.cs")
        m_fmt = re.search(r"new\s+WaveFormat\((\d+),\s*(\d+),\s*(\d+)\)", cap)
        m_buf = re.search(r"BufferMilliseconds\s*=\s*(\d+)", cap)
        self.assertIsNotNone(m_fmt)
        self.assertIsNotNone(m_buf)
        sample_rate, bits_per_sample, channels = (int(x) for x in m_fmt.groups())
        buffer_ms = int(m_buf.group(1))
        samples_per_chunk = sample_rate * buffer_ms // 1000
        bytes_per_chunk = samples_per_chunk * (bits_per_sample // 8) * channels
        self.assertEqual(samples_per_chunk, 800)
        self.assertEqual(bytes_per_chunk, 1600)

        vits = read_text("6.6.3_VitsTts.cs")
        m_tts_sr = re.search(r"int\s+sampleRate\s*=\s*(\d+);", vits)
        self.assertIsNotNone(m_tts_sr)
        tts_sr = int(m_tts_sr.group(1))
        self.assertEqual(tts_sr, 22050)
        self.assertEqual(struct.calcsize("<f"), 4)
        self.assertEqual(tts_sr * struct.calcsize("<f"), 88200)


class EvidenceParityTests(unittest.TestCase):
    def test_readmes_list_all_nine_files_and_book_context(self) -> None:
        en = read_text("README.md")
        cn = read_text("README-CN.md")
        self.assertIn("Edge-Side AI: Training, Optimizing and Deploying Small Models", en)
        self.assertIn("《边缘侧AI小模型训练、优化与部署》", cn)
        for name in ALL_SOURCE_FILES:
            self.assertIn(name, en, f"README.md missing {name}")
            self.assertIn(name, cn, f"README-CN.md missing {name}")

    def test_readmes_match_source_extracted_numbers(self) -> None:
        en = read_text("README.md")
        cn = read_text("README-CN.md")
        required_tokens = (
            "6.6.3",
            "16,000",
            "50",
            "1,600",
            "1024",
            "22,050",
            "32767",
            "-32768",
            "2026",
            str(EXPECTED_TEST_COUNT),
        )
        for token in required_tokens:
            self.assertIn(token, en, f"README.md missing {token}")
            self.assertIn(token, cn, f"README-CN.md missing {token}")

    def test_testing_docs_exist_with_required_backlinks(self) -> None:
        testing_en = read_text("docs/TESTING.md")
        testing_cn = read_text("docs/TESTING_CN.md")
        self.assertIn("../README.md", testing_en)
        self.assertIn("TESTING_CN.md", testing_en)
        self.assertIn("../README-CN.md", testing_cn)
        self.assertIn("../README.md", testing_cn)
        self.assertIn("TESTING.md", testing_cn)
        self.assertIn(str(EXPECTED_TEST_COUNT), testing_en)
        self.assertIn(str(EXPECTED_TEST_COUNT), testing_cn)


if __name__ == "__main__":
    unittest.main()
