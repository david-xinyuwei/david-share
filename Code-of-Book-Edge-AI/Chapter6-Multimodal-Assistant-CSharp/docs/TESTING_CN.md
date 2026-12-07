# 测试说明

[English](TESTING.md) · 返回 [中文 README](../README-CN.md) · [English README](../README.md)

本页说明 `Code-of-Book-Edge-AI/Chapter6-Multimodal-Assistant-CSharp` 中离线检查验证的内容、运行方法，以及在没有 Windows .NET WPF 工程构建环境和模型权重时无法覆盖的范围。

## 检查项

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线单元测试 | `python -m unittest discover -s tests -v` | 仅需 Python 3 标准库 | 8 个 `.cs` 代码片段与 `6.6.3_build_phi4_mini_onnx.sh` 全部存在、括号配对正确、关键常量与 API 调用保持原貌、Phi-4-mini 导出目录与 C# `Model(...)` 路径一致、16-bit PCM 与音频缓冲计算正确，且与 `README.md`、`README-CN.md` 中的数字一致 | 8 个片段合入 WPF 工程后能否直接编译通过，或 ONNX Runtime 与 DirectML 在目标 GPU 上的实际运行表现 |

## 离线测试

```bash
python -m unittest discover -s tests -v
```

全部 19 项测试在离线状态下运行，不需要 .NET SDK、NuGet 还原、GPU 或模型下载。测试在 Python 3.13.17（Windows 11）上运行通过。

| 测试类 | 数量 | 断言内容 |
|---|---|---|
| `CompanionFilesInventoryTests` | 2 | 全部 9 个配套文件（8 个 `.cs` + 1 个 `.sh`）存在、为非空 UTF-8、首行注释带有书名与 `§6.6.3`，且与磁盘上的文件列表完全一致 |
| `CSharpSnippetStructureTests` | 10 | 全部 8 个 `.cs` 文件在注释与字面量之外的 `{}`、`()`、`[]` 均平衡；各片段保留关键类型、方法、张量名与常量（`16000`、`50`、`whisper-small.onnx`、`onnxruntime_extensions.dll`、`audio_stream`、去除尾空格的 `Phi-4-mini-int4-cpu`、`max_length` `1024`、4 个对话标签、`vits.onnx`、`22050`、`assistant_output.wav`、`32767` / `-32768`、`BufferedWaveProvider`、3 次 `Task.Run`、4 个界面状态字符串、`AppendExecutionProvider_DML()`）；文档披露的两处片段注意事项（`6.6.3_WhisperAsr.cs` 中 `sessionOptions` 顺序与 `6.6.3_VitsTts.cs` 中的 `'<unk>'`）与原文一致 |
| `Phi4ExportScriptTests` | 2 | `6.6.3_build_phi4_mini_onnx.sh` 包含精确的 `pip install onnxruntime-genai` 与 `onnxruntime_genai.models.builder` 命令（`-m microsoft/Phi-4-mini-instruct -e cpu -p int4 -o ./Phi-4-mini-int4-cpu`），且输出目录名与 `6.6.3_PhiLlmGeneration.cs` 中的 `new Model("Phi-4-mini-int4-cpu")` 一致 |
| `AudioPcmMathTests` | 2 | `6.6.3_WavFileWriter.cs` 的裁剪与小端字节位移逻辑在 `0.0`、`±1.0`、`±1.5`、`0.5` 上与 `struct.pack("<h", ...)` 一致；16,000 Hz / 16-bit / 单声道 50 ms 缓冲为 800 样本、1,600 字节；22,050 Hz 单声道 4 字节 IEEE 浮点播放每秒吞吐 88,200 字节 |
| `EvidenceParityTests` | 3 | `README.md` 与 `README-CN.md` 均写明书名与全部 9 个文件，包含源码提取的关键数字（`6.6.3`、`16,000`、`50`、`1,600`、`1024`、`22,050`、`32767`、`-32768`、`2026`、`19`），且 `docs/TESTING.md` 与 `docs/TESTING_CN.md` 均包含返回 README 的链接 |

## 离线环境下未测试的内容

- **C# / WPF 编译。** 8 个 `.cs` 文件为书中按节展示的代码片段，不含 `.csproj` 或 `.sln` 工程文件，也不含外层类与命名空间包装，同时保留了两处与印刷版一致的片段细节（`6.6.3_WhisperAsr.cs` 中 `sessionOptions` 初始化顺序与 `6.6.3_VitsTts.cs` 中的 `char2id['<unk>']`）。离线测试不调用 `dotnet build`。
- **模型导出与推理。** 运行 `6.6.3_build_phi4_mini_onnx.sh` 需要访问 PyPI 与 Hugging Face（`microsoft/Phi-4-mini-instruct`）；运行 Whisper-small、Phi-4-mini 与 VITS 推理需要本地模型与扩展文件（`whisper-small.onnx`、`onnxruntime_extensions.dll`、`Phi-4-mini-int4-cpu`、`vits.onnx`、`tokens.txt`）、麦克风/音频设备及 Windows DirectML 驱动。
- **运行时性能。** 本章目录未记录端到端延迟、词元生成速度或内存占用，`tests/test_offline.py` 也不采集性能指标。
