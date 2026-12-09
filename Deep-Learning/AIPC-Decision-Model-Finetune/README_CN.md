# 骁龙 X Elite 上的 Kev 0.8B 与 4B 决策模型：业务微调、校准与端侧推理优化

[![模型](https://img.shields.io/badge/%E6%A8%A1%E5%9E%8B-Kev%200.8B%20%C2%B7%204B%20on%20Qwen3.5-0078D4)](#目的)
[![硬件](https://img.shields.io/badge/%E7%A1%AC%E4%BB%B6-Snapdragon%20X%20Elite%20%C2%B7%20H100%20NVL%20%C2%B7%20llama.cpp%20b11935-0078D4)](#实现效果)
[![实测日期](https://img.shields.io/badge/%E5%AE%9E%E6%B5%8B-2026--10--27%20to%202026--11--03-0078D4)](#实现效果)
[![交付物](https://img.shields.io/badge/%E4%BA%A4%E4%BB%98-0.8B%20Round--2%20C%20Q8__0%20%C2%B7%20775%20MiB-0078D4)](#操作步骤)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-70%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

专用决策模型不生成自由文本，而是在一次前向计算中从给定选项里选出答案并返回概率，适合工单分诊、路由与本地助手工具选择。面向边缘设备、离线场景或数据不能离开笔记本的客户，开放权重决策模型需要同时满足两点：在本地 CPU 和内存上不调用云端模型运行，以及在业务规则变化时接受业务数据微调。2026 年 10 月 27 日至 2026 年 11 月 3 日，本项目在 Azure `Standard_NC40ads_H100_v5` 虚拟机（1× NVIDIA H100 NVL）上，用 Contoso PC 模拟工单与助手数据微调开放权重 [Kev](https://github.com/jaredpalmer/kev)（基于 Qwen3.5-Base 的 0.8B 与 4B），完成温度校准与 GGUF 导出，并用 [llama.cpp b11935](https://github.com/ggml-org/llama.cpp/releases/tag/b11935) 在骁龙 X Elite 笔记本和 AMD EPYC 7763 x86-64 虚拟机上验证端侧推理，回答 5 个问题：

1. 业务数据微调能否让开放权重 Kev（0.8B 与 4B）超过发布版和提示词写入规则，同时把通用能力跌幅控制在 2 个百分点以内？
2. 校准后的 0.8B GGUF（`Contoso-Kev-0.8B-FTcf-R2C-Q8_0.gguf`，775 MiB）能否在骁龙 X Elite 笔记本 CPU 上离线完成单题决策？准确率、时延、内存与校准表现如何？
3. 同一份 GGUF 能否在 x86-64 CPU 上原样运行？量化（`Q8_0` 对 `Q4_K_M`）、上下文与批大小参数、计算后端（CPU 对 Adreno OpenCL）分别怎样改变一致率、时延与内存？
4. 在云机 x86-64 上进行单题并发请求时，内存与吞吐如何变化？先触及上限的是处理速度还是内存？
5. 当工单附带 3,034–8,052 token 的长历史记录且历史事实决定答案时，0.8B 第二轮 C 在 `-c 8192` 下的准确率、拒答数和时延表现如何？

答案见[实现效果](#实现效果)。模型选型与权重组成见[模型选择与结构](#模型选择与结构)。归档的完整原版报告与全表见 [docs/RESULTS_CN.md](docs/RESULTS_CN.md)，离线测试覆盖见 [docs/TESTING_CN.md](docs/TESTING_CN.md)，双语深度文档保留在 [文档/](文档/)。要运行离线测试或复现端侧推理与训练，请按[操作步骤](#操作步骤)执行。

<img src="images/training.png" width="900" alt="双泳道流程图：客户笔记本负责准备训练、校准与开发切分并运行量化 GGUF；Azure 训练主机（1× H100 NVL）加载发布版 Kev 0.8B 或 4B，顺序完成第 1 步监督微调（LoRA r16 + 指针头）、第 2 步温度校准、人工开发评估反馈、第 3 步 CPU 导出 GGUF、第 4 步 CPU 量化为 Q8_0 或 Q4_K_M 后回传笔记本。">

图里画的是整条训练与交付路径：训练、校准与 GGUF 导出在云端 GPU 主机完成（第 3–4 步只用 CPU），日常业务判断留在笔记本 CPU 上且不调用云端模型。作者原创解释图（来源与哈希见 [images/provenance.json](images/provenance.json)；英文版架构图：[images/training-en.png](images/training-en.png)）。

开始之前要知道 5 点：

- **实测日期与软件版本。** 实测窗口为 2026 年 10 月 27 日至 2026 年 11 月 3 日（截至 2026 年 11 月 3 日）：Kev 提交 `2074cc44256200bb37540103fa4572901faa10f3`、`Python 3.13`、`flash-linear-attention==0.5.2`、`triton==3.7.1`、`causal_conv1d==1.7.0`、Ubuntu 24.04 与 CUDA 12.8（`Standard_NC40ads_H100_v5`），端侧为 `llama.cpp b11935`，运行于 Windows 11 ARM64（骁龙 X Elite X1E80100，12 核，64 GB 内存）与 x86-64（AMD EPYC 7763，64 GiB 内存）。x86-64 虚拟机的 Azure 区域未记录；Spain Central 仅记录于 2026 年 10 月 27 日的 H100 NVL 目录价查询（每小时 9.07 美元）。
- **模拟数据与非盲测迭代。** 全部业务记录均为 Contoso PC 模拟工单与助手样本（[data/contoso/final/manifest.json](data/contoso/final/manifest.json)），标签由规则代码计算。测试集错误已指导 FT-cf 与第二轮 C 迭代，因此现有分数不是独立盲测客户验收。
- **单题与历史三题范围分开。** 骁龙单题实测覆盖 1/7 个配置（交付的 0.8B 第二轮 C `Q8_0`，2026 年 11 月 3 日共 2,949 次请求）；其余 6 个配置保留 2026 年 10 月 27 日的历史三题测量，不混入单题耗时。
- **大权重文件不入 Git。** 微调检查点与 GGUF 文件超过 GitHub 100 MB 限制，仓库未收录；按[第 3–5 步](#3-在-gpu-主机搭建环境并复现公开基线)可重新产出。离线验证只需 Python，共运行 70 项测试。
- **预览状态与未测边界。** 截至 2026 年 11 月 3 日，Microsoft-Decision-1 在 Microsoft Foundry 为预览状态，本项目未测试。训练只跑了单个随机种子（`seed=1`）；4B 未跑第二轮 C；Hexagon NPU、骁龙单题并发及长时电池/温控负载均未测试。

## 实现效果

按工作的先后顺序，5 个结果：

1. [业务微调提升准确率并保留通用能力](#结果-1业务微调提升准确率并保留通用能力)：0.8B 第二轮 C 达到工单同分布 `96.3%`（相对发布版 `44.7%` 提高 `+51.6` 个百分点）、助手同分布 `100.0%`、工单分布外 `88.4%`、助手分布外 `97.3%`，656 道公开 transfer-v4 通用题为 `65.2%`（`+0.5` 个百分点）；4B FT-cf 达到 `95.9%` / `99.8%` / `91.4%` / `98.8%`。
2. [交付 GGUF 在骁龙 X Elite 上离线运行单题推理](#结果-2交付-gguf-在骁龙-x-elite-上离线运行单题推理)：2,949 次单题请求 `0` 错误，0.8B 第二轮 C `Q8_0` 同分布准确率 `97.06%` / `99.58%`，分布外 `88.72%` / `96.95%`，中位耗时 `386.34`–`635.37` ms，整轮峰值工作集 `2,585` MiB，ECE 为 `0.007`–`0.047`。
3. [同一份 GGUF 在 x86-64 原样运行并测得优化杠杆](#结果-3同一份-gguf-在-x86-64-原样运行并测得优化杠杆)：同一份 775 MiB 文件在骁龙（`96.9%` / `99.6%`）与 AMD EPYC 7763（`96.5%` / `99.8%`）上有 `982/987` 题答案一致（`99.5%`）；精简参数 `-c 2048 -b 512 -ub 512` 把骁龙提交内存从 `5,014` 降到 `2,119` MiB 且 `987/987` 答案不变，而 Adreno OpenCL 使 0.8B FT 从 `669` 慢到 `1,035` ms 且峰值工作集升至 `4,105` MiB。
4. [云机 x86-64 并发先触及处理速度上限而非内存](#结果-4云机-x86-64-并发先触及处理速度上限而非内存)：在 `Standard_D16as_v5`（`8` 线程，每档 384 次单题请求）上，并发 1–16 全部成功（`384/384`），吞吐维持在 `0.919`–`0.930` 请求/秒，中位耗时从 `0.92` 秒升至 `26.20` 秒，峰值工作集从 `1,674` 升至 `6,906` MiB（并发 4 为 `2,238` MiB），并发 32 出现 `9` 次超时（`375/384`）时整机仍有 `29,011` MiB 空闲物理内存。
5. [长历史工单在 8192 上下文下准确率下降并出现 7 条拒答](#结果-5长历史工单在-8192-上下文下准确率下降并出现-7-条拒答)：160 条模拟长历史工单在 x86-64（`-c 8192`）上有 `7` 条被拒（`2` 次 HTTP `400`、`5` 次 HTTP `500`）；其余 153 条仅答对 `206/459` 题（`44.9%`，去掉历史为 `63.1%`，训练格式为 `84.0%`），中位耗时 `26,395` ms，峰值工作集 `5,060` MiB。

数据来源：结果 1 来自 2026 年 10 月 27 日第一轮 H100 NVL 实测（[验证结果/微调评测_20261027-220226/summary/summary.json](验证结果/微调评测_20261027-220226/summary/summary.json)）与 2026 年 11 月 1 日第二轮实测（[验证结果/第二轮微调评测_20261101-101948/summary/round2_summary.json](验证结果/第二轮微调评测_20261101-101948/summary/round2_summary.json)）。结果 2 来自 2026 年 11 月 3 日骁龙单题评测（[验证结果/单题端侧评测_骁龙_20261103-111934/公开](验证结果/单题端侧评测_骁龙_20261103-111934/公开)）。结果 3 来自 2026 年 10 月 27 日至 2026 年 11 月 2 日骁龙与 x86-64 实测（[验证结果/端侧引擎_20261027-124700](验证结果/端侧引擎_20261027-124700)、[验证结果/端侧引擎_骁龙第二轮C_20261101-203702](验证结果/端侧引擎_骁龙第二轮C_20261101-203702)、[验证结果/端侧引擎_x64第二轮C_20261101-171344](验证结果/端侧引擎_x64第二轮C_20261101-171344)、[验证结果/单题接口验收_20261102-161257](验证结果/单题接口验收_20261102-161257)）。结果 4 来自 2026 年 11 月 3 日云机 x64 并发容量测试（[验证结果/云机单题并发容量_20261103-130933/公开](验证结果/云机单题并发容量_20261103-130933/公开)）。结果 5 来自 2026 年 11 月 1 日 x64 长历史测试（[验证结果/端侧引擎_x64长输入真题_20261101-224312/summary/long_numbers.json](验证结果/端侧引擎_x64长输入真题_20261101-224312/summary/long_numbers.json)）。完整表格与原版全文见 [docs/RESULTS_CN.md](docs/RESULTS_CN.md)，双语分册指南与日志在 [文档/](文档/)，离线校验见 [docs/TESTING_CN.md](docs/TESTING_CN.md)。

### 结果 1：业务微调提升准确率并保留通用能力

下表固定 H100 NVL / PyTorch 评测路径（`kev.benchmark`），在同一批 Contoso PC 工单与助手题目上比较不同配方。分布外测试集同时更换了消息生成模型与字段分布。

| 参数规模 | 测试集（题数） | GPU 准确率：发布版 | GPU 准确率：FT-cf<br>业务样本 3,832 条，训练 2 遍 | GPU 准确率：C<br>业务样本 4,038 条，训练 4 遍 | 最终方案相对发布版提升（百分点） |
|---|---|---|---|---|---|
| 0.8B | 工单·同分布（510 题） | 44.7% | 86.9% | **96.3%** | +51.6 |
| 0.8B | 助手·同分布（477 题） | 67.1% | 97.5% | **100.0%** | +32.9 |
| 0.8B | 工单·分布外（1,011 题） | 43.0% | 82.5% | **88.4%** | +45.4 |
| 0.8B | 助手·分布外（951 题） | 65.7% | 94.4% | **97.3%** | +31.5 |
| 4B | 工单·同分布（510 题） | 60.8% | 95.9% | 未做 | +35.1 |
| 4B | 助手·同分布（477 题） | 81.8% | 99.8% | 未做 | +18.0 |
| 4B | 工单·分布外（1,011 题） | 60.7% | 91.4% | 未做 | +30.7 |
| 4B | 助手·分布外（951 题） | 81.9% | 98.8% | 未做 | +16.9 |

发布版不做业务微调。FT-cf 用 3,832 条业务样本训练 2 遍；第二轮 C 追加 206 条针对地区与上门正例的变体，用 4,038 条训练 4 遍。两者都混入 1,000 条 Kev 通用回放，从同一发布版检查点（`jaredpalmer/kev-{0.8b,4b}@v1.0`）独立训练，C 不是从 FT-cf 续训。仅把规则全文写进提示词（`B0-policy`）比微调低 10.5–30.2 个百分点，且在 0.8B 助手分布外集上反而低于发布版（`63.6%` 对 `65.7%`）。

#### 训练资源与通用能力保持

- **通用能力（656 道公开 transfer-v4 题目，遗忘警戒线为下降超过 2 个百分点）：** 0.8B 发布版 `64.8%`、FT `64.8%`、FT-cf `64.8%`、第二轮 C `65.2%`（`+0.5` 个百分点）；4B 发布版 `81.7%`、FT `80.9%`（`-0.8` 个百分点）、FT-cf `82.6%`（`+0.9` 个百分点）。公开题 Brier 在业务校准后变差（0.8B 从 `0.430` 升至 FT `0.560` / FT-cf `0.574`），同时服务业务与通用任务时应使用混合数据校准。
- **训练时长、显存峰值与温度：** 在 1× H100 NVL 上，0.8B 第二轮 C 耗时 22 分 42 秒（`2,520` 步，处理 `20,152` 条记录），`nvidia-smi` 整卡峰值 `7,475` MiB（PyTorch 分配峰值 `5,311` MiB），拟合温度 `T = 2.83`（984 道校准题 ECE 从 `0.025` 降至 `0.010`）；0.8B FT-cf 耗时 `11.6` 分钟（峰值 `7,573` MiB，`T = 1.15`）；4B FT-cf 耗时 `20.1` 分钟（峰值 `26,215` MiB，`T = 2.35`）。按 2026 年 10 月 27 日 Spain Central 目录价每小时 9.07 美元估算，单次 0.8B 训练约 1.8–4.1 美元，4B 约 2.4–3.0 美元。
- **边界：** 只跑了单个随机种子（`seed=1`）；4B 未做第二轮 C；0.8B C 在分布外电池循环变体上仍为 `47.6%`，分布外上门正例仅答对 `10/26`。

### 结果 2：交付 GGUF 在骁龙 X Elite 上离线运行单题推理

**每次请求只回答一道题。** 下表只列 2026 年 11 月 3 日回传并逐条核验的单题实测：1/7 个配置（`r2c-kev-0.8b-Q8_0-cpu`）、4/28 组，共 2,949 次正式请求，0 错误。固定条件：骁龙 X Elite X1E80100 CPU（12 线程）、`llama.cpp b11935`、并发 1、每个数据集预热 2 次、`-c 8192 -b 2048 -ub 2048 --cache-ram 0`。耗时从客户端发出到完整收到 JSON，单位毫秒，不含加载（服务就绪等待 `2.3` 秒）与预热。

| 模型（0.8B，骁龙 X Elite CPU，默认参数） | 测试集（题数） | 单题准确率（%，含失败题） | 单题耗时中位数（毫秒，每请求 1 题） | 整轮进程峰值工作集（MiB） | 校准误差 ECE（0–1，越低越好） | 有效概率覆盖率（%） |
|---|---|---|---|---|---|---|
| 第二轮 C，Q8_0（交付） | 工单·同分布（510 题） | 97.06% | 386.34 | 2,585 | 0.034 | 100.0% |
| 第二轮 C，Q8_0（交付） | 助手·同分布（477 题） | 99.58% | 409.32 | 2,585 | 0.007 | 100.0% |
| 第二轮 C，Q8_0（交付） | 工单·分布外（1,011 题） | 88.72% | 635.37 | 2,585 | 0.047 | 100.0% |
| 第二轮 C，Q8_0（交付） | 助手·分布外（951 题） | 96.95% | 448.31 | 2,585 | 0.007 | 100.0% |

<img src="images/inference.png" width="900" alt="端侧推理架构图：业务应用将无标签客户原话、设备字段和问题发往骁龙 X Elite 笔记本 CPU 上的 llama-server，加载含校准温度的微调 GGUF 后返回结构化答案与概率，全程无云端模型请求，后续动作由业务应用决定。">

图里画的是日常推理路径：业务程序调用本机 `llama-server` 的 `POST /v1/systemone`，后续业务动作由应用负责，不调用云端模型。作者原创解释图（[images/provenance.json](images/provenance.json)；英文版架构图：[images/inference-en.png](images/inference-en.png)）。

#### 内存与并发边界

同一个 `llama-server` 进程顺序处理全部 2,949 次请求；`2,585` MiB（私有提交 `5,125` MiB）是整轮运行（含加载、预热、常驻权重和缓冲）的最高工作集，四行重复显示同一峰值，不是每请求增量内存，也不能推算最大并发。其余 6/7 个配置尚未回传单题结果，未用 2026 年 10 月 27 日历史三题数字填充（完整历史三题矩阵保留在 [docs/RESULTS_CN.md](docs/RESULTS_CN.md) 与 [文档/](文档/)）。

### 结果 3：同一份 GGUF 在 x86-64 原样运行并测得优化杠杆

#### 跨架构一致率与真实单题调用例子

2026 年 11 月 1 日，将完全相同的 `Contoso-Kev-0.8B-FTcf-R2C-Q8_0.gguf`（774.8 MiB，SHA-256 `c427ed7a8e797e1f6b6a838a80d4c32d8735b85dfa742f2dafba89307808ad05`）配合 `llama.cpp b11935` x64 CPU 在 AMD EPYC 7763 Azure 虚拟机（8 线程）运行，三题批量模式下工单与助手准确率为 `96.5%` / `99.8%`（与 PyTorch 一致率 `99.0%` / `99.8%`，峰值工作集 `1,552` MiB，提交内存 `4,253` MiB，中位耗时 `1,260` / `1,430` ms），骁龙同配方为 `96.9%` / `99.6%`（与 PyTorch 一致率 `98.6%` / `99.6%`，峰值 `2,314` MiB，提交 `5,014` MiB，中位耗时 `635` / `905` ms）。两台机器跨架构一致率为 `982/987`（`99.5%`），同机重跑 `987/987` 答案与概率逐位一致。

2026 年 11 月 2 日在 x86-64 上采集的 3 条真实单题调用（[验证结果/单题接口验收_20261102-161257](验证结果/单题接口验收_20261102-161257)）保留了答对与答错样本（单次观察值，非骁龙中位耗时）：

```text
Example 1 (test_support row 0, queue):   pred=sales_ops (p=0.999)     label=sales_ops    ok=true   latency=1.302s  input_tokens=218  output_tokens=0
Example 2 (test_assistant row 0, tool):  pred=support_chat (p=1.000)  label=support_chat ok=true   latency=1.708s  input_tokens=268  output_tokens=0
Example 3 (ood_support row 0, queue):    pred=sales_ops (p=0.857)     label=damage_claim ok=false  latency=1.831s  input_tokens=295  output_tokens=0
```

#### 量化、上下文长度与计算后端杠杆

以下数据来自 2026 年 10 月 27 日与 2026 年 11 月 1 日的三题批量实测（不与单题耗时混比）：

- **上下文与批大小（`-c 8192 -b 2048 -ub 2048` → `-c 2048 -b 512 -ub 512`）：** 骁龙 0.8B C `Q8_0` 提交内存从 `5,014` 降至 `2,119` MiB、峰值工作集从 `2,314` 降至 `2,196` MiB，`987/987` 答案不变，工单中位耗时从 `635` 升至 `851` ms；x86-64 提交内存从 `4,253` 降至 `1,360` MiB，`987/987` 答案不变（`1,260` → `1,238` ms）。
- **权重量化（`Q8_0` 对定制 `Q4_K_M`）：** 骁龙 0.8B FT 文件从 `775` 降至 `528` MiB、峰值工作集从 `2,314` 降至 `1,819` MiB，但与 PyTorch 一致率从 `99.2%` / `99.6%` 降至 `94.9%` / `97.9%`，工单中位耗时从 `669` 变为 `812` ms；骁龙 4B FT-cf 文件从 `4,276` 降至 `2,893` MiB、峰值工作集从 `9,609` 降至 `6,842` MiB（`96.1%` / `99.8%` → `95.3%` / `99.6%`）；x86-64 0.8B C 的 `Q4_K_M` 准确率下降（`95.3%` 对 `96.5%`）且进程峰值工作集未减少（`1,583` 对 `1,552` MiB）。
- **计算后端（CPU 对 Adreno OpenCL `-ngl 99`）：** 骁龙 0.8B FT `Q8_0` 切到 Adreno OpenCL 后更慢（工单中位 `1,035` 对 `669` ms）、进程峰值工作集更高（`4,105` 对 `2,314` MiB，另占约 `3,400` MiB 共享显存），且与 PyTorch 一致率降至 `97.6%` / `99.0%`（CPU 为 `99.2%` / `99.6%`）。Hexagon NPU 因 Windows 测试签名未启用而未测。

### 结果 4：云机 x86-64 并发先触及处理速度上限而非内存

2026 年 11 月 3 日，同一份 `Contoso-Kev-0.8B-FTcf-R2C-Q8_0.gguf` 在 Azure `Standard_D16as_v5` 虚拟机（AMD EPYC 7763，16 个逻辑处理器，约 64 GiB 内存，Windows 11 Pro，`llama.cpp b11935` x64 CPU，8 线程）上做单题并发压测。每档客户端保持 `N` 个单题请求在途、服务端开 `N` 个每槽 `8,192` token 的槽位（`-c 8192×N`），发送同一批 384 次单题请求（四套测试集各前 32 条），客户端超时 180 秒。

| 同时在途请求数（= 服务端槽位，每槽 8,192 token） | 成功请求 / 总请求 | 答对 / 总请求（同一 384 题，失败计答错） | 耗时中位数（秒，成功请求） | p95 耗时（秒，成功请求，最近秩） | 吞吐（成功请求/秒，墙钟） | 整轮进程峰值工作集（MiB） | 私有提交峰值（MiB，每 0.5 秒采样） | 整机最低可用物理内存（MiB，含其他进程） |
|---|---|---|---|---|---|---|---|---|
| 1 | 384 / 384 | 360 / 384 | 0.92 | 1.85 | 0.923 | 1,674 | 4,263 | 32,845 |
| 2 | 384 / 384 | 360 / 384 | 2.32 | 2.81 | 0.929 | 1,790 | 4,378 | 33,750 |
| 4 | 384 / 384 | 360 / 384 | 4.21 | 5.30 | 0.930 | 2,238 | 4,827 | 33,467 |
| 8 | 384 / 384 | 360 / 384 | 8.48 | 10.83 | 0.925 | 3,756 | 6,349 | 32,101 |
| 16 | 384 / 384 | 360 / 384 | 16.57 | 20.04 | 0.927 | 5,033 | 7,648 | 30,893 |
| 32 | 375 / 384 | 353 / 384 | 26.20 | 41.08 | 0.919 | 6,906 | 9,505 | 29,011 |

#### 并发边界与骁龙三题并发对照

- **处理速度先到上限，不是内存：** 各档吞吐始终停在 `0.919`–`0.930` 请求/秒，增加并发只拉长等待，中位耗时从 `0.92` 秒升至 `26.20` 秒。峰值工作集随槽位从 `1,674` 升至 `6,906` MiB（`3` GiB 以内最高实测档为并发 4 的 `2,238` MiB，并发 5–7 未测）。
- **并发 32 出现超时：** `9` 个请求触及 `180` 秒客户端超时，`server.log` 无内存分配失败，整机最低仍有 `29,011` MiB 空闲物理内存（剩余提交空间 `33,760` MiB）。无错下界为并发 `16`；按协议在首个失败档停止，并发 `64`、`128`、`256` 未运行。
- **骁龙对照（三题模式，2026 年 11 月 1 日）：** 骁龙 0.8B C `Q8_0` 实测 5 档（并发 1–8，4 槽或 8 槽），并发吞吐维持 `0.85`–`0.97` 请求/秒（顺序估算 `1.15` 请求/秒），工单中位耗时从 `624` ms 升至 `7,959` ms（4 槽）或 `5,619` ms（8 槽）。云机 x64 数据不能换算到骁龙。

### 结果 5：长历史工单在 8192 上下文下准确率下降并出现 7 条拒答

2026 年 11 月 1 日，160 条模拟长历史工单（`case_history` 长度 5,350–30,379 字符，每题平均 3,034–8,052 token，中位 4,869，每请求 3 题，由历史条款 H1/H2/H3 决定标签）在 x86-64 上使用 0.8B 第二轮 C `Q8_0` 与 `-c 8192`（4 槽）运行；两组对照分别去掉历史保留条款（`longshort`）和去掉历史与条款（`longplain`，训练格式）：

```text
long_test_support (160 records, -c 8192):
  refused: 7 records (2x HTTP 400 "request (... tokens) exceeds the available context size (8192 tokens)",
                      5x HTTP 500 "Context size has been exceeded")
  scored:  153 records / 459 questions -> 206/459 correct (44.9%)
           queue 26.1% (40/153), onsite_eligible 77.1% (118/153), urgency 31.4% (48/153)
           H1/H2 controls: 0/53 (0.0%); median latency 26,395 ms (p90 37,560 ms); peak WS 5,060 MiB; 146 KV purges
longshort control (160 records / 480 questions): 303/480 correct (63.1%), median 2,578 ms, peak WS 1,722 MiB
longplain control (160 records / 480 questions): 403/480 correct (84.0%), median 1,338 ms, peak WS 1,403 MiB
```

边界：最长成功请求合计输入 `24,155` token（三题均摊约 `8,052` token）。更大 `-c` 窗口、单题长输入、骁龙与 4B 长历史均未测试；本结果证明 0.8B C 在该组模拟长历史工单上准确率不足且在 `-c 8192` 下发生拒答，并未测出模型的绝对最大上下文。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 离线测试，70 项 `unittest`（第 1 步） | 本机，只用 CPU | 30 秒以内 | 无 Azure 费用 |
| 生成 Contoso 模拟数据：两个生成模型写客户原话，`gpt-5.4` 写长历史 | 兼容 OpenAI 接口的生成端点；运行机器和端点都未记录 | 未记录 | 不计价：记录了 token 数，没有记录 token 单价 |
| GPU 主机环境搭建，`remote_setup.sh`（第 3 步），2026 年 10 月 27 日 | Azure `Standard_NC40ads_H100_v5`，1 × H100 NVL（95,830 MiB） | 11 秒，环境此前已经存在；从零搭建没有计时 | 0.03 美元（Spain Central） |
| 公开 transfer-v4 基线，发布版 Kev-0.8B 与 Kev-4B，656 道题（第 3 步） | 同一台虚拟机 | 3 分 8 秒，其中两次评测分别用 85 秒和 103 秒 | 0.47 美元（Spain Central） |
| 第一轮训练：0.8B FT、0.8B FT-cf、4B FT、4B FT-cf（结果 1） | 同一台虚拟机 | 1,614 秒、698 秒、940 秒、1,207 秒，合计 74.3 分钟 | 4.07、1.76、2.37、3.04 美元，合计 11.24 美元（Spain Central） |
| 2026 年 10 月 27 日第一轮整段会话：环境、基线、两个尺寸两种配方、校准、评测、GGUF 转换和显存探测 | 同一台虚拟机 | 虚拟机用时 2 小时 53 分钟 | 26.16 美元（Spain Central） |
| 第二轮训练 0.8B 的 A、B、C 三组，2026 年 11 月 1 日（结果 1；C 即第 4 步） | Azure `Standard_NC40ads_H100_v5`，1 × H100 NVL | 855 秒、1,318 秒、1,362 秒 | 2.16、3.32、3.43 美元（Spain Central） |
| 第二轮 C 导出 GGUF（第 4 步） | 同一台虚拟机，只用 CPU | BF16 转换未记录；量化为 `Q8_0` 用 1.81 秒，为 `Q4_K_M` 用 2.45 秒 | 量化部分 0.01 美元（Spain Central） |
| 笔记本三题请求评测，11 个配置，2026 年 10 月 27 日（结果 3） | 骁龙 X Elite X1E80100 笔记本，CPU 与 Adreno GPU | 未记录 | 无 Azure 费用 |
| 本机试用，3 次请求（第 2 步），2026 年 10 月 28 日与 30 日 | 骁龙 X Elite 笔记本；一台 AMD EPYC 7763 的 Azure 虚拟机 | 笔记本每次 617–784 ms，虚拟机每次 1,633–1,823 ms | 笔记本无 Azure 费用；虚拟机不计价：规格未记录 |
| 笔记本上的第二轮 C：两次默认参数、精简参数和 5 档并发，2026 年 11 月 1 日（结果 3、4） | 骁龙 X Elite X1E80100 笔记本，CPU | 每次运行 254.5–393.7 秒 | 无 Azure 费用 |
| 骁龙单题评测，2,949 次请求，2026 年 11 月 3 日（第 5 步；结果 2） | 骁龙 X Elite X1E80100 笔记本，CPU，12 线程 | 1,787.3 秒（29.8 分钟），含每套测试集 2 次预热 | 无 Azure 费用 |
| x86-64 三题请求评测：FT-cf（两次运行和五档并发）与第二轮 C（两次默认参数、精简参数、`Q4_K_M`），2026 年 10 月 30 日至 11 月 1 日（结果 3） | Azure 虚拟机，AMD EPYC 7763，8 核 16 线程，64 GB；规格和区域未记录 | `run.json` 有记录的运行每次 348.6–463.9 秒；10 月 30 日的两次运行没有记录 | 不计价：虚拟机规格未记录 |
| x86-64 长历史测试，160 条工单和两组对照，2026 年 11 月 1 日（结果 5） | 配置描述相同的 Azure 虚拟机 | 带历史 4,413.7 秒（73.6 分钟）；两组对照 424.1 秒和 218.5 秒；更早一次 FT-cf 的 8k token 输入运行用了 1,773.3 秒 | 不计价：虚拟机规格未记录 |
| 单题接口验收，3 次请求，2026 年 11 月 2 日（结果 3） | 一台 x86-64 机器；规格未记录 | 每次 1.302、1.708、1.831 秒 | 不计价：机器规格未记录 |
| 云机 x86-64 并发，6 档，每档 384 次单题请求，2026 年 11 月 3 日（第 6 步；结果 4） | Azure `Standard_D16as_v5`，AMD EPYC 7763，16 个逻辑处理器；区域未记录 | 从第一档开始到最后一档结束共 41 分 45 秒 | 不计价：没有读取 `Standard_D16as_v5` 的目录价 |

数据来源：离线测试耗时取自 2026 年 12 月 8 日运行 `python -m unittest discover -s tests` 打印的 `Ran 70 tests in 28.571s`。token 数在 [data/contoso](data/contoso) 和 [data/pilot](data/pilot) 下的 `*.usage.json` 里。环境搭建和基线耗时取自 [setup.log](验证结果/公开基线复现_20261027-123403/logs/setup.log) 与 [public_baseline.log](验证结果/公开基线复现_20261027-123403/logs/public_baseline.log) 的 `SETUP_START`、`SETUP_DONE`、`BENCH_START`、`PUBLIC_BASELINE_DONE` 行；setup.log 里有卸载旧包的记录，说明环境此前已经存在。第一轮训练耗时是 [0.8B](验证结果/微调评测_20261027-220226/runs/0.8b) 与 [4B](验证结果/微调评测_20261027-220226/runs/4b) 状态文件里 `TRAIN_DONE`、`TRAIN_CF_DONE` 行的 `wall_s`。2 小时 53 分钟是第一轮报告第 4.1 节写明的虚拟机用时（[英文版](文档/Finetuning-and-On-Device-Validation-Report.md)、[中文版](文档/微调与端侧验证报告_20261027-130700.md)）；日志从 UTC 19:29:05 记到 22:03:37，之后才做 GGUF 转换。第二轮耗时是 [round2_summary.json](验证结果/第二轮微调评测_20261101-101948/summary/round2_summary.json) 里的 `training.*.wall_s`。量化耗时取自 [quantize-Q8_0.log](验证结果/第二轮微调评测_20261101-101948/gguf/0.8b-r2C/quantize-Q8_0.log) 和 [quantize-Q4_K_M.log](验证结果/第二轮微调评测_20261101-101948/gguf/0.8b-r2C/quantize-Q4_K_M.log) 的 `quantize time` 行；[convert.log](验证结果/第二轮微调评测_20261101-101948/gguf/0.8b-r2C/convert.log) 没有记录耗时。端侧各次运行的耗时是各自 `run.json` 里的 `wall_seconds_incl_warmup`；机器配置写在目录里的 `machine.json` 里，没有这个文件的目录看 `device_info.txt` 或 `run.json`：[骁龙，10 月 27 日](验证结果/端侧引擎_20261027-124700)（这批 `run.json` 没有记录耗时）、[x86-64 FT-cf](验证结果/端侧引擎_x64_20261030-234858)、[x86-64 并发](验证结果/端侧引擎_x64并发_20261031-013937)、[x86-64 第二轮 C](验证结果/端侧引擎_x64第二轮C_20261101-171344)、[x86-64 长历史](验证结果/端侧引擎_x64长输入真题_20261101-224312)、[x86-64 8k token 输入](验证结果/端侧引擎_x64长输入_20261101-101318)、[骁龙第二轮 C](验证结果/端侧引擎_骁龙第二轮C_20261101-203702)、[骁龙并发](验证结果/端侧引擎_骁龙并发第二轮C_20261101-225349)和[单题评测](验证结果/单题端侧评测_骁龙_20261103-111934/公开/r2c-kev-0.8b-Q8_0-cpu/run.json)。本机试用耗时是 [本机试用_20261028-201046](验证结果/本机试用_20261028-201046) 和 [本机试用_x64_20261030-135532](验证结果/本机试用_x64_20261030-135532/environment.public.json) 里的 `client_latency_ms`，单题接口验收耗时是 [单题接口验收_20261102-161257](验证结果/单题接口验收_20261102-161257) 里的 `latency_ms`。云机并发用时从 [云机单题并发容量_20261103-130933/公开](验证结果/云机单题并发容量_20261103-130933/公开) 下第一档 `result.json` 的 `started_utc` 算到最后一档的 `finished_utc`，同目录的 [machine.json](验证结果/云机单题并发容量_20261103-130933/公开/machine.json) 写明了虚拟机规格。价格取自 Azure Retail Prices API 的 Linux 按量付费目录价，读取日期为 2026 年 12 月 8 日：`Standard_NC40ads_H100_v5` 在 Spain Central 每小时 9.074 美元，Spain Central 是本项目自己查价时用的区域（2026 年 10 月 27 日为每小时 9.07 美元）。这些数字不含磁盘与存储、网络流量、各阶段之间的虚拟机空闲时间（2 小时 53 分钟那一行除外）、生成模型的 token 费用，也不含笔记本。

## 模型选择与结构

### 为什么选 Kev 0.8B 与 4B

Kev 采用 Apache-2.0 开放权重，支持带标签 JSONL 微调并可直接导出至 `llama.cpp`。下表中的作者评测数字来自 [Jared Palmer / Kev](https://github.com/jaredpalmer/kev/blob/2074cc44256200bb37540103fa4572901faa10f3/README.md)（提交 `2074cc44`），不是本项目的 Contoso 业务成绩；完整选型分析见 [docs/RESULTS_CN.md](docs/RESULTS_CN.md) 与 [文档/](文档/)。

<img src="images/kev-leaderboard.png" width="900" alt="未修改的 Jared Palmer / Kev 提交 2074cc44 官方原图：transfer-v4 开发集准确率为 Jev 85.7%、Kev-27B 85.1%、Kev-9B 82.0%、Kev-4B 81.7%、Kev-0.8B 64.8%，并按来源任务分列。">

图里展示的是作者公布的 transfer-v4 开发集准确率对比（未修改原图，来源 [jaredpalmer/kev](https://github.com/jaredpalmer/kev/blob/2074cc44256200bb37540103fa4572901faa10f3/README.md)，Apache-2.0，登记于 [images/provenance.json](images/provenance.json)）。

| 模型 | 基座标称参数规模 | transfer-v4 开发集准确率（作者评测） | 训练时 state 上限（token） | 验证过仍准的输入长度（token） | 权重与本项目范围 |
|---|---|---|---|---|---|
| Microsoft-Decision-1 | 9B（Qwen3.5-9B，微软后训练） | 未在此套件评测 | 未披露 | 产品承诺单次输入 32,768 | Microsoft Foundry 托管，Preview；本项目未测试 |
| Jev | 作者未披露 | 85.7% | 未披露 | 未披露 | TypeSafe 托管 API；本项目未测试 |
| Kev-27B | 27B | 85.1% | 32,768 | 65,536 | 开放权重；本项目未部署 |
| Kev-9B | 9B | 82.0% | 7,552 | 8,192 | 开放权重；本项目未部署 |
| Kev-4B | 4B | 81.7% | 7,552 | 8,192 | 开放权重；本项目微调并部署到端侧 |
| Kev-0.8B | 0.8B | 64.8% | 7,552 | 8,192 | 开放权重；本项目微调并部署到端侧 |

### 微调更新了哪些部件并打包进 GGUF

运行中的 `jaredpalmer/kev-0.8b@v1.0` 由**冻结的 Qwen3.5-0.8B-Base 主干**（`--base`、`--base_revision`）、**Kev 已训练的秩 16 LoRA 适配器**（`lora=16`、`full_ft=0`）和 **Kev 256 维指针头**（两个线性层分别读 `<decide>` 与各选项 `</opt>` 隐状态打分）组成。传入 `--init_from jaredpalmer/kev-0.8b@v1.0` 是在原有 LoRA 和指针头参数上继续微调（0.8B 可训练参数 `11.3M`，4B 为 `33.8M`），不叠加第二套适配器（见 [training_config.json](验证结果/第二轮微调评测_20261101-101948/runs/0.8b/r2-C/training_config.json) 与 [Kev `Checkpoint.warm_start()`](https://github.com/jaredpalmer/kev/blob/2074cc44256200bb37540103fa4572901faa10f3/kev/checkpoint.py)）。随后校准阶段冻结全部权重，在 `calib.jsonl` 上拟合单个温度标量 `T`（第二轮 C 为 `T = 2.83`）。GGUF 导出会把 LoRA 合并进主干，并将指针头、分词器与 `qwen35.decision.temperature.{choice,score,noul}` 一并打包进单个独立文件。

## 操作步骤

以下步骤用于运行离线校验、本机试用已有微调 GGUF，或在 H100 主机与笔记本上端到端复现训练、导出和评测。本机命令均从项目根目录 `Deep-Learning/AIPC-Decision-Model-Finetune` 执行。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本机 | 拉取代码并运行全部 70 项离线测试 | `git sparse-checkout`、`python -m unittest discover -s tests` | 测试 28 到 30 秒（[实测](docs/TESTING_CN.md#离线测试)） |
| 2 | 本机（Windows ARM64/x64） | 启动 `llama-server` 并发送一条 `/v1/systemone` 请求 | `llama-server.exe`、`python -B scripts\systemone_client.py --request ...` | 加载约 2.3–4.6 秒；单次请求骁龙 <1 秒、x64 1.6–1.8 秒 |
| 3 | Linux GPU 主机（1× H100 NVL） | 安装 Kev 提交 `2074cc44` 并复现公开 transfer-v4 基线 | `bash scripts/remote_setup.sh`、`bash scripts/remote_public_baseline.sh` | 基线 3 分 8 秒；从零搭建未计时 |
| 4 | 本机 → GPU 主机 | 上传数据、训练校准第二轮 C、导出并量化 GGUF | `scp`、`bash scripts/remote_round2.sh 0.8b C`、`bash scripts/remote_export_round2.sh 0.8b C` | 训练 22 分 42 秒（导出未记录） |
| 5 | 本机（骁龙 / x64） | 拉取校验后的 GGUF 并运行单题端侧评测 | `.\scripts\pull_gguf.ps1 -Size 0.8b-r2C -Only Q8_0`、`pwsh -File scripts\run_engine_eval.ps1 ...` | 骁龙全 4 套约 30 分钟 |
| 6 | 可选（Windows x64 / 本机） | 运行单题并发容量压测或本机浏览器试用页 | `python scripts\run_concurrency_capacity.py ...`、`python -B scripts\try_ui.py --start-server` | x64 6 档约 42 分钟；UI 交互式 |

前提条件：

- **离线测试（第 1 步）。** Python 3.11+（已在 Python 3.13 验证）；Markdown 表格校验可选安装 `pip install -r requirements-docs.txt`（`Pillow==12.3.0`、`markdown-it-py==4.2.0`），脚本失败路径测试需 Git Bash 与 PowerShell 7。
- **本机推理（第 2、5、6 步）。** Windows 11 ARM64（骁龙 X Elite）或 Windows x86-64、PowerShell 7、Python 3.11+，以及 [llama.cpp b11935](https://github.com/ggml-org/llama.cpp/releases/tag/b11935)：ARM64 下载 `llama-b11935-bin-win-cpu-arm64.zip`（SHA-256 `fe9db0136dd8f7e39240c90cd1c1107ff59a8ef27c5517472e9d2c4c0dc9511f`）解压至 `C:\Tools\llama.cpp\b11935-cpu\`，x64 下载 `llama-b11935-bin-win-cpu-x64.zip`（SHA-256 `d13e3d617a724eef10a533b18d1178b5292f7f1395965adf4e83b1ab4e9fc4b6`）。微调 GGUF（`Contoso-Kev-0.8B-FTcf-R2C-Q8_0.gguf`，775 MiB）由第 4 步生成。
- **GPU 训练主机（第 3–4 步）。** Ubuntu 24.04 与支持 `bf16` 的 NVIDIA GPU（实测 Azure `Standard_NC40ads_H100_v5`，1× H100 NVL，驱动 615.71.10，CUDA 12.8），`/mnt` 约 50 GB 可用空间，可访问 GitHub 与 Hugging Face，并配置免密 SSH（`$SSH_TARGET`、`$SSH_PORT`）。虚拟机释放前按小时计费，脚本不会自动关机或释放。

### 1. 获取代码并运行离线测试

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Deep-Learning/AIPC-Decision-Model-Finetune
cd Deep-Learning/AIPC-Decision-Model-Finetune

python -m unittest discover -s tests
```

预期输出（安装 `requirements-docs.txt` 并具备 Bash 和 PowerShell 7 时）：

```text
Ran 70 tests in <n>s

OK
```

### 2. 本机试用已有微调 GGUF

在第一个 PowerShell 7 终端启动 `llama-server`（按需替换 `$Engine` 与 `$Model` 路径）：

```powershell
$Engine = 'C:\Tools\llama.cpp\b11935-cpu\llama-server.exe'
$Model = 'C:\Tools\models\contoso-kev\Contoso-Kev-0.8B-FTcf-R2C-Q8_0.gguf'
if (-not (Test-Path -LiteralPath $Engine)) { throw 'llama-server not found' }
if (-not (Test-Path -LiteralPath $Model)) { throw 'fine-tuned GGUF not found' }
& $Engine -m $Model --alias contoso-kev-0.8b-r2c --host 127.0.0.1 --port 8080 `
    -c 8192 -b 2048 -ub 2048 -ngl 0 --cache-ram 0 --offline
```

在第二个 PowerShell 7 终端的项目根目录检查健康状态并发送一条无标签请求：

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8080/health
$Run = Join-Path '验证结果' ('本机试用_' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
python -B scripts\systemone_client.py --url http://127.0.0.1:8080/v1/systemone `
    --request data\contoso\examples\support.json --out "$Run\support-us"
```

预期服务日志标记与客户端输出结构（来自 2026 年 10 月 28 日与 2026 年 11 月 3 日实测）：

```text
init: decision model type: kev
load_model: initializing, n_slots = 4, n_ctx_slot = 8192, kv_unified = 'true'
# 客户端将结果写入 $Run\support-us\result.json，包含 captured_utc、url、input_sha256、request、client_latency_ms、response（usage.output_tokens = 0）
```

### 3. 在 GPU 主机搭建环境并复现公开基线

将 `scripts/` 上传至 Linux GPU 主机后，在 Bash 中执行：

```bash
bash scripts/remote_setup.sh
bash scripts/remote_public_baseline.sh
```

预期完成输出（来自 [scripts/remote_setup.sh](scripts/remote_setup.sh) 与 2026 年 10 月 27 日公开基线复现）：

```text
triton 3.7.1 fla 0.5.2
SETUP_DONE <timestamp> kev_commit=2074cc44256200bb37540103fa4572901faa10f3
# transfer-v4 dev (656 题): Kev-0.8B acc=0.6479, Kev-4B acc=0.8171
```

### 4. 上传数据、训练校准并导出第二轮 C

在项目根目录用 PowerShell 7 上传经过清单校验的 JSONL 数据：

```powershell
$files = @((Get-ChildItem -LiteralPath data\contoso\final -Filter *.jsonl).FullName) + (Resolve-Path -LiteralPath data\contoso\final\manifest.json).Path
ssh -n -p $SSH_PORT $SSH_TARGET "mkdir -p /mnt/aipc/data/contoso"
scp -P $SSH_PORT $files "${SSH_TARGET}:/mnt/aipc/data/contoso/"
ssh -n -p $SSH_PORT $SSH_TARGET "cd /mnt/aipc/data/contoso && sha256sum *.jsonl"
```

核对每个哈希与 [data/contoso/final/manifest.json](data/contoso/final/manifest.json) 一致后，在 GPU 主机执行第二轮 C 训练、校准、评测与导出（若主机尚无 `b0-*` 基线评测目录，先跑 `bash scripts/remote_pipeline_v2.sh 0.8b`；第一轮完整命令保留在 [docs/RESULTS_CN.md](docs/RESULTS_CN.md)）：

```bash
bash scripts/remote_round2.sh 0.8b C
bash scripts/remote_llama_prep.sh
bash scripts/remote_export_round2.sh 0.8b C
```

`~/remote-workspaces/aipc-decision/state/round2-0.8b-C.status` 与 `/mnt/aipc/gguf/0.8b-r2C/` 预期标记：

```text
TRAIN_DONE arm=C wall_s=<seconds> peak_gpu_mib=<mib> epochs=4 <timestamp>
CALIBRATED arm=C ...
ROUND2_DONE arm=C <timestamp>
# /mnt/aipc/gguf/0.8b-r2C/ 下生成 Contoso-Kev-0.8B-FTcf-R2C-Q8_0.gguf、metadata.txt、gguf.sha256
```

### 5. 拉取 GGUF 并运行本机单题评测

在项目根目录用 PowerShell 7 执行（先设置 `$SSH_TARGET` 与 `$SSH_PORT`，并确保 8118 端口空闲）：

```powershell
.\scripts\pull_gguf.ps1 -Size 0.8b-r2C -Only Q8_0 -SshTarget $SSH_TARGET -SshPort $SSH_PORT
$Run = Join-Path '验证结果' ('单题端侧评测_骁龙_' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
pwsh -NoProfile -ExecutionPolicy Bypass -File scripts\run_engine_eval.ps1 `
    -Model C:\Tools\models\contoso-kev\Contoso-Kev-0.8B-FTcf-R2C-Q8_0.gguf `
    -Label r2c-kev-0.8b-Q8_0-cpu -SingleQuestion -OutRoot $Run -Port 8118
```

预期完成输出（来自 [scripts/pull_gguf.ps1](scripts/pull_gguf.ps1) 与 [scripts/run_engine_eval.ps1](scripts/run_engine_eval.ps1)）：

```text
Contoso-Kev-0.8B-FTcf-R2C-Q8_0.gguf  sha256 <16-hex>  OK
__PULL_GGUF_DONE__ 0.8b-r2C
test_support: acc=<n> p50=<ms> ms p90=<ms> ms
__ENGINE_EVAL_DONE__ r2c-kev-0.8b-Q8_0-cpu
```

### 6. 可选：云机 x86-64 并发容量压测与本机浏览器试用

在 Windows x64 主机运行单题并发容量扫描，或启动本机浏览器表单页（`http://127.0.0.1:8090`，按 Ctrl+C 同时停止页面与服务）：

```powershell
python scripts\run_concurrency_capacity.py --engine C:\Tools\llama.cpp\b11935-cpu-x64\llama-server.exe `
    --model C:\Tools\models\contoso-kev\Contoso-Kev-0.8B-FTcf-R2C-Q8_0.gguf `
    --data data\contoso\final --out 验证结果\云机单题并发容量_新运行

python -B scripts\try_ui.py --start-server
```

### 某一步停下来时

| 看到的提示 | 怎么做 |
|---|---|
| `engine output already exists: <path>` 或 `FileExistsError` | 换一个新的带时间戳的 `-OutRoot` 或 `--out` 目录，脚本拒绝覆盖已有证据 |
| `port <Port> is still in use after 60 s` | 用 `Get-NetTCPConnection -LocalPort <Port> -State Listen` 查占用进程，停止之前手动启动的 `llama-server` 或更换 `-Port` |
| `llama-server exited with code <code>; see <log>` 或 `not healthy after 900 s` | 打开日志排查；确认 `b11935` 二进制包与 CPU 架构（ARM64/x64）一致且 GGUF 文件路径存在 |
| `The endpoint did not return an answer for every requested question` | 检查 `llama-server` 日志中是否有 `decision model type: kev`（需 `llama.cpp b11935` 与 Kev GGUF，不能用普通聊天模型） |
| `triton` 导入时在 `fla 0.5.2` 的 `"BT"` 键报错 | 直接调用 `/mnt/aipc/kev/.venv/bin/python`，禁止用 `uv run`（会把 `triton` 降回 3.4） |
| `MISSING_DATA <path>` 或 `MISSING_COMPARISON_INPUT` | 先上传完整 `data/contoso/final/*.jsonl`，并确认 `b0-*` 基线评测目录已存在后再运行 `remote_round2.sh` |
| `NOT_CALIBRATED`、`CONVERT_FAILED` 或 `QUANT_FAILED` | 查看对应 `.status`、`convert.log` 或 `quantize-*.log`；先完成校准再导出，不要交付未校准文件 |
| `pass -SshTarget user@host or set $env:AIPC_SSH_TARGET` | 显式传入 `-SshTarget` 与 `-SshPort`，或先设置环境变量 `AIPC_SSH_TARGET` 和 `AIPC_SSH_PORT` |
| `<n> GGUF file(s) failed the SHA-256 check` 或 `no gguf.sha256 for <Size>` | 先在 GPU 主机跑完第 4 步导出，再重跑 `scripts\pull_gguf.ps1` 重新拉取损坏分片 |
| `no PyTorch rows for <w> under <TorchPrefix>` 或 `parity comparison failed` | 单题评测保持默认 `-SingleQuestion`；仅在复现历史三题（`-SingleQuestion:$false`）时把 `-TorchPrefix` 指到含 `rows.json` 的目录 |
| `400 request (... tokens) exceeds the available context size (8192 tokens)` 或 `500 Context size has been exceeded` | 输入与选项总长度超过 `-c 8192` 单槽窗口；调用 0.8B 前先缩短或预抽取工单历史 |

<!-- REPORT:SOURCES
{
    "first_summary": "验证结果/微调评测_20261027-220226/summary/summary.json",
    "round2_summary": "验证结果/第二轮微调评测_20261101-101948/summary/round2_summary.json",
    "device_results": "验证结果/端侧引擎_20261027-124700",
    "round2_device_results": "验证结果/端侧引擎_骁龙第二轮C_20261101-203702",
    "single_question_results": "验证结果/单题端侧评测_骁龙_20261103-111934/公开",
    "cloud_capacity_results": "验证结果/云机单题并发容量_20261103-130933/公开"
}
-->
