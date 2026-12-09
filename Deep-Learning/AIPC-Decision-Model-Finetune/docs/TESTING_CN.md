# 测试说明

[English](TESTING.md) · 返回 [README](../README_CN.md)

本页说明本项目每层验证证明了什么、离线测试怎么跑、每个测试类断言的内容，以及哪些项目未在离线测试中覆盖。

## 验证分层

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线测试 | `python -m unittest discover -s tests -v` | Python 3.11+（Markdown 表格检查可选 `requirements-docs.txt`；脚本失败路径测试需 Git Bash 与 PowerShell 7） | 数据集 SHA-256 与规则标签、切分隔离、反事实变体翻标签、客户端请求/容错/并发逻辑、引擎一致率与校准数学、报告表格对齐、脚本 AST 语法、以及 README 与证据文件的数字一致 | GPU 主机能否跑通训练，或本机能否启动 `llama-server` |
| 图表与文档预览链接检查 | `python -B scripts\render_diagrams.py --preview` | `requirements-docs.txt`（`Pillow`、`markdown-it-py`） | 双语文档所有本地链接与页内锚点都能解析，预览 HTML 渲染正常 | 实测模型准确率或时延 |
| 固定模型概率诊断 | `python scripts\calibration_boundary.py --runs <runs> --data data\contoso\final --sizes 0.8b --recipes r2-C --out <new-dir>` | 只要 Python 和已保存的 GPU `rows.json` | 在已保存 logits 上重算 ECE、Brier 和案例组 95% 置信区间，不动权重和温度 `T` | 真实客户生产数据上的表现 |
| 本机单题端侧评测 | `pwsh -NoProfile -ExecutionPolicy Bypass -File scripts\run_engine_eval.ps1 -Model <gguf> -Label r2c-kev-0.8b-Q8_0-cpu -SingleQuestion -OutRoot <new-dir> -Port 8118` | Windows ARM64/x64、PowerShell 7、`llama.cpp b11935`、已微调 GGUF | 目标 CPU 上的实时单题准确率、中位时延、进程峰值工作集和 ECE | 云端训练复现或多客户端并发表现 |
| 云机 x86-64 并发容量测试 | `python scripts\run_concurrency_capacity.py --engine <llama-server.exe> --model <gguf> --data data\contoso\final --out <new-dir>` | Windows x64、`llama.cpp b11935` x64、已校准 GGUF | 被测机器上多槽位并发的吞吐、时延、峰值工作集、私有提交内存与超时档位 | 骁龙笔记本并发或内存耗尽上限 |
| GPU 训练与公开基线复现 | `bash scripts/remote_setup.sh`、`bash scripts/remote_public_baseline.sh`、`bash scripts/remote_round2.sh 0.8b C` | Ubuntu 24.04 Linux 主机与 NVIDIA GPU（实测 H100 NVL）、CUDA 12.8、Hugging Face 网络访问 | 端到端 Kev 微调、温度校准、公开 transfer-v4 通用题保持与 GGUF 导出 | 真实客户独立盲测生产验收 |

## 离线测试

```powershell
python -m unittest discover -s tests -v
```

离线测试包含 2 个文件、共 70 项测试，不调用 Azure、不启动 `llama-server`，也不下载模型。缺少 `markdown-it-py` 时 `BilingualDocumentationTests` 自动跳过；缺少 Bash 或 PowerShell 7 时对应脚本失败路径测试自动跳过；`tests/test_offline.py` 遇到未拉取的 Git LFS 指针文件时也会安全跳过。2026-12-09 在一台 Windows 虚拟机上用 Python 3.13 实测：`python -m unittest discover -s tests` 跑 3 次，70 项测试全部通过，从启动到退出用了 27.8 到 30.0 秒（unittest 报告 26.8 到 28.2 秒）。

### `tests/test_data_and_scoring.py`（61 项测试）

| 测试类 | 数量 | 断言的内容 |
|---|---|---|
| `PipelineCompletionTests` | 3 | 缺少评测输入、`kev.compare` 失败、`Q8_0` / `Q4_K_M` 量化失败时，流水线脚本以非零退出码终止，不输出 `PIPELINE_DONE` 或 `EXPORT_DONE` |
| `EngineRunnerTests` | 3 | `scripts/run_engine_eval.ps1` 在启动服务前拒绝覆盖已有输出目录；默认使用 `-SingleQuestion` 且保留 `-SingleQuestion:$false` 历史模式；三题模式下缺少 PyTorch 对照行或一致率比对失败时阻止完成 |
| `DataTests` | 6 | `data/contoso/final/manifest.json` 每份文件的 SHA-256、记录数与题数一致；全部非长输入标签与 `scripts/vendor_policy.py` 一致；长历史标签遵循 H1/H2/H3 条款及对照组；同一 `_meta.group` 不跨 train/calib/dev/test/ood 切分；`policy_*` 文件仅改动 `instructions`；每条反事实变体至少改变一道题的标签 |
| `RequestTests` | 8 | `scripts/systemone_client.py` 拒绝覆盖已有输出目录；发送请求前剥离 `label` 与 `_meta`；单题模式下逐题独立请求与计时；超时和非法概率保留在准确率分母内；ECE/Brier 与 `calibration_boundary.py` 一致；单次请求完整保留输入与原始响应；`--concurrency` 保持记录顺序并记录吞吐字段 |
| `ReportLayoutTests` | 17 | `calibration_table()`、`overview_blocks()`、`report_sources()`、`saved_request_examples()`、`record_request_tables()`、`peak_working_set_cell()`、`single_question_tables()`、`capacity_table()`、`summarize_results.py` 与 `summarize_engine.py` 均从原始文件重算表格，拒绝缺失/越界路径、拒绝被拆分的槽位上下文或错配架构，并如实保留未跑单元格 |
| `BilingualDocumentationTests` | 15 | 详细报告与重算的端侧/校准表格对齐且不含越界推论；归档的 `docs/RESULTS.md` / `docs/RESULTS_CN.md` 与 `文档/` 双语文件在表数、数值格、代码块、模型组成说明、C 配方 bash 语法及根 `README.md` 参考布局 H2 上一致；官方图标与架构图哈希与 `images/vendor/sources.json` 和 `images/provenance.json` 一致 |
| `ScoringTests` | 9 | `scripts/parity.py` 对相同答案报 1.0 一致率且能检出单题改动；`scripts/temperature_whatif.py` 复现 Kev 发布版 Brier `0.6413`；`scripts/calibration_boundary.py` 在不同温度下保持 argmax 不变、验证案例组自助法并拒绝残缺目录；`summarize_results.py` 配对自助法拒绝缺题/重复题并给出正确的 95% 置信区间 |

### `tests/test_offline.py`（9 项测试）

| 测试类 | 数量 | 断言的内容 |
|---|---|---|
| `EvidenceParityTests` | 4 | `README.md` 与 `README_CN.md` 中训练准确率（0.8B 与 4B）、骁龙单题实测（2,949 次请求、准确率、中位毫秒、ECE、2,585 MiB 峰值）、云机 x86-64 并发档位（1–32）以及长历史实测（7 条拒答、206/459、44.9%、26,395 ms、5,060 MiB）的核心数字均与保存的 JSON 证据文件逐项吻合 |
| `ScriptAndPolicyTests` | 3 | `scripts/` 下全部 `.py` 文件均能通过 `ast.parse` 语法解析；`vendor_policy.support_labels()` 在文档记录的 Premium Care 3Y 案例中将美国（US）判为 `onsite_repair`、新加坡（SG）判为 `depot_repair`；`data/contoso/final/manifest.json` 记录数（`3,832`、`4,038`、`160`）与双语 README 一致 |
| `DocumentationParityTests` | 2 | `docs/RESULTS.md`、`docs/RESULTS_CN.md`、`docs/TESTING.md` 与 `docs/TESTING_CN.md` 均存在且包含指向另一语言版本及对应根 README 的链接；2026-11-02 保存的 3 条单题原始记录与报告中的题号及预测一致 |

## 离线测试未覆盖的范围

- **真实 GPU 训练与 GGUF 导出**：需要装有 CUDA 12.8 的 NVIDIA GPU 主机和 Hugging Face 访问权限（见[操作步骤第 3–4 步](../README_CN.md#3-在-gpu-主机搭建环境并复现公开基线)）。
- **真实 `llama-server` 推理与内存**：`RequestTests` 中的模拟 HTTP 响应仅验证客户端评分与容错逻辑，不验证 GGUF 加载或 CPU 时延。
- **未采集的硬件与场景**：骁龙单题其余 6/7 配置、骁龙单题并发、4B 第二轮 C 训练、多随机种子、Hexagon NPU、长时温控/电池功耗以及真实客户独立盲测均未运行。
