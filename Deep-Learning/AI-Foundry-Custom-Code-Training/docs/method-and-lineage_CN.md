# 方法与证据链路

[English](method-and-lineage.md) · 返回 [中文 README](../README-CN.md) / [English README](../README.md)

本仓库是生产方官方示例的工程配套，不是另起炉灶的训练方法。Custom Code Training 的产品定义和权威作业路径属于 [`microsoft-foundry/custom-code-training`](https://github.com/microsoft-foundry/custom-code-training)。

## 权威来源锁定

| 阶段 | 权威来源 | 本次实测执行 | 状态 |
|---|---|---|---|
| 产品界面 | Microsoft Foundry portal 与官方仓库 | project、datasets、托管 Compute、`CommandJob`、Ray 分布式 | **EXECUTED** |
| 提交入口 | 官方 `Retail_Customer_Agent_verl_RFT.ipynb` | `datasets.upload_folder` → `validate()` → `create_or_update()` | **EXECUTED** |
| 训练负载 | 官方 commit `018d095f508280efce9e79c4b19fc941d7361b30` 下的 `code/` 与 `data/` | 零售工具、奖励函数、JSONL 适配器、verl 启动脚本 | **REUSED_INPUT** |
| 基础模型 | 官方 Configure 单元格中的 AzureML registry 模型 | Qwen3-14B version 2 | **EXECUTED** |
| 容器镜像 | 官方 `acft-rft-training:15` 加实测纯 Python 兼容层 | [`evidence/image-build.json`](../evidence/image-build.json) | **EXECUTED_AS_LAYERS** |
| 运行时覆盖 | 本仓库基于单变量排障序列沉淀的 6 项配置 | [`configs/verified-overrides.json`](../configs/verified-overrides.json) | **EXECUTED** |
| 训练指标 | verl 控制台输出 | [`evidence/training-metrics.jsonl`](../evidence/training-metrics.jsonl) | **14 STEPS CAPTURED** |
| 最终产出 | 后训练验证与导出模型 | 4 次验证通道及注册的 model/checkpoint 资产 | **EXECUTED** |

## 冻结的上游输入

离线预检基于上述 commit 下的生产方示例运行。以下 12 个文件决定训练负载身份，并非新写的替代实现：

| 上游路径 | 字节数 | SHA-256 |
|---|---:|---|
| `code/verl_rft_startup.sh` | 9,563 | `6068e57909376e1e88d3c9cfad6d63a6533bfbf5c39d464d0a6e18be54ff41c6` |
| `code/reasoning_train_rft.py` | 67,272 | `ff2b99cdf537f5111aebd44aed1920d4b0f4b3ff5251a6d1dc004f6148bc4ef9` |
| `code/jsonl_dataset.py` | 3,018 | `3437e7e366904117b69f2e3516669e34955cd7746319cc181b77c6f01e3952e2` |
| `code/retail_tool.py` | 3,703 | `d0a4c0e0a36db3660eb7232df3fd78ae8302e5b404166ed4f49358f17e81ed57` |
| `code/retail_tools.py` | 27,337 | `86ca1f537f4ed4cdc928e9f57d12d4419a029bef6a91124816842e2e6c535e74` |
| `code/retail_db.json` | 24,619 | `311e84f45a03f3707c7b8fe410a338564767fa3ba8d329e980f4c52dbbba44e3` |
| `code/retail_grader_rft_tools_v3.py` | 26,079 | `a298bce3de3bcf6f9b52747c08de7130214eb506f76ec601ea9c9c94f7b05fdb` |
| `code/retail_toolcall_reward.py` | 4,709 | `86284726df54071c16188952c888c06adbb86b4125e0cc20cb267a92dee2dd82` |
| `code/config/interaction_config/interaction_config_template.yaml` | 234 | `5c701cc09823073f3708893e4b5b17ff2614a5720f84afde5b95d9464d31c3aa` |
| `code/config/tool_config/tool_config_template.yaml` | 5,444 | `8ca14526300036332bab94d39650dec00081b37703c8eeb82e4f013e98321f64` |
| `data/train.jsonl` | 863,163 | `b1329f6b419617285c9cefe93f40e7015a6534196745b3f1568ddd2ce83885a1` |
| `data/validation.jsonl` | 196,329 | `6a587a65d2d29e4e40753488d4b25fc5c85aa41a15a5f99130f3000e7f874d59` |

数据集包含 **270 条训练记录与 62 条验证记录**。每条记录均通过同一套离线契约检查：`data_source`、包含 `user` 轮次的非空 role/content 消息列表、`reward_model.ground_truth` 以及对象类型的 `extra_info`。

## 保持一致的部分

- 数据集内容、奖励函数、工具定义和模型 URI。
- `${{inputs.*}}` 只读挂载，以及带单次运行后缀的 `${{outputs.*}}` 挂载。
- 单节点 `CommandJob`、Ray 端口 6379、Premium SLA 与自动扩缩容计数 1。
- 上游启动脚本中的 GRPO 超参数：batch 128、prompt/response 各 2,048 token、每条 prompt 采样 3 个 rollout、LoRA rank 64、`kl_coef=0.01`。
- SDK 调用链：先离线执行 `client.beta.jobs.validate(job).try_raise()`，再执行 `client.beta.jobs.create_or_update()`。

## 调整的部分与原因

| 相对上游 Configure 单元格的差异 | 证据 | 对实验身份的影响 |
|---|---|---|
| 使用 4 卡 NC96ads A100 v4，而非 Notebook 默认的 8 卡 ND96 | Portal 截图与实际拓扑 | 官方 SKU 映射允许的文档化绑定 |
| 镜像使用 `:15` 而非 `:20` | `troubleshooting_CN.md` 中的实测 tag 矩阵 | **DERIVED IMAGE**；保留产品训练路径，变更容器字节 |
| `verl 0.7.1`、`accelerate 1.14.0` | `image-build.json` 中的构建门禁 | 纯 Python 兼容层；CUDA 栈不变 |
| FSDP2 set 保护与 out-of-place 温度缩放 | patch 测试与镜像构建门禁 | fail-closed 且幂等的源码回移植 |
| 禁用 NCCL P2P 与 SHM | 两条 NCCL 传输路径均触发 CUDA 217 | 托管 hypervisor 下 PCIe A100 的拓扑适配 |
| vLLM 显存比例设为 `0.6` | 设为 `0.4` 时需 6.25 GiB 而仅剩 1.96 GiB | 显存预算适配 |
| 权重同步分桶设为 4,096 MB | Qwen3 embedding 张量 3.11 GB 超出默认 2,048 MB | 宽词表模型形状适配 |
| 开启 actor 分块熵计算 | 未开启时 4.37 GiB 瞬时分配 OOM | 显存适配；数值定义不变 |
| 日志后端改为 `console` | PyPI 版 verl 不含 `azureml` 追踪后端 | 移除 AzureML 指标上报；控制台日志作为权威来源 |

由于镜像和运行时做了兼容性适配，准确表述是：**使用官方训练负载与衍生兼容镜像完成的一次 Foundry Custom Code Training 作业**，而不是对 Notebook 默认镜像的原样重放。

## 结论边界

采集的证据证明：产品接收了作业、挂载了资产、拉起 Ray、加载了 Qwen3-14B、跑完全部 14 个计划的 GRPO 优化器 step、完成了第 0、5、10、14 步的 4 次验证并注册了模型与 checkpoint 产出。它**不证明**模型已收敛、质量有提升、可直接迁移到其他 SKU 或已达到生产就绪状态。第 0、5、10、14 步的验证序列如实呈现，不做趋势外推。
