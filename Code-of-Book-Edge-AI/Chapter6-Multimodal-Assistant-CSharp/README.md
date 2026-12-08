# Chapter 6: Building a Multimodal AI Assistant on the AI PC — C#/WPF ONNX Runtime Companion Code

[![Book: China Machine Press 2026](https://img.shields.io/badge/book-China%20Machine%20Press%202026-0078D4)](#purpose)
[![Listings: 8 C# + 1 Shell](https://img.shields.io/badge/listings-8%20C%23%20%2B%201%20Shell-0078D4)](#results)
[![Offline tests: 19 unittest](https://img.shields.io/badge/offline%20tests-19%20unittest-0078D4)](docs/TESTING.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../LICENSE)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

This folder holds the companion code for Chapter 6, *Building a Multimodal AI Assistant on the AI PC* (第6章 AIPC边缘端多模态智能助手构建), of the book [*Edge-Side AI: Training, Optimizing and Deploying Small Models*](../README.md) (《边缘侧AI小模型训练、优化与部署》, by Xinyu Wei, China Machine Press, 2026). All 9 listings come from section 6.6.3 and show how a local Windows AI PC voice assistant combines NAudio microphone capture, Whisper-small speech recognition, Phi-4-mini INT4 local text generation, VITS speech synthesis, audio playback, and DirectML GPU execution inside a C# / WPF application. This folder answers 4 questions:

1. Which section 6.6.3 companion files does Chapter 6 provide, and how do they connect capture, ASR, LLM, TTS, and playback in an asynchronous WPF pipeline?
2. What audio format, buffer size, and ONNX tensor contract do the microphone capture and Whisper-small ASR snippets use?
3. How is Phi-4-mini exported to ONNX and invoked for token-by-token local text generation?
4. How do the VITS synthesis, WAV writer, in-memory playback, and DirectML execution provider snippets configure audio output and GPU acceleration?

The answers are under [Results](#results). To fetch the folder, run the offline verification tests, export Phi-4-mini, and assemble the snippets into a WPF project, follow [Steps](#steps). What the offline tests check and leave untested is in [`docs/TESTING.md`](docs/TESTING.md).

Four things to know before you start: the earliest commit in this repository for this folder is 18 September 2026, and the offline checks reported below ran on 8 December 2026 (no original runtime run date, latency, or memory benchmark is recorded); the 8 `.cs` files are book code snippets ordered by section 6.6.3 without a `.csproj` or `.sln` project file and are meant to be combined in one Windows C# / WPF project; 1 difference from the printed text is kept in `6.6.3_PhiLlmGeneration.cs` (the trailing space in `"Phi-4-mini-int4-cpu "` was removed), while 2 printed-snippet caveats remain untouched for readers to adjust during WPF assembly (noted under Results 2 and 4); and the code is released under the [MIT License](../../LICENSE).

## Results

Four results, in the order of the work:

1. [Nine 6.6.3 listings form one asynchronous WPF pipeline](#result-1-nine-663-listings-form-one-asynchronous-wpf-pipeline): 8 C# snippets and 1 shell export script span 5 modules, and `6.6.3_AsyncPipeline.cs` chains 3 `Task.Run` stages with 4 UI status labels.
2. [Audio capture and Whisper-small ASR define a 16,000 Hz contract](#result-2-audio-capture-and-whisper-small-asr-define-a-16000-hz-contract): `6.6.3_AudioCapture.cs` records 16,000 Hz, 16-bit mono audio in 50 ms buffers (800 samples, 1,600 bytes per chunk); `6.6.3_WhisperAsr.cs` loads `whisper-small.onnx` with `onnxruntime_extensions.dll` and feeds a `[1, audioData.Length]` `byte` tensor named `audio_stream`.
3. [Phi-4-mini exports to CPU INT4 ONNX and decodes up to 1024 tokens](#result-3-phi-4-mini-exports-to-cpu-int4-onnx-and-decodes-up-to-1024-tokens): `6.6.3_build_phi4_mini_onnx.sh` exports `microsoft/Phi-4-mini-instruct` (`-e cpu -p int4`) to `./Phi-4-mini-int4-cpu`; `6.6.3_PhiLlmGeneration.cs` formats prompts with 4 chat tags and sets `max_length` to 1024.
4. [VITS synthesis, WAV output, float playback, and DirectML complete the stack](#result-4-vits-synthesis-wav-output-float-playback-and-directml-complete-the-stack): `6.6.3_VitsTts.cs` synthesizes 22,050 Hz float PCM from `vits.onnx`; `6.6.3_WavFileWriter.cs` clamps samples into `-32768` to `32767` for 16-bit little-endian WAV (`assistant_output.wav`); `6.6.3_BufferedPlayback.cs` copies 4-byte floats (88,200 bytes per second); `6.6.3_OnnxRuntimeDirectML.cs` enables DirectML via `AppendExecutionProvider_DML()`.

Where they come from: book and chapter metadata come from the parent index [`../README.md`](../README.md); all constants, filenames, tensor contracts, and CLI flags come directly from the 9 source files committed on 18 September 2026; static structural checks, PCM math checks, and README number parity were verified on 8 December 2026 by running all 19 tests in [`tests/test_offline.py`](tests/test_offline.py) on Python 3.13.17 (Windows 11), documented in [`docs/TESTING.md`](docs/TESTING.md).

### Result 1: Nine 6.6.3 listings form one asynchronous WPF pipeline

All 9 files correspond to section 6.6.3 of Chapter 6 (out of 7 chapters in the book, where Chapter 1 has no code and Chapters 2 to 7 hold companion code) and are kept at their original book paths:

| Section | File | Description |
|---|---|---|
| 6.6.3 | [`6.6.3_AudioCapture.cs`](6.6.3_AudioCapture.cs) | Capture 16,000 Hz / 16-bit mono audio with NAudio |
| 6.6.3 | [`6.6.3_WhisperAsr.cs`](6.6.3_WhisperAsr.cs) | Run Whisper-small with ONNX Runtime to produce transcription text |
| 6.6.3 | [`6.6.3_build_phi4_mini_onnx.sh`](6.6.3_build_phi4_mini_onnx.sh) | Export Phi-4-mini to CPU INT4 ONNX with `onnxruntime-genai` |
| 6.6.3 | [`6.6.3_PhiLlmGeneration.cs`](6.6.3_PhiLlmGeneration.cs) | Load Phi-4-mini with `Microsoft.ML.OnnxRuntimeGenAI` and generate tokens one by one |
| 6.6.3 | [`6.6.3_VitsTts.cs`](6.6.3_VitsTts.cs) | Map characters to token IDs and run VITS ONNX inference to synthesize waveform floats |
| 6.6.3 | [`6.6.3_WavFileWriter.cs`](6.6.3_WavFileWriter.cs) | Convert float PCM samples into a 16-bit WAV file |
| 6.6.3 | [`6.6.3_BufferedPlayback.cs`](6.6.3_BufferedPlayback.cs) | Play float audio directly in memory with NAudio `BufferedWaveProvider` |
| 6.6.3 | [`6.6.3_AsyncPipeline.cs`](6.6.3_AsyncPipeline.cs) | Chain ASR, LLM, and TTS with `async`/`await` without blocking the WPF UI thread |
| 6.6.3 | [`6.6.3_OnnxRuntimeDirectML.cs`](6.6.3_OnnxRuntimeDirectML.cs) | Enable the DirectML execution provider for GPU acceleration |

In [`6.6.3_AsyncPipeline.cs`](6.6.3_AsyncPipeline.cs), `private async void OnRecordingStopped(object sender, StoppedEventArgs e)` moves 3 inference stages off the UI thread via `Task.Run`: `RunWhisperASR(audioStream)` writes `userInputTextBox.Text`, `RunLLM(userText)` writes `assistantTextBox.Text`, `RunTTS(answerText)` returns `float[] speech`, and `PlayAudio(speech)` plays the result. Across the handler, `statusLabel.Content` updates through 4 states in order: `"正在识别..."`, `"正在思考..."`, `"正在合成语音..."`, and `"完成"`.

Limits: the folder ships 8 standalone `.cs` snippets rather than a complete Visual Studio solution, so full WPF compilation and runtime UI responsiveness were not executed in the 8 December 2026 offline check.

### Result 2: Audio capture and Whisper-small ASR define a 16,000 Hz contract

- **Microphone capture ([`6.6.3_AudioCapture.cs`](6.6.3_AudioCapture.cs)).** Configures `WaveInEvent` on `DeviceNumber = 0` (default microphone) with `new WaveFormat(16000, 16, 1)` (16,000 Hz sample rate, 16-bit depth, 1 mono channel) and `BufferMilliseconds = 50`. Each 50 ms callback writes `e.Buffer` (`0` to `e.BytesRecorded`) into `audioStream`. At 16,000 Hz × 2 bytes per sample × 1 channel, each 50 ms chunk holds 800 samples (1,600 bytes).
- **Whisper-small ONNX inference ([`6.6.3_WhisperAsr.cs`](6.6.3_WhisperAsr.cs)).** Loads `"whisper-small.onnx"`, registers `"onnxruntime_extensions.dll"` through `sessionOptions.RegisterCustomOpsLibrary(...)`, reads `audioData = audioStream.ToArray()`, wraps it in `DenseTensor<byte>(audioData, new int[] { 1, audioData.Length })` under input name `"audio_stream"`, executes `session.Run(inputs)`, and reads the output string with `results.First().AsEnumerable<string>().First()`.
- **Snippet caveat left untouched.** In [`6.6.3_WhisperAsr.cs`](6.6.3_WhisperAsr.cs), line 4 passes `sessionOptions` to `new InferenceSession("whisper-small.onnx", sessionOptions)` before lines 6 and 7 run `sessionOptions = new SessionOptions()` and `RegisterCustomOpsLibrary("onnxruntime_extensions.dll")`. When integrating the snippet into a WPF project, construct `sessionOptions` and register the extensions library before creating `InferenceSession`.

Limits: `whisper-small.onnx` and `onnxruntime_extensions.dll` are not bundled in this repository; recognition accuracy and latency are not recorded.

### Result 3: Phi-4-mini exports to CPU INT4 ONNX and decodes up to 1024 tokens

- **Model export ([`6.6.3_build_phi4_mini_onnx.sh`](6.6.3_build_phi4_mini_onnx.sh)).** Installs `onnxruntime-genai` and runs `python -m onnxruntime_genai.models.builder -m microsoft/Phi-4-mini-instruct -e cpu -p int4 -o ./Phi-4-mini-int4-cpu` to produce the CPU INT4 ONNX folder `Phi-4-mini-int4-cpu`.
- **Token-by-token generation ([`6.6.3_PhiLlmGeneration.cs`](6.6.3_PhiLlmGeneration.cs)).** Imports `Microsoft.ML.OnnxRuntimeGenAI`, loads `new Model("Phi-4-mini-int4-cpu")` and `new Tokenizer(model)`, sets the Chinese system prompt (`"你是一个智能助手，请用简洁风格回答用户问题。"`), builds the chat template with 4 tags (`<|system|>`, `<|user|>`, `<|assistant|>`, `<|end|>`), encodes it into `long[] inputIds`, configures `GeneratorParams` with `SetSearchOption("max_length",1024)`, and loops `while (!generator.IsDone())` calling `ComputeLogits()`, `GenerateNextToken()`, `GetSequence(0)`, and `tokenizer.Decode(new long[] { newToken })` into a `StringBuilder`.
- **Difference from the printed text.** In `6.6.3_PhiLlmGeneration.cs`, the printed model directory name `"Phi-4-mini-int4-cpu "` had a trailing space; the repository file removes that trailing space so it matches `-o ./Phi-4-mini-int4-cpu` in `6.6.3_build_phi4_mini_onnx.sh`.

Limits: exporting requires downloading `microsoft/Phi-4-mini-instruct` from Hugging Face; export time, disk footprint, and tokens per second are not recorded.

### Result 4: VITS synthesis, WAV output, float playback, and DirectML complete the stack

- **VITS ONNX synthesis ([`6.6.3_VitsTts.cs`](6.6.3_VitsTts.cs)).** Reads `"tokens.txt"` into `Dictionary<char,int> char2id` (filtering entries with `x.tok.Length == 1`), maps `inputText` into `int[] textIds`, runs `InferenceSession("vits.onnx")` with `DenseTensor<int>(textIds, new int[] { 1, textIds.Length })` bound to input name `"text"`, reads `float[] audioFloats`, and sets `int sampleRate = 22050` (22,050 Hz).
- **Snippet caveat left untouched.** Line 8 of [`6.6.3_VitsTts.cs`](6.6.3_VitsTts.cs) uses `char2id['<unk>']`, which triggers C# compiler error `CS1012` because single quotes hold only 1 character, and line 6 filters out multi-character tokens (`Length == 1`). When assembling a WPF project, replace that fallback with a string-keyed vocabulary or an explicit integer unknown-token ID.
- **16-bit WAV writer ([`6.6.3_WavFileWriter.cs`](6.6.3_WavFileWriter.cs)).** Creates `WaveFileWriter("assistant_output.wav", new WaveFormat(sampleRate, 16, 1))`, clamps `sample * 32767` into `[-32768, 32767]`, and writes each sample as 2 little-endian bytes (`intSample & 0xFF` followed by `(intSample >> 8) & 0xFF`).
- **In-memory float playback ([`6.6.3_BufferedPlayback.cs`](6.6.3_BufferedPlayback.cs)).** Avoids disk I/O by creating `WaveOutEvent`, `WaveFormat.CreateIeeeFloatWaveFormat(sampleRate, 1)`, and `BufferedWaveProvider`, copying `audioFloats.Length * sizeof(float)` bytes (4 bytes per sample; 88,200 bytes per second at 22,050 Hz mono) via `Buffer.BlockCopy`, calling `AddSamples`, `Init`, and `Play`.
- **DirectML GPU acceleration ([`6.6.3_OnnxRuntimeDirectML.cs`](6.6.3_OnnxRuntimeDirectML.cs)).** Creates `new SessionOptions()`, calls `options.AppendExecutionProvider_DML()`, and passes `options` into `new InferenceSession("model.onnx", options)` so ONNX models share the DirectML execution provider on Windows GPUs.

Limits: `vits.onnx`, `tokens.txt`, and `model.onnx` are not bundled; audio output quality and DirectML speedup over CPU are not recorded.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Export `microsoft/Phi-4-mini-instruct` to CPU INT4 ONNX with `onnxruntime_genai.models.builder` (step 2) | your machine (row 2 of the Steps table); the machine used for the book is not recorded | not recorded: this folder stores no export log | no Azure charge: it runs on your own machine |
| Combine the 8 `.cs` snippets into one WPF project and build it (step 3) | Windows AI PC with Visual Studio / .NET WPF; the PC model is not recorded | not recorded: this folder holds no `.csproj`, `.sln` or build log | no Azure charge: it runs on your own PC |
| Run the voice pipeline: microphone capture, Whisper-small ASR, Phi-4-mini generation, VITS synthesis and playback, on the CPU or on a Windows GPU through DirectML (step 3) | Windows AI PC; its model, CPU and GPU are not recorded | not recorded: this folder holds no measurement of recognition latency, tokens per second, synthesis time or memory | no Azure charge: it runs on your own PC |
| Offline tests (step 1) | your machine; measured on Windows 11 with Python 3.13.17 | under 1 second: `Ran 19 tests in 0.015s`, 0.2 s wall clock | no Azure charge |

Where these come from: this folder records no duration. The 9 source files contain code and no timing; [`docs/TESTING.md`](docs/TESTING.md) states that latency, tokens per second and memory usage are not recorded; the Limits lines of Results 1 to 4 state that the WPF project was not compiled and that recognition latency, export time, tokens per second and DirectML speedup are not recorded; no export, build or run log is stored. The offline-test time was measured on 8 December 2026 by running the step 1 command on [`tests/test_offline.py`](tests/test_offline.py). The parent page [`../README.md`](../README.md) says the book's experiments ran on Azure GPU VMs and that Chapter 6 is a C#/WPF sample for Windows AI PCs; this folder names no Azure VM size or region, so no row has a list price from the Azure Retail Prices API (Linux pay-as-you-go, read on 8 December 2026). The table leaves out the download of `microsoft/Phi-4-mini-instruct` from Hugging Face, the Whisper-small and VITS model files, the NuGet restore, disk space and network, which this folder does not record.

## Steps

These steps fetch this chapter folder, run the offline verification suite, export Phi-4-mini to CPU INT4 ONNX, and integrate the 8 C# snippets into a Windows WPF project.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | get the chapter folder and run the 19 offline tests | `git clone --filter=blob:none --sparse`, `git sparse-checkout set Code-of-Book-Edge-AI/Chapter6-Multimodal-Assistant-CSharp`, `python -m unittest discover -s tests -v` | not recorded |
| 2 | your machine | export `microsoft/Phi-4-mini-instruct` to CPU INT4 ONNX | `pip install onnxruntime-genai`, then `python -m onnxruntime_genai.models.builder -m microsoft/Phi-4-mini-instruct -e cpu -p int4 -o ./Phi-4-mini-int4-cpu` | not recorded |
| 3 | Windows AI PC (Visual Studio / .NET WPF) | add the 4 NuGet packages and combine the 8 `.cs` snippets with local model files | assemble snippets from Results 1 to 4 into one WPF project and fix the 2 snippet caveats | not recorded |

Prerequisites:

- **Offline tests (Step 1).** Python 3 standard library only; no .NET SDK, GPU, or network access required. Tested with Python 3.13.17 on Windows 11. Linux and macOS were not tested.
- **Model export (Step 2).** Python with `pip`, network access to PyPI and Hugging Face for `microsoft/Phi-4-mini-instruct`, and local disk space for the exported `Phi-4-mini-int4-cpu` folder.
- **WPF integration and execution (Step 3).** Windows AI PC running C# / WPF (.NET) with the 4 NuGet packages listed in the book: `NAudio`, `Microsoft.ML.OnnxRuntime`, `Microsoft.ML.OnnxRuntimeGenAI`, and `Microsoft.ML.OnnxRuntime.DirectML`, plus local model artifacts (`whisper-small.onnx`, `onnxruntime_extensions.dll`, `Phi-4-mini-int4-cpu`, `vits.onnx`, and `tokens.txt`).

### 1. Get the code and run the offline tests

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Code-of-Book-Edge-AI/Chapter6-Multimodal-Assistant-CSharp
cd Code-of-Book-Edge-AI/Chapter6-Multimodal-Assistant-CSharp
python -m unittest discover -s tests -v
```

The test command needs no .NET SDK, GPU, or network access and ends with:

```text
Ran 19 tests in <n>s

OK
```

### 2. Export the Phi-4-mini INT4 ONNX model

Run the exact commands from [`6.6.3_build_phi4_mini_onnx.sh`](6.6.3_build_phi4_mini_onnx.sh):

```bash
pip install onnxruntime-genai
python -m onnxruntime_genai.models.builder -m microsoft/Phi-4-mini-instruct -e cpu -p int4 -o ./Phi-4-mini-int4-cpu
```

Expected result: a local `./Phi-4-mini-int4-cpu` directory matching `new Model("Phi-4-mini-int4-cpu")` in [`6.6.3_PhiLlmGeneration.cs`](6.6.3_PhiLlmGeneration.cs). Export duration and exact output log are not recorded in this repository.

### 3. Assemble the 8 C# snippets into one WPF project

1. Create a Windows C# / WPF (.NET) project and install the 4 NuGet packages: `NAudio`, `Microsoft.ML.OnnxRuntime`, `Microsoft.ML.OnnxRuntimeGenAI`, and `Microsoft.ML.OnnxRuntime.DirectML`.
2. Wrap the 8 `.cs` snippets into methods (`RunWhisperASR`, `RunLLM`, `RunTTS`, `PlayAudio`) called by `OnRecordingStopped` in [`6.6.3_AsyncPipeline.cs`](6.6.3_AsyncPipeline.cs), placing `whisper-small.onnx`, `onnxruntime_extensions.dll`, `Phi-4-mini-int4-cpu`, `vits.onnx`, and `tokens.txt` in the runtime output directory.
3. Apply the 2 snippet integration fixes noted under Results 2 and 4: initialize `sessionOptions` and register `"onnxruntime_extensions.dll"` before `new InferenceSession("whisper-small.onnx", sessionOptions)`, and replace `char2id['<unk>']` with a valid string-dictionary or integer fallback token ID.
4. To run ONNX sessions on a Windows GPU instead of CPU, apply `options.AppendExecutionProvider_DML()` as shown in [`6.6.3_OnnxRuntimeDirectML.cs`](6.6.3_OnnxRuntimeDirectML.cs).

### If a step stops

| You see | Do |
|---|---|
| `Use of unassigned local variable 'sessionOptions'` when compiling `6.6.3_WhisperAsr.cs` | move `var sessionOptions = new SessionOptions();` and `sessionOptions.RegisterCustomOpsLibrary("onnxruntime_extensions.dll");` above `new InferenceSession("whisper-small.onnx", sessionOptions)` |
| C# compiler error `CS1012: Too many characters in character literal` on `char2id['<unk>']` in `6.6.3_VitsTts.cs` | map tokens with `Dictionary<string, int>` (or store a dedicated integer unknown-token ID) instead of indexing `Dictionary<char, int>` with `'<unk>'` |
| Model folder not found when loading `"Phi-4-mini-int4-cpu "` from the printed book text | remove the trailing space so the path is `"Phi-4-mini-int4-cpu"`, matching `-o ./Phi-4-mini-int4-cpu` in `6.6.3_build_phi4_mini_onnx.sh` |
| ONNX Runtime fails to register custom ops for `whisper-small.onnx` | place `onnxruntime_extensions.dll` matching your architecture in the WPF output directory alongside `whisper-small.onnx` |
| File not found for `whisper-small.onnx`, `vits.onnx`, `tokens.txt`, or `Phi-4-mini-int4-cpu` | export `Phi-4-mini-int4-cpu` via step 2 and place the Whisper-small and VITS artifacts in the application working directory (this folder does not bundle model weights) |
| `python -m unittest discover -s tests -v` runs 0 tests | switch into `Code-of-Book-Edge-AI/Chapter6-Multimodal-Assistant-CSharp` before running the discovery command |

