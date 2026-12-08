# Azure 上的 Qwen3-VL-8B 商品打标：Decoder LoRA 微调、vLLM FP8 推理与 GPT-5.4 对比

[![模型](https://img.shields.io/badge/%E6%A8%A1%E5%9E%8B-Qwen3--VL--8B--Instruct%20%2B%20FP8-0078D4)](#目的)
[![硬件](https://img.shields.io/badge/%E7%A1%AC%E4%BB%B6-1x%20Azure%20H100%20NVL%2095%20GB-0078D4)](#实现效果)
[![实测日期](https://img.shields.io/badge/%E5%AE%9E%E6%B5%8B-2026%20%E5%B9%B4%205%20%E6%9C%88-0078D4)](#实现效果)
[![技术栈](https://img.shields.io/badge/%E6%8A%80%E6%9C%AF%E6%A0%88-vLLM%200.20.2%20%2B%20LLaMA--Factory-0078D4)](#操作步骤)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-16%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

时尚零售商品打标需要把商品图片和可选文本转成严格符合受控类目体系的 JSON 字段（主类目、细节标签、同图搭配服饰和置信度）。通用视觉语言模型排行榜不能预测 JSON 合规率或属性 F1；推理端点返回 HTTP 200，也可能根本没读入图片，或在量化后质量崩塌。2026 年 5 月 12 日至 19 日，在单台 Azure `NC40ads H100 v5` 虚拟机（1 × NVIDIA H100 NVL 95 GB）上，针对 **Qwen3-VL-8B-Instruct** 在公开 Fashionpedia 验证集上完成了端到端受控测试，回答五个问题：

1. 在 200 张 Fashionpedia 训练图（50 张验证图、无类目提示）上，Decoder 微调能把结构化打标质量在 Qwen3-VL-8B 基础模型上提高多少？放开视觉层或做全量文本微调能否超过 LoRA？
2. 微调完成后，LoRA 适配器应该合并进基础权重还是在 vLLM 中运行时挂载？延迟差距来自哪个推理阶段？
3. 在单张 H100 NVL 上，vLLM 和 SGLang 哪个更适合并发 VLM 推理？哪些 vLLM 参数真正提升吞吐？
4. 在 14 个 Qwen3-VL-8B 量化候选中，哪个压缩权重在 H100 上保住打标质量？为什么只看延迟会误判？
5. 在相同的 50 张 Fashionpedia 图片、严格 JSON 提示词和解析器下，本地微调的 Qwen3-VL-8B 与零样本 Azure OpenAI GPT-5.4 系列模型表现如何？

五个问题的答案在[实现效果](#实现效果)。五道上线质量门禁（Q0 到 Q4）和生产容量换算见[五道质量门禁与生产选型](#五道质量门禁与生产选型)。要在自己的 GPU 或 Azure OpenAI 端点复现，按[操作步骤](#操作步骤)执行。完整测试表格、消融记录与逐样本分析见 [docs/RESULTS_CN.md](docs/RESULTS_CN.md)，离线与在线检查范围见 [docs/TESTING_CN.md](docs/TESTING_CN.md)。

<img src="images/solution_architecture.png" width="900" alt="从左到右的参考架构流程。左侧输入为商品图片（Product Image）与标题描述及类目提示（Title / Description / Taxonomy Hint），进入 Prompt Builder（Schema + version），调用 Qwen3-VL 推理端点（Qwen3-VL Serving Endpoint）。输出经过 JSON 解析与 Schema 校验（JSON Parser / Schema Validation），进入业务指标与错题池（Metrics + Error Pool），驱动 LoRA 或 QLoRA 微调闭环回流至推理端点。">

图里画的是 schema 先行的完整链路：商品图片与文本进入 Prompt Builder 拼装，发往 Qwen3-VL OpenAI 兼容端点，输出经严格 JSON Schema 校验并计算分字段业务指标，错题进入 Error Pool 驱动下一轮 LoRA / QLoRA 微调。这是由 [`scripts/generate_public_assets.py`](scripts/generate_public_assets.py) 生成的原创架构图。

开始之前要知道四点：

- **测试日期与硬件：** 全部 GPU 实验于 2026 年 5 月 12 日至 19 日在单台 Azure `NC40ads H100 v5` 虚拟机（1 × NVIDIA H100 NVL 95 GB；Azure 区域为 Spain Central，量化锦标赛的 [`data/benchmark/quantization/phase2_tournament_summary.json`](data/benchmark/quantization/phase2_tournament_summary.json) 有记录）完成，软件版本为 vLLM `0.20.2`、SGLang `v0.5.9` 与 `v0.5.11`、`transformers 4.57.1`、`PEFT 0.19.1`、`bitsandbytes 0.43.3`、PyTorch `2.7+`、CUDA `13.0`。
- **数据集边界：** 质量指标均在 50 张公开 Fashionpedia 验证图上无类目提示测得（N = 50 时 1 张图翻动即 2 个百分点）。生产上线前必须在至少 1,000 张客户自有商品图上重跑验收（见 [VALIDATION_CHECKLIST.md](VALIDATION_CHECKLIST.md)）。
- **预览与版本边界：** Azure OpenAI 对比使用预览版 Responses API `2025-04-01-preview`（截至 2026 年 5 月 18 日）；SGLang Issue `#23271` 截至 2026 年 5 月 19 日仍未关闭，`#21512` 截至 SGLang `v0.5.12` 仍未实现多请求 VLM 并发；在 vLLM `0.20.2` 上，KV Cache FP8（`fp8_e5m2`）和 AutoRound 权重在 Qwen3-VL 上不可用，NVFP4 需要 Blackwell 硬件。
- **Git LFS 文件：** 仓内 35 个 `.json` 文件（包括 [`schemas/product_tag.schema.json`](schemas/product_tag.schema.json) 和 [`data/`](data/) 下的基准汇总）由 Git LFS 托管。运行 `scripts/validate_public_repo.py` 或 `scripts/smoke_openai_vlm.py` 前需先执行 `git lfs pull`；离线 `unittest` 同时兼容实体 JSON 与 LFS 指针。

## 实现效果

按工作的先后顺序，五个结果：

1. [Decoder 微调把 Detail F1 从 45.53% 提高到 78.11%](#结果-1decoder-微调把-detail-f1-从-4553-提高到-7811)：T1 decoder QLoRA 达到 67.99%，受控 5-epoch BF16 Full LoRA 达到 78.11%（JSON 合规率 100%）；放开视觉层（T3）停在 66.79%，同预算 5-epoch 全量文本微调为 77.05%，与 Full LoRA 处于同一区间。
2. [合并 LoRA 权重把 P50 延迟从 354 ms 降到 266 至 269 ms](#结果-2合并-lora-权重把-p50-延迟从-354-ms-降到-266-至-269-ms)：16 次稳态实测中，合并权重 P50 为 266–269 ms，运行时 LoRA 为 354 ms（运行时 LoRA 慢 31.6% 到 33.1%），质量无稳定方向性差异；88–89 ms 差距中约 95% 来自解码阶段（166.7 vs 125.6 tok/s）。
3. [vLLM 0.20.2 在 BF16 base64 并发下吞吐是 SGLang 0.5.11 的 3.6 倍](#结果-3vllm-0202-在-bf16-base64-并发下吞吐是-sglang-0511-的-36-倍)：并发 32（短输出）时，vLLM BF16 达 51.17 req/s、FP8 达 57.26 req/s，SGLang 仅 14.29 req/s；全长结构化打标并发 16 时，BF16 为 5.982 req/s（21,535 件/小时），FP8 为 4.711 req/s（16,960 件/小时）。
4. [14 个量化候选中官方 FP8 排第一，动态在线 FP8 质量崩塌](#结果-414-个量化候选中官方-fp8-排第一动态在线-fp8-质量崩塌)：Qwen 官方 FP8 细节标签 F1 为 49.2%、P50 为 284 ms（cyankiwi AWQ 4-bit 第二，49.1%、282 ms）；vLLM 动态 FP8 虽然 P50 只有 218 ms，但大类准确率跌到 2.0%，细节标签 F1 跌到 0.0%。
5. [受控微调后的 Qwen3-VL-8B 在细节标签 F1 上追平并超过零样本 GPT-5.4](#结果-5受控微调后的-qwen3-vl-8b-在细节标签-f1-上追平并超过零样本-gpt-54)：同一 50 张 Fashionpedia 验证图上，受控 BF16 Full LoRA（5 epoch）细节标签 F1 为 78.1%、本地 P50 为 318 ms，零样本 `gpt-5.4`（`effort=none`）为 72.9%、3364 ms，`gpt-5.4-mini`（`effort=low`）大类准确率最高达 80%（细节标签 F1 65.9%，P50 5094 ms）。

数据来源：全部 GPU 实测来自 2026 年 5 月 12 日至 19 日单台 Azure `NC40ads H100 v5` 虚拟机（1 × NVIDIA H100 NVL 95 GB；其中 5 月 13 日跑推理引擎与消融扫描，5 月 18 日跑受控微调与 GPT-5.4 对比，5 月 19 日跑合并权重与运行时 LoRA 对比），每组对比固定图片集、提示词、解码参数与解析器。完整方法、全量表格、逐样本输出和局限见 [docs/RESULTS_CN.md](docs/RESULTS_CN.md)；原始数据归档于 [`data/public_validation_summary.json`](data/public_validation_summary.json)、[`data/sample_analysis_examples.json`](data/sample_analysis_examples.json)、[`data/benchmark/`](data/benchmark/)、[`data/gpt-vs-qwen/`](data/gpt-vs-qwen/) 和 [`configs/`](configs/)。测试覆盖范围见 [docs/TESTING_CN.md](docs/TESTING_CN.md)。

### 结果 1：Decoder 微调把 Detail F1 从 45.53% 提高到 78.11%

<img src="images/fine_tuning_evidence.png" width="900" alt="微调实测对比图：T0 基础模型、T1 decoder QLoRA 与 T3 视觉加解码器在 50 张 Fashionpedia 验证图上的指标卡片、柱状对比、训练格式及样本前后对比">

| 微调阶段（50 张 Fashionpedia 验证图，无类目提示） | 训练图数 | Epochs | JSON | 大类准确率 | Detail F1 | Co-garment F1 | P50 / P95（ms） |
|---|---:|---:|---:|---:|---:|---:|---:|
| T0 基础模型（`Qwen3-VL-8B-Instruct`，未微调） | 0 | 0 | 100% | 64.0% | 45.53% | 38.39% | 852 / 1227 |
| T1 decoder QLoRA（初版，训练 109 s + 合并 226 s） | 200 | 1 | 100% | 64.0% | 67.99% | 60.14% | 885 / 4041 |
| T3 视觉层 + 解码器（解码器 + 末层视觉层） | 200 | 1 | 100% | 64.0% | 66.79% | 59.92% | 821 / 3785 |
| 受控 T1 QLoRA 重跑（2026 年 5 月 18 日） | 200 | 1 | 100% | 78.0% | 68.52% | 63.23% | 410 / 632 |
| 受控 BF16 Full LoRA（2026 年 5 月 18 日） | 200 | 1 | 100% | 74.0% | 70.73% | 60.37% | 313 / 468 |
| 受控文本全量微调（2026 年 5 月 18 日） | 200 | 1 | 100% | 72.0% | 75.21% | 67.03% | 311 / 455 |
| 受控文本全量微调（2026 年 5 月 18 日） | 200 | 5 | 100% | 76.0% | 77.05% | 73.72% | 315 / 445 |
| 受控 BF16 Full LoRA（2026 年 5 月 18 日） | 200 | 5 | 100% | 74.0% | 78.11% | 73.27% | 318 / 421 |

仅训练解码器投影层（`q_proj,k_proj,v_proj,o_proj,gate_proj,up_proj,down_proj`，`lora_rank=16`，`lora_alpha=32`）就拿到了主要收益，把模型已看到的视觉特征对齐到受控标签词表（细节标签准确率从 T0 的 43.04% 升至 T1 的 79.90%；真实样例前后对比见 [docs/RESULTS_CN.md §2.6](docs/RESULTS_CN.md#26-真实输入图片与分析样例)）。2026 年 5 月 18 日同预算 5-epoch 对比中，BF16 Full LoRA（78.11% Detail F1）与文本全量微调（77.05% Detail F1）相差 1.06 个百分点，落在 N = 50 单图波动范围内，不构成方法优劣定论。更早的混淆版 T2 / T3 Full LoRA（17.72% 与 0.80% Detail F1）源于训练标签生成路径变动，已作为失败模式记录保留在 [docs/RESULTS_CN.md §4.1](docs/RESULTS_CN.md#41-微调实验结果)。

### 结果 2：合并 LoRA 权重把 P50 延迟从 354 ms 降到 266 至 269 ms

2026 年 5 月 19 日，使用两个受控 Full LoRA 适配器（1 epoch 与 5 epoch）分别测试合并独立权重和 vLLM `--enable-lora` 运行时挂载，每组 5 轮（丢弃第 1 轮冷启动，共 16 个稳态数据点；`temperature=0` 下第 2–5 轮全部 50 张图的输出 JSON 逐字节一致）。

| 适配器与部署方式（2026 年 5 月 19 日，热启动第 2–5 轮） | Detail F1 | 非流式 P50（ms） | 流式 TTFT P50（ms） | 流式解码（tok/s） | 流式 E2E P50（ms） | 平均输出 token |
|---|---:|---:|---:|---:|---:|---:|
| Full LoRA 5e — 路线 A：合并权重 | 78.78% | 269 | 22 | 166.7 | 265.5 | 41.4 |
| Full LoRA 5e — 路线 B：运行时 LoRA | 77.13% | 354 | 27 | 125.6 | 354 | 41.7 |
| Full LoRA 1e — 路线 A：合并权重 | 70.40% | 266 | 22 | 166.4 | 265 | 41.9 |
| Full LoRA 1e — 路线 B：运行时 LoRA | 71.63% | 354 | 26 | 125.6 | 353 | 42.4 |

Detail F1 在两个适配器上方向相反（5e 上合并高 1.65 pp，1e 上运行时高 1.23 pp），属于 N = 50 噪声。延迟方面合并权重稳定领先（运行时 LoRA 的 P50 在 5e 上高 31.6%，在 1e 上高 33.1%）。流式拆解显示，TTFT 只差 4–5 ms（占 88–89 ms 总差距约 5%），解码阶段占 +84 ms（约 95%，-41 tok/s 即 -24.6%），原因是每个解码步都要在 36 层 × 7 个目标模块上执行额外低秩 `BA` 乘法。单适配器生产和量化部署应选合并权重，仅多租户热切换场景保留运行时 LoRA（详见 [docs/RESULTS_CN.md §4.4.1](docs/RESULTS_CN.md#441-merged-checkpoint-vs-runtime-lora-adapter-部署方式实测对比)）。

### 结果 3：vLLM 0.20.2 在 BF16 base64 并发下吞吐是 SGLang 0.5.11 的 3.6 倍

<img src="images/inference_evidence.png" width="900" alt="推理引擎实测对比图：vLLM BF16、vLLM FP8 与 SGLang 0.5.11 的 base64 并发吞吐曲线及 vLLM FP8 分辨率扫描表">

2026 年 5 月 13 日，先用短输出（约 33 token）base64 并发扫描隔离引擎吞吐，再在全长结构化打标负载（约 106–114 输出 token）上测量实际容量：

| 推理引擎与负载（2026 年 5 月 13 日，1 × H100 NVL） | 并发数 | 吞吐（req/s） | P50（ms） | P95（ms） | 产能（件/小时） |
|---|---:|---:|---:|---:|---:|
| vLLM 0.20.2 BF16 — 短输出 base64 扫描 | 32 | 51.17 | 545 | 565 | 184,212 |
| SGLang 0.5.11 BF16 — 短输出 base64 扫描 | 32 | 14.29 | 2208 | 2230 | 51,444 |
| vLLM 0.20.2 FP8 — 短输出 base64 扫描（峰值；C64 回落至 54.22） | 32 | 57.26 | 483 | 517 | 206,136 |
| vLLM 0.20.2 BF16 — 全长结构化打标（平均 114 输出 token） | 16 | 5.982 | 2326 | 2663 | 21,535 |
| vLLM 0.20.2 FP8 — 全长结构化打标（平均 113 输出 token） | 16 | 4.711 | 2892 | 3365 | 16,960 |

2026 年 5 月 13 日同批次测得的引擎问题与 vLLM 消融结论（详见 [docs/RESULTS_CN.md §5.2–§5.5](docs/RESULTS_CN.md#52-sglang-踩坑记录)）：

- **SGLang 瓶颈：** SGLang `v0.5.9` 静默忽略图片（全部数据已废弃）。升级到 `v0.5.11` 修复看图后，使用 `image_url` 仍触发同步下载阻塞（Issue `#23271`），C1–C64 吞吐卡在 5.7–7.0 tok/s（同期 vLLM 为 40.7–869.1 tok/s）；改用 base64 让 SGLang 提升 40 倍（C32 从 6.4 升至约 257 tok/s），但 req/s 仍落后 vLLM 3.6 倍。
- **短输出扫描与真实打标差异：** 短输出场景下 FP8 比 BF16 快 35%，但全长结构化打标场景下 BF16 反而更高（C16 为 5.982 vs 4.711 req/s）。生产容量规划必须以全长打标数据为准。
- **vLLM 关键开关：** 保持 CUDA Graph + `torch.compile` 开启比 `enforce-eager` 快 3.8 倍（C1：188.3 vs 50.0 tok/s）到 1.7 倍（C32：1875.1 vs 1083.6 tok/s）；Prefix caching 预热后吞吐提升 32%（4.04 升至 5.34 req/s，命中率 91.6%）；最长边 672 px 消耗 312 prompt token、C8 达 37.06 req/s；KV Cache FP8（`fp8_e5m2`）启动即崩溃。

### 结果 4：14 个量化候选中官方 FP8 排第一，动态在线 FP8 质量崩塌

<img src="images/quantization_evidence.png" width="900" alt="量化实测对比图：5 个候选的细节标签 F1 柱状图、锦标赛排名表、官方 FP8 优选结论以及动态在线 FP8 淘汰记录">

| 量化候选（共测 14 个，50 张 Fashionpedia 验证图） | 量化方式 | 大类准确率 | Detail F1 | Co-garment F1 | MAE | Within 50% | P50（ms） | 决策 |
|---|---|---:|---:|---:|---:|---:|---:|---|
| 1. Qwen 官方 FP8 | FP8 细粒度量化 | 64.0% | 49.2% | 38.5% | 498.9 | 65% | 284 | H100/H200 默认优选 |
| 2. cyankiwi AWQ 4-bit | AWQ W4 `group_size=32` | 64.0% | 49.1% | 35.0% | 600.9 | 58% | 282 | 最佳 INT4 备选 |
| 3. sitatech GPTQ Int4 | GPTQ Int4 | 66.0% | 46.8% | 35.7% | 614.1 | 60% | 318 | GPTQ 备选 |
| 4. BNB NF4 | BNB NF4 在线加载 | 66.0% | 47.6% | 34.7% | 636.0 | 58% | 445 | 适合训练省显存，推理偏慢 |
| 淘汰：vLLM 动态 FP8 | 在线 `--quantization fp8` | 2.0% | 0.0% | 10.0% | 2007.8 | 16% | 218 | 淘汰：未过 Q2 业务质量门 |

其余 9 个候选完整记录见 [docs/RESULTS_CN.md §6.2](docs/RESULTS_CN.md#62-全候选测试记录14-个候选3-个失败)：MLliu6 AWQ W4A16（`group_size=128`，Detail F1 43.8%）、cyankiwi AWQ 8-bit（质量反低于同作者 4-bit，说明校准数据质量高于位宽）、四版自建 AWQ（纯文本校准质量差，多模态校准需 500+ 样本），以及 3 个 Q0 启动失败项（Vishva AutoRound-AWQ、Vishva AutoRound-GPTQ 在 vLLM 报 HTTP 400，NVFP4-FP8 Dynamic 在 H100 上缺少原生 FP4 kernel）。

### 结果 5：受控微调后的 Qwen3-VL-8B 在细节标签 F1 上追平并超过零样本 GPT-5.4

2026 年 5 月 18 日，在相同的 50 张 Fashionpedia 验证图、严格 JSON 提示词和正则 JSON 解析器下，将 Azure OpenAI Responses API（`2025-04-01-preview`）零样本模型与本地自部署 Qwen3-VL-8B 各阶段权重横向对比（`scripts/bench_gpt_vs_qwen.py`）：

| 模型与配置（2026 年 5 月 18 日，50 张 Fashionpedia 图片） | 是否微调 | JSON | 大类准确率 | Detail F1 | Co-garment F1 | P50（ms） | 平均输出 token |
|---|---|---:|---:|---:|---:|---:|---:|
| Qwen3-VL-8B-FP8（T0 基础模型） | 否 | 100% | 64% | 45.5% | 38.4% | 852 | 48 |
| Qwen3-VL-8B-FP8（T1 QLoRA，200 图，1e） | 是 | 100% | 64% | 68.0% | 60.1% | 885 | 41 |
| Qwen3-VL-8B（受控 T1 QLoRA 重跑，1e） | 是 | 100% | 78% | 68.5% | 63.2% | 410 | 42 |
| Qwen3-VL-8B（受控文本全量微调，5e） | 是 | 100% | 76% | 77.1% | 73.7% | 315 | 42 |
| Qwen3-VL-8B（受控 BF16 Full LoRA，5e） | 是 | 100% | 74% | 78.1% | 73.3% | 318 | 42 |
| `gpt-5.4`（`effort=none`） | 否 | 100% | 72% | 72.9% | 67.1% | 3364 | 36 |
| `gpt-5.4-mini`（`effort=low`） | 否 | 100% | 80% | 65.9% | 58.0% | 5094 | 92 |
| `gpt-5.4-nano`（`effort=low`） | 否 | 100% | 58% | 64.8% | 27.6% | 4257 | 136 |

口径边界：GPT-5.4 系列为零样本且经过 Azure OpenAI 公网调用，Qwen3-VL 为本地 H100 vLLM 延迟且在 Fashionpedia 上做过微调；两者 P50 差距代表部署架构权衡，而非推理引擎基准。逐样本输出（含 [`data/gpt-vs-qwen/`](data/gpt-vs-qwen/) 下 25 条原始预测）及完整 `effort=none/low` 扫描见 [docs/RESULTS_CN.md §11](docs/RESULTS_CN.md#11-跨模型对比qwen3-vl-vs-azure-openai-gpt-5)。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 离线测试，共 16 项（步骤 1） | 本机，只用 Python 标准库 | 不到 1 秒，2026 年 12 月 8 日实测 | 不产生 Azure 费用 |
| 在 vLLM 中加载 FP8 模型（步骤 2） | 1 × H100 NVL 95 GB，Azure Standard_NC40ads_H100_v5 | 启动日志记录 18.3 s；其余启动步骤未记录 | 0.05 美元 |
| 生成 Fashionpedia JSON，200 张训练图和 50 张验证图（步骤 3） | 未记录 | 未记录 | 未计价：未记录运行机器 |
| T1 decoder QLoRA 初版：训练并合并适配器（步骤 3） | 1 × H100 NVL 95 GB，Azure Standard_NC40ads_H100_v5 | 训练 109 s + 合并 226 s | 0.84 美元（0.27 + 0.57） |
| 受控文本全量微调，5 epoch，125 个优化步（2026 年 5 月 18 日） | 1 × H100 NVL 95 GB，Azure Standard_NC40ads_H100_v5 | 训练 502.4 s | 1.27 美元 |
| 其他训练：T3 视觉层 + 解码器、受控 T1 QLoRA 重跑、受控 BF16 Full LoRA 1 epoch 与 5 epoch、受控文本全量微调 1 epoch、混淆版 T2 与 T3 | 1 × H100 NVL 95 GB，Azure Standard_NC40ads_H100_v5 | 未记录 | 每小时 9.074 美元（Spain Central） |
| 推理引擎压测，2026 年 5 月 13 日共 15 组（结果 3） | 1 × H100 NVL 95 GB，Azure Standard_NC40ads_H100_v5 | 请求耗时合计 24.4 分钟 | 3.69 美元 |
| 结构化打标压测，BF16 与 FP8，并发 1 到 16（结果 3） | 1 × H100 NVL 95 GB，Azure Standard_NC40ads_H100_v5 | 请求耗时合计 55.1 s：BF16 22.3 s，FP8 32.8 s | 0.14 美元 |
| 在 50 张验证图上给各个权重打分，以及 2026 年 5 月 19 日的合并权重与运行时 LoRA 对比（结果 1、2、5） | 1 × H100 NVL 95 GB，Azure Standard_NC40ads_H100_v5 | 未记录；文件只记录了每个请求的延迟 | 每小时 9.074 美元（Spain Central） |
| 量化锦标赛，14 个候选，2026 年 5 月 16 日（结果 4） | 1 × H100 NVL 95 GB，Azure Standard_NC40ads_H100_v5，Spain Central | 未记录；5 次 Q0 冒烟请求各用 0.4 到 1.6 s | 每小时 9.074 美元 |
| Azure OpenAI `gpt-5.4`、`gpt-5.4-mini`、`gpt-5.4-nano` 和 `gpt-5-mini`，每个模型和配置 50 张图（步骤 5，结果 5） | Azure OpenAI Responses API `2025-04-01-preview`；未记录区域和部署类型 | 未记录 | 按 Azure OpenAI token 计费；仓库未记录 token 单价 |

数据来源：训练和合并耗时取自 [`data/public_validation_summary.json`](data/public_validation_summary.json) 的 `train_seconds` 与 `merge_seconds`，以及 [`data/gpt-vs-qwen/qwen_controlled_full_finetune_text_5e_20260518.json`](data/gpt-vs-qwen/qwen_controlled_full_finetune_text_5e_20260518.json) 的 `train_runtime_seconds`；模型加载耗时取自 [docs/RESULTS_CN.md §5.6](docs/RESULTS_CN.md#benchmark-怎么跑的) 里的 vLLM 启动日志；压测耗时是 [`data/benchmark/engine/`](data/benchmark/engine/) 下 15 个文件的 `wall_time_s` 之和，以及 [`data/benchmark/structured_tagging/`](data/benchmark/structured_tagging/) 里 `elapsed_s` 之和；Q0 请求耗时取自 [`data/benchmark/quantization/q0_smoke_summary.json`](data/benchmark/quantization/q0_smoke_summary.json) 的 `latency_ms`。虚拟机规格和区域 Spain Central 记录在 [`data/benchmark/quantization/phase2_tournament_summary.json`](data/benchmark/quantization/phase2_tournament_summary.json) 中，对应 2026 年 5 月 16 日的量化锦标赛；其他文件都没有写区域，本页写明全部 GPU 实验在同一台虚拟机上完成，所以所有价格都按 Spain Central 计算。价格是 Azure Retail Prices API 的目录价，Linux 按需付费，2026 年 12 月 8 日读取：Standard_NC40ads_H100_v5 在 Spain Central 每小时 9.074 美元。15 组推理引擎压测在 2026 年 5 月 13 日 UTC 05:33 到 10:48 之间先后启动；各组之间的时间（重启服务、加载模型、空闲）没有记录，也没有计价。以上数字不含存储、网络、模型和数据集下载、空闲时间和 Azure OpenAI token 费用。离线测试用 Python 3.13.17 在一台 Windows 虚拟机上计时两次：`unittest` 报告 16 项测试分别用时 0.183 s 和 0.192 s。

## 五道质量门禁与生产选型

<img src="images/quality_gates.png" width="900" alt="VLM 商品打标上线前五道检查 Q0 到 Q4：图片输入检查、JSON 格式检查、业务质量检查、服务能力检查和改动后不退步">

不能只凭 HTTP 200 或低 P50 延迟放行 VLM 服务。上线前按顺序通过五道门禁：`Q0` 看图冒烟 -> `Q1` [`schemas/product_tag.schema.json`](schemas/product_tag.schema.json) 格式校验 -> `Q2` 业务字段指标 -> `Q3` 并发服务 SLA -> `Q4` 难例回归防退步（完整清单见 [VALIDATION_CHECKLIST.md](VALIDATION_CHECKLIST.md)）。基于 2026 年 5 月 12 日至 19 日实测的 H100 推荐基线：

| 生产配置项 | 推荐值 | 实测依据 |
|---|---|---|
| 基础或合并权重 | `Qwen/Qwen3-VL-8B-Instruct-FP8`（零样本）或合并后的 BF16 Full LoRA | 官方 FP8 规避动态 FP8 质量崩塌；合并 LoRA 让 P50 降低约 32% |
| 推理引擎 | vLLM `>= 0.20.2` 并加 `--trust-remote-code` | 默认启用 CUDA Graph 与 Prefix caching |
| 解码参数 | `temperature=0.0`、`max_tokens=512`、`max_model_len=4096–8192` | 保证确定性 JSON 输出并节省 KV cache 显存 |
| 图片传输与尺寸 | Base64 编码，最长边缩放到 448–672 px | 消除 URL 下载串行阻塞；672 px 兼顾 312 prompt token 与细节识别 |
| 容量估算公式 | `products/hour = measured_req_per_s * 3600 * accepted_rate` | 按全长结构化打标吞吐（16,960–21,535 件/小时）估算，不套用短输出压测 |

Azure GPU 选型、多卡横向扩展和开源致谢见 [docs/RESULTS_CN.md §9](docs/RESULTS_CN.md#9-azure-部署说明) 与 [ATTRIBUTION.md](ATTRIBUTION.md)。

## 操作步骤

以下步骤先在本机运行离线测试，再在单卡 Azure GPU 虚拟机上复现 Q0 冒烟、微调、推理压测与 Azure OpenAI 对比。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本机 | 拉取项目并运行 16 项离线单元测试 | `git clone`、`python -m unittest discover -s tests` | 未记录 |
| 2 | GPU 虚拟机（1 × H100 / A100） | 启动 vLLM 并执行 Q0 看图冒烟测试 | `docker run ... vllm/vllm-openai:latest`、`python scripts/smoke_openai_vlm.py` | 模型加载 18.3 s；冒烟未记录 |
| 3 | GPU 虚拟机（LLaMA-Factory） | 生成 Fashionpedia JSON、训练 T1 QLoRA 并合并权重 | `prepare_fashionpedia_v2_dataset.py`、`llamafactory-cli train`、`llamafactory-cli export` | 训练 109 s + 合并 226 s（T1 5 步） |
| 4 | GPU 虚拟机 | 运行并发压测并计算 v2 字段评估指标 | `run_openai_vlm_bench.py`、`batch_infer_openai_compatible.py`、`evaluate_predictions_v2.py` | 未记录 |
| 5 | 本机或虚拟机（可选） | 将 Azure OpenAI GPT-5.4 部署与 Qwen 预测横向对比 | `python scripts/bench_gpt_vs_qwen.py` | 未记录 |

前置条件：

- **硬件（步骤 2–4）：** 1 × NVIDIA H100 NVL 95 GB（实测于 Azure `NC40ads H100 v5`）或 A100 80 GB GPU，安装 Docker 与 NVIDIA Container Toolkit。步骤 1 只需要 Python。
- **Git LFS（步骤 2–4 及 `validate_public_repo.py`）：** 安装 Git LFS 并执行 `git lfs pull`，将 35 个 `.json` 文件从 128–131 字节指针还原为实体 JSON。
- **Python 依赖：** 实测于 Python 3.10+（离线测试仅依赖标准库）。`pip install -r requirements.txt` 安装 `httpx>=0.27.0`、`pillow>=10.4.0`、`jsonschema>=4.23.0`；其他脚本另需 `openai`（`batch_infer_openai_compatible.py`）、`requests`（`bench_gpt_vs_qwen.py`）、`datasets`（`prepare_fashionpedia_v2_dataset.py`）、`torch` 与 `transformers`（`probe_qwenvl_modules.py`），步骤 3 还需 `llamafactory-cli`。
- **Azure OpenAI（仅步骤 5）：** 支持 Responses API `2025-04-01-preview` 的 Azure OpenAI 端点，并已部署 `--models` 指定模型（配置 `AOAI_ENDPOINT` 与 `AOAI_KEY`）。

### 1. 获取代码并运行离线测试

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Deep-Learning/Qwen3-VL-Product-Tagging-on-Azure
cd Deep-Learning/Qwen3-VL-Product-Tagging-on-Azure

python -m unittest discover -s tests -v
```

离线测试无需 GPU、网络或 Git LFS 拉取，运行结束后输出：

```text
Ran 16 tests in <n>s

OK
```

如已安装 Git LFS 及 `requirements.txt` 依赖，可拉取实体 JSON 并运行公开仓库资产校验：

```bash
git lfs pull
pip install -r requirements.txt
python scripts/validate_public_repo.py
```

预期输出：

```text
PUBLIC_REPO_VALIDATION_PASS
```

### 2. 启动 vLLM 并运行 Q0 看图冒烟测试

启动预校准 FP8 权重的 OpenAI 兼容 vLLM 服务（如需 BF16，去掉 `-FP8` 并加 `--dtype bfloat16`；脚本模板见 [`configs/vllm_qwen3vl.example.sh`](configs/vllm_qwen3vl.example.sh)）：

```bash
docker run --gpus all --rm -p 8000:8000 \
  vllm/vllm-openai:latest \
  --model Qwen/Qwen3-VL-8B-Instruct-FP8 \
  --max-model-len 8192 \
  --trust-remote-code
```

2026 年 5 月 13 日 H100 实测关键启动日志：

```text
INFO:     Loading model Qwen/Qwen3-VL-8B-Instruct-FP8 ...
INFO:     Model loaded in 18.3s
INFO:     Using FlashAttention-3 backend (H100)
INFO:     CUDA graphs compiled for batch sizes: [1, 2, 4, 8, 16, 32]
INFO:     Prefix caching: enabled
INFO:     max_model_len: 8192
INFO:     Uvicorn running on http://0.0.0.0:8000
```

执行 Q0 看图冒烟检查（需先通过 `git lfs pull` 还原 `schemas/product_tag.schema.json`）：

```bash
python scripts/smoke_openai_vlm.py \
  --base-url http://localhost:8000/v1 \
  --model Qwen/Qwen3-VL-8B-Instruct-FP8 \
  --image data/sample_images/synthetic_jacket.png
```

预期输出：

```text
SMOKE_PASS
{
  "category": "jacket",
  ...
}
```

如需在不依赖 `jsonschema` 的情况下记录量化候选 Q0 结果，使用 `scripts/q0_openai_vlm_smoke.py`：

```bash
python scripts/q0_openai_vlm_smoke.py \
  --base-url http://localhost:8000/v1 \
  --model Qwen/Qwen3-VL-8B-Instruct-FP8 \
  --image data/sample_images/fashionpedia_val_00000.jpg \
  --label official_fp8 \
  --output reports/official_fp8_smoke.json
```

### 3. 准备 Fashionpedia 数据、微调并合并权重

流式拉取 Hugging Face 上的 `detection-datasets/fashionpedia` 并生成 200 训练 / 50 验证的 v2 对话格式 JSON：

```bash
python scripts/prepare_fashionpedia_v2_dataset.py \
  --train-size 200 \
  --val-size 50 \
  --image-root ./data/fashionpedia_v2/images \
  --out-dir ./data/fashionpedia_v2
```

在 [`configs/dataset_info_fashionpedia.json`](configs/dataset_info_fashionpedia.json) 中指向生成的 JSON 后，使用 [`configs/qwen3vl_t1_qlora_fashionpedia.yaml`](configs/qwen3vl_t1_qlora_fashionpedia.yaml) 训练 T1 decoder QLoRA（或使用 [`configs/qwen3vl_controlled_full_lora_5e_fashionpedia.yaml`](configs/qwen3vl_controlled_full_lora_5e_fashionpedia.yaml) 跑受控 BF16 Full LoRA）：

```bash
llamafactory-cli train configs/qwen3vl_t1_qlora_fashionpedia.yaml
```

H100 5 步 T1 实测训练日志摘要：

```text
[INFO] trainable params: 20,971,520 || all params: 8,309,755,904 || trainable%: 0.2524
  Num examples = 200
  Total optimization steps = 5
{'loss': 1.6438, 'grad_norm': 2.13, 'learning_rate': 1e-04, 'epoch': 0.20}  Step 1/5
{'loss': 0.3912, 'grad_norm': 1.21, 'learning_rate': 9.55e-06, 'epoch': 1.00}  Step 5/5
[INFO] Training completed. Total time: 109s
```

生产推理前先将 LoRA 适配器合并为独立权重（H100 实测约 226 s）：

```bash
llamafactory-cli export \
  --model_name_or_path Qwen/Qwen3-VL-8B-Instruct \
  --adapter_name_or_path ./output/qwen3vl_t1_qlora \
  --template qwen2_vl \
  --export_dir ./merged_model/qwen3vl_t1 \
  --export_size 2
```

预期输出：

```text
Model saved to ./merged_model/qwen3vl_t1
```

### 4. 压测推理吞吐并评估业务字段

用 `scripts/run_openai_vlm_bench.py` 测量引擎并发吞吐（将 base64 data URI 写入 `--image-url-file` 以复现 2026 年 5 月 13 日的 base64 扫描；实时监控 GPU 可运行 `bash scripts/monitor_vllm.sh --once`）：

```bash
python scripts/run_openai_vlm_bench.py \
  --endpoint http://localhost:8000 \
  --model Qwen/Qwen3-VL-8B-Instruct-FP8 \
  --image-url-file ./image_b64.txt \
  --concurrency 1 2 4 8 16 32 \
  --requests 32 \
  --label vllm-fp8 \
  --output reports/vllm_fp8_bench.json
```

执行全长结构化打标并发压测、批量推理，并用 `scripts/evaluate_predictions_v2.py` 计算业务字段指标：

```bash
python scripts/benchmark_concurrency.py \
  --val-json ./data/fashionpedia_v2/fashionpedia_v2_val.json \
  --base-url http://localhost:8000/v1 \
  --model Qwen/Qwen3-VL-8B-Instruct-FP8 \
  --concurrencies 1,2,4,8,16 \
  --output reports/structured_concurrency.json

python scripts/batch_infer_openai_compatible.py \
  --base-url http://localhost:8000/v1 \
  --model Qwen/Qwen3-VL-8B-Instruct-FP8 \
  --input ./data/sample_products.jsonl \
  --output reports/predictions.jsonl \
  --max-tokens 512 \
  --temperature 0

python scripts/evaluate_predictions_v2.py \
  --val-json ./data/fashionpedia_v2/fashionpedia_v2_val.json \
  --predictions reports/predictions.jsonl \
  --output reports/eval_v2.json
```

`scripts/evaluate_predictions_v2.py` 的标准输出为 JSON 汇总，包含 `schema_validity`、`category_accuracy`、`detail_tags_f1`、`co_garments_f1`、`latency_p50_ms` 和 `latency_p95_ms`。

### 5. 对比 Azure OpenAI GPT-5.4（可选）

```bash
export AOAI_ENDPOINT="https://<your-aoai>.openai.azure.com/openai"
export AOAI_KEY="<your-key>"

python scripts/bench_gpt_vs_qwen.py \
  --images-dir ./data/fashionpedia_v2/images \
  --val-json ./data/fashionpedia_v2/fashionpedia_v2_val.json \
  --endpoint "$AOAI_ENDPOINT" \
  --api-key "$AOAI_KEY" \
  --models gpt-5.4 gpt-5-mini \
  --max-images 50 \
  --out-dir ./bench_out \
  --qwen-predictions ./qwen_t1_predictions.jsonl
```

预期输出以 `=== Summary written to ./bench_out/summary.json ===` 及各模型 JSON 指标汇总结尾。

### 某一步停下来时

| 你看到 | 怎么做 |
|---|---|
| 读取 `schemas/product_tag.schema.json` 报 `json.decoder.JSONDecodeError`（文件内容为 `version https://git-lfs.github.com/spec/v1`） | 运行 `git lfs pull` 拉取全部 35 个 Git LFS `.json` 实体文件 |
| `scripts/validate_public_repo.py` 报 `VALIDATION_FAILED: ...` | 按 `VALIDATION_FAILED:` 后的提示排查，确认已执行 `git lfs pull` 且未引入断链或敏感词 |
| `Image not found: <path>` 或 `Response did not contain a JSON object` | 检查 `--image` 路径是否存在，并确认提示词要求仅输出 JSON 且 `max_tokens >= 512` |
| `SCHEMA_ERROR <path>: <message>`（退出码 2） | 模型输出未通过 `schemas/product_tag.schema.json`，按打印字段排查并检查是否被 `max_tokens` 截断 |
| `IMAGE_OBSERVED_WARNING: parsed JSON did not mention expected visible product terms`（退出码 3） | 端点仅按文本作答而未读入图片；确认 vLLM 已加 `--trust-remote-code`，SGLang 需升级到 `v0.5.9` 以上 |
| vLLM 启动日志出现 `enforce-eager mode` | 去掉 `--enforce-eager` 并确认 CUDA Graph 编译完成，eager 模式会慢 1.7–3.8 倍 |
| vLLM 加 `--enable-lora` 启动时报 `no matching PunicaWrapper ... visual.blocks` | 仅做 decoder LoRA（`q_proj` 到 `down_proj`）时该告警无害；确认 `--max-lora-rank` 与适配器 rank（16）一致 |
| `ERROR: Model architecture AutoRoundQwen3VLForConditionalGeneration is not supported.` | vLLM `0.20.2` 不支持 AutoRound 权重，改用 `Qwen/Qwen3-VL-8B-Instruct-FP8` 或 AWQ 4-bit |
| 动态在线 FP8（`--quantization fp8`）返回 HTTP 200 但标签全错（大类准确率 2%、Detail F1 0%） | 去掉 `--quantization fp8`，改加载预校准权重 `Qwen/Qwen3-VL-8B-Instruct-FP8` |
| Docker 运行报 `CUDA_ERROR_MAP_FAILED` | 在 `docker run` 中增加 `--shm-size=16g` |
| `--endpoint and --api-key are required (or set AOAI_ENDPOINT / AOAI_KEY)` | 先导出 `AOAI_ENDPOINT` 与 `AOAI_KEY`，或通过 `--endpoint` 与 `--api-key` 显式传参 |
| `Gold rows (<n>) and prediction rows (<m>) differ.` | 对齐 `--gold` 与 `--predictions` JSONL 的行数后再运行 `scripts/evaluate_tagging.py` |
| `scripts/monitor_vllm.sh` 报 `Unknown argument: <arg>` | 只支持 `--once`、`--refresh <sec>`、`--container <name>` 和 `--endpoint <url>` 参数 |
