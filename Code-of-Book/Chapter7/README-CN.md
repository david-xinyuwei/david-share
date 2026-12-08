# Llama 2 7B 的 4-Bit GPTQ 量化与开源语音对话应用（图书第 7 章）

[![量化](https://img.shields.io/badge/GPTQ-Llama%202%207B%204--bit-0078D4)](#结果-2llama-2-7b-的-4-bit-gptq-量化与注释记录的-tgi-数据)
[![语音对话](https://img.shields.io/badge/voice%20chat-Whisper%20%C2%B7%20Mistral%20%C2%B7%20Bark-0078D4)](#结果-3本地-mistral-对话与-gradio-语音应用的保存输出)
[![图书](https://img.shields.io/badge/book-China%20Machine%20Press%202024%20%C2%B7%20Ch.%207-0078D4)](../README_CN.md)
[![离线测试](https://img.shields.io/badge/offline%20tests-18%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

FP16 精度的 7B 语言模型在推理时要占用超过 12 GB 显存；不调用云端接口而在单台 GPU 主机上搭建本地语音助手，则需要把语音识别、开源语言模型和语音合成串成一条本地链路。本目录存放《[大语言模型原理、训练及应用——基于GPT](../README_CN.md)》（机械工业出版社，2024 年 9 月，272 页，[豆瓣条目](https://book.douban.com/subject/37196036/)）第 7 章“语言模型小型化及在边缘端的部署”的配套 notebook、依赖清单和 Git LFS 演示视频。本目录的文件回答 3 个问题：

1. 第 7 章包含哪些配套文件、notebook 结构、Git LFS 媒体和 Python 依赖？
2. [`optimize-llama-2-gptq.ipynb`](optimize-llama-2-gptq.ipynb) 如何为 `philschmid/llama-2-7b-instruction-generator` 配置 4-bit GPTQ 量化，代码注释与文本记录了哪些显存和延迟数字？
3. [`osschat-successfully.ipynb`](osschat-successfully.ipynb) 为本地 `mistral` 服务、`openai/whisper-large-v2`、`suno/bark` 和 Gradio 语音应用保存了哪些运行输出？

答案见[实现效果](#实现效果)。验证范围与离线检查规则见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)，测试代码在 [`tests/test_offline.py`](tests/test_offline.py)。如需本地离线核验文件或在 GPU 机器上复现任一 notebook，按[操作步骤](#操作步骤)执行。

开始之前要知道 4 点：

- **只有一份 notebook 保存了运行输出。** [`osschat-successfully.ipynb`](osschat-successfully.ipynb) 的全部 3 个代码单元格都保存了实际执行输出（本地 `mistral` 调用时间戳为 2024 年 4 月 2 日 UTC）。[`optimize-llama-2-gptq.ipynb`](optimize-llama-2-gptq.ipynb) 保存了 0 个单元格输出；其中的显存和延迟数字仅写在代码注释和 Markdown 文本中，来自原教程在 AWS EC2 `g5.2xlarge`（NVIDIA A10G GPU）上的记录。
- **成书年代与依赖漂移（截至 2024 年 9 月）。** [`optimize-llama-2-gptq.ipynb`](optimize-llama-2-gptq.ipynb) 的元数据记录 Python `3.9.16`，第 1 号单元格固定安装 `transformers==4.32.1`、`optimum==1.12.0`、`auto-gptq==0.4.2`、`accelerate==0.22.0` 和 `safetensors>=0.3.1`。[`osschat-successfully.ipynb`](osschat-successfully.ipynb) 运行在 Python `3.10` 的 conda 环境（`/opt/miniconda/envs/assistant`）中，调用了 `voice_model.to_bettertransformer()`，而新版 `transformers` 已改用 PyTorch SDPA。这些文件在当前仓库中的最早提交日期为 2026 年 6 月 15 日（`0f9ffd4b`）。
- **Git LFS 演示视频。** [`OLMchat.mp4`](OLMchat.mp4) 存放在 Git LFS 中（`2,171,304` 字节，约 `2.17 MB` / `2.07 MiB`，此前简写为 `2.2 MB`）。未执行 `git lfs pull` 时，工作区只有 `132` 字节的指针文件，因此离线状态未检查视频时长、分辨率和画面内容。
- **原书 notebook 中保留未改动的细节。** 为与出版图书保持一致，两份原文件未做修改：[`optimize-llama-2-gptq.ipynb`](optimize-llama-2-gptq.ipynb) 的第 4 号单元格把 `optimum.gptq` 拼写成了 `optimum.qptq`，第 8 号单元格漏写量化耗时数字（`took ~minutes.`），第 11 号单元格在读取 `config.json` 的 `with open(..., "r")` 块内部嵌套了写句柄，第 25 号单元格硬编码了 `/home/ubuntu/test-gptq` 而非 `quantized_llama`，第 27 号单元格作为代码单元格写了不带 `!` 前缀的 `curl` 命令。[`osschat-successfully.ipynb`](osschat-successfully.ipynb) 中，`transcribe_and_query_llm_voice` 未检查 `audio_file_path is None`，Bark 批切片 `BATCH_SIZE*i` 在回复超过 12 句时会跳过第 `12` 到 `143` 句，未调用 `nltk.download("punkt")`，并且 `split_sentence_into_chunks`、`WORDS_PER_CHUNK = 25` 和 `sample_rate = 48000` 定义后未被调用。

## 实现效果

按章节资产的先后顺序，3 个结果：

1. [配套文件、notebook 结构、LFS 媒体与依赖划分](#结果-1配套文件notebook-结构lfs-媒体与依赖划分)：2 份 nbformat 4.2 notebook（[`optimize-llama-2-gptq.ipynb`](optimize-llama-2-gptq.ipynb) 共 `30` 个单元格、`0` 个保存输出；[`osschat-successfully.ipynb`](osschat-successfully.ipynb) 共 `3` 个代码单元格、`3` 个保存输出），1 个 Git LFS 视频（[`OLMchat.mp4`](OLMchat.mp4)，`132` 字节指针指向 `2,171,304` 字节），[`requirements.txt`](requirements.txt) 含 `8` 个未固定版本的包，GPTQ 第 1 号单元格另固定 `5` 个包。
2. [Llama 2 7B 的 4-bit GPTQ 量化与注释记录的 TGI 数据](#结果-2llama-2-7b-的-4-bit-gptq-量化与注释记录的-tgi-数据)：以 `bits=4`、`dataset="wikitext2"`、`model_seqlen=4096` 并开启 ExLlama 量化 `philschmid/llama-2-7b-instruction-generator`；代码注释记录显存从 `12.62 GB` 降至 `3.83 GB`（减少 `69.7%`，缩小 `3.30` 倍；正文写作约 `4` 倍），延迟从 `37.49 ms/token` 到 `36.0 ms/token`，Markdown 记录 Text Generation Inference `1.0.3` 延迟为 `22.942983 ms/token`（保存输出为 `0`）。
3. [本地 Mistral 对话与 Gradio 语音应用的保存输出](#结果-3本地-mistral-对话与-gradio-语音应用的保存输出)：2024 年 4 月 2 日 UTC（`created=1712061118`），第 0 号单元格请求 `http://localhost:8000/v1` 的 `mistral` 模型并返回 `Sydney, Australia`，总计 `103` 个 token（输入 `65`、输出 `38`）；第 1 号单元格在 `cuda:0` 加载 `openai/whisper-large-v2`；第 2 号单元格在 `7860` 端口启动整合 Whisper + Mistral + `suno/bark` 的 Gradio 应用并生成 `72` 小时有效的临时公网链接，日志记录 `1` 次空音频 `ValueError` 与 `3` 次 Bark 语音生成，随后由键盘中断关闭。

数据来源：以上 3 个结果全部直接提取自 [`optimize-llama-2-gptq.ipynb`](optimize-llama-2-gptq.ipynb)、[`osschat-successfully.ipynb`](osschat-successfully.ipynb)（保存的实测运行记录于 2024 年 4 月 2 日 UTC）、[`OLMchat.mp4`](OLMchat.mp4)（Git LFS 指针）和 [`requirements.txt`](requirements.txt)（本仓库最早提交于 2026 年 6 月 15 日），并由 [`tests/test_offline.py`](tests/test_offline.py) 中的 `18` 项离线单元测试核验（详见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)）。

### 结果 1：配套文件、notebook 结构、LFS 媒体与依赖划分

`Code-of-Book/Chapter7` 包含 4 个未改动的配套文件。[`tests/test_offline.py`](tests/test_offline.py) 离线校验了两份 notebook 的 JSON 结构、`ast.parse` 语法解析（跳过 `%`/`!` 魔术行、多行 shell 续行与第 27 号单元格的裸 `curl` 命令）、Git LFS 指针元数据以及依赖对应关系。

| 配套文件 | 本目录核验结果 |
|---|---|
| [`optimize-llama-2-gptq.ipynb`](optimize-llama-2-gptq.ipynb) | `16,981` 字节，nbformat `4.2`，Python `3.9.16`（`pytorch` 内核），共 `30` 个单元格（`14` 个代码、`16` 个 Markdown），`0` 个单元格保存输出（全部 `14` 个代码单元格 `execution_count: null`） |
| [`osschat-successfully.ipynb`](osschat-successfully.ipynb) | `16,027` 字节，nbformat `4.2`，Python `3.10`（`/opt/miniconda/envs/assistant` 下的 `Python 3 (ipykernel)`），共 `3` 个单元格（`3` 个代码、`0` 个 Markdown），`3` 个单元格全部保存输出（`execution_count` 分别为 `1`、`3`、`5`） |
| [`OLMchat.mp4`](OLMchat.mp4) | Git LFS 指针（当前检出为 `132` 字节），指向 `2,171,304` 字节（`2.17 MB` / `2.07 MiB`，此前简写为 `2.2 MB`），`oid sha256:357ce42510b7896e30d41e869071e99c801eb0ab9d4dff2f280a3c8cd1c952fb` |
| [`requirements.txt`](requirements.txt) | `60` 字节，含 `8` 个未固定版本的包：`IPython`、`gradio`、`nltk`、`numpy`、`openai`、`optimum`、`torch`、`transformers` —— 覆盖 [`osschat-successfully.ipynb`](osschat-successfully.ipynb) 直接导入的全部 `7` 个包以及 `to_bettertransformer()` 所需的 `optimum` |
| GPTQ 第 1 号单元格固定安装 | 通过 `!pip install` 安装 `5` 个指定版本包：`transformers==4.32.1`、`optimum==1.12.0`、`auto-gptq==0.4.2`、`accelerate==0.22.0`、`safetensors>=0.3.1`（`auto-gptq`、`accelerate`、`safetensors` 未列入 [`requirements.txt`](requirements.txt)） |

边界：离线校验只验证 JSON 合法性、AST 语法、LFS 指针完整性与依赖匹配，不安装第三方包、不拉取 LFS 视频本体，也不执行 GPU 实测。

### 结果 2：Llama 2 7B 的 4-bit GPTQ 量化与注释记录的 TGI 数据

[`optimize-llama-2-gptq.ipynb`](optimize-llama-2-gptq.ipynb) 通过 Hugging Face Optimum 和 AutoGPTQ 对 [`philschmid/llama-2-7b-instruction-generator`](https://huggingface.co/philschmid/llama-2-7b-instruction-generator) 执行 [GPTQ](https://arxiv.org/abs/2210.17323) 训练后量化（改写自 [Phil Schmid 的指令微调教程](https://www.philschmid.de/instruction-tune-llama-2)，原教程运行在带 NVIDIA A10G GPU 的 AWS EC2 `g5.2xlarge` 实例上）。

第 3 至 11 号单元格使用 `dataset_id = "wikitext2"` 作为校准数据（第 2 号单元格建议至少 `128` 条样本），配置 `GPTQQuantizer(bits=4, dataset=dataset_id, model_seqlen=4096)`，以 `AutoTokenizer.from_pretrained(model_id, use_fast=False)`（注释注明 `# bug with fast tokenizer`）和 FP16（`torch.float16`、`low_cpu_mem_usage=True`）加载模型。量化结果以 `safe_serialization=True` 保存至 `quantized_llama`，并在 `quantize_config.json` 与 `config.json` 中将 `disable_exllama` 设为 `False` 以启用 ExLlama 内核。第 13 号单元格的 `generate_helper` 先预热 `5` 次 `"Warm up"`，再以 `max_new_tokens=100`（`do_sample=True`、`top_p=0.9`、`temperature=0.9`）统计单 token 延迟。

| `optimize-llama-2-gptq.ipynb` 中的模式 | 推理栈与关键参数 | 记录的显存占用 | 记录的单 token 延迟 | notebook 中的依据来源 |
|---|---|---|---|---|
| FP16 基线（第 15、17 号单元格） | `transformers` `pipeline`、`torch.float16`、`device_map="auto"`、`max_new_tokens=100` | `12.62 GB` | `37.49 ms/token` | 第 17 号单元格代码注释（`0` 个保存输出） |
| 4-bit GPTQ（第 20、22 号单元格） | `transformers` `pipeline` 加载 `quantized_llama`、`torch.float16`、`disable_exllama = False` | `3.83 GB`（减少 `69.7%`，缩小 `3.30` 倍；第 23 号单元格正文写作约 `4` 倍） | `36.0 ms/token` | 第 22 号单元格代码注释（`0` 个保存输出） |
| 4-bit GPTQ + TGI（第 25、27、28 号单元格） | `ghcr.io/huggingface/text-generation-inference:1.0.3`、端口 `8080:80`、`num_shard=1`、`quantize="gptq"`、`max_input_length=1562`、`max_total_tokens=4096`、`max_new_tokens=256`、`temperature=0.2`、`top_p=0.95` | 未记录 | `22.942983 ms/token`（比 `36.0` 快 `1.57` 倍；第 28 号单元格正文写作 `2` 倍） | 第 28 号单元格 Markdown 正文（`0` 个保存输出） |

第 17 和 22 号单元格注释中记录的原文如下：

```text
# Cell 17 (FP16 baseline comments)
# Latency: 37.49ms/token
# GPU memory: 12.62 GB
# Generated Instruction: Write a request for PTO letter to my boss

# Cell 22 (4-bit GPTQ comments)
# Latency: 36.0ms/token
# GPU memory: 3.83 GB
# Generated Instruction: Write a letter requesting time off
```

边界：[`optimize-llama-2-gptq.ipynb`](optimize-llama-2-gptq.ipynb) 保存了 `0` 个单元格运行输出，上述显存、延迟和 TGI 数据都没有对应的已保存执行日志佐证，量化总耗时也未填写（第 8 号单元格保留了缺数字的 `took ~minutes.`）。离线测试套件从第 13 号单元格提取 `generate_helper` 并使用内存桩对象验证其 `5` 次预热逻辑和 `ms/token` 格式化输出。

### 结果 3：本地 Mistral 对话与 Gradio 语音应用的保存输出

[`osschat-successfully.ipynb`](osschat-successfully.ipynb) 在单台 GPU 主机上串联了三个开源模型：用 `openai/whisper-large-v2`（FP16，`cuda:0`）做语音识别，调用位于 `http://localhost:8000/v1` 的本地 `mistral` 模型生成回复，再用 `suno/bark`（`AutoProcessor`、`BarkModel`、FP16、`cuda:0`、`to_bettertransformer()`、音色预设 `v2/en_speaker_9`、`BATCH_SIZE = 12`、`min_eos_p=0.2`、每批后拼 `0.25` 秒静音）合成语音，并通过 Gradio `Blocks` 界面提供 `Submit Text` 与 `Submit Voice` 两种入口。

| 单元格与执行计数 | 执行阶段 | notebook 保存的关键输出 |
|---|---|---|
| 第 0 号单元格（`execution_count: 1`，`1` 条输出） | 本地 OpenAI 兼容 `mistral` 接口冒烟测试（`http://localhost:8000/v1`） | `finish_reason='stop'`，回答 2000 年奥运会举办地为 `Sydney, Australia`，`created=1712061118`（2024 年 4 月 2 日 12:31:58 UTC），`prompt_tokens=65`、`completion_tokens=38`、`total_tokens=103` |
| 第 1 号单元格（`execution_count: 3`，`1` 条输出） | 加载 Whisper 语音识别管线（`openai/whisper-large-v2`、`torch.float16`、`cuda:0`） | 仅输出 1 条 stderr special-tokens 提示，无异常退出 |
| 第 2 号单元格（`execution_count: 5`，输出 0–2） | 启动 Gradio 语音对话应用（`ssl_verify=False`、`share=True`、`debug=True`） | 监听本地 `http://127.0.0.1:7860` 并生成 `72` 小时有效的临时公网地址 `https://77c505f3a238ad775b.gradio.live`，嵌入 `100%` × `500` px iframe；报错路径显示环境为 `/opt/miniconda/envs/assistant/lib/python3.10` |
| 第 2 号单元格（`execution_count: 5`，输出 3） | 实时交互请求记录 | `1` 次空语音提交触发 `ValueError: We expect a numpy ndarray as input, got <class 'NoneType'>`，`1` 条 Whisper 多语言变更提示（`pull/28687`），以及 `3` 次完整的 Bark 语音合成日志（`eos_token_id:10000`、`float64` 自动转为 `16-bit int`） |
| 第 2 号单元格（`execution_count: 5`，输出 4–5） | 服务关闭 | 输出 `Keyboard interruption in main thread... closing server.` 并关闭 `127.0.0.1:7860` 隧道 |

保存的单元格输出关键节选如下：

```text
# Cell 0 stdout (2024-04-02 12:31:58 UTC)
ChatCompletion(id='chatcmpl-<resource-id>', choices=[Choice(finish_reason='stop', index=0, logprobs=None, message=ChatCompletionMessage(content='The 2000 Olympics actually refer to the Summer Olympics of the year 2000. They were held in Sydney, Australia.\n', role='assistant', function_call=None, tool_calls=None))], created=1712061118, model='mistral', object='chat.completion', system_fingerprint=None, usage=CompletionUsage(completion_tokens=38, prompt_tokens=65, total_tokens=103))

# Cell 2 stdout + stderr highlights
Running on local URL:  http://127.0.0.1:7860
Running on public URL: https://77c505f3a238ad775b.gradio.live
This share link expires in 72 hours.
...
ValueError: We expect a numpy ndarray as input, got `<class 'NoneType'>`
...
Setting `pad_token_id` to `eos_token_id`:10000 for open-end generation.   # logged 3 times
...
Keyboard interruption in main thread... closing server.
Killing tunnel 127.0.0.1:7860 <> https://77c505f3a238ad775b.gradio.live
```

边界：保存的 stderr 证明服务成功完成了 `3` 次 Bark 语音生成，但 Gradio 界面没有把用户提问、音频波形、模型文本回复和单次请求耗时打印到标准输出。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| Llama 2 7B 的 4-bit GPTQ 量化（[`optimize-llama-2-gptq.ipynb`](optimize-llama-2-gptq.ipynb) 第 1 至 11 号单元格） | AWS EC2 `g5.2xlarge`，1 × NVIDIA A10G（第 0 号单元格中原教程的说明） | 未记录（第 8 号单元格没写耗时数字：`took ~minutes.`） | 无法计算：这是 AWS 实例，没有记录 Azure 虚拟机规格 |
| FP16 与 4-bit GPTQ 延迟对比（第 13 至 22 号单元格） | 同一台 `g5.2xlarge` | 未记录（第 17、22 号单元格只在注释里记录了单 token 延迟：`37.49 ms/token` 和 `36.0 ms/token`） | 无法计算：没有记录 Azure 虚拟机规格 |
| 用 TGI `1.0.3` 部署 4-bit 模型（第 25 至 28 号单元格） | 同一台 `g5.2xlarge`，运行在 Docker 中 | 未记录（第 28 号单元格只在正文里记录了单 token 延迟：`22.942983 ms/token`） | 无法计算：没有记录 Azure 虚拟机规格 |
| 语音对话应用：本地 `mistral`、Whisper large-v2、Bark 和 Gradio（[`osschat-successfully.ipynb`](osschat-successfully.ipynb) 第 0 至 2 号单元格） | 带 CUDA 的 GPU 主机（`cuda:0`），conda 环境 `/opt/miniconda/envs/assistant`；没有记录 GPU 型号和虚拟机规格 | 未记录（第 0 号单元格只记录了回复的生成时间：2024 年 4 月 2 日 12:31:58 UTC） | 无法计算：没有记录虚拟机规格 |
| 离线测试（步骤 1） | 本机；在 Windows 上用 Python 3.13.17 实测 | 不到 1 秒：18 项测试用时 0.016 至 0.026 秒，含 Python 启动共 0.163 至 0.225 秒（2026 年 12 月 8 日运行 3 次） | 不产生 Azure 费用 |

数据来源：前三行的主机和 GPU 来自 [`optimize-llama-2-gptq.ipynb`](optimize-llama-2-gptq.ipynb) 第 0 号单元格中原教程的说明（`g5.2xlarge AWS EC2 Instance, including an NVIDIA A10G GPU`）；这份 notebook 保存了 `0` 个输出，第 8 号单元格也没有写量化耗时。[`osschat-successfully.ipynb`](osschat-successfully.ipynb) 里唯一的时间是第 0 号单元格输出中的 `created=1712061118`，主机信息只有代码里的 `cuda:0` 设备和第 2 号单元格输出里的 `/opt/miniconda/envs/assistant` 路径。两份 notebook 都没有保存单元格计时元数据。离线测试耗时来自 2026 年 12 月 8 日运行 3 次 `python -m unittest discover -s tests` 的结果。两份 notebook 都没有记录 Azure 虚拟机规格，所以没有一行按 Azure 目录价计费；核对的价目表是 Azure Retail Prices API（Linux 按需付费，2026 年 12 月 8 日读取）。表中不含存储、网络、空闲时间、从 Hugging Face 下载模型以及 AWS 的费用；语音应用调用的是本地 `mistral` 服务，不消耗 Azure OpenAI token。

## 操作步骤

以下步骤先在本地离线校验本目录文件，再分别在独立 GPU 环境中复现两份 notebook。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本机 | 稀疏拉取本目录并运行 `18` 项离线测试 | `git clone`、`python -m unittest discover -s tests -v` | 测试不到 1 秒 |
| 2 | 本机（可选） | 从 Git LFS 拉取 `2,171,304` 字节的演示视频 | `git lfs pull --include "Code-of-Book/Chapter7/OLMchat.mp4"` | 未记录 |
| 3 | GPU 主机（独立 Python `3.9` 环境） | 运行 [`optimize-llama-2-gptq.ipynb`](optimize-llama-2-gptq.ipynb) 完成 4-bit GPTQ 量化与对比 | 执行第 1 号单元格固定 `pip install`，再运行第 3 至 22 号单元格 | 未记录 |
| 4 | GPU 主机（独立 Python `3.10` 环境） | 在 `8000` 端口启动本地 `mistral` 服务、装包并运行 [`osschat-successfully.ipynb`](osschat-successfully.ipynb) | `pip install -r requirements.txt`，再依次运行第 0 至 2 号单元格 | 未记录 |

前置条件：

- **离线测试（步骤 1）。** 仅需 Python 3 标准库，不需要 GPU、CUDA、Git LFS 视频本体或公网访问。已在 Python 3.13 下通过验证。
- **硬件要求（步骤 3、4）。** 一台带 NVIDIA GPU 和 CUDA 的机器（GPTQ 原教程注明使用带 1 块 NVIDIA A10G GPU 的 AWS EC2 `g5.2xlarge`；第 17 号单元格注释中 FP16 Llama 2 7B 基线占用 `12.62 GB` 显存；语音应用会在 `cuda:0` 上以 FP16 同时加载 Whisper large-v2 和 Bark）。
- **两个隔离的 Python 环境。** [`optimize-llama-2-gptq.ipynb`](optimize-llama-2-gptq.ipynb) 应在独立环境中运行，因为第 1 号单元格会安装 `transformers==4.32.1`、`optimum==1.12.0`、`auto-gptq==0.4.2`、`accelerate==0.22.0` 和 `safetensors>=0.3.1`（原环境为 Python `3.9.16`）。[`osschat-successfully.ipynb`](osschat-successfully.ipynb) 应在单独的 Python `3.10` 环境中按 [`requirements.txt`](requirements.txt) 装包并准备 NLTK `punkt` 数据。
- **本地语言模型服务（步骤 4）。** 需在 `http://localhost:8000/v1` 启动一个对外暴露模型名 `mistral` 的 OpenAI 兼容服务（例如使用 vLLM）。
- **Docker 与 NVIDIA Container Toolkit（可选 TGI 环节）。** 仅在运行 [`optimize-llama-2-gptq.ipynb`](optimize-llama-2-gptq.ipynb) 第 25、27 号单元格时需要。

### 1. 获取代码并运行离线测试

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Code-of-Book/Chapter7
cd Code-of-Book/Chapter7
python -m unittest discover -s tests -v
```

离线测试预期末尾输出：

```text
Ran 18 tests in <n>s

OK
```

如需在本地播放演示视频 [`OLMchat.mp4`](OLMchat.mp4)，在仓库根目录（`david-share`）拉取 LFS 对象：

```bash
git lfs pull --include "Code-of-Book/Chapter7/OLMchat.mp4"
```

预期：`Code-of-Book/Chapter7/OLMchat.mp4` 从 `132` 字节指针更新为 `2,171,304` 字节。

### 2. 运行 4-bit GPTQ 量化（`optimize-llama-2-gptq.ipynb`）

新建独立 Python 环境（Python `3.9` 与 notebook 元数据一致），启动 Jupyter 并依次执行 [`optimize-llama-2-gptq.ipynb`](optimize-llama-2-gptq.ipynb) 第 1 至 22 号单元格：

```bash
pip install "transformers==4.32.1" "optimum==1.12.0" "auto-gptq==0.4.2" "accelerate==0.22.0" "safetensors>=0.3.1" --upgrade
jupyter notebook optimize-llama-2-gptq.ipynb
```

第 9、17、22 号单元格的预期产物与打印字段：

```text
quantized_llama/config.json          # quantization_config.disable_exllama = false
quantized_llama/quantize_config.json # disable_exllama = false
Latency: <n>ms/token
GPU memory: <n> GB
Generated Instruction: <text>
```

如需体验可选的 TGI 部署（第 25、27 号单元格），先把第 25 号单元格的 `model="/home/ubuntu/test-gptq"` 改成 `quantized_llama` 的绝对路径，再在终端中执行第 27 号单元格的 `curl` 命令（或在 notebook 里加上 `!` 前缀）。

### 3. 运行开源语音对话应用（`osschat-successfully.ipynb`）

1. 在 `http://localhost:8000/v1` 启动提供 `mistral` 模型的 OpenAI 兼容服务（例如用 vLLM）。
2. 在独立的 Python `3.10` 环境中安装 [`requirements.txt`](requirements.txt) 并下载 NLTK 分句数据：

```bash
pip install -r requirements.txt
python -c "import nltk; nltk.download('punkt'); nltk.download('punkt_tab')"
jupyter notebook osschat-successfully.ipynb
```

3. 依次运行第 0、1、2 号单元格。第 2 号单元格启动后的预期输出：

```text
Running on local URL:  http://127.0.0.1:7860
Running on public URL: https://<id>.gradio.live
```

页面打开后可直接点击 `Submit Text`，或先录音再点击 `Submit Voice`。如不需要 `72` 小时有效的临时公网链接，把 `demo.launch(...)` 中的 `share=True` 改为 `share=False`。

### 某一步停下来时

| 看到什么 | 怎么办 |
|---|---|
| `ValueError: We expect a numpy ndarray as input, got <class 'NoneType'>`（`osschat-successfully.ipynb` 第 2 号单元格保存的真实报错） | 点击 `Submit Voice` 前先在麦克风控件中录好或上传音频，或改用 `Submit Text` 提交文本 |
| `osschat-successfully.ipynb` 第 0 或 2 号单元格连接 `http://localhost:8000/v1` 被拒 | 先在 `8000` 端口启动暴露模型名 `mistral` 的 OpenAI 兼容服务（例如 vLLM），再运行 notebook |
| 运行 `sent_tokenize` 时报 `LookupError: Resource punkt not found` | 在当前环境执行一次 `python -c "import nltk; nltk.download('punkt'); nltk.download('punkt_tab')"` |
| 调用 `voice_model.to_bettertransformer()` 报 `AttributeError` 或安装 `auto-gptq` 编译失败 | 将两份 notebook 隔离到 2024 年对应版本环境（GPTQ 用 `transformers==4.32.1`、`optimum==1.12.0`、`auto-gptq==0.4.2`；对话应用用与 `optimum` 兼容的 `transformers`，或在新版 PyTorch SDPA 下移除 `.to_bettertransformer()`） |
| `optimize-llama-2-gptq.ipynb` 第 27 号单元格执行 `curl 127.0.0.1:8080/generate` 报 `SyntaxError` | 在 Jupyter 中给该命令加上 `!` 前缀，或直接复制到系统终端执行 |
| 第 25 号单元格启动 Docker 时找不到挂载目录 `/home/ubuntu/test-gptq` | 把 `model="/home/ubuntu/test-gptq"` 改为第 9 号单元格生成的 `quantized_llama` 绝对路径 |
| `optimize-llama-2-gptq.ipynb` 第 7 号单元格快速分词器报错 | 按第 7 号单元格原样保留 `AutoTokenizer.from_pretrained(model_id, use_fast=False)` |
| `OLMchat.mp4` 只有 `132` 字节且无法播放 | 在仓库根目录执行 `git lfs pull --include "Code-of-Book/Chapter7/OLMchat.mp4"` 拉取 `2,171,304` 字节的完整视频 |
| 在 Windows 上运行 `optimize-llama-2-gptq.ipynb` 第 11 号单元格时出现 `PermissionError` 或 `config.json` 被清空 | 先关闭读模式文件句柄，再单独打开写句柄写入 `config.json`（原第 11 号单元格在读块内部嵌套了写句柄） |
| 长回复下 Bark 漏读第 `12` 句之后的内容 | 将 `osschat-successfully.ipynb` 第 2 号单元格中的切片从 `model_input[BATCH_SIZE*i:min(BATCH_SIZE*(i+1), len(model_input))]` 改为 `model_input[i:i+BATCH_SIZE]` |
