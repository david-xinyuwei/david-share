# 基于 NVIDIA NeMo 与 ONNX Runtime 的 SST-2 BERT 情感分析（图书第 3 章）

[![模型](https://img.shields.io/badge/%E6%A8%A1%E5%9E%8B-bert--base--uncased%20%C2%B7%20NVIDIA%20NeMo-0078D4)](#实现效果)
[![数据集](https://img.shields.io/badge/%E6%95%B0%E6%8D%AE%E9%9B%86-SST--2%20(GLUE)-0078D4)](#结果-2sst-2-下载与-nemo-tsv-预处理)
[![图书](https://img.shields.io/badge/%E5%9B%BE%E4%B9%A6-%E6%9C%BA%E6%A2%B0%E5%B7%A5%E4%B8%9A%E5%87%BA%E7%89%88%E7%A4%BE%202024%20%C2%B7%20%E7%AC%AC%203%20%E7%AB%A0-0078D4)](../README_CN.md)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-18%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

本目录收录《[大语言模型原理、训练及应用——基于GPT](../README_CN.md)》（机械工业出版社，2024 年 9 月，272 页；[豆瓣条目](https://book.douban.com/subject/37196036/)）第 3 章“GPU池化——构建大语言模型算力基础”的配套 notebook。它提供一个完整的 NVIDIA NeMo GPU 训练与推理示例：在 [Stanford Sentiment Treebank（SST-2）](https://nlp.stanford.edu/sentiment/index.html) 数据集上微调 `bert-base-uncased`，并分别使用 NeMo 原生接口与 ONNX Runtime 执行推理，供读者查看并复现整条流程。本目录的文件回答 4 个问题：

1. 配套 notebook 的结构是什么，需要哪些依赖包，里面保存了哪些运行输出？
2. notebook 如何下载 SST-2 并转换为 NeMo `TextClassificationModel` 要求的 TSV 格式？
3. 微调、检查点评估与原生 NeMo 推理配置了哪些预训练模型、训练参数与路径？
4. 训练后的模型如何导出为 ONNX，并用 ONNX Runtime 执行推理？

答案见[实现效果](#实现效果)。离线验证范围与测试详情见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)，测试脚本为 [`tests/test_offline.py`](tests/test_offline.py)。本地离线检查或在 GPU 环境运行 notebook 的方法见[操作步骤](#操作步骤)。

开始之前要知道 4 点：

- **没有保存任何运行输出。** [`Text_Classification_Sentiment_Analysis.ipynb`](Text_Classification_Sentiment_Analysis.ipynb) 在元数据中设置了 `colab.private_outputs: true`，全文件有 0 个单元格有已保存输出。本目录未记录实测的训练损失、验证准确率、预测标签或运行耗时。
- **出版时间与上游版本漂移（截至 2024 年 9 月）。** notebook 元数据记录 Python 版本为 `3.8.12`，第 0 号单元格从 `BRANCH = 'main'` 安装 `NVIDIA/NeMo`，第 44 号单元格的注释编译示例指向 ONNX Runtime `v1.8.0`。[2024 年 9 月](../README_CN.md)出版之后 NeMo 的 `main` 分支已演进，如遇接口变化，应将 `BRANCH` 固定到仍保留 `nemo.collections.nlp.models.text_classification` 与 `examples/nlp/text_classification/conf/text_classification_config.yaml` 的发行版本。该 notebook 首次提交于 2024 年 9 月 1 日（[`4a0fffcd`](https://github.com/david-xinyuwei/david-share/commit/4a0fffcd81b366b9e97b1a11a75b848d2bcc513a)，在标签 [`audio-assets-v1`](https://github.com/david-xinyuwei/david-share/tree/audio-assets-v1) 保留的早期历史中）。
- **运行环境前提。** 第 7、10、11 号单元格调用 Unix shell 命令（`wget`、`unzip`、`sed`、`ls`、`head`），面向带 NVIDIA GPU 和 CUDA 的 Linux、WSL 或 Google Colab 环境；第 33 号单元格的 `%tensorboard` 扩展仅在 Google Colab 中生效。
- **原始 notebook 保留未改的几处瑕疵。** 为保持图书配套原件不变，以下细节按原样保留：第 15 号单元格将 `print(OmegaConf.to_yaml(config))` 误存为 Markdown 单元格而非代码单元格；第 16 号单元格文字写成 `0-positive and 1-negative`，但第 5 号单元格 SST-2 示例与第 48 号单元格代码实际采用 `{"0": "negative", "1": "positive"}`；第 18 号单元格文字写 `classes_num` / `file_name`，而第 17、19 号单元格代码实际使用 `num_classes` / `file_path`；第 38 号单元格文字写 `model.infer()`，第 41 号单元格代码实际调用 `infer_model.classifytext(...)`；第 42 号单元格存在拼写错误（`text_classifciation_with_bert.py`、`text_classifciation_config.py`、`--config-name==`）。

## 实现效果

按 notebook 流程的先后顺序，4 个结果：

1. [notebook 结构、依赖与已保存输出](#结果-1notebook-结构依赖与已保存输出)：共 49 个单元格（23 个代码、26 个 Markdown，nbformat 4.4，元数据记录 Python 3.8.12），[`requirements.txt`](requirements.txt) 列出 6 个非 NeMo 包并由 `BRANCH = 'main'` 安装 NeMo，全文件有 0 个单元格有已保存输出。
2. [SST-2 下载与 NeMo TSV 预处理](#结果-2sst-2-下载与-nemo-tsv-预处理)：从 `SST-2.zip` 解压 3 个文件（`train.tsv`、`dev.tsv`、`test.tsv`），用 `sed 1d` 去掉 2 个有标签文件的表头，并用 `head -n 5` 预览前 5 行。
3. [BERT 微调、评估与原生 NeMo 推理配置](#结果-3bert-微调评估与原生-nemo-推理配置)：使用 `bert-base-uncased`、`num_classes = 2`、`devices = 1`、`max_epochs = 1`（第 42 号单元格命令行示例为 `max_epochs = 50`、`devices = 2`），以 `batch_size = 64`（`num_samples = -1`）评估 `dev_nemo_format.tsv`，并对 3 条示例查询运行 `classifytext`（`max_seq_length = 512`）。
4. [ONNX 导出与 ONNX Runtime 推理流程](#结果-4onnx-导出与-onnx-runtime-推理流程)：导出 `trained-model.onnx`，用 `onnxruntime.InferenceSession`（`CPUExecutionProvider`）在 4 条示例查询（`max_seq_length = 512`、`num_workers = 2`）上喂入 3 个输入张量，并按 `{"0": "negative", "1": "positive"}` 映射 `argmax` 结果。

数据来源：以上 4 个结果全部直接提取自 [`Text_Classification_Sentiment_Analysis.ipynb`](Text_Classification_Sentiment_Analysis.ipynb)（首次提交于 2024 年 9 月 1 日，[`4a0fffcd`](https://github.com/david-xinyuwei/david-share/commit/4a0fffcd81b366b9e97b1a11a75b848d2bcc513a)）和 [`requirements.txt`](requirements.txt)（2026 年 12 月 7 日更新），并由 [`tests/test_offline.py`](tests/test_offline.py) 中的 18 项离线单元测试核验（详情见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)）。由于原 notebook 保留 0 个已保存输出，本页不声称任何实测准确率、损失或延迟。

### 结果 1：notebook 结构、依赖与已保存输出

[`Text_Classification_Sentiment_Analysis.ipynb`](Text_Classification_Sentiment_Analysis.ipynb) 是一份未保留运行输出的 NVIDIA NeMo 教程副本，配套 [`requirements.txt`](requirements.txt)。将 `%` 与 `!` 魔术行替换后，全部 23 个代码单元格均能通过 Python `ast.parse` 解析（`tests/test_offline.py`）。

| notebook 检查项目 | 本目录中的真实值 |
|---|---|
| 文件格式与单元格数量 | nbformat 4.4；共 49 个单元格（23 个代码单元格、26 个 Markdown 单元格） |
| 已保存输出与执行计数 | 0 个单元格有已保存输出（`colab.private_outputs: true`）；全部 23 个代码单元格的 `execution_count` 均为 `null` |
| 元数据记录的环境 | `accelerator: "GPU"`，内核 `Python 3 (ipykernel)`，`language_info.version: "3.8.12"` |
| `requirements.txt` 中的非 NeMo 依赖 | 6 个包：`numpy`、`omegaconf`、`onnxruntime`、`pytorch_lightning`、`torch`、`wget` |
| NeMo 安装来源（第 0 号单元格） | `BRANCH = 'main'`，通过 `pip install git+https://github.com/NVIDIA/NeMo.git@$BRANCH#egg=nemo_toolkit[nlp]` 安装 |

局限：离线静态检查只证明 notebook JSON 完整性、Python 语法合法性与依赖覆盖一致，不证明当前 NeMo `main` 分支可直接安装通过。

### 结果 2：SST-2 下载与 NeMo TSV 预处理

第 4 至 11 号单元格从 [GLUE Benchmark](https://gluebenchmark.com/tasks) 下载 [SST-2](https://nlp.stanford.edu/sentiment/index.html) 压缩包，并转换为 NeMo [TextClassificationModel](https://github.com/NVIDIA/NeMo/blob/stable/nemo/collections/nlp/models/text_classification/text_classification_model.py) 要求的无表头 `[sentence][TAB][label]` 格式。

```text
Cell 7:  wget https://dl.fbaipublicfiles.com/glue/data/SST-2.zip
         unzip -o SST-2.zip -d DATA_DIR
         -> 3 extracted files: train.tsv, dev.tsv, test.tsv

Cell 10: sed 1d DATA_DIR/SST-2/train.tsv > DATA_DIR/SST-2/train_nemo_format.tsv
         sed 1d DATA_DIR/SST-2/dev.tsv   > DATA_DIR/SST-2/dev_nemo_format.tsv
         ls -l DATA_DIR/SST-2

Cell 11: head -n 5 DATA_DIR/SST-2/train_nemo_format.tsv
         head -n 5 DATA_DIR/SST-2/test.tsv
```

第 9 号单元格说明：`train.tsv` 和 `dev.tsv` 首行多出一行表头，由 `sed 1d` 去除；`test.tsv` 格式不同且不含标签。notebook 未记录数据集行数和下载耗时。

### 结果 3：BERT 微调、评估与原生 NeMo 推理配置

第 14 至 42 号单元格通过 `OmegaConf` 加载 `text_classification_config.yaml`，构建预训练 [BERT](https://arxiv.org/pdf/1810.04805.pdf) 加 `[CLS]` 分类头模型，使用 PyTorch Lightning（`pl.Trainer`）和 NeMo `exp_manager` 执行微调，重载最佳检查点评估，并调用 `classifytext` 完成原生推理。

| 流程阶段 | 参数 | notebook 中的配置值 |
|---|---|---|
| 配置下载（第 14 号单元格） | `MODEL_CONFIG` / `CONFIG_DIR` | `WORK_DIR/configs/` 下的 `text_classification_config.yaml` |
| 数据集与产物（第 17、19 号单元格） | `num_classes` / `save_to` / `export_to` | `2` / `trained-model.nemo` / `trained-model.onnx` |
| 预训练骨干（第 29 号单元格） | `pretrained_model_name` | `bert-base-uncased` |
| 训练器（第 23、26 号单元格） | `accelerator` / `devices` / `strategy` / `max_epochs` | 有 CUDA 用 `'gpu'` 否则 `'cpu'` / `1` / `'auto'` / `1`（日志默认 `./nemo_experiments`） |
| 检查点评估（第 37 号单元格） | `file_path` / `batch_size` / `shuffle` / `num_samples` | `dev_nemo_format.tsv` / `64` / `False` / `-1`（单卡 `strategy = 'auto'`） |
| 原生 NeMo 推理（第 41 号单元格） | `queries` / `batch_size` / `max_seq_length` | 3 条示例查询 / `3` / `512`，调用 `infer_model.classifytext(...)` |
| 命令行脚本示例（第 42 号单元格） | `num_classes` / `max_epochs` / `devices` / `accelerator` | `2` / `50` / `2` / `'gpu'` |

局限：`trainer.fit(model)`、`eval_trainer.test(...)` 和 `classifytext(...)` 在 notebook 中均无已保存输出，训练用时、验证损失和准确率均未记录。

### 结果 4：ONNX 导出与 ONNX Runtime 推理流程

第 44 至 48 号单元格安装 `onnxruntime`，在第 46 号单元格用 `model.export(config.export_to)` 导出 `trained-model.onnx`，并在第 48 号单元格通过 `to_numpy`、`postprocessing` 和 `create_infer_dataloader` 三个辅助函数运行 CPU 推理。

```text
Cell 46: model.export(config.export_to)  # config.export_to = 'trained-model.onnx'

Cell 48: queries = 4 sample movie-review strings
         TextClassificationDataset(..., max_seq_length=512)
         DataLoader(..., batch_size=len(queries), shuffle=False, num_workers=2, pin_memory=True, drop_last=False)
         onnxruntime.InferenceSession('trained-model.onnx', providers=['CPUExecutionProvider'])
         ort_inputs = {input_0: input_ids, input_1: input_mask, input_2: input_type_ids}  # 3 tensors
         preds = tensor2list(torch.argmax(logits, dim=-1))
         postprocessing(preds, {"0": "negative", "1": "positive"})
```

离线测试套件从第 48 号单元格的抽象语法树中提取 `postprocessing`，验证 `[0, 1, 0, 1]` 映射为 `["negative", "positive", "negative", "positive"]`。notebook 未保存实机 ONNX 导出与 ONNX Runtime 推理的输出。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 离线测试：18 项 `unittest` 测试（第 1 步） | 本机，只用 Python 3 标准库；实测环境为 Windows 上的 Python 3.13.17 | 不到 1 秒：2026 年 12 月 8 日跑了 3 次，分别为 235、327 和 420 毫秒，含 Python 启动时间 | 不产生 Azure 费用 |
| 安装依赖包并启动 Jupyter（第 2 步） | 带 CUDA 的 NVIDIA GPU 机器（Linux 或 WSL），或开启 GPU 运行时的 Google Colab；未记录 GPU 型号 | 未记录 | 无法计价：未记录 GPU 型号和 VM 规格 |
| 安装 NeMo、下载 SST-2 并预处理 TSV（第 3 步，第 0 至 11 号单元格） | 同第 2 步 | 未记录 | 无法计价：未记录 GPU 型号和 VM 规格 |
| 微调 `bert-base-uncased` 1 个 epoch、评估并运行原生 NeMo 推理（第 4 步，第 14 至 41 号单元格） | 同第 2 步，使用 1 个设备（`devices = 1`） | 未记录 | 无法计价：未记录 GPU 型号和 VM 规格 |
| 导出 ONNX 并用 ONNX Runtime 推理 4 条示例查询（第 5 步，第 44 至 48 号单元格） | 同第 2 步；ONNX Runtime 在 CPU 上运行（`CPUExecutionProvider`） | 未记录 | 无法计价：未记录 GPU 型号和 VM 规格 |

数据来源：离线测试的耗时是 2026 年 12 月 8 日实测的。第 1 步的命令 `python -m unittest discover -s tests -v` 跑了 3 次，每次执行 [`tests/test_offline.py`](tests/test_offline.py) 中的 18 项测试；`unittest` 自己报告的测试耗时为 25 到 41 毫秒。其余各行来自 [`Text_Classification_Sentiment_Analysis.ipynb`](Text_Classification_Sentiment_Analysis.ipynb)：它保留 0 个已保存输出，也没有执行计数，所以没有记录运行耗时；元数据只写了 `accelerator: "GPU"`，没有写硬件型号。价格本应取自 Azure Retail Prices API（Linux，即用即付，2026 年 12 月 8 日读取），但本目录没有记录 Azure VM 规格和区域，所以每一行都没有计价。表中不含存储、网络流量和空闲时间。

## 操作步骤

以下步骤先在本地做离线检查，再到 GPU 环境中执行 notebook。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本机 | 稀疏克隆本目录并运行 18 项离线测试 | `git clone`，`python -m unittest discover -s tests -v` | 测试不足 1 秒（[docs/TESTING_CN.md](docs/TESTING_CN.md)） |
| 2 | 带 GPU 的 Linux、WSL 或 Google Colab | 安装 6 个非 NeMo 依赖包并启动 Jupyter | `pip install -r requirements.txt` | 未记录 |
| 3 | notebook 内（第 0 至 11 号单元格） | 按 `BRANCH` 安装 NeMo，下载 `SST-2.zip` 并去除 TSV 表头 | 按顺序运行第 0 至 11 号单元格 | 未记录 |
| 4 | notebook 内（第 14 至 41 号单元格） | 下载配置，微调 `bert-base-uncased` 1 个 epoch，评估并运行原生推理 | 按顺序运行第 14 至 41 号单元格 | 未记录 |
| 5 | notebook 内（第 44 至 48 号单元格） | 导出 `trained-model.onnx` 并用 ONNX Runtime 推理 4 条示例查询 | 按顺序运行第 44 至 48 号单元格 | 未记录 |

前置条件：

- **离线测试（第 1 步）。** 仅需 Python 3 标准库，无需 GPU、CUDA 或网络连接。已在 Python 3.13 上验证通过（[docs/TESTING_CN.md](docs/TESTING_CN.md)）。
- **运行 notebook（第 2 至 5 步）。** 需要带 CUDA 的 NVIDIA GPU（或开启 GPU 运行时的 Google Colab）、Linux/WSL 命令行工具（`wget`、`unzip`、`sed`、`ls`、`head`）、可访问 GitHub（`NVIDIA/NeMo`）、`dl.fbaipublicfiles.com`（SST-2）和 Hugging Face（`bert-base-uncased`）的网络，以及 [`requirements.txt`](requirements.txt) 中的依赖和 `nemo_toolkit[nlp]`。
- **NeMo 分支兼容性。** 第 0 号单元格设定 `BRANCH = 'main'`。该 notebook 配套 [2024 年 9 月出版的图书](../README_CN.md)（元数据 Python `3.8.12`），若当前 `main` 分支已移除或重命名相关模块，请将 `BRANCH` 调整为保留 `nemo.collections.nlp.models.text_classification` 的历史版本标签。

### 1. 获取代码并运行离线测试

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Code-of-Book/Chapter3
cd Code-of-Book/Chapter3
python -m unittest discover -s tests -v
```

离线测试末尾预期输出：

```text
Ran 18 tests in <n>s

OK
```

### 2. 安装依赖并打开 notebook

在带 GPU 的 Linux/WSL 机器上执行（或直接上传 `Text_Classification_Sentiment_Analysis.ipynb` 到 Google Colab）：

```bash
pip install -r requirements.txt
jupyter notebook Text_Classification_Sentiment_Analysis.ipynb
```

如在本地非 Colab 环境中遇到缺少 `IProgress` 的报错，运行第 1 号单元格（`pip install ipywidgets` 与 `jupyter nbextension enable --py widgetsnbextension`）后重启内核。

### 3. 运行 SST-2 预处理、微调、评估与 ONNX 导出

在 [`Text_Classification_Sentiment_Analysis.ipynb`](Text_Classification_Sentiment_Analysis.ipynb) 中从第 0 号单元格按顺序执行至第 48 号单元格。notebook 代码定义的关键预期检查点：

```text
Cell 10: DATA_DIR/SST-2/train_nemo_format.tsv and DATA_DIR/SST-2/dev_nemo_format.tsv created
Cell 11: Contents (first 5 lines) of train.tsv:
         Contents (first 5 lines) of test.tsv:
Cell 14: Config file downloaded!
         WORK_DIR/configs/text_classification_config.yaml
Cell 35: trained-model.nemo saved in the working directory
Cell 41: The prediction results of some sample queries with the trained model:
         (3 Query / Predicted label pairs)
Cell 46: trained-model.onnx exported in the working directory
Cell 48: The prediction results of some sample queries with the trained model:
         (4 Query / Predicted label pairs mapped to negative or positive)
```

由于配套 notebook 保留 0 个已保存输出，本仓库未记录具体的损失、准确率和耗时数值。

### 某一步停下来时

| 看到的现象 | 处理方法 |
|---|---|
| `ImportError: IProgress not found. Please update jupyter and ipywidgets.`（第 1 号单元格注释） | 运行第 1 号单元格（`pip install ipywidgets` 与 `jupyter nbextension enable --py widgetsnbextension`），然后重启 Jupyter 内核 |
| `To use tensorboard, please use this notebook in a Google Colab environment.`（第 33 号单元格） | 在非 Colab 环境中属正常输出；如需本地查看 TensorBoard，可在终端另行执行 `tensorboard --logdir ./nemo_experiments` |
| 提示找不到 `wget`、`unzip`、`sed`、`ls` 或 `head` 命令（第 7、10、11 号单元格） | 改在 Linux、WSL 或 Google Colab 中运行，不要在原生 Windows `cmd`/PowerShell 中直接执行 |
| NeMo 导入报错或下载 `text_classification_config.yaml` 返回 404（第 0、2、14 号单元格） | 将第 0 号单元格的 `BRANCH = 'main'` 改为保留 `nemo.collections.nlp.models.text_classification` 和 `examples/nlp/text_classification/conf/text_classification_config.yaml` 的 NeMo 版本标签，重装后重启内核 |
| 第 15 号单元格只显示文字，不打印 `config` | 原始 notebook 将第 15 号单元格存成了 Markdown 类型；如需打印 `OmegaConf.to_yaml(config)`，将其切换为 Code 单元格 |
| 重复执行第 26 号单元格报 `exp_manager` 错误，或第 37 号单元格多卡评估异常 | 保留第 26 号单元格中重新创建 `trainer = pl.Trainer(**config.trainer)` 的代码（同一个 trainer 不能两次绑定 `exp_manager`），并在第 37 号单元格保持单卡 `strategy = 'auto'` |
| 第 16 号单元格文字（`0-positive and 1-negative`）与第 48 号单元格代码（`{"0": "negative", "1": "positive"}`）相反 | 以 SST-2 标准标签、第 5 号单元格示例和第 48 号单元格代码为准（`0 = negative`，`1 = positive`） |
| 第 42 号单元格的命令行示例报文件不存在或参数错误（`text_classifciation_with_bert.py`、`--config-name==`） | 将拼写修正为 `text_classification_with_bert.py`，并把 `--config-name==PATH_TO_CONFIG_FILE` 改为单个 `=` |

