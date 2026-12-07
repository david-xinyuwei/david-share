# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page states what the offline checks in `Code-of-Book-Edge-AI/Chapter6-Multimodal-Assistant-CSharp` verify, how to run them, and what is not tested without a Windows .NET WPF build and model weights.

## The checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline unit tests | `python -m unittest discover -s tests -v` | Python 3 standard library only | all 8 `.cs` snippets and `6.6.3_build_phi4_mini_onnx.sh` exist, carry balanced delimiters, keep their exact constants and API calls, align the Phi-4-mini export directory with the C# `Model(...)` path, match the 16-bit PCM and buffer-size math, and agree with the numbers in `README.md` and `README-CN.md` | that the 8 snippets compile together as a WPF application, or that ONNX Runtime and DirectML run on a target GPU |

## Offline tests

```bash
python -m unittest discover -s tests -v
```

All 19 tests run offline with no .NET SDK, no NuGet restore, no GPU, and no model downloads. Tested with Python 3.13.17 on Windows 11.

| Test class | Tests | What it asserts |
|---|---|---|
| `CompanionFilesInventoryTests` | 2 | all 9 companion files (8 `.cs` + 1 `.sh`) exist, are non-empty UTF-8, carry the book title and `§6.6.3` header comment, and match the exact filename list on disk |
| `CSharpSnippetStructureTests` | 10 | all 8 `.cs` files have balanced `{}`, `()`, and `[]` outside comments and quoted literals; each snippet keeps its exact types, methods, tensor names, and constants (`16000`, `50`, `whisper-small.onnx`, `onnxruntime_extensions.dll`, `audio_stream`, `Phi-4-mini-int4-cpu` without trailing space, `max_length` `1024`, 4 chat tags, `vits.onnx`, `22050`, `assistant_output.wav`, `32767` / `-32768`, `BufferedWaveProvider`, 3 `Task.Run` stages, 4 UI status labels, `AppendExecutionProvider_DML()`); the two documented snippet caveats (`sessionOptions` order in `6.6.3_WhisperAsr.cs` and `'<unk>'` in `6.6.3_VitsTts.cs`) remain accurately reflected |
| `Phi4ExportScriptTests` | 2 | `6.6.3_build_phi4_mini_onnx.sh` contains the exact `pip install onnxruntime-genai` and `onnxruntime_genai.models.builder` commands (`-m microsoft/Phi-4-mini-instruct -e cpu -p int4 -o ./Phi-4-mini-int4-cpu`); its output directory matches `new Model("Phi-4-mini-int4-cpu")` in `6.6.3_PhiLlmGeneration.cs` |
| `AudioPcmMathTests` | 2 | the `6.6.3_WavFileWriter.cs` clamping and little-endian byte shifts match `struct.pack("<h", ...)` across `0.0`, `±1.0`, `±1.5`, and `0.5`; 16,000 Hz / 16-bit / 1-channel audio at 50 ms equals 800 samples and 1,600 bytes per buffer, and 22,050 Hz 4-byte IEEE float playback streams 88,200 bytes per second |
| `EvidenceParityTests` | 3 | `README.md` and `README-CN.md` name the book and all 9 files, carry every source-extracted number (`6.6.3`, `16,000`, `50`, `1,600`, `1024`, `22,050`, `32767`, `-32768`, `2026`, `19`), and `docs/TESTING.md` + `docs/TESTING_CN.md` link back to the README files |

## What is not tested offline

- **C# / WPF compilation.** The 8 `.cs` files are book code snippets without a `.csproj` or `.sln` file, missing surrounding class/namespace declarations, and keeping two printed-code caveats (`sessionOptions` declaration order in `6.6.3_WhisperAsr.cs` and `char2id['<unk>']` in `6.6.3_VitsTts.cs`). They are not compiled with `dotnet build` in offline tests.
- **Model export and inference.** Running `6.6.3_build_phi4_mini_onnx.sh` requires network access to PyPI and Hugging Face (`microsoft/Phi-4-mini-instruct`), and running Whisper-small, Phi-4-mini, and VITS requires local model files (`whisper-small.onnx`, `onnxruntime_extensions.dll`, `Phi-4-mini-int4-cpu`, `vits.onnx`, `tokens.txt`), audio hardware, and Windows DirectML drivers.
- **Runtime performance.** Latency, tokens per second, and memory usage are not recorded in this chapter folder and are not measured by `tests/test_offline.py`.
