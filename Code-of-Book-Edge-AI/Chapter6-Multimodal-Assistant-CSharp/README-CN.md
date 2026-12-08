# 第 6 章 AIPC 边缘端多模态智能助手构建：C#/WPF 与 ONNX Runtime 配套代码

[![图书：机械工业出版社 2026](https://img.shields.io/badge/%E5%9B%BE%E4%B9%A6-%E6%9C%BA%E6%A2%B0%E5%B7%A5%E4%B8%9A%E5%87%BA%E7%89%88%E7%A4%BE%202026-0078D4)](#目的)
[![代码：8 个 C# + 1 个 Shell](https://img.shields.io/badge/%E4%BB%A3%E7%A0%81-8%20%E4%B8%AA%20C%23%20%2B%201%20%E4%B8%AA%20Shell-0078D4)](#实现效果)
[![离线测试：19 项 unittest](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-19%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../LICENSE)

作者：魏新宇 · [English](README.md)

## 目的

本目录收录[《边缘侧AI小模型训练、优化与部署》](../README-CN.md)（魏新宇著，机械工业出版社，2026）第 6 章《AIPC 边缘端多模态智能助手构建》的配套代码。全部 9 个文件对应 §6.6.3，展示如何在 Windows AI PC 的 C# / WPF 应用中组合 NAudio 麦克风采集、Whisper-small 语音识别、Phi-4-mini INT4 本地文本生成、VITS 语音合成、音频播放与 DirectML GPU 加速。本目录回答 4 个问题：

1. 第 6 章提供哪些 6.6.3 配套文件，它们如何在异步 WPF 流水线中串联采集、语音识别（ASR）、语言模型（LLM）、语音合成（TTS）与播放？
2. 麦克风采集与 Whisper-small ASR 片段使用什么音频格式、缓冲区大小与 ONNX 张量接口？
3. Phi-4-mini 如何导出为 ONNX 模型，并在本地逐词元生成回答？
4. VITS 语音合成、WAV 写入、内存播放与 DirectML 执行提供程序如何配置音频输出与 GPU 加速？

答案在[实现效果](#实现效果)。获取目录、运行离线校验测试、导出 Phi-4-mini 并整合进 WPF 工程的步骤见[操作步骤](#操作步骤)。离线测试覆盖与未覆盖的范围见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。

开始之前要知道 4 点：本目录在仓库中最早的提交日期为 2026 年 9 月 18 日，下文离线检查运行于 2026 年 12 月 8 日（未记录原始实验运行日期、推理延迟或内存占用）；8 个 `.cs` 文件是按 6.6.3 讲解顺序拆分的代码片段，不含 `.csproj` 或 `.sln` 工程文件，需合入同一 Windows C# / WPF 工程中编译运行；仓库在 `6.6.3_PhiLlmGeneration.cs` 中保留了 1 处相对印刷版的修正（去掉了 `"Phi-4-mini-int4-cpu "` 末尾空格），同时原样保留了 2 处印刷片段的整合注意事项（见结果 2 与结果 4）；代码采用 [MIT 许可证](../../LICENSE)。

## 实现效果

按工作的先后顺序，4 个结果：

1. [9 个 6.6.3 文件组成异步 WPF 语音流水线](#结果-19-个-663-文件组成异步-wpf-语音流水线)：8 个 C# 片段与 1 个 Shell 导出脚本覆盖 5 个模块，`6.6.3_AsyncPipeline.cs` 用 3 次 `Task.Run` 与 4 个界面状态串联全链路。
2. [音频采集与 Whisper-small 识别约定 16,000 Hz 输入接口](#结果-2音频采集与-whisper-small-识别约定-16000-hz-输入接口)：`6.6.3_AudioCapture.cs` 以 16,000 Hz、16-bit 单声道和 50 ms 缓冲采集音频（每块 800 样本、1,600 字节）；`6.6.3_WhisperAsr.cs` 加载 `whisper-small.onnx` 与 `onnxruntime_extensions.dll`，构造 `[1, audioData.Length]` 的 `byte` 张量 `audio_stream`。
3. [Phi-4-mini 导出为 CPU INT4 ONNX 并按 1024 词元上限逐词解码](#结果-3phi-4-mini-导出为-cpu-int4-onnx-并按-1024-词元上限逐词解码)：`6.6.3_build_phi4_mini_onnx.sh` 将 `microsoft/Phi-4-mini-instruct` 导出为 CPU `int4` 格式到 `./Phi-4-mini-int4-cpu`；`6.6.3_PhiLlmGeneration.cs` 使用 4 个对话标签并将 `max_length` 设为 1024。
4. [VITS 合成、WAV 写出、浮点播放与 DirectML 补齐边缘端链路](#结果-4vits-合成wav-写出浮点播放与-directml-补齐边缘端链路)：`6.6.3_VitsTts.cs` 通过 `vits.onnx` 输出 22,050 Hz 浮点 PCM；`6.6.3_WavFileWriter.cs` 按 `-32768` 至 `32767` 限幅写成 16-bit 小端 WAV（`assistant_output.wav`）；`6.6.3_BufferedPlayback.cs` 拷贝 4 字节浮点样本（每秒 88,200 字节）；`6.6.3_OnnxRuntimeDirectML.cs` 通过 `AppendExecutionProvider_DML()` 启用 DirectML GPU 执行。

数据来源：书名与章节信息来自父目录索引 [`../README-CN.md`](../README-CN.md)；所有常量、文件名、张量接口与命令行参数均直接取自 2026 年 9 月 18 日提交的 9 个源码文件；静态结构校验、PCM 换算与 README 数字一致性于 2026 年 12 月 8 日在 Python 3.13.17（Windows 11）上通过 [`tests/test_offline.py`](tests/test_offline.py) 的 19 项离线测试核验，详情见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。

### 结果 1：9 个 6.6.3 文件组成异步 WPF 语音流水线

全部 9 个文件均对应第 6 章 6.6.3 节（全书共 7 章，第 1 章无代码，第 2 至 7 章含配套代码），并保持书中原始路径不变：

| 章节 | 文件 | 说明 |
|---|---|---|
| 6.6.3 | [`6.6.3_AudioCapture.cs`](6.6.3_AudioCapture.cs) | NAudio 采集 16kHz/16bit 单声道音频 |
| 6.6.3 | [`6.6.3_WhisperAsr.cs`](6.6.3_WhisperAsr.cs) | ONNX Runtime 运行 Whisper-small 得到转录文本 |
| 6.6.3 | [`6.6.3_build_phi4_mini_onnx.sh`](6.6.3_build_phi4_mini_onnx.sh) | 用 onnxruntime-genai 把 Phi-4-mini 导出为 CPU INT4 ONNX |
| 6.6.3 | [`6.6.3_PhiLlmGeneration.cs`](6.6.3_PhiLlmGeneration.cs) | Microsoft.ML.OnnxRuntimeGenAI 加载 Phi-4-mini 并逐 token 生成回答 |
| 6.6.3 | [`6.6.3_VitsTts.cs`](6.6.3_VitsTts.cs) | 字符→ID 映射与 VITS ONNX 推理得到语音波形 |
| 6.6.3 | [`6.6.3_WavFileWriter.cs`](6.6.3_WavFileWriter.cs) | 把浮点 PCM 写成 16-bit WAV |
| 6.6.3 | [`6.6.3_BufferedPlayback.cs`](6.6.3_BufferedPlayback.cs) | NAudio BufferedWaveProvider 直接播放 |
| 6.6.3 | [`6.6.3_AsyncPipeline.cs`](6.6.3_AsyncPipeline.cs) | ASR → LLM → TTS 的 async/await 串联，不阻塞 UI 线程 |
| 6.6.3 | [`6.6.3_OnnxRuntimeDirectML.cs`](6.6.3_OnnxRuntimeDirectML.cs) | 启用 DirectML 执行提供程序 |

在 [`6.6.3_AsyncPipeline.cs`](6.6.3_AsyncPipeline.cs) 中，`private async void OnRecordingStopped(object sender, StoppedEventArgs e)` 用 3 次 `Task.Run` 将推理阶段移出 UI 线程：`RunWhisperASR(audioStream)` 将文本写入 `userInputTextBox.Text`，`RunLLM(userText)` 将回答写入 `assistantTextBox.Text`，`RunTTS(answerText)` 生成 `float[] speech`，再由 `PlayAudio(speech)` 播放。过程中 `statusLabel.Content` 按顺序切换 4 个状态：`"正在识别..."`、`"正在思考..."`、`"正在合成语音..."` 与 `"完成"`。

局限：本目录提供 8 个独立的 `.cs` 片段而非完整 Visual Studio 解决方案，2026 年 12 月 8 日的离线核验未执行 WPF 工程编译与界面交互实测。

### 结果 2：音频采集与 Whisper-small 识别约定 16,000 Hz 输入接口

- **麦克风采集（[`6.6.3_AudioCapture.cs`](6.6.3_AudioCapture.cs)）。** 使用 `WaveInEvent`，指定 `DeviceNumber = 0`（默认麦克风）、`new WaveFormat(16000, 16, 1)`（16,000 Hz 采样率、16-bit 位深、1 单声道）与 `BufferMilliseconds = 50`。每次触发 `DataAvailable` 回调时，将 `e.Buffer`（从 `0` 到 `e.BytesRecorded`）写入 `audioStream`。按 16,000 Hz × 每样本 2 字节 × 1 声道计算，每 50 ms 缓冲包含 800 个样本（1,600 字节）。
- **Whisper-small ONNX 推理（[`6.6.3_WhisperAsr.cs`](6.6.3_WhisperAsr.cs)）。** 加载 `"whisper-small.onnx"`，通过 `sessionOptions.RegisterCustomOpsLibrary("onnxruntime_extensions.dll")` 注册自定义算子库；读取 `audioData = audioStream.ToArray()`，构造形状为 `{ 1, audioData.Length }`、名称为 `"audio_stream"` 的 `DenseTensor<byte>`；调用 `session.Run(inputs)` 后，用 `results.First().AsEnumerable<string>().First()` 读取转录字符串。
- **原样保留的片段注意事项。** [`6.6.3_WhisperAsr.cs`](6.6.3_WhisperAsr.cs) 第 4 行先执行 `new InferenceSession("whisper-small.onnx", sessionOptions)`，第 6、7 行才执行 `sessionOptions = new SessionOptions()` 与 `RegisterCustomOpsLibrary("onnxruntime_extensions.dll")`。合入 WPF 工程时，需先初始化 `sessionOptions` 并注册扩展库，再创建 `InferenceSession`。

局限：仓库未附带 `whisper-small.onnx` 与 `onnxruntime_extensions.dll`；语音识别准确率与延迟未记录。

### 结果 3：Phi-4-mini 导出为 CPU INT4 ONNX 并按 1024 词元上限逐词解码

- **模型导出（[`6.6.3_build_phi4_mini_onnx.sh`](6.6.3_build_phi4_mini_onnx.sh)）。** 安装 `onnxruntime-genai`，并执行 `python -m onnxruntime_genai.models.builder -m microsoft/Phi-4-mini-instruct -e cpu -p int4 -o ./Phi-4-mini-int4-cpu`，生成 CPU INT4 格式的 ONNX 目录 `Phi-4-mini-int4-cpu`。
- **逐词元生成（[`6.6.3_PhiLlmGeneration.cs`](6.6.3_PhiLlmGeneration.cs)）。** 引入 `Microsoft.ML.OnnxRuntimeGenAI`，加载 `new Model("Phi-4-mini-int4-cpu")` 与 `new Tokenizer(model)`；设定中文系统提示词（`"你是一个智能助手，请用简洁风格回答用户问题。"`），使用 4 个对话标签（`<|system|>`、`<|user|>`、`<|assistant|>`、`<|end|>`）拼装提示词并编码为 `long[] inputIds`；在 `GeneratorParams` 中设置 `SetSearchOption("max_length",1024)`；循环 `while (!generator.IsDone())` 依次执行 `ComputeLogits()`、`GenerateNextToken()`、`GetSequence(0)`，并用 `tokenizer.Decode(new long[] { newToken })` 追加到 `StringBuilder`。
- **与印刷版的差异说明。** `6.6.3_PhiLlmGeneration.cs` 中，印刷版模型目录名 `"Phi-4-mini-int4-cpu "` 末尾多 1 个空格，仓库文件已去掉该尾空格，使之与 `6.6.3_build_phi4_mini_onnx.sh` 的 `-o ./Phi-4-mini-int4-cpu` 一致。

局限：导出阶段需要从 Hugging Face 下载 `microsoft/Phi-4-mini-instruct`；导出耗时、磁盘体积与词元生成速度均未记录。

### 结果 4：VITS 合成、WAV 写出、浮点播放与 DirectML 补齐边缘端链路

- **VITS ONNX 语音合成（[`6.6.3_VitsTts.cs`](6.6.3_VitsTts.cs)）。** 读取 `"tokens.txt"` 并筛选 `x.tok.Length == 1` 构建 `Dictionary<char,int> char2id`，将 `inputText` 映射为 `int[] textIds`；调用 `InferenceSession("vits.onnx")`，输入张量名为 `"text"`、形状 `{ 1, textIds.Length }`（`DenseTensor<int>`），输出 `float[] audioFloats`，并设定 `int sampleRate = 22050`（22,050 Hz）。
- **原样保留的片段注意事项。** [`6.6.3_VitsTts.cs`](6.6.3_VitsTts.cs) 第 8 行写作 `char2id['<unk>']`，在 C# 中单引号仅允许 1 个字符，会触发编译错误 `CS1012`；且第 6 行 `Length == 1` 会过滤掉多字符词条 `<unk>`。合入 WPF 工程时，需改为字符串键字典或直接指定整数未知词 ID。
- **16-bit WAV 文件写出（[`6.6.3_WavFileWriter.cs`](6.6.3_WavFileWriter.cs)）。** 创建 `WaveFileWriter("assistant_output.wav", new WaveFormat(sampleRate, 16, 1))`，将 `sample * 32767` 限幅至 `[-32768, 32767]`，按小端序逐样本写入 2 字节（先 `intSample & 0xFF`，再 `(intSample >> 8) & 0xFF`）。
- **无文件内存播放（[`6.6.3_BufferedPlayback.cs`](6.6.3_BufferedPlayback.cs)）。** 使用 `WaveOutEvent`、`WaveFormat.CreateIeeeFloatWaveFormat(sampleRate, 1)` 与 `BufferedWaveProvider` 直接播放；通过 `Buffer.BlockCopy` 拷贝 `audioFloats.Length * sizeof(float)` 字节（每样本 4 字节，22,050 Hz 单声道每秒 88,200 字节），调用 `AddSamples`、`Init` 与 `Play`。
- **DirectML GPU 加速（[`6.6.3_OnnxRuntimeDirectML.cs`](6.6.3_OnnxRuntimeDirectML.cs)）。** 创建 `new SessionOptions()`，调用 `options.AppendExecutionProvider_DML()` 并传入 `new InferenceSession("model.onnx", options)`，使 ONNX 模型可在 Windows GPU 上通过 DirectML 运行。

局限：仓库未附带 `vits.onnx`、`tokens.txt` 与 `model.onnx`；合成音质与 DirectML 相对 CPU 的加速比均未记录。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 用 `onnxruntime_genai.models.builder` 把 `microsoft/Phi-4-mini-instruct` 导出为 CPU INT4 ONNX（第 2 步） | 本机（操作步骤表第 2 行）；写书时用的机器未记录 | 未记录：本目录没有保存导出日志 | 无 Azure 费用：在自己的机器上运行 |
| 把 8 个 `.cs` 片段合入同一个 WPF 工程并编译（第 3 步） | 装有 Visual Studio / .NET WPF 的 Windows AI PC；PC 型号未记录 | 未记录：本目录没有 `.csproj`、`.sln` 文件，也没有编译日志 | 无 Azure 费用：在自己的 PC 上运行 |
| 运行语音链路：麦克风采集、Whisper-small 识别、Phi-4-mini 生成、VITS 合成与播放，在 CPU 上运行，或通过 DirectML 在 Windows GPU 上运行（第 3 步） | Windows AI PC；PC 型号、CPU 和 GPU 未记录 | 未记录：本目录没有识别延迟、词元生成速度、合成耗时或内存占用的测量数据 | 无 Azure 费用：在自己的 PC 上运行 |
| 离线测试（第 1 步） | 本机；实测环境为 Windows 11、Python 3.13.17 | 不到 1 秒：`Ran 19 tests in 0.015s`，墙钟时间 0.2 秒 | 无 Azure 费用 |

数据来源：本目录没有记录任何耗时。9 个源码文件只有代码，没有计时；[`docs/TESTING_CN.md`](docs/TESTING_CN.md) 写明未记录端到端延迟、词元生成速度和内存占用；结果 1 至 4 的“局限”写明没有编译 WPF 工程，识别延迟、导出耗时、词元生成速度和 DirectML 加速比都未记录；本目录也没有保存导出、编译或运行日志。离线测试的耗时是 2026 年 12 月 8 日用第 1 步的命令运行 [`tests/test_offline.py`](tests/test_offline.py) 时测得的。父目录页面 [`../README-CN.md`](../README-CN.md) 写明书中实验在 Azure GPU VM 上完成，第 6 章是 Windows AI PC 上的 C#/WPF 示例；本目录没有写 Azure VM 规格和区域，因此所有行都没有 Azure Retail Prices API 的目录价（Linux 按需付费，2026 年 12 月 8 日读取）。表中不含从 Hugging Face 下载 `microsoft/Phi-4-mini-instruct`、Whisper-small 与 VITS 模型文件、NuGet 包还原、磁盘空间和网络，本目录没有记录这些。

## 操作步骤

以下步骤用于拉取本章目录、运行离线校验测试、导出 Phi-4-mini CPU INT4 ONNX 模型，并将 8 个 C# 片段合入 Windows WPF 工程。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本机 | 拉取本章目录并运行 19 项离线测试 | `git clone --filter=blob:none --sparse`、`git sparse-checkout set Code-of-Book-Edge-AI/Chapter6-Multimodal-Assistant-CSharp`、`python -m unittest discover -s tests -v` | 未记录 |
| 2 | 本机 | 将 `microsoft/Phi-4-mini-instruct` 导出为 CPU INT4 ONNX | `pip install onnxruntime-genai`，再运行 `python -m onnxruntime_genai.models.builder -m microsoft/Phi-4-mini-instruct -e cpu -p int4 -o ./Phi-4-mini-int4-cpu` | 未记录 |
| 3 | Windows AI PC（Visual Studio / .NET WPF） | 安装 4 个 NuGet 包并整合 8 个 `.cs` 片段与本地模型文件 | 按结果 1 至 4 合入同一 WPF 工程并修正 2 处片段注意事项 | 未记录 |

前置条件：

- **离线测试（第 1 步）。** 仅需 Python 3 标准库，无需 .NET SDK、GPU 或网络。已在 Python 3.13.17（Windows 11）上验证，未在 Linux 或 macOS 上测试。
- **模型导出（第 2 步）。** 带 `pip` 的 Python 环境，可访问 PyPI 与 Hugging Face 下载 `microsoft/Phi-4-mini-instruct`，并具备保存 `Phi-4-mini-int4-cpu` 目录的磁盘空间。
- **WPF 整合与运行（第 3 步）。** Windows AI PC 上的 C# / WPF（.NET）开发环境，安装书中列出的 4 个 NuGet 包：`NAudio`、`Microsoft.ML.OnnxRuntime`、`Microsoft.ML.OnnxRuntimeGenAI` 与 `Microsoft.ML.OnnxRuntime.DirectML`，并准备本地模型与扩展文件（`whisper-small.onnx`、`onnxruntime_extensions.dll`、`Phi-4-mini-int4-cpu`、`vits.onnx`、`tokens.txt`）。

### 1. 获取代码并运行离线测试

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Code-of-Book-Edge-AI/Chapter6-Multimodal-Assistant-CSharp
cd Code-of-Book-Edge-AI/Chapter6-Multimodal-Assistant-CSharp
python -m unittest discover -s tests -v
```

测试命令无需 .NET SDK、GPU 或网络，末尾输出：

```text
Ran 19 tests in <n>s

OK
```

### 2. 导出 Phi-4-mini INT4 ONNX 模型

直接执行 [`6.6.3_build_phi4_mini_onnx.sh`](6.6.3_build_phi4_mini_onnx.sh) 中的两条命令：

```bash
pip install onnxruntime-genai
python -m onnxruntime_genai.models.builder -m microsoft/Phi-4-mini-instruct -e cpu -p int4 -o ./Phi-4-mini-int4-cpu
```

预期结果：在当前目录生成 `./Phi-4-mini-int4-cpu`，与 [`6.6.3_PhiLlmGeneration.cs`](6.6.3_PhiLlmGeneration.cs) 中的 `new Model("Phi-4-mini-int4-cpu")` 路径一致。导出耗时与完整输出日志未在本仓库记录。

### 3. 将 8 个 C# 片段整合进 WPF 工程

1. 新建 Windows C# / WPF（.NET）工程，安装 4 个 NuGet 包：`NAudio`、`Microsoft.ML.OnnxRuntime`、`Microsoft.ML.OnnxRuntimeGenAI`、`Microsoft.ML.OnnxRuntime.DirectML`。
2. 将 8 个 `.cs` 片段封装为 `RunWhisperASR`、`RunLLM`、`RunTTS`、`PlayAudio` 方法，接入 [`6.6.3_AsyncPipeline.cs`](6.6.3_AsyncPipeline.cs) 的 `OnRecordingStopped` 回调，并将 `whisper-small.onnx`、`onnxruntime_extensions.dll`、`Phi-4-mini-int4-cpu`、`vits.onnx` 与 `tokens.txt` 放入运行目录。
3. 应用结果 2 与结果 4 中标注的 2 处整合修正：将 `sessionOptions` 的初始化与 `"onnxruntime_extensions.dll"` 注册移至 `new InferenceSession("whisper-small.onnx", sessionOptions)` 之前；将 `char2id['<unk>']` 替换为字符串字典查找或整数未知词 ID。
4. 若要在 Windows GPU 上运行 ONNX 会话，按 [`6.6.3_OnnxRuntimeDirectML.cs`](6.6.3_OnnxRuntimeDirectML.cs) 调用 `options.AppendExecutionProvider_DML()`。

### 某一步停下来时

| 看到的现象 | 处理方法 |
|---|---|
| 编译 `6.6.3_WhisperAsr.cs` 时报错 `Use of unassigned local variable 'sessionOptions'` | 将 `var sessionOptions = new SessionOptions();` 与 `sessionOptions.RegisterCustomOpsLibrary("onnxruntime_extensions.dll");` 移到 `new InferenceSession("whisper-small.onnx", sessionOptions)` 之前 |
| 编译 `6.6.3_VitsTts.cs` 时报错 `CS1012`（字符字面量字符过多：`char2id['<unk>']`） | 改用 `Dictionary<string, int>`（或单独保存整数未知词 ID），避免在 `Dictionary<char, int>` 中使用 `'<unk>'` |
| 按印刷版路径 `"Phi-4-mini-int4-cpu "` 加载模型时提示目录不存在 | 去掉末尾空格，使用 `"Phi-4-mini-int4-cpu"`，与 `6.6.3_build_phi4_mini_onnx.sh` 的 `-o ./Phi-4-mini-int4-cpu` 一致 |
| 加载 `whisper-small.onnx` 注册自定义算子失败 | 将与当前平台架构匹配的 `onnxruntime_extensions.dll` 放到 WPF 输出目录并与 `whisper-small.onnx` 同级 |
| 提示找不到 `whisper-small.onnx`、`vits.onnx`、`tokens.txt` 或 `Phi-4-mini-int4-cpu` | 先执行第 2 步导出 `Phi-4-mini-int4-cpu`，并将 Whisper-small 与 VITS 模型文件放入程序运行目录（本仓库不附带模型权重） |
| 运行 `python -m unittest discover -s tests -v` 显示找到 0 个测试 | 先切换到 `Code-of-Book-Edge-AI/Chapter6-Multimodal-Assistant-CSharp` 目录再执行测试命令 |

