# 测试说明

[English](TESTING.md) · 返回 [README](../README-CN.md) · [English README](../README.md)

本页说明 `Code-of-Book/Chapter7` 中每项检查证明了什么、如何运行离线测试套件、每个测试类断言的内容，以及哪些项目无法在离线环境下测试。

## 三项检查

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线测试 | `python -m unittest discover -s tests -v` | 仅需 Python 3 标准库 | 两份 notebook 均为合法的 nbformat 4.2 JSON；Python 代码单元格通过 `ast.parse`（跳过 `%`/`!` 魔术行、shell 续行与第 27 号单元格的裸 `curl`）；提取出的纯函数（`generate_helper` 与 `split_sentence_into_chunks`）执行结果符合预期；`osschat-successfully.ipynb` 保存的输出与记录的 Mistral 回答、Gradio 启动、空音频 `ValueError`、3 次 Bark 语音生成及关闭日志一致；`OLMchat.mp4` 符合 Git LFS 指针（`2,171,304` 字节与 SHA-256）或拉取后的视频校验；`requirements.txt` 列出全部 8 个包；`README.md` 与 `README-CN.md` 中报告的每个数字均与源文件一致 | 2024 年固定版本包能否在当前 CUDA 工具链上编译安装、GPTQ 量化实测显存与延迟能否复现注释数字，以及 `OLMchat.mp4` 能否正常播放 |
| 实机运行 4-bit GPTQ notebook | 运行 `optimize-llama-2-gptq.ipynb` 第 1 至 22 号单元格 | 带 CUDA 的 NVIDIA GPU（FP16 基线注释记录 `12.62 GB`）、按第 1 号单元格固定版本的独立 Python `3.9` 环境、Hugging Face 访问 | 端到端完成 `philschmid/llama-2-7b-instruction-generator` 的 4-bit GPTQ 量化、`quantized_llama` 导出与实测显存/延迟对比 | 离线套件不执行该流程，仓库原 notebook 本身保存了 `0` 个单元格输出 |
| 实机运行语音对话 notebook | 运行 `osschat-successfully.ipynb` 第 0 至 2 号单元格 | 带 CUDA 的 NVIDIA GPU、`8000` 端口上的本地 `mistral` OpenAI 兼容服务、安装 `requirements.txt` 与 NLTK `punkt` 数据的独立 Python `3.10` 环境 | 实时运行 Whisper large-v2 语音识别、本地 `mistral` 对话、Bark 语音合成与 `7860` 端口 Gradio 界面 | 离线套件不执行实时推理（仅核验 notebook 中 2024 年 4 月 2 日 UTC 保存的历史输出） |

## 离线测试

```powershell
python -m unittest discover -s tests -v
```

全部 18 项测试无需 GPU、无需联网、无需拉取 LFS 视频本体，也无需安装任何第三方依赖包。

| 测试类 | 数量 | 断言的内容 |
|---|---|---|
| `TestCompanionFilesAndLfs` | 4 | 全部必需项目文件存在且非空；`OLMchat.mp4` 要么与固定的 `132` 字节 Git LFS 指针一致（`size 2171304`、`oid sha256:357ce425...`），要么在执行 `git lfs pull` 后具有精确的 `2,171,304` 字节大小与匹配的 SHA-256；`requirements.txt` 恰好包含 8 个不重复的包（`IPython`、`gradio`、`nltk`、`numpy`、`openai`、`optimum`、`torch`、`transformers`）；`requirements.txt` 中每个包均与两份 notebook 的导入或 `to_bettertransformer()` 对应 |
| `TestGptqNotebookStructureAndSyntax` | 4 | `optimize-llama-2-gptq.ipynb` 为合法 nbformat 4.2 JSON（Python `3.9.16`，`30` 个单元格：`14` 个代码、`16` 个 Markdown，`0` 个保存输出，全部 `execution_count` 为 `None`）；去除 `!`/`%` 魔术行及续行、并确认第 27 号单元格为裸 `curl` 命令后，其余全部 Python 代码单元格通过 `ast.parse`；第 1 号单元格固定 `transformers==4.32.1`、`optimum==1.12.0`、`auto-gptq==0.4.2`、`accelerate==0.22.0`、`safetensors>=0.3.1`，量化与 TGI 单元格包含 `wikitext2`、`bits=4`、`model_seqlen=4096`、`quantized_llama`、`disable_exllama = False`、`text-generation-inference:1.0.3`、`1562`、`4096`；提取出的 `generate_helper` 执行 `5` 次 `"Warm up"` 并输出 `ms/token` 格式，第 17/22/28 号单元格注释与文本保留 `37.49ms/token`、`12.62 GB`、`36.0ms/token`、`3.83 GB` 与 `22.942983ms` |
| `TestOsschatNotebookStructureAndPureLogic` | 4 | `osschat-successfully.ipynb` 为合法 nbformat 4.2 JSON（`3` 个代码单元格、`0` 个 Markdown、`3` 个单元格有保存输出，`execution_count` 为 `[1, 3, 5]`）；全部 `3` 个代码单元格直接通过 `ast.parse`，并定义 `split_sentence_into_chunks`、`transcribe_and_query_llm_voice`、`transcribe_and_query_llm_text`、`WORDS_PER_CHUNK = 25`、`sample_rate = 48000` 和 `voice_preset = "v2/en_speaker_9"`；提取出的 `split_sentence_into_chunks` 对短句原样返回、对长句按词数分块；管线代码串联 `http://localhost:8000/v1`、`mistral`、`openai/whisper-large-v2`、`suno/bark`、`to_bettertransformer()`、`BATCH_SIZE = 12`、`0.25` 秒静音与 `demo.launch(ssl_verify=False, share=True, debug=True)` |
| `TestOsschatSavedOutputs` | 3 | 第 0 号单元格保存的 stdout 记录 `model='mistral'`、`finish_reason='stop'`、`Sydney, Australia`、`created=1712061118`（2024 年 4 月 2 日 UTC）、`prompt_tokens=65`、`completion_tokens=38`、`total_tokens=103`；第 1 号单元格保存的 stderr 仅有 special-tokens 提示且无异常；第 2 号单元格保存 `6` 条输出，包含 Python `3.10` 环境路径、`http://127.0.0.1:7860` 与 `https://77c505f3a238ad775b.gradio.live` （有效期 `72` 小时）、`1` 次空音频 `ValueError`、`3` 次 Bark 生成日志（`eos_token_id:10000`、`float64` 转 `16-bit int`）以及键盘中断关闭日志 |
| `TestEvidenceNumberParity` | 3 | 从两份 notebook、`OLMchat.mp4` 指针和 `requirements.txt` 动态提取的全部计数、配置值、注释记录数字与保存输出数字均出现在 `README.md`（`## Results`）与 `README-CN.md`（`## 实现效果`）中；两份 README 均标明图书名、第 7 章，以及 GPTQ notebook 保存 `0` 个输出、语音对话 notebook 保存 `3` 个输出的边界 |

## 离线测试未覆盖的范围

- **依赖安装与 GPU 执行。** 离线环境不安装 2024 年固定版本包（`auto-gptq==0.4.2`、`transformers==4.32.1`、`optimum==1.12.0`），也不在 CUDA GPU 上加载 Llama 2 7B、Whisper large-v2 和 Bark 模型。
- **GPTQ 量化精度与实测速度。** `optimize-llama-2-gptq.ipynb` 本身保存了 `0` 个单元格输出，因此 `12.62 GB`、`3.83 GB`、`37.49 ms/token`、`36.0 ms/token` 与 `22.942983 ms/token` 仅对照原 notebook 注释和 Markdown 核验，未在硬件上重测。
- **演示视频播放。** 仅校验 `OLMchat.mp4` 的 Git LFS 指针（或拉取后的字节数与 SHA-256），不解码视频帧、音轨和时长。
