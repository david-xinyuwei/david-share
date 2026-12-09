# Microsoft AI Foundry Custom Code Training：Hello World、SFT 与 GRPO

[![Foundry Preview](https://img.shields.io/badge/Microsoft%20Foundry-Preview-0067b8)](#目的)
[![CI](https://github.com/david-xinyuwei/david-share/actions/workflows/ai-foundry-custom-code-training-ci.yml/badge.svg)](https://github.com/david-xinyuwei/david-share/actions/workflows/ai-foundry-custom-code-training-ci.yml)
[![verl](https://img.shields.io/badge/verl-0.7.1-blue)](#实现效果)
[![GPU](https://img.shields.io/badge/GPU-4%C3%97A100%2080GB%20PCIe-green)](#结果-2单个-nc96ads-a100-节点需要-96-个-azure-ml-dedicated-vcpu)
[![Offline tests](https://img.shields.io/badge/offline%20tests-8%20unittest%20%2B%2090%20pytest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 (Xinyu Wei) · [English](README.md)

## 目的

Custom Code Training 是 Microsoft Foundry 面向标准托管 fine-tuning 之外的代码驱动训练路径：训练脚本、数据集和容器镜像由用户提供，托管 GPU compute、作业编排、Ray 分布式、可观测性与版本化模型产出由平台负责。本仓库在 2026 年 8 月 11–12 日分三层实测了这条路径——`hello-world`、`Qwen/Qwen3-14B` LoRA SFT，以及在单个 4×A100 80GB PCIe 节点上完整跑通的 14 步 VERL GRPO——同时整合了 2026 年 12 月 7 日并入的 Build 2026 Agent Post-Training 专题章节（[`Foundry-Agent-Post-Training-Deep-Dive/`](Foundry-Agent-Post-Training-Deep-Dive/)）。全文回答 6 个问题：

1. Microsoft Foundry Custom Code Training 在 portal workbench、作业契约和三条 SDK 路径（`hello-world`、`quickstart-sft`、`rft-with-verl`）上分别提供什么能力？
2. 在 Foundry Compute 上提交训练节点前，需要哪些 full-node GPU SKU 与 Azure Machine Learning VM-family quota？
3. `Qwen/Qwen3-14B` 能否在单个 4×A100 80GB PCIe 节点上带着实时 vLLM rollout 跑完全部 14 步 GRPO，单步耗时与验证分数是多少？
4. 哪些容器镜像、包版本固定、源码补丁和运行时覆盖解决了该 PCIe A100 拓扑进入训练循环前的 9 类兼容性失败？
5. 离线预检、隔离运行快照与测试套件能否在无 Azure 凭据时做到 fail-closed 可复现校验？
6. 并入的 Build 2026 章节如何梳理 Foundry 三层 Agent Post-Training 体系（蒸馏/SFT、RFT 与 Low-Level Training API）？

实测结论见 [实现效果](#实现效果)，单节点显存与互连设计见 [架构、显存预算与互连](#架构显存预算与互连)，完整复现流程见 [操作步骤](#操作步骤)。延伸文档覆盖 [方法与证据链路](docs/method-and-lineage_CN.md)、[复现步骤详解](docs/reproduction_CN.md)、[兼容性排障指南](docs/troubleshooting_CN.md)、[自动化测试说明](docs/TESTING_CN.md)、并入的 [Build 2026 Agent Post-Training 深度拆解](Foundry-Agent-Post-Training-Deep-Dive/)、受访问控制的 [产品源码仓库](https://github.com/microsoft-foundry/custom-code-training) 以及 [MIT 许可证](LICENSE)。

<img src="images/portal-code-workbench-overview.png" width="900" alt="Microsoft Foundry portal Train 页面（Preview）Code workbench 页签截图：Workbenches 子页签为空，提供 Create quickstart workbench 和 Create empty workbench 两个按钮，下方是 VERL 和 SLIME 两张强化学习模板卡片以及 Browse all templates；另外两个页签是 Training 和 Managed compute clusters。">

图示说明：作者截取的 Microsoft Foundry **Train → Code workbench** 界面，把常驻 workbench、可复用模板（`Quickstart`、`VERL`、`SLIME`）和托管计算集群集中在同一入口。Workbenches 页签是开发与运行自定义训练代码的起点。

开始之前要知道 4 点：截至 2026 年 8 月，Microsoft Foundry Custom Code Training 处于 Preview 阶段；2026 年 8 月 11–12 日在 `polandcentral` 测得的 `Qwen/Qwen3-14B` 结果属于单套 4×A100 PCIe 配置的验证记录，不构成跨 SKU 性能对比或模型收敛证明；执行 `plan`、`validate` 或 `submit` 需要拥有受控预览仓库 `microsoft-foundry/custom-code-training`（commit `018d095f508280efce9e79c4b19fc941d7361b30`）的授权 GitHub 身份；并入章节 [`Foundry-Agent-Post-Training-Deep-Dive/`](Foundry-Agent-Post-Training-Deep-Dive/) 保留其 Build 2026 原始日期、幻灯片与公开数字，与 2026 年 8 月的单节点实测边界分开。

### 平台提供什么，用户负责什么

| 平台提供 | 你提供 |
|---|---|
| 托管 GPU 集群，作为 Foundry 资源创建和释放 | 容器镜像，含你的框架和 CUDA build |
| 作业提交、排队、重试、状态 | 入口脚本及其命令行 |
| **Ray** 分布式，节点内不需要自己搭 | 训练代码、数据集、reward function |
| 输入只读挂载，输出自动收集并版本化 | 模型权重，注册成 Foundry dataset |
| 每个作业的代码、日志、指标、模型都能在 portal 里翻 | 镜像里没有、而你的框架需要的一切 |

这笔交换是明确的：训练循环完全归你控制，镜像里的每一个依赖也完全归你负责。这个 repo 的大部分篇幅花在后半句上。

### 本仓库验证的范围

| 产品能力 | 验证内容 | 证据 |
|---|---|---|
| 托管 compute 与作业生命周期 | Compute 创建、排队、节点注册、执行、完成和清理 | [Portal 截图](images/portal-training-job-list.png)和下文三个已完成的 SDK demo |
| 版本化数据与模型资产 | 只读输入挂载，以及版本化的 SFT adapter、GRPO model 和 checkpoint 产出 | [作业输出](images/portal-job-model-output.png)与[模型列表](images/portal-models-deploy.png) |
| 自定义分布式 runtime | 单个托管 4×A100 节点上的 Ray、FSDP2、vLLM rollout 和 GRPO 更新 | [完成作业详情](images/portal-job-details.png)与[runtime 设置](images/portal-job-outputs-and-env.png) |
| 实测可观测性 | 四次 validation，以及 14 个优化器 step 每步约 80 个指标 | [`evidence/`](evidence/)与下文生成表格 |
| 可复现工程控制 | 固定 SDK、schema 校验、fail-closed 配置、patch 测试和 Python 3.11/3.12 CI | [`scripts/`](scripts/)、[`tests/`](tests/)与上方 CI badge |

## 实现效果

按工作的先后顺序，6 个结果：

1. [三个 SDK demo 与 Foundry workbench 契约](#结果-1三个-sdk-demo-与-foundry-workbench-契约)：单台 4×A100 80GB 节点上，`hello-world` 耗时 7 分 38 秒、`quickstart-sft` 耗时 2 小时 09 分 52 秒、`rft-with-verl` 耗时 5 小时 41 分，分别注册 `retail-sft-lora-c78047` 与 `model_output_dfead6`。
2. [单个 NC96ads A100 节点需要 96 个 Azure ML dedicated vCPU](#结果-2单个-nc96ads-a100-节点需要-96-个-azure-ml-dedicated-vcpu)：`polandcentral` 实时预检读到 `standardNCADSA100v4Family` 为 `100` 上限 / `96` 已用，`TotalDedicatedCores` 为 `200` / `96`，因此项目上限为 1 个节点（可新增 0 个节点）。
3. [Qwen3-14B 在 5 小时 41 分内完成 14 步 GRPO，单步耗时稳定](#结果-3qwen3-14b-在-5-小时-41-分内完成-14-步-grpo单步耗时稳定)：第 1–13 步均值 1399.53 s、波幅 3.34%（每个 rank 每步约 148 K token，rank 不均衡峰值 2.27%）；第 14 步含最终 checkpoint 保存与验证，耗时 1575.99 s；验证准确率位于 `0.05242` 到 `0.05726` 之间。
4. [4 个镜像兼容层、2 个源码补丁与 6 项运行时覆盖解决进入循环前的 9 类失败](#结果-44-个镜像兼容层2-个源码补丁与-6-项运行时覆盖解决进入循环前的-9-类失败)：保留 `acft-rft-training:15`（驱动 `570.195.03` 对应 CUDA 12.8），固定 `verl 0.7.1` 与 `accelerate 1.14.0`，应用 2 个源码补丁并注入 6 项实测覆盖（含 `0.6` vLLM 占比与 `4096` MB 权重分桶）后顺利进入优化器循环。
5. [离线预检、隔离运行快照与测试套件离线校验作业契约](#结果-5离线预检隔离运行快照与测试套件离线校验作业契约)：`preflight.py` 零云端调用校验 12 个上游文件哈希及 `270` 条训练 / `62` 条验证记录；8 项 `unittest`、90 项 `pytest` 与 `validate_repo.py` 全部离线通过。
6. [Build 2026 Agent Post-Training 深度拆解覆盖三层 Foundry 训练体系](#结果-6build-2026-agent-post-training-深度拆解覆盖三层-foundry-训练体系)：并入的 BRK231 与 BRK232 章节梳理蒸馏/SFT、RFT 和 Low-Level Training API，记录公开结果 `Qwen3-32B` 达到 `86.9%` `retail_quality`（约 $0.50/M tokens），高于 `GPT-5.4` 的 `65%`（$15/M tokens），现场 demo 算力费用约 $419。

数据来源：结果 1 至 5 来自 2026 年 8 月 11–12 日在 `polandcentral` 基于上游 commit `018d095f508280efce9e79c4b19fc941d7361b30` 完成的 Microsoft Foundry Custom Code Training 实测，原始数据原样存于 [`evidence/sdk-demo-runs.jsonl`](evidence/sdk-demo-runs.jsonl)、[`evidence/compute-quota.jsonl`](evidence/compute-quota.jsonl)、[`evidence/training-metrics.jsonl`](evidence/training-metrics.jsonl)、[`evidence/validation-baseline.json`](evidence/validation-baseline.json)、[`evidence/image-build.json`](evidence/image-build.json)、[`evidence/input-manifest.jsonl`](evidence/input-manifest.jsonl) 与 [`evidence/run-manifest.json`](evidence/run-manifest.json)，审计链路见 [`docs/method-and-lineage_CN.md`](docs/method-and-lineage_CN.md)，测试覆盖见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。结果 6 概括并入章节 [`Foundry-Agent-Post-Training-Deep-Dive/`](Foundry-Agent-Post-Training-Deep-Dive/) 中 Microsoft Build 2026 BRK231 与 BRK232 的公开材料。

### 结果 1：三个 SDK demo 与 Foundry workbench 契约

三个 demo 在 2026 年 8 月 11–12 日使用同一个 Foundry project 和托管 A100 compute，验证深度逐步增加。每一项都到达终态 `Complete`；它们是三条不同的产品路径，不是同一个 benchmark 重复跑三次。

| SDK demo | 验证的产品路径 | 实际运行 | 产出 / 证据 |
|---|---|---|---|
| `hello-world` | Compute 创建、排队、节点注册和命令执行 | `sdk-hello-world-a5b1` —— **Complete**，7 分 38 秒 | 无需 dataset；[结构化运行证据](evidence/sdk-demo-runs.jsonl) |
| `quickstart-sft` | Dataset 上传与挂载、`Qwen/Qwen3-14B` LoRA SFT、版本化产出回收 | `sft-lora-862f` —— **Complete**，2 小时 09 分 52 秒 | `retail-sft-lora-c78047` adapter；[模型列表](images/portal-models-deploy.png)与[运行证据](evidence/sdk-demo-runs.jsonl) |
| `rft-with-verl` | 自定义镜像、Ray、FSDP2、vLLM rollout、GRPO 更新和四次验证 | `verl-rft-dpactor-f3e1` —— **Complete**，5 小时 41 分，14/14 步 | `model_output_dfead6`、checkpoint、[运行证据](evidence/sdk-demo-runs.jsonl)与[逐步指标](evidence/training-metrics.jsonl) |

#### Code workbench 模板与入口

<div align="center"><img src="images/portal-code-workbench-templates.png" width="900" alt="Microsoft Foundry portal Code workbench 的 Templates 页签截图，展示 Quickstart、VERL 与 SLIME 三条自定义训练模板。"/></div>

Templates 页签提供三条产品路径：**Quickstart**、**VERL** 和 **SLIME**。这两张总览图先交代产品入口，再进入下文的启动方式和作业细节。

<div align="center"><img src="images/portal-start-training-entry-points.png" width="440" alt="Microsoft Foundry portal 启动训练入口下拉菜单，提供 Experiment and train on compute 与 Submit training from the browser 两个选项。"/></div>

**Experiment and train on compute** 会创建一个常驻 workbench 供你连上去——适合反复改代码。**Submit training from the browser** 直接用 VS Code for the Web 对着作业定义改，适合简单任务。下文全部走第一条。

<div align="center"><img src="images/portal-new-workbench-templates.png" width="720" alt="Foundry 新建 workbench 对话框截图，列出 Quickstart、VERL 与 SLIME 模板选项。"/></div>

创建 workbench 时可以选择同一组 Quickstart、VERL 和 SLIME 路径。2026 年 8 月实测采用 **VERL**；SLIME notebook 面向多节点拓扑，不在本次单节点验证范围内。

<div align="center"><img src="images/portal-new-workbench-idle-shutdown.png" width="720" alt="Foundry 新建 workbench 对话框截图，展示默认 1 小时的 idle shutdown 空闲关机计时器配置。"/></div>

GPU workbench 开着就在计费，跟你有没有在敲键盘无关，所以创建对话框里带了 idle shutdown 计时器，默认一小时。建议按成本策略主动设置该值，不要直接沿用默认值。

#### 托管计算集群与作业契约

<div align="center"><img src="images/portal-managed-compute-cluster.png" width="900" alt="Foundry portal 托管计算集群列表截图，显示一个 A100 集群状态为 Complete，可用 GPU 显示为 0/4 GPUs available。"/></div>

一个 A100 集群，状态 `Complete`，可用 GPU 显示 **0/4**——因为下面的作业把四张卡全占了。集群状态和作业状态是两回事：集群健康不代表作业在跑。

<div align="center"><img src="images/portal-job-command-and-tags.png" width="900" alt="Foundry 训练作业 Command 与 Tags 页面截图，显示带输入输出挂载占位符的 verl_rft_startup.sh 启动命令。"/></div>

command 就是一条普通 shell 命令，平台负责把你注册的资产绑进去：

```bash
bash "${{inputs.code_dataset}}/verl_rft_startup.sh" \
  --model-path            "${{inputs.model}}" \
  --dataset-path          "${{inputs.train_data}}" \
  --code-path             "${{inputs.code_dataset}}" \
  --output-model-path     "${{outputs.model_output}}" \
  --output-intermediate-folder "${{outputs.intermediate_folder}}"
```

`${{inputs.*}}` 和 `${{outputs.*}}` 在运行时解析成挂载路径。你的脚本里不需要写死任何 storage account——它拿到的是目录。环境变量和 tag 在同一屏设置，`VERL_EXTRA_OVERRIDES` 这类框架级配置就是从这里注入的。

<div align="center"><img src="images/portal-job-details.png" width="900" alt="Foundry 完成作业 Details 页签截图，显示 5h 41m 耗时、Complete 状态、Singularity.NC96ad_A100_v4-n1 实例类型、Distribution type Ray 与 ReadOnlyMount 输入。"/></div>

Details 页是这次运行的可复现记录：job ID、状态与墙钟耗时、compute target、容器镜像（此处已遮蔽）、instance type `Singularity.NC96ad_A100_v4-n1`、shared memory size，以及 **Distribution type: Ray**——Ray 集群由平台拉起，你的代码直接用。输入以 `URI folder / ReadOnlyMount` 形式出现。这就是 2026 年 8 月 12 日跑完的那次：`Complete`，**5 小时 41 分**。

#### 产出、环境变量、代码浏览与作业历史

<div align="center"><img src="images/portal-job-outputs-and-env.png" width="900" alt="Foundry 作业 Details 下半区截图，列出注册产出及平台记录的环境变量，含 NCCL_P2P_DISABLE、NCCL_SHM_DISABLE、ROLLOUT_GPU_MEMORY_UTILIZATION 与 VERL_EXTRA_OVERRIDES。"/></div>

输入表下面，同一页列出作业产出了什么，以及它带着哪些环境变量跑。[`configs/verified-overrides.json`](configs/verified-overrides.json) 里的六个值就在这里，是平台实际记录下来的样子——`NCCL_P2P_DISABLE=1`、`NCCL_SHM_DISABLE=1`、`NCCL_DEBUG=INFO`、`ROLLOUT_GPU_MEMORY_UTILIZATION=0.6`、`TRAINER_LOGGER=["console"]` 和 `VERL_EXTRA_OVERRIDES`。

<div align="center"><img src="images/portal-job-code.png" width="900" alt="Foundry 作业 Code 页签截图，按文件列出已挂载的启动脚本、训练器、数据适配器、奖励函数与工具定义。"/></div>

Code 页按文件展示作业实际执行的内容，包括启动脚本、训练器、数据适配器、奖励函数和工具定义，便于在长时间运行期间核查与排障。

<div align="center"><img src="images/portal-training-job-list.png" width="900" alt="Foundry 训练作业历史列表截图（Train 页面 Training 页签），可见 8 行：6 个 node-probe 兼容性探针作业状态为 Complete，每个不到 2 分 30 秒；2 个 verl-retail-grpo-1node-4gpu 训练作业状态为 Failed；compute target 都是 Singularity.NC96ad_A100 n1，创建日期都是 2026/8/11。"/></div>

每次尝试的状态、时长和 compute target。那些很短的 `Complete` 行是在 14 步正式运行前完成的兼容性探针；镜像、显存和互连方面的工程经验集中在 [`docs/troubleshooting_CN.md`](docs/troubleshooting_CN.md)。

#### 版本化模型产出

<div align="center"><img src="images/portal-job-model-output.png" width="900" alt="Foundry 作业产出面板截图，列出 Custom model 类型的 model_output_dfead6 与保存 checkpoint 的 intermediate_folder_dfead6。"/></div>

命令里声明的输出会以带版本的 asset 形式回来，而不是让你去 storage account 里找文件。`model_output_dfead6` 的类型是 `Custom model`；`intermediate_folder_dfead6` 装的是 checkpoint。

<div align="center"><img src="images/portal-models-deploy.png" width="900" alt="Foundry Deployments Models 模型清单截图，已选中完整模型 model_output_dfead6 并显示 Deploy 按钮，列表并列显示此前 SFT 产出的 LoRA adapter retail-sft-lora-c78047。"/></div>

它们随后出现在 **Deployments → Models** 下，和之前 SFT 跑出的 LoRA adapter 并列。截图中的 **Deploy** 操作对应当前选中的完整模型产物 `model_output_dfead6`；SFT adapter 仅表示训练产物已注册，不代表其已作为部署目标完成验证。删掉 compute 集群不会碰到这些资产——它们存在项目的 storage 里，这也是跑完就能放心释放 GPU 的原因。

### 结果 2：单个 NC96ads A100 节点需要 96 个 Azure ML dedicated vCPU

Custom Code Training job 运行在 **Foundry Compute** 上。它是 Foundry account 下的托管 compute 资源：创建 GPU pool 时选择 Azure VM SKU，提交 job 时再使用该 SKU 对应的 Singularity `instance_type`。它不是自建 IaaS VM；训练 sample 只接受 **full-node SKU**，不接受 `D4_v3`、`NC24ad_A100` 这类 sub-node size。

| Workload | 文档要求的 compute | 本 repo 的验证配置 |
|---|---|---|
| Hello World | 挂在 project 下的 GPU compute；不涉及模型显存能否放下 | 1 × `Standard_NC96ads_A100_v4` |
| Quickstart SFT | 单节点 GPU compute；显存下限由模型与镜像决定 | 4 × A100 80GB 上的 Qwen3-14B LoRA SFT |
| VERL GRPO | 单节点 **A100/H100 或更高规格 GPU** | 4 × A100 80GB 上的 Qwen3-14B，14/14 步 |
| SLIME GRPO | 多节点 **A100 或更高规格 GPU**；[BRK232 的 SLIME recipe](https://github.com/microsoft/Build26-BRK232-train-and-deploy-custom-oss-reasoning-models-with-foundry#prerequisites) 默认用 4 个 `ND96amsr_A100_v4`（[每个 8 GPU](https://learn.microsoft.com/en-us/azure/virtual-machines/sizes/gpu-accelerated/ndma100v4-series)）或 `ND96r_H100_v5` 节点 | 不在本次单节点验证范围内 |

sample 内置的 job 映射覆盖 full-node A100、H100 和 H200 family。能映射只表示 Foundry 可以把 compute SKU 绑定到 job 的 `instance_type`；它**不等于**某个具体模型、镜像和序列长度已经在该 SKU 上验证通过。

| GPU family | Compute cluster SKU 示例 | Job `instance_type` 示例 | 证据状态 |
|---|---|---|---|
| A100 | `STANDARD_NC96ADS_A100_V4`、`STANDARD_ND96AMS_A100_V4`、`STANDARD_ND96AMSR_A100_V4` | `Singularity.NC96ad_A100_v4-n1`、`Singularity.ND96am_A100_v4-n1` | NC96ads 已实测；ND 变体已映射但本文未测性能 |
| H100 | `STANDARD_ND96IS_H100_V5`、`STANDARD_ND96ISR_H100_V5`、`STANDARD_ND96ISRF_H100_V5` | `Singularity.ND96_H100_v5`、`Singularity.ND96r_H100_v5` | sample 已映射；本文未实测 |
| H200 | `STANDARD_ND96IS_H200_V5`、`STANDARD_ND96ISR_H200_V5`、`STANDARD_ND96ISRF_H200_V5` | `Singularity.ND96_H200_v5`、`Singularity.ND96r_H200_v5` | sample 已映射；本文未实测 |

这里消耗的是 **Azure Machine Learning VM-family quota**，不是模型/token quota，也不是普通 Microsoft.Compute core quota。quota 按 subscription + region 计量，scope 位于 `Microsoft.MachineLearningServices/locations/<region>`。创建 compute 前要同时检查两道门：

1. 目标 VM family 的 dedicated vCPU quota，例如 `standardNCADSA100v4Family`；
2. `TotalDedicatedCores`，即该区域的 dedicated vCPU 总 quota。

`node_count` 个节点需要两项 quota 都至少剩余 `node_count × 每个 full node 的 vCPU 数`。2026 年 8 月 11–12 日实测使用一个 NC96ads 节点，需要 96 vCPU。`polandcentral` 实时预检读到 family `limit=100 / usage=96`（剩余 4），区域总量 `200 / 96`（剩余 104），因此真正限制节点数量的是 family quota：项目只能同时存在 1 个节点（可新增 0 个节点）。脱敏后的实测记录见 [`evidence/compute-quota.jsonl`](evidence/compute-quota.jsonl)。

```bash
az extension add --name quota --yes
SUBSCRIPTION_ID="<subscription-id>"
REGION="<region>"
SCOPE="/subscriptions/${SUBSCRIPTION_ID}/providers/Microsoft.MachineLearningServices/locations/${REGION}"

az quota show --scope "$SCOPE" --resource-name standardNCADSA100v4Family
az quota usage show --scope "$SCOPE" --resource-name standardNCADSA100v4Family
az quota show --scope "$SCOPE" --resource-name TotalDedicatedCores
az quota usage show --scope "$SCOPE" --resource-name TotalDedicatedCores
```

配额申请入口是 **Azure portal → Usage + quotas**，筛选目标 region 和 VM family 后提交 increase request。自动审批不可用时，提交 **Service and subscription limits (quotas) → Machine Learning Service: Virtual Machine Quota** 支持请求。quota 本身不产生 GPU 费用，也不保证后台一定有容量；真正的 capacity 会在创建 compute 时判定。参考：[Microsoft Learn：管理 Azure Machine Learning quota](https://learn.microsoft.com/azure/machine-learning/how-to-manage-quotas)。

### 结果 3：Qwen3-14B 在 5 小时 41 分内完成 14 步 GRPO，单步耗时稳定

RL 后训练未必需要多节点集群。2026 年 8 月 12 日，`Qwen/Qwen3-14B` 的 GRPO 训练在单台 4×A100 80GB PCIe 节点上带着常驻 vLLM rollout engine 跑完了全部 14 步——前提是明确算清 80 GB 显存切分与 PCIe NCCL 传输通道。

| 维度 | 实测配置 |
|---|---|
| **任务** | 零售客服 agent，工具调用，由自定义 reward function 打分 |
| **模型** | `Qwen/Qwen3-14B` —— vocab 151936，hidden 5120，intermediate 17408 |
| **算法** | GRPO，LoRA rank 64 覆盖全部 linear 层，`kl_loss_coef=0.01`（low-variance KL） |
| **Rollout** | vLLM，每个 prompt 采样 `n=3`，tensor parallel = 1（每张卡加载完整 14B 权重，见 [docs/troubleshooting_CN.md](docs/troubleshooting_CN.md#4-vllm-剩余空间不足以分配-kv-cache)） |
| **切分** | FSDP2，开启 gradient checkpointing |
| **硬件** | 4× A100 80GB **PCIe**，无 NVLink，driver `570.195.03`，CUDA 12.8 |
| **序列** | prompt 2048 + response 2048 |

#### 运行阶段与验证基线

2026 年 8 月 12 日线上实测阶段，按发生顺序：

| 阶段 | 观测 |
|---|---|
| 模型加载与 FSDP2 包装 | 完整 state dict 在 4 个 rank 之间广播 |
| vLLM engine 启动 | CUDA graph 捕获完成 |
| Agent-loop server | rollout server 注册完成 |
| 验证通道 | grader 完成评估集打分 —— `acc/mean@1 = 0.05565`，每个 episode 最少 2 轮 |
| Rollout 生成 | 首个训练批次 21.1 s（128 prompt × 3 采样），取 step 1 的 `timing_s/gen` |
| 权重同步 | 分桶广播，actor → vLLM |
| 优化器 step | 对 LoRA adapter 做 GRPO 更新 |

第一次验证是**未训练策略在 grader 上的基线**，在任何优化器 step 之前采集。评估集此后每 5 步跑一次，结束时再跑一次：

| 验证通道 | `val-core/retail_grader/acc/mean@1` |
|---|---|
| 训练前 | 0.05565 |
| step 5 之后 | 0.05242 |
| step 10 之后 | 0.05565 |
| step 14 之后（最终） | 0.05726 |

**这既不能说明学到了东西，也不能说明训坏了。** 这条曲线先降、回到基线、再升；整个区间只跨越 0.005，而基线本身贴近下限，step 10 精确落回基线值。单次 14 步运行无法把它和噪声区分开。四次验证都在 [`evidence/validation-baseline.json`](evidence/validation-baseline.json) 里；想判断方向需要重复运行和远多于此的步数。

#### 全部 14 步稳态训练指标

2026 年 8 月 12 日作业跑完全部 14 步。下表由 [`tools/make_steps_table.py`](tools/make_steps_table.py) 从 [`evidence/training-metrics.jsonl`](evidence/training-metrics.jsonl) 直接生成而非手抄，保证与源日志同步。`s/step` 取 verl 自己的 `perf/time_per_step`：

| Step | s/step | `global_seqlen/mean` | rank 间不均衡 | `actor/entropy` | `critic/score/mean` | `actor/kl_loss` | `actor/grad_norm` |
|---|---|---|---|---|---|---|---|
| 1 | 1381.62 | 147 628 | 1 885 | 5.6864 | 0.0577 | 0.0326 | 0.0313 |
| 2 | 1391.57 | 147 906 | 2 845 | 5.7761 | 0.0551 | 0.0669 | 0.0688 |
| 3 | 1411.82 | 148 133 | 837 | 5.7379 | 0.0566 | 0.0596 | 0.0412 |
| 4 | 1413.00 | 148 756 | 3 099 | 5.7788 | 0.0563 | 0.0534 | 0.0111 |
| 5 | 1403.31 | 149 836 | 3 397 | 6.1491 | 0.0552 | 0.0501 | 0.0261 |
| 6 | 1378.17 | 148 397 | 1 985 | 5.8183 | 0.0573 | 0.0748 | 0.0526 |
| 7 | 1380.81 | 148 623 | 600 | 5.7896 | 0.0557 | 0.0789 | 0.0291 |
| 8 | 1379.47 | 148 284 | 2 521 | 5.9270 | 0.0573 | 0.0888 | 0.0252 |
| 9 | 1424.94 | 148 536 | 1 582 | 5.9374 | 0.0564 | 0.1043 | 0.0371 |
| 10 | 1409.09 | 147 899 | 839 | 5.8163 | 0.0568 | 0.1378 | 0.0349 |
| 11 | 1400.95 | 149 339 | 2 547 | 6.1412 | 0.0573 | 0.1193 | 0.0228 |
| 12 | 1420.04 | 148 335 | 2 395 | 5.8874 | 0.0551 | 0.1616 | 0.0518 |
| 13 | 1399.12 | 147 989 | 2 168 | 5.9197 | 0.0557 | 0.1804 | 0.0239 |
| 14 | 1575.99 | 149 131 | 3 130 | 6.1207 | 0.0569 | 0.2023 | 0.0554 |

**开销稳定且可预测。** 第 1–13 步均值 1399.53 s（约 23 分钟一步），最快与最慢相差 3.34%，每个 rank 每步约 148 K token（4 个 rank 合计每步约 594 K，即 `perf/total_num_tokens`），rank 间序列长度不均衡峰值 2.27%。第 14 步耗时 1575.99 s，因为它还要保存最终 checkpoint（167.64 s，`timing_s/save_checkpoint`）并跑最终验证通道（1.87 s，`timing_s/testing`）——整个序列里唯一的离群点就是它。端到端训练循环耗时 **5 小时 29 分 38 秒**，作业总墙钟 **5 小时 41 分**，差额来自镜像拉取、Ray 启动、模型加载和产物上传。

**利用率很低，而这正是设计使然。** `perf/mfu/actor` 位于 6.08% 到 6.37% 之间。每一步里，actor 更新用 681–708 s（`timing_s/update_actor`），两次 log-prob 计算各用 326–350 s（`timing_s/old_log_prob`、`timing_s/ref`），vLLM 采样 128 prompt × 3 用 19–45 s（`timing_s/gen`）。把 6% MFU 读成效率低，是误解了 RL 一步的工作构成。

**模型没有收敛，14 步本来也远不足以收敛。** `critic/score/mean` 在全部 14 步里始终处于 0.0551–0.0577 之间，无明显趋势。`actor/kl_loss` 从 0.033 升到 0.202，第 3–5 步和第 11 步有回落，表明策略持续离开 reference——符合预期，相对 `kl_coef=0.01` 仍很小。熵在 5.69 到 6.15 之间震荡而未坍缩：策略仍在探索。

### 结果 4：4 个镜像兼容层、2 个源码补丁与 6 项运行时覆盖解决进入循环前的 9 类失败

让 VERL 作业走到第一个优化器 step 分成两步：在 Foundry 上注册三份资产并选对与节点驱动匹配的镜像，以及在容器内配齐 PCIe A100 显存与互连约束。

**在 Foundry 上**——注册三份资产，让 VERL template 指向它们：

| 资产 | 是什么 | 在 command 里的形态 |
|---|---|---|
| Model | Qwen3-14B 权重，注册成 Foundry dataset | `${{inputs.model}}` |
| Code | 上面 Code 页里那个目录，含 `verl_rft_startup.sh` | `${{inputs.code_dataset}}` |
| Data | 训练集和验证集 JSONL | `${{inputs.train_data}}` |

NC96ads 节点驱动 `570.195.03` 上限为 CUDA 12.8。在实测的 5 个 `acft-rft-training` tag 中，`:15`（`torch 2.10.0+cu128`、`vllm 0.19.1`、`transformers 5.8.1`）的 CUDA 版本与节点匹配；在此之上叠了 4 个实测兼容层（`verl==0.7.1`、`accelerate==1.14.0`、FSDP2 set 保护、out-of-place `dp_actor` 温度缩放），构建证据在 [`evidence/image-build.json`](evidence/image-build.json)，进入循环前的 9 次尝试记录在 [`evidence/run-timeline.md`](evidence/run-timeline.md) 和 [`docs/troubleshooting_CN.md`](docs/troubleshooting_CN.md)。

**在容器里**——以下键原本就存在，直接普通覆盖，不加 Hydra `+` 前缀：

```
actor_rollout_ref.rollout.gpu_memory_utilization=0.6
actor_rollout_ref.rollout.checkpoint_engine.update_weights_bucket_megabytes=4096
actor_rollout_ref.actor.entropy_from_logits_with_chunking=True
```

宽词表模型上 `entropy_from_logits_with_chunking` 最关键：不开启时，即使 `entropy_coeff=0`，熵计算仍会在一次分配里物化完整的 `[tokens, 151936]` 张量（4.37 GiB）。在 `transformers 5.8.1` 与 PCIe 硬件上还需要两个幂等、fail-closed 的源码补丁：

```bash
python patches/01-fsdp2-set-guard/verify.py        # 先只看，不写盘
python patches/01-fsdp2-set-guard/apply.py
python patches/02-dp-actor-out-of-place/apply.py
```

### 结果 5：离线预检、隔离运行快照与测试套件离线校验作业契约

本仓库不是纯文章，而是可执行工程控制。所有云端动作先复制到隔离运行快照，并在访问 Azure 前逐项记录状态：

| 路径 | 契约 |
|---|---|
| [`configs/`](configs/) | JSON Schema、fail-closed 示例配置、6 个实测 runtime override |
| [`scripts/preflight.py`](scripts/preflight.py) | 离线检查 schema/hash，并盘点完整 `code/`、`data/` 上传树；不 import Azure，也无副作用 |
| [`scripts/submit_job.py`](scripts/submit_job.py) | 云端动作只读取隔离运行快照；每个 dataset 状态变化都先落 evidence，再执行 SDK `validate` 或计费 `submit` |
| [`scripts/job_status.py`](scripts/job_status.py) | 一次只读 job 查询，不打开会阻塞的 log stream |
| [`docker/Dockerfile`](docker/Dockerfile) | 合并后的 CUDA 兼容镜像配方，内含 build-time compatibility gate |
| [`patches/`](patches/) | 两个幂等、fail-closed 的源码转换和读回验证 |
| [`evidence/`](evidence/) | 原始结构化指标、验证结果、输入/日志 hash、镜像 build differential |
| [`tests/`](tests/) | patch、契约、JSONL、快照隔离、部分上传恢复、credential、SKU、image tag、Hydra 拒绝路径 |

离线检查不依赖 GPU、CUDA 或 Azure 凭据：`tests/test_offline.py` 提供 8 项标准库 `unittest`，覆盖契约校验、快照隔离、补丁幂等与 README-证据一致性；`pytest tests -q` 共跑 98 项测试（90 项拒绝路径与内存 SDK fake 测试加 8 项 `unittest`，系统无非特权目录符号链接权限时跳过 1 项）；`scripts/validate_repo.py` 核对全部 23 个必需文件、12 个上游文件哈希（`270` 条训练 / `62` 条验证记录）、双语结构对称与全部 14 步数据行。CI 在 Python 3.11 与 3.12 上运行且不提交作业。完整测试说明见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。

### 结果 6：Build 2026 Agent Post-Training 深度拆解覆盖三层 Foundry 训练体系

2026 年 12 月 7 日，原先独立的 Build 2026 专题目录按原文并入 [`Foundry-Agent-Post-Training-Deep-Dive/`](Foundry-Agent-Post-Training-Deep-Dive/)（子目录内 README 与截图原样保留）。基于 Microsoft Build 2026 的 BRK231 与 BRK232 场次，该章节拆解了为什么 Agent 每轮消耗传统对话 20–30× 的 token、微调如何带来 >10× 成本效率，以及 Foundry 的三层定制路径：Layer 1（蒸馏与托管 SFT）、Layer 2（可验证 grader 驱动的 RFT，可走托管或 Ray/SLIME 代码驱动）与 Layer 3（由 Foundry 托管 GPU、通过 `sample()`、`forward_backward()`、`sync_weights()` 控制的 Low-Level Training API）。在 BRK232 公开的零售退货基准中，用 Low-Level Training API 训练的 `Qwen3-32B` 达到 **86.9%** `retail_quality`（较 58.1% 基座提升 +28.8 pp，约 $0.50/M tokens），高于 `GPT-5.4` 的 65%（$15/M tokens）；现场 demo 的 Managed Compute 总成本约 $419（$256.28 H100 + $163.13 A100）。上述 Build 2026 数字出自微软官方场次材料与 BRK232 仓库，不属于上方 2026 年 8 月 11–12 日单节点 NC96ads 实测。

### 证据文件

| 文件 | 内容 |
|---|---|
| [`evidence/training-metrics.jsonl`](evidence/training-metrics.jsonl) | 每步约 80 个指标，原样保留 |
| [`evidence/validation-baseline.json`](evidence/validation-baseline.json) | 每次验证通道的 grader 分数 |
| [`evidence/run-manifest.json`](evidence/run-manifest.json) | 源日志的 SHA-256、记录数、捕获了哪些 step |
| [`evidence/image-build.json`](evidence/image-build.json) | 基础镜像/包版本、compatibility probe 前后对比、四个 layer digest |
| [`evidence/sdk-demo-runs.jsonl`](evidence/sdk-demo-runs.jsonl) | Hello World、SFT 和 VERL GRPO 的终态、时长、拓扑与产出 |
| [`evidence/input-manifest.jsonl`](evidence/input-manifest.jsonl) | 上传 sample 树中全部 12 个文件的字节数与 SHA-256，以及 270/62 dataset 记录数 |
| [`evidence/compute-quota.jsonl`](evidence/compute-quota.jsonl) | 脱敏后的 family/区域 quota 观测与节点容量计算 |
| [`evidence/run-timeline.md`](evidence/run-timeline.md) | 每次兼容性尝试改了什么，以及运行到哪个阶段 |

稳态表和四次验证数字都由上述文件生成。早期兼容性尝试在进入优化器循环前结束，因此没有指标行，诊断签名保留在 [`docs/troubleshooting_CN.md`](docs/troubleshooting_CN.md)。环境标识已脱敏，没有任何数值被改动。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 步骤 1 的离线测试（`unittest`、`pytest`、`validate_repo.py`） | 本机 | 三条命令合计 5 秒以内 | 不产生 Azure 费用 |
| 离线预检与作业计划（步骤 3） | 本机 | 未记录 | 不产生 Azure 费用 |
| 构建兼容镜像：在 `acft-rft-training:15` 上叠 4 层（步骤 4） | Azure Container Registry quick build | 未记录 | 未计价：没有记录构建耗时 |
| 上传数据集并执行 SDK `validate`（步骤 4） | Foundry 项目存储 | 未记录 | 未计价：`validate` 不创建计算作业 |
| `hello-world` 作业 `sdk-hello-world-a5b1` | Foundry Compute，1 × `Standard_NC96ads_A100_v4`（4 × A100 80 GB PCIe），`polandcentral` | 7 分 38 秒 | 2.43 美元 |
| `quickstart-sft` 作业 `sft-lora-862f`，`Qwen/Qwen3-14B` LoRA SFT | 同一节点规格、同一区域 | 2 小时 09 分 52 秒（运行 2 小时 04 分 48 秒） | 41.34 美元 |
| 作业历史截图里的探针作业 `node-probe-*` | 同一节点规格、同一区域 | 每个 1 分 25 秒到 2 分 28 秒；截图里的 6 个合计 10 分 33 秒 | 3.36 美元 |
| GRPO 作业的第 1–9 次兼容性尝试 | 同一节点规格、同一区域 | 第 2–9 次每次容器运行 2 分 13 秒到 19 分 31 秒，合计 55 分 39 秒；第 1 次未记录 | 按这 55 分 39 秒计 17.72 美元 |
| `rft-with-verl` 作业 `verl-rft-dpactor-f3e1`，`Qwen/Qwen3-14B` 14 步 GRPO | 同一节点规格、同一区域 | 5 小时 41 分（训练循环 5 小时 29 分 38 秒） | 108.55 美元 |
| 提取指标并生成逐步表（步骤 6） | 本机 | 未记录 | 不产生 Azure 费用 |

上面计价的各行合计 9 小时 04 分 42 秒节点时间，按目录价 173.40 美元；其中三个 SDK demo 作业是 7 小时 58 分 30 秒、152.32 美元。

数据来源：三个 SDK demo 的作业名和时长取自 [`evidence/sdk-demo-runs.jsonl`](evidence/sdk-demo-runs.jsonl) 的 `jobName`、`duration`、`runningDuration` 和 `trainingLoopDuration` 字段，GRPO 作业的 5 小时 41 分也显示在[作业 Details 截图](images/portal-job-details.png)上。探针作业的时长读自[作业历史截图](images/portal-training-job-list.png)，这张截图只显示了一部分历史。兼容性尝试的时间取自 [`evidence/run-timeline.md`](evidence/run-timeline.md) 的 `Running` 列，从进入运行状态算到终态，不含排队和镜像拉取。节点规格取自该 JSONL 文件的 `computeClusterSku`，以及作业 Details 截图上的实例类型 `Singularity.NC96ad_A100_v4-n1`；探针作业显示同一 NC96ad A100 实例类型，[`docs/troubleshooting_CN.md`](docs/troubleshooting_CN.md) 记录的各次尝试都在单个托管 NC96ads A100 v4 节点上，[`evidence/compute-quota.jsonl`](evidence/compute-quota.jsonl) 把区域 `polandcentral` 与实测 compute 记在一起。离线测试时间于 2026 年 12 月 9 日实测，Windows 机器、Python 3.13.17，每条命令跑 3 次：`unittest` 最长 0.5 s，`pytest` 3.8 s，`validate_repo.py` 0.1 s；`git clone` 和 `pip install` 没有计时。价格是 `polandcentral` 区域 `Standard_NC96ads_A100_v4` 的 Linux 按需目录价，每小时 19.1 美元，取自 Azure Retail Prices API，2026 年 12 月 8 日读取；费用 = 小时数 × 该价格，四舍五入到美分。这些数字不含存储、网络、镜像仓库构建、记录的作业时间和容器时间以外的节点时间，也不含折扣；没有核对 Azure 账单。结果 6 里约 $419 是微软在 Build 2026 demo 中展示的 Managed Compute 费用，不是上面这些运行的费用。

## 架构、显存预算与互连

四个角色共享同样的四张卡：actor 负责 FSDP2 训练（`Qwen3-14B + LoRA`），vLLM 负责生成，grader 负责打分，reference policy 负责锚定 KL 项。每个优化器 step 结束后，更新过的 actor 权重通过分桶广播同步进正在运行的 vLLM engine。

```mermaid
flowchart TB
    subgraph node["one node · 4 x A100 80GB PCIe"]
        direction LR
        subgraph train["training side · FSDP2"]
            ACT["actor<br/>Qwen3-14B + LoRA"]
            REF["reference policy<br/>KL anchor"]
        end
        subgraph infer["inference side · vLLM"]
            ROLL["rollout engine<br/>agent-loop servers"]
        end
        RM["reward model<br/>grader"]
    end

    ACT -->|"weight sync<br/>bucketed broadcast"| ROLL
    ROLL -->|"sampled episodes<br/>n=3 per prompt"| RM
    RM -->|"rewards"| ACT
    REF -.->|"log-prob for KL"| ACT

    style ACT fill:#e3f2fd,stroke:#1976d2
    style ROLL fill:#f3e5f5,stroke:#7b1fa2
    style RM fill:#fff3e0,stroke:#f57c00
    style node fill:#fafafa,stroke:#bbb
```

图上两条最耗工程量的边是：**权重同步**（`weight sync`，actor 到 vLLM，需要搬运 3.11 GB embedding 张量）与 **KL log-prob 通道**（物化 `[tokens, 151936]` logits 张量）。

### 显存预算

在 80 GB 卡上、tensor parallel = 1 时，vLLM 会在**每张卡**加载一份完整的 14B 模型（见 [docs/troubleshooting_CN.md](docs/troubleshooting_CN.md#4-vllm-剩余空间不足以分配-kv-cache)）：

| 占用方 | 大小 | 来源 |
|---|---|---|
| vLLM 预留（`gpu_memory_utilization=0.6`） | 未记录 | 推算：比例 × 可用显存 |
| └ KV cache 余量 | 未记录 | 推算：预留量减去一份完整 14B 权重 |
| FSDP actor 进程 | **26.7–27.8 GB** | **实测** —— `perf/max_memory_reserved_gb`，14 步 |
| 空闲余量 | ~4 GB | 余数；吸收瞬时的 logits 张量（约 3.9 GiB，见 [docs/troubleshooting_CN.md](docs/troubleshooting_CN.md#6-即使系数为-0熵仍会被物化计算)） |

只有 actor 这一行有实测遥测；vLLM 和 KV cache 两行由配置比例与模型大小推算得出，已在表内标明为推算。

规划运行前的两条边界：

**这个比例不是自由旋钮。** 调低会饿死 KV cache——在 `0.4` 时引擎报告需要 6.25 GiB 而只剩 1.96 GiB。调高会饿死 actor，其 log-prob 通道在 vocab 151936 下需要 4.37 GiB 瞬时显存。这里可行的取值是 `0.6`，窗口很窄。

**宽词表的代价不体现在参数量里。** vocab 151936 时，仅 embedding 张量在 fp32 下就是 `151936 × 5120 × 4 B ≈ 3.11 GB`，超过默认 2048 MB 权重传输分桶；同一词表规模也是那 4.37 GiB 瞬时分配的来源。

### 互连：实际可用的是哪条

在 hypervisor 下的 PCIe A100 上，`cudaDeviceEnablePeerAccess` 返回 CUDA error 217。NCCL 两条快速节点内传输路径都会调用它——peer-to-peer 路径，以及 `shm.cc:590` 中的共享内存路径。collective 因此回退到 socket 传输：

```bash
export NCCL_P2P_DISABLE=1
export NCCL_SHM_DISABLE=1
export NCCL_DEBUG=INFO      # 打印实际选中的 transport
```

在这类节点上，collective 带宽受 TCP 限制。单节点 GRPO 仍可行，是因为主导通信是周期性权重同步，而非多节点每步梯度 all-reduce。

## 操作步骤

以下步骤先在本地完成离线测试，再在具备受控预览仓库权限与 Azure quota 后校验并提交 VERL GRPO 作业。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本机 | 拉取代码、安装固定依赖并运行离线 `unittest`、`pytest` 与仓库门禁 | `git clone`、`pip install -r requirements-dev.txt`、`python -m unittest discover -s tests`、`python -m pytest tests -q`、`python scripts/validate_repo.py` | 1 分钟以内 |
| 2 | 本机 | 获取固定 commit 的预览示例并生成本地配置 | `git fetch --depth 1 origin 018d095f508280efce9e79c4b19fc941d7361b30`、`cp configs/foundry-job.example.json configs/foundry-job.local.json` | 未记录 |
| 3 | 本机 | 运行离线预检并生成作业计划（`sideEffects: []`） | `python scripts/preflight.py ...`、`python scripts/submit_job.py --action plan ...` | 未记录 |
| 4 | Azure ACR 与 Foundry | 构建 CUDA 12.8 兼容镜像、上传数据集并执行 SDK `validate` | `az acr build ...`、`python scripts/submit_job.py --action validate ...` | 未记录 |
| 5 | Foundry Compute（计费 GPU） | 提交作业并做非阻塞状态查询 | `python scripts/submit_job.py --action submit ...`、`python scripts/job_status.py ...` | 14 步 VERL GRPO 5 小时 41 分（Hello World 7 分 38 秒；SFT 2 小时 09 分 52 秒） |
| 6 | 本机 | 解析控制台日志并重生成稳态指标表 | `python tools/extract_training_evidence.py ...`、`python tools/make_steps_table.py ...` | 未记录 |

第 5 步是记录的作业时长（[evidence/sdk-demo-runs.jsonl](evidence/sdk-demo-runs.jsonl)），第 1 步的时间是首次运行的估计，不是实测。

前置条件：

- **源码访问权限。** 步骤 2–5 需要已获 `microsoft-foundry/custom-code-training` 访问授权的 GitHub 身份；步骤 1 的公开测试与证据无需该权限。
- **Quota 与计算集群。** Azure Machine Learning dedicated vCPU quota（`standardNCADSA100v4Family` 与 `TotalDedicatedCores`）每台 `Standard_NC96ads_A100_v4` 节点至少剩余 96 vCPU，且目标 Foundry Compute 集群处于 `provisioningState=Succeeded`。
- **身份与 RBAC。** 用户分配托管标识（`uamiId`）及项目身份对目标镜像仓库具备 `AcrPull`，并可通过 `storageConnectionName` 写入数据。
- **本地工具。** Python 3.11 或 3.12（CI 矩阵）、Git 及 Git LFS、用于查配额的 Azure CLI（含 `quota` 扩展）以及 `requirements-dev.txt`（`azure-ai-projects==2.3.0a20260525001`、`azure-identity==1.26.0b2`、`pytest==9.1.1`）。

### 1. 获取代码并运行离线测试

```bash
git lfs version
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
git -C david-share sparse-checkout set Deep-Learning/AI-Foundry-Custom-Code-Training .github/workflows
git -C david-share lfs pull --include="Deep-Learning/AI-Foundry-Custom-Code-Training/**"
cd david-share/Deep-Learning/AI-Foundry-Custom-Code-Training
python -m venv .venv
source .venv/bin/activate            # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install --no-input -r requirements-dev.txt
python -m unittest discover -s tests
python -m pytest tests -q
python scripts/validate_repo.py
```

最后三条命令不依赖 GPU、CUDA 或 Azure 凭据，预期以如下结果结束：

```text
Ran 8 tests in <n>s

OK
98 passed, 1 skipped
REPO_GATE=PASS
```

### 2. 获取固定 commit 的上游示例并建立本地配置

训练适配器依赖受访问控制的产品预览仓库源码与数据集，本仓库不二次分发。拉取返回 `404` 表示尚未开通源码访问权限，应停止而非替换为其他公开实现。

```bash
git init upstream-custom-code-training
git -C upstream-custom-code-training remote add origin https://github.com/microsoft-foundry/custom-code-training.git
git -C upstream-custom-code-training fetch --depth 1 origin 018d095f508280efce9e79c4b19fc941d7361b30
git -C upstream-custom-code-training checkout --detach FETCH_HEAD
cp configs/foundry-job.example.json configs/foundry-job.local.json
```

实测证据链固定在 commit `018d095f508280efce9e79c4b19fc941d7361b30`。若预览仓库已无法读取该对象，应先将本地文件与 [`docs/method-and-lineage_CN.md`](docs/method-and-lineage_CN.md) 中的 12 个哈希逐一比对，再决定是否建立新的证据链。

### 3. 运行离线预检与作业计划

替换 `configs/foundry-job.local.json` 中所有 `<...>` 占位符，在认证与任何云端调用之前先跑离线门禁：

```bash
python scripts/preflight.py \
    --config configs/foundry-job.local.json \
    --overrides configs/verified-overrides.json \
    --sample-dir upstream-custom-code-training/code-samples/sdk/training/rft-with-verl \
    --write-plan run-output/preflight.json

python scripts/submit_job.py --action plan \
    --config configs/foundry-job.local.json \
    --overrides configs/verified-overrides.json \
    --sample-dir upstream-custom-code-training/code-samples/sdk/training/rft-with-verl
```

预期关键输出（`sideEffects: []`）：

```text
"status": "PREFLIGHT_PASS"
"sideEffects": []
train records: 270, validation records: 62, input hashes: 12
```

### 4. 构建镜像、校验并提交作业

在 Azure Container Registry 中构建合并后的 CUDA 12.8 镜像，再分步执行 `validate` 与 `submit`：

```bash
# 在仓库根目录构建 CUDA 12.8 兼容镜像。
az acr build --registry <your-registry-name> --image verl-rft:cu128-verified --file docker/Dockerfile .

# 上传带版本 code/data 资产并调用 validate().try_raise()，不创建作业。
python scripts/submit_job.py --action validate <same --config/--overrides/--sample-dir args>

# 申请 GPU 执行。运行前先确认 quota、后台容量和 idle-shutdown 策略。
python scripts/submit_job.py --action submit <same --config/--overrides/--sample-dir args>
```

两个云端动作都会先把 config、overrides、预期清单和完整 `code/`、`data/` 目录复制到同一个隔离运行快照。第二次预检与两次上传只读取该快照。evidence 在首次云端调用前落盘，并记录每个 dataset 的状态转换（`PENDING` → `UPLOADING` → `UPLOADED`）。失败时记录所有可能已创建的 dataset 版本（提交超时不确定时在 RPC 前记录作业名），由操作者核查后再决定复用或重试；默认关闭自动删除以免误删其他作业引用的资产。`--tenant-id` 仅允许配合 `--credential azure-cli` 使用；托管标识、Workload Identity 与 Service Principal 仍可使用 `DefaultAzureCredential`。完整构建、RBAC 与恢复流程见 [`docs/reproduction_CN.md`](docs/reproduction_CN.md)。

### 5. 监控作业并提取指标

用单次只读查询查看作业状态，避免使用会阻塞的日志流；拿到控制台日志后提取结构化指标：

```bash
python scripts/job_status.py --config configs/foundry-job.local.json --job-name <job-name>
python tools/extract_training_evidence.py --log <captured-console-log> --out run-output/metrics
python tools/make_steps_table.py --metrics run-output/metrics/training-metrics.jsonl
```

### 工具与兼容性说明

| 工具 | 用途 |
|---|---|
| [`tools/extract_training_evidence.py`](tools/extract_training_evidence.py) | 把捕获的作业日志解析成 `evidence/` 下的 JSON，脱敏环境标识，不改动任何数值 |
| [`tools/make_steps_table.py`](tools/make_steps_table.py) | 从 `evidence/training-metrics.jsonl` 重新生成上面的稳态表 |
| [`tools/inspect_config_path.ps1`](tools/inspect_config_path.ps1) | 从 runtime config dump 还原 key 的真实点分路径 |
| [`tools/scan_job_log.ps1`](tools/scan_job_log.ps1) | 过滤几 MB 的作业日志，折叠重复刷屏，让第一个异常浮出来 |

两个 PowerShell 工具均按 UTF-16LE 读取，因为 PowerShell 5.1 的 `*>` 重定向写出 UTF-16，常规 grep 工具在这类文件上会静默返回零匹配。实测环境兼容性记录见 [`docs/troubleshooting_CN.md`](docs/troubleshooting_CN.md)，逐次尝试时长见 [`evidence/run-timeline.md`](evidence/run-timeline.md)。

### 某一步停下来时

| 看到报错 | 处理方式 |
|---|---|
| 拉取 `microsoft-foundry/custom-code-training` 返回 GitHub `404` | 确认当前 GitHub 身份已获预览访问授权，不要替换为无关公开实现 |
| `PREFLIGHT_FAIL: placeholder remains at ...` | 替换 `configs/foundry-job.local.json` 中每一个 `<...>` 占位符 |
| `PREFLIGHT_FAIL: environmentImage must not use the mutable :latest tag` | 将 `environmentImage` 固定为明确 tag 或 `@sha256:<64-hex>` digest |
| `PREFLIGHT_FAIL: verified Hydra overrides target existing keys and must not start with '+'` | 去掉 `+` 前缀，使用 `actor_rollout_ref.rollout.checkpoint_engine.update_weights_bucket_megabytes=4096` |
| `PREFLIGHT_FAIL: input drift from measured lineage` 或 `complete upload tree drift` | 确认上游 checkout 位于 commit `018d095f508280efce9e79c4b19fc941d7361b30`，且 `code/` 与 `data/` 下无多余文件 |
| `SUBMIT_FAIL: --tenant-id requires --credential azure-cli` | 指定 `--tenant-id` 时同时传 `--credential azure-cli`，或在使用 `DefaultAzureCredential` 时去掉 `--tenant-id` |
| `SUBMIT_FAIL: Foundry SDK is not installed` | 激活 `.venv` 并运行 `python -m pip install --no-input -r requirements-dev.txt` |
| 数据集上传后提交超时或失败 | 重试前先用 `scripts/job_status.py` 查询 `recovery.potentiallyCreatedJobs`，并核查 `recovery.potentiallyCreatedDatasetVersions` |
| `CUDA driver too old (found version 12080)` | 使用 `docker/Dockerfile` 中固定的 CUDA 12.8 基础镜像 `acft-rft-training:15` |
| `Parameter.__new__() got an unexpected keyword argument '_is_hf_initialized'` 或 `'set' object is not subscriptable` | 使用 `--no-deps` 安装 `accelerate==1.14.0` 并应用 `patches/01-fsdp2-set-guard/apply.py` |
| `Cuda failure 217 'peer access is not supported'` | 同时设置 `NCCL_P2P_DISABLE=1`、`NCCL_SHM_DISABLE=1` 与 `NCCL_DEBUG=INFO` |
| `KV cache is needed, but only ... available`、`too large for the 2048 MB bucket`、`entropy_from_logits` OOM 或 `SqueezeBackward1 ... modified inplace` | 补齐 `configs/verified-overrides.json` 中全部 6 项覆盖并应用 `patches/02-dp-actor-out-of-place/apply.py`，详见 [`docs/troubleshooting_CN.md`](docs/troubleshooting_CN.md) |
