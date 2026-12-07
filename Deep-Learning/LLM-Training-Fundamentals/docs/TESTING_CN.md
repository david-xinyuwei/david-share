# 测试说明

[English](TESTING.md) · 返回 [README](../README_CN.md)

本页说明本目录中离线检查验证了什么、如何运行、每个测试类断言的内容，以及哪些项目无法离线验证。

## 检查项目

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线测试 | `python -m unittest discover -s tests -v` | 仅需 Python 3 标准库 | 9 个章节目录和双语 README 全部存在；汇总 README 引用的定量数字均可在对应章节原文中找到；第 8 章 WARC 文档漏斗严格递减且 `5728 - 180 == 5548`；`after.jsonl` 包含 4 条有效 JSONL 记录，合计 40,103 字符、10,228 个 token；`warc.paths.gz` 是合法的 gzip 文件或 Git LFS 指针；3 个 notebook 均为有效 JSON；4 个章节 `.py` 脚本全部通过 `ast` 语法解析并包含文档所述函数与阶段 | GPU 算子、云端训练任务、Docker 容器或 Azure 服务在运行时的行为 |
| 第 1 章示意图生成（手动） | `python generate_diagrams.py`（在 `Distributed-Training-Parallelism-Guide` 目录内） | Python + `Pillow` | 重新生成 `Distributed-Training-Parallelism-Guide/images/` 下的 4 张 PNG 示意图 | 多卡分布式扩展效率或 NCCL 吞吐 |
| 第 8 章 WARC 清洗管线（手动） | `python3 process_common_crawl_dump.py CC-MAIN-2023-23` 与 `python minhash_deduplication.py` | 安装了 `datatrove`、`nltk`、`warcio`、`trafilatura` 的 Linux 环境及已下载的 Common Crawl WARC 分片 | 在本地执行 6 阶段基础过滤和 4 阶段 MinHash 去重 | 全量 Common Crawl 语料在多节点集群上的吞吐 |

## 离线测试

```powershell
python -m unittest discover -s tests -v
```

18 项测试仅使用 Python 标准库，不调用 GPU、Azure 或外部网络。

| 测试类 | 数量 | 断言的内容 |
|---|---|---|
| `ChapterStructureTests` | 3 | 9 个章节目录均存在且包含精确大小写的中英文 README 且非空；`README.md`、`README_CN.md`、`docs/TESTING.md` 与 `docs/TESTING_CN.md` 均存在；中英文汇总 README 均链接了全部 9 个章节目录 |
| `EvidenceParityTests` | 9 | 每章对应 1 项测试，断言中英文汇总 README 引用的数字、日期、模型/虚拟机名称与指标原文存在于对应章节 README；第 4 章直接从 `Optimizers/readme.md` 解析并核对 30 项优化器列表；第 8 章校核文档漏斗单调递减及 `5728 - 180 == 5548` |
| `WarcDataAndNotebooksTests` | 3 | `Make-High-Quality-Dataset-From-WARC/after.jsonl` 含 4 条来自 `CC-MAIN-2023-23`（`language == "en"`）的有效 JSONL 记录，总字符数（`40103`）与总 token 数（`10228`）与章节日志一致；`warc.paths.gz` 为有效的 Git LFS 指针或包含 `CC-MAIN-2023-23` 的 gzip 文件；3 个 `.ipynb` 文件均为包含非空 `cells` 的有效 JSON |
| `ChapterScriptsSyntaxTests` | 3 | 4 个章节 `.py` 文件（`generate_diagrams.py`、`download_warc_file.py`、`process_common_crawl_dump.py`、`minhash_deduplication.py`）全部通过 `ast.parse`；`generate_diagrams.py` 定义了 4 个绘图函数且对应 4 张 PNG 已存在；WARC 脚本包含文档记录的全部 DataTrove 管线阶段与命令行参数错误退出分支 |

## 离线测试不覆盖的内容

- 第 1、2、3、4、5、6、7 章涉及的多卡与多节点 GPU 训练实测（NCCL、DeepEP/NVSHMEM、MS-AMP/MSCCL 编译、BitsAndBytes 分页优化器、FlashAttention 2 无填充微调、Unsloth 继续预训练、Megatron-DeepSpeed 及 Nanotron）。
- 第 8 章的 Common Crawl 实际下载、DataTrove 在线执行，以及调用 Azure OpenAI 的合成问答 notebook（`corpus-suggestions.ipynb`、`generate-QA.ipynb`、`数据清洗步骤-dataclean.ipynb`）。
- 第 9 章所述的 Azure CycleCloud Workspace for Slurm 集群部署、`azslurm` 弹性扩缩与 ND 系列 InfiniBand 作业调度。
