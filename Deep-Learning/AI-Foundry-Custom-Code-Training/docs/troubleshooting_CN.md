# NC96ads A100 拓扑兼容性排障指南

[English](troubleshooting.md) · 返回 [中文 README](../README-CN.md) / [English README](../README.md)

本指南记录在单个托管 NC96ads A100 v4 节点上跑通 VERL 示例所需的镜像、依赖、显存与互连配置。所有观测仅对应下方标注日期的软件栈；其他 Foundry GPU 型号或更新的官方镜像应以各自驱动与包版本重新验证。

每条观测对应的环境：4× A100 80GB **PCIe**（无 NVLink）、驱动 `570.195.03`、最高 CUDA 12.8、`verl 0.7.1`、`transformers 5.8.1`、`torch 2.10+cu128`、`NCCL 2.27.5`、`Qwen/Qwen3-14B`（vocab 151936、hidden 5120、intermediate 17408）、LoRA rank 64、开启 gradient checkpointing、`entropy_coeff=0`。

## 速查索引

| 报错特征 | 跳转 |
|---|---|
| `CUDA driver too old (found version 12080)` | [镜像矩阵](#先选一个-cuda-版本与节点驱动匹配的镜像) |
| `Parameter.__new__() ... '_is_hf_initialized'` | [1](#1-将-accelerate-与-transformers-v5-参数元数据对齐) |
| `'set' object is not subscriptable` | [2](#2-_no_split_modules-变成了-set) |
| `Cuda failure 217 'peer access is not supported'` | [3](#3-nccl-的-p2p-与-shm-两条路径都会调用-peer-access) |
| `KV cache is needed, but only ... available` | [4](#4-vllm-剩余空间不足以分配-kv-cache) |
| `too large for the 2048 MB bucket` | [5](#5-权重传输分桶过小) |
| `OutOfMemoryError` 出现在 `entropy_from_logits` | [6](#6-即使系数为-0熵仍会被物化计算) |
| `SqueezeBackward1 is a view and is being modified inplace` | [7](#7-原地温度缩放触发视图修改报错) |

---

## 先选一个 CUDA 版本与节点驱动匹配的镜像

这一项排在编号问题之前，因为它决定容器能否启动。同一天、同一计算节点、同一驱动下实测 5 个官方 tag：

| 镜像 | torch | 编译 CUDA | `cuda_is_available` | 结果 |
|---|---|---|---|---|
| `acft-rft-training:20` *（实测 commit 时的模板默认值）* | 2.11.0+cu130 | 13.0 | **false** | CUDA 13.0 要求高于实测节点的驱动版本 |
| `acft-rft-training:18` | 2.11.0+cu130 | 13.0 | **false** | 与 `:20` 相同的驱动/运行时边界 |
| `acft-rft-training:19` | — | — | — | 启动导入兼容检查中断，报 `ValueError: Either a revision or a version must be specified.` |
| `acft-rft-training:23` | — | — | — | 探针仅产生平台计算元数据，无用户进程日志 |
| `acft-rft-training:15` | 2.10.0+cu128 | 12.8 | **true** | CUDA 可用；需对齐 verl 与 transformers 版本 |
| `acft-hf-nlp-gpu:122` *（SFT 参考镜像）* | 2.8.0+cu126 | 12.6 | **true** | 用作对照，证明节点本身健康 |

节点驱动为 `570.195.03`，最高支持 CUDA **12.8**。针对 CUDA 13.0 编译的 torch 能成功 import，但随后报无可用设备，而且报错会由 4 个 worker 进程同时抛出，而非加载器报错。先检查编译 CUDA 版本可以把驱动边界和分布式故障区分开。

`:15` 是实测中 CUDA 匹配的 tag，但它内置 `verl 0.7.0` 和 `transformers 5.8.1`。`verl 0.7.0` 仍在导入 transformers v5 已移除的 `AutoModelForVision2Seq`。已验证方案保留 `:15` 的 CUDA 12.8 底层栈，仅替换纯 Python 的 `verl` 包，不动 torch 和 vLLM：

```dockerfile
FROM mcr.microsoft.com/azureml/curated/acft-rft-training:15@sha256:38f3766a5056d43a0be699986ad3613cec0d247405455046346c2051d62f65ac
RUN pip install --no-deps --no-cache-dir verl==0.7.1
```

`--no-deps` 是安全边界：去掉它会让 pip 在可用的 CUDA 构建下重装其他版本的 torch。验证必须在真实 GPU 节点执行，构建机没有 GPU，`cuda_is_available` 在构建期没有参考意义：

```python
import torch
print(torch.__version__, torch.version.cuda, torch.cuda.is_available(), torch.cuda.device_count())
```

下文所有条目均基于该镜像。

---

## 1. 将 accelerate 与 transformers v5 参数元数据对齐

```
TypeError: Parameter.__new__() got an unexpected keyword argument '_is_hf_initialized'
```

transformers v5 会给参数附加 `_is_hf_initialized` 标记。旧版 `accelerate` 将该参数透传给 `torch.nn.Parameter`，而后者不接受该关键字。模型初始化在物化完 443 个权重中的第 97 个后才中断，因此报错出现在构建开始较久之后。

```bash
pip install --no-deps accelerate==1.14.0
```

`--no-deps` 防止 pip 破坏已验证的 torch 和 transformers 依赖栈。

## 2. `_no_split_modules` 变成了 set

```
TypeError: 'set' object is not subscriptable
  verl/utils/fsdp_utils.py, in apply_fsdp2
```

transformers v5 将 `_no_split_modules` 从 list 改成了 set，而 verl 在为 FSDP2 选择 transformer 层类时用下标 `[0]` 访问它。

[`patches/01-fsdp2-set-guard`](../patches/01-fsdp2-set-guard) 在索引前先将其转为 list，与上游 verl 修复一致；当且仅当匹配唯一锚点时才会写入。

## 3. NCCL 的 P2P 与 SHM 两条路径都会调用 peer access

```
transport/shm.cc:590 NCCL WARN Cuda failure 217
  'peer access is not supported between these two devices'
```

在 hypervisor 下的 PCIe A100 上，`cudaDeviceEnablePeerAccess` 调用失败。仅禁用 P2P **不够**：NCCL 2.27.5 的共享内存传输路径也会在 `shm.cc:590` 调用同一个 API，返回完全相同的 217 错误。设置 `NCCL_SHM_USE_CUDA_MEMCPY=0` 无法绕过该问题。

```bash
export NCCL_P2P_DISABLE=1
export NCCL_SHM_DISABLE=1
export NCCL_DEBUG=INFO
```

保留 `NCCL_DEBUG=INFO` 可以打印实际选中的传输通道；告警里的源文件名（`shm.cc` 对比 `net_socket.cc`）能直接定位故障归属。

> 去掉 `NCCL_SHM_DISABLE=1` 的单变量探针在 `shm.cc:590` 复现了错误 217，证实两个开关在该拓扑上缺一不可。

## 4. vLLM 剩余空间不足以分配 KV cache

```
ValueError: ... 6.25 GiB KV cache is needed, but only 1.96 GiB is available
```

每张卡先加载完整 14B 权重，再划分 KV cache。`gpu_memory_utilization` 过低时，余量不足以容纳目标序列长度所需的 KV cache。

```
actor_rollout_ref.rollout.gpu_memory_utilization=0.6
```

**这一比例有双向代价。** vLLM 与 FSDP actor 共享同一张 80 GB 显存——把 vLLM 占比提到 0.6 后，actor 侧仅余约 31 GB，从而暴露第 6 节的显存约束。必须把两侧视作统一预算，完整拆分见 [主 README](../README-CN.md#显存预算)。

## 5. 权重传输分桶过小

```
Weight model.embed_tokens.weight(151936, 5120) fp32 = 3.11GB
  is too large for the 2048 MB bucket.
  Please increase rollout.update_weights_bucket_megabytes
```

`151936 × 5120 × 4 B ≈ 3.11 GB`，超过默认的 2048 MB 分桶。宽词表模型都会碰到这一限制。

在实测包版本中，该配置键的真实路径比报错提示多一层 `checkpoint_engine`：

```
actor_rollout_ref.rollout.checkpoint_engine.update_weights_bucket_megabytes=4096
```

如果按报错里的短路径传参，Hydra 会提示 *“To append to your config use `+actor_rollout_ref.rollout.update_weights_bucket_megabytes=...`”*。采纳 `+` 前缀会**合法新增一个任何 dataclass 都不读取的键**：配置合成通过、作业启动，约两分钟后在配置绑定时失败：

```
TypeError: RolloutConfig.__init__() got an unexpected keyword argument
           'update_weights_bucket_megabytes'
```

此时 Ray worker 已退出，NCCL 在上面叠加约 200 行 `NET/Socket : unable to allocate requests`。那些传输告警只是下游连锁症状，不是根因。

[`tools/inspect_config_path.ps1`](../tools/inspect_config_path.ps1) 可从运行时配置转储还原真实点分路径，不必盲信报错文本。

## 6. 即使系数为 0，熵仍会被物化计算

```
torch.OutOfMemoryError: CUDA out of memory. Tried to allocate 4.37 GiB
  verl/utils/torch_functional.py, in entropy_from_logits
    entropy = torch.logsumexp(logits, dim=-1) - torch.sum(pd * logits, dim=-1)
```

`entropy_from_logits` 会物化 `[tokens, vocab]` 张量。在 vocab 151936、约 7 700 packed token 时，fp32 占用 4.37 GiB，超出 vLLM 预留后剩余的约 3.9 GiB 余量。verl 内置了分块实现，默认关闭：

```
actor_rollout_ref.actor.entropy_from_logits_with_chunking=True
```

该键在 `ref` 和 `critic.model.fsdp_config` 下也有同名项。由于报错调用栈经过 `fsdp_workers.compute_log_prob → self.actor.compute_log_prob`，真正生效的是 **actor** 下这一项。

本配置中 `entropy_coeff=0`，但未开启分块前仍会完整分配该张量再乘以零。

## 7. 原地温度缩放触发视图修改报错

```
RuntimeError: Output 0 of SqueezeBackward1 is a view and is being modified inplace.
  This view was created inside a custom Function ... This behavior is forbidden.
  You can fix this by cloning the output of the custom Function.
    verl/workers/actor/dp_actor.py, in _forward_micro_batch
      logits_rmpad.div_(temperature)
```

`logits.squeeze(0)` 返回视图，`.div_()` 原地修改它。两个调用方会执行这一行：

| 调用方 | Autograd 状态 | 结果 |
|---|---|---|
| `compute_log_prob` | 位于 `torch.no_grad()` 内 | 通过——不追踪视图 |
| `update_policy` | 开启 | **被 PyTorch 拒绝** |

开启 gradient checkpointing 后，logits 来自自定义 autograd `Function`。原地修改视图会破坏自定义反向传播并静默算错梯度，因此 PyTorch 主动抛错拦截。

因为 `compute_log_prob` 先执行且能通过，该问题只有在前 6 项全修通并进入首个优化器 step 时才会暴露，因此排在最后。

[`patches/02-dp-actor-out-of-place`](../patches/02-dp-actor-out-of-place) 将每条独立语句改写为 `x = x.div(temperature)`：数值等价，以新分配替代视图别名；若遇到非独立语句则中止。

---

## 阅读多进程日志的两条经验

**刷屏最多的报错往往是最后发生的症状。** 第 5 节的真实根因是一行 `TypeError`，埋在约 200 行因 worker 退出触发的 NCCL 告警下面。按出现频次排序只能看到症状，按调用栈排序才能找到根因。

**控制面耗时不等于真实进度。** 控制面作业状态比容器事件滞后 2 到 3 分钟。两次同样显示「约 3 分钟失败」的运行，根因可能完全不同。

[`tools/scan_job_log.ps1`](../tools/scan_job_log.ps1) 会折叠连续重复刷屏，方便直接定位几 MB 日志中的第一条真实异常。
