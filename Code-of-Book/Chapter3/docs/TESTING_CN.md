# 测试说明

[English](TESTING.md) · 返回 [README](../README-CN.md) · [English README](../README.md)

本页说明 `Code-of-Book/Chapter3` 中每项检查证明了什么、如何运行离线测试套件、每个测试类断言的内容，以及哪些项目无法在离线环境下测试。

## 两项检查

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线测试 | `python -m unittest discover -s tests -v` | 仅需 Python 3 标准库 | `Text_Classification_Sentiment_Analysis.ipynb` 是合法的 nbformat 4.4 JSON，共 49 个单元格（23 个代码、26 个 Markdown）且已保存输出为 0；将 `%`/`!` 魔术命令替换为缩进 `pass` 后，全部 23 个代码单元格通过 `ast.parse` 语法解析；提取出的 `postprocessing` 函数正确把 `0`/`1` 映射为 `negative`/`positive`；`requirements.txt` 列出 notebook 直接导入的 6 个非 NeMo 依赖；`README.md` 与 `README-CN.md` 中的配置与统计数字与 notebook 及 `requirements.txt` 一致 | NeMo 在 `BRANCH = 'main'` 上能否正常安装、SST-2 能否下载，以及 GPU 训练与 ONNX 导出能否收敛 |
| 实机运行 notebook | 按顺序运行 `Text_Classification_Sentiment_Analysis.ipynb` | 带 CUDA 的 NVIDIA GPU（或 Google Colab）、Linux/WSL 命令行工具（`wget`、`unzip`、`sed`、`head`）、公网访问、NeMo 与 `requirements.txt` | 端到端完成 SST-2 预处理、`bert-base-uncased` 微调、检查点评估、NeMo `classifytext` 推理，以及用 ONNX Runtime 运行 `trained-model.onnx` | 离线测试不执行该流程，仓库原 notebook 也未保存运行输出 |

## 离线测试

```powershell
python -m unittest discover -s tests -v
```

全部 18 项测试无需 GPU、无需联网，也无需安装任何第三方依赖包。2026-12-09 在一台 Windows 11 虚拟机上用 Python 3.13.17 实测：`python -m unittest discover -s tests -v` 跑了 3 次，分别用了 0.22 到 0.24 秒，含 Python 启动时间。

| 测试类 | 数量 | 断言的内容 |
|---|---|---|
| `TestNotebookStructure` | 4 | `Text_Classification_Sentiment_Analysis.ipynb` 为合法 nbformat 4.4 JSON，含 49 个单元格（23 个代码、26 个 Markdown）；元数据记录 `accelerator = "GPU"`、Python `3.8.12` 与 `colab.private_outputs = true`；全部 23 个代码单元格的 `outputs` 为空且 `execution_count` 为 `None`；原始文件中第 15 号单元格保持为 Markdown 类型未改动 |
| `TestCodeCellsSyntaxAndPureLogic` | 3 | 将 `%`/`!` 行替换为同缩进 `pass` 后，全部 23 个代码单元格通过 `ast.parse`；第 48 号单元格定义了 `to_numpy`、`postprocessing` 和 `create_infer_dataloader` 三个函数；独立执行提取出的 `postprocessing` 函数，验证 `[0, 1, 0, 1]` 经 `{"0": "negative", "1": "positive"}` 映射为 `["negative", "positive", "negative", "positive"]` |
| `TestNotebookConfigurationAndPipeline` | 6 | 第 0 号单元格设置 `BRANCH = 'main'`，第 14 号单元格拉取 `text_classification_config.yaml`；第 7、10、11 号单元格下载 `SST-2.zip`、用 `sed 1d` 去表头并用 `head -n 5` 预览前 5 行；微调配置为 `num_classes = 2`、`bert-base-uncased`、`devices = 1`、`max_epochs = 1`、`strategy = 'auto'`、`trained-model.nemo` 与 `trained-model.onnx`；评估使用 `batch_size = 64`、`num_samples = -1`，原生推理跑 3 条查询（`max_seq_length = 512`）；第 42 号单元格 CLI 示例使用 `max_epochs = 50`、`devices = 2`；第 46 和 48 号单元格导出 ONNX 并用 `CPUExecutionProvider` 在 4 条查询上喂入 3 个输入张量、`num_workers = 2` |
| `TestRequirementsFile` | 2 | `requirements.txt` 恰好包含 6 个无重复的非 NeMo 包（`numpy`、`omegaconf`、`onnxruntime`、`pytorch_lightning`、`torch`、`wget`）；列出的每个包都在 notebook 代码单元格中有对应导入语句 |
| `TestEvidenceNumberParity` | 3 | 从 notebook 与 `requirements.txt` 动态提取的全部计数与配置数字（`49`、`23`、`26`、`0`、`6`、`4.4`、`3.8.12`、`3`、`2`、`5`、`64`、`50`、`512`、`4`）均完整出现在 `README.md`（`## Results`）与 `README-CN.md`（`## 实现效果`）中；两份 README 均标明图书名与第 3 章，且明确说明 0 个单元格保存了运行输出 |

## 离线测试未覆盖的范围

- **NeMo 安装与接口兼容性。** 第 0 号单元格从 `BRANCH = 'main'` 安装 `NVIDIA/NeMo`，上游分支会持续变动。离线套件不安装 NeMo，也不验证最新 `main` 分支是否仍保留 `nemo.collections.nlp.models.text_classification`。
- **数据集下载与 Unix 命令。** 第 7、10、11 号单元格调用 `wget`、`unzip`、`sed` 和 `head` 处理 `https://dl.fbaipublicfiles.com/glue/data/SST-2.zip`。离线套件不发网络请求，也不执行 shell 命令。
- **模型训练、准确率与 ONNX 导出。** 离线环境不执行 GPU 训练、验证集评估、检查点重载或 ONNX Runtime 会话推理；仓库里的原 notebook 本身也未保存任何运行输出。
