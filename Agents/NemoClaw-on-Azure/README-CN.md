# NemoClaw 在 Azure 上：OpenClaw 沙箱部署、Azure OpenAI 本地代理与 Pi 架构实测

[![技术栈](https://img.shields.io/badge/%E6%8A%80%E6%9C%AF%E6%A0%88-NemoClaw%20v0.0.14%20%2B%20OpenShell%20v0.0.26%20%2B%20OpenClaw%20v2026.3.11-0078D4)](#目的)
[![环境](https://img.shields.io/badge/Azure%20VM-Ubuntu%2024.04%20%C2%B7%204%20vCPU%20%C2%B7%208%20GB%20RAM-0078D4)](#实现效果)
[![测试时间](https://img.shields.io/badge/%E6%B5%8B%E8%AF%95%E6%97%B6%E9%97%B4-2026%20%E5%B9%B4%204%20%E6%9C%88%20%C2%B7%20Alpha-0078D4)](#实现效果)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-20%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

能够自主执行 Shell 命令、读写文件并访问外部接口的编码与个人 AI Agent，在云端虚拟机上评估之前需要先解决宿主机隔离问题。本目录汇集了 2026 年 4 月的两项 Azure 实测：在 Azure Linux VM 上通过本地代理将 NVIDIA [NemoClaw](https://github.com/NVIDIA/NemoClaw)（[OpenShell](https://github.com/NVIDIA/OpenShell) 沙箱运行时与 [OpenClaw](https://openclaw.ai/)）接入 Azure OpenAI GPT-5.4，以及 2026 年 12 月 7 日并入本目录的早期章节 [`Pi-Agent-OpenClaw-Architecture/`](Pi-Agent-OpenClaw-Architecture/README-CN.md)（原始文件与 2026 年 4 月结论保持不变）。两部分合起来回答 4 个问题：

1. NemoClaw 能否在 Azure Linux VM 上安装并运行 OpenClaw 代理，需要多少虚拟机规格与磁盘空间？
2. NemoClaw 是否原生支持 Azure OpenAI，[`scripts/aoai-proxy.js`](scripts/aoai-proxy.js) 如何将 OpenAI 兼容请求转换为 Azure OpenAI GPT-5.4 格式？
3. 相比原生 OpenClaw，NemoClaw 增加了哪几层安全隔离，能否满足企业多用户或跨虚机部署？
4. 并入的 [`Pi-Agent-OpenClaw-Architecture/`](Pi-Agent-OpenClaw-Architecture/README-CN.md) 章节中，Pi 的极简架构、源码级工程特性和 OpenClaw 的 Azure 部署在实测中表现如何？

4 个问题的答案见[实现效果](#实现效果)。完整的 NemoClaw 部署指南、全部 8 个文档列出的推理提供者、与原生 OpenClaw 的 7 维对比、多用户能力矩阵以及 7 项已知限制见 [`docs/GUIDE_CN.md`](docs/GUIDE_CN.md)。离线验证说明见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。完整的 Pi 与 OpenClaw 架构分析见 [`Pi-Agent-OpenClaw-Architecture/README-CN.md`](Pi-Agent-OpenClaw-Architecture/README-CN.md)。要在本地运行离线测试或在 Azure VM 上复现，按[操作步骤](#操作步骤)执行。

```mermaid
graph LR
    A["OpenClaw Agent in Sandbox"] -->|"inference.local"| B["OpenShell Gateway (k3s)"]
    B -->|"Authorization: Bearer"| C["scripts/aoai-proxy.js (host :9100)"]
    C -->|"api-key + /openai/deployments/..."| D["Azure OpenAI / APIM (GPT-5.4)"]
```

图里画的是三层架构（NemoClaw CLI 与策略层、OpenShell k3s Gateway 运行时、受隔离的 OpenClaw 沙箱）经宿主机 Node.js 代理 [`scripts/aoai-proxy.js`](scripts/aoai-proxy.js) 接入 Azure OpenAI 的链路。沙箱内的代理只访问 `inference.local`，推理凭据留在宿主机 VM 上。这是原创解释图。

开始之前要知道四点：全部结论对应 2026 年 4 月的软件状态（仓库首次可见提交日期为 2026 年 6 月 15 日），测试版本为 NemoClaw `v0.0.14`、OpenShell `v0.0.26` 与 OpenClaw `v2026.3.11`；[NemoClaw](https://docs.nvidia.com/nemoclaw/latest/) 自 2026 年 3 月起仍处于 Alpha 阶段，非生产就绪，API 可能随时变更；2026 年 4 月的原始测试记录未记载具体 Azure 区域和各步骤安装耗时（下文标为未记录）；[`Pi-Agent-OpenClaw-Architecture/`](Pi-Agent-OpenClaw-Architecture/README-CN.md) 完整保留 2026 年 4 月原始文件与结论。

## 实现效果

按工作的先后顺序，4 个结果：

1. [NemoClaw 可手动安装到 Azure Linux VM，最低需要 12 至 15 GB 磁盘](#结果-1nemoclaw-可手动安装到-azure-linux-vm最低需要-12-至-15-gb-磁盘)：2026 年 4 月在 Ubuntu `24.04`（4 vCPU、8 GB RAM、1 TB 数据盘）上验证了 NemoClaw `v0.0.14`、OpenShell `v0.0.26` 和 OpenClaw `v2026.3.11`（`29dc654`），需要 Node.js `22.16+`、推荐 `40GB+` 磁盘，实际最低占用 `~12-15 GB`（基础镜像 `~3.8 GB`、构建镜像 `~3.8 GB`、k3s Gateway `~850 MB`、解压层 `~2-3 GB`）。
2. [端口 9100 上的本地代理将 NemoClaw 接入 Azure OpenAI GPT-5.4](#结果-2端口-9100-上的本地代理将-nemoclaw-接入-azure-openai-gpt-54)：Azure OpenAI 不在 NemoClaw 文档列出的 8 个推理提供者之内；在宿主机 `9100` 端口运行 [`scripts/aoai-proxy.js`](scripts/aoai-proxy.js) 将 `Authorization: Bearer` 转为 `api-key` 并改写 OpenAI 路径到 Azure OpenAI（`api-version=2025-04-01-preview`，默认 `gpt-5.4`），已在沙箱内通过 Azure OpenAI APIM 验证调用 GPT-5.4。
3. [NemoClaw 提供 4 层安全隔离，但仍为单用户 Alpha 软件](#结果-3nemoclaw-提供-4-层安全隔离但仍为单用户-alpha-软件)：强制执行默认拒绝的 YAML 出站网络策略、Landlock LSM `/sandbox` 只读、seccomp 与 `ulimit 512` 进程上限以及 Gateway 侧凭据注入，但自 `2026` 年 3 月起仍为单用户单沙箱 Alpha 软件，不原生提供按用户隔离的沙箱、跨虚机管理、中央管理面板或 RBAC。
4. [Pi Agent 与 OpenClaw 章节验证 23 个提供商、833 个模型与 GPT-5.4 编码任务](#结果-4pi-agent-与-openclaw-章节验证-23-个提供商833-个模型与-gpt-54-编码任务)：在 Node `22` 上安装 `@mariozechner/pi-coding-agent`（`257` 个包耗时 `13` 秒），实测确认 4 个默认工具（共 7 个）、`23` 个提供商（`10` 种 API 适配器）、`833` 个预配置模型、`24` 行系统提示词（低于声明的 `50` 行）、约 `300` 行上下文压缩（`200K` 压至约 `22K` token）、约 `336` 行模糊编辑匹配、经 APIM 调用 Azure OpenAI GPT-5.4 返回 `Paris`、自主完成 `fibonacci(10) = 55` 编码验证，以及 OpenClaw 的 `20+` 通信渠道（在 Azure OpenAI 上需显式指定 `openai-completions` 规避 `400 Bad Request`）。

数据来源：结果 1 至 3 来自 2026 年 4 月 Azure Linux VM 实测记录 [`docs/GUIDE_CN.md`](docs/GUIDE_CN.md) 与代理源码 [`scripts/aoai-proxy.js`](scripts/aoai-proxy.js)。结果 4 来自 2026 年 4 月的源码分析与实测记录 [`Pi-Agent-OpenClaw-Architecture/README-CN.md`](Pi-Agent-OpenClaw-Architecture/README-CN.md)。离线结构、语法与数字一致性测试见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。

### 结果 1：NemoClaw 可手动安装到 Azure Linux VM，最低需要 12 至 15 GB 磁盘

NemoClaw 没有官方 Azure 部署路径，但在 2026 年 4 月的实测中可以手动安装到 Azure Linux VM。沙箱镜像压缩体积约 4 GB，叠加构建镜像与 k3s 运行时后最低需要 12 至 15 GB 空间，因此 30 GB 系统盘必须先将 Docker 与 k3s 数据迁移至数据盘（见 [`docs/GUIDE_CN.md`](docs/GUIDE_CN.md#磁盘空间注意事项)）。

| VM 或存储组件 | 实测配置或最低空间需求 |
|---|---|
| 2026 年 4 月测试 VM | Azure Linux VM，Ubuntu 24.04，4 vCPU，8 GB RAM，1 TB 数据盘（区域未记录） |
| 实测软件栈版本 | NemoClaw `v0.0.14`、OpenShell `v0.0.26`、OpenClaw `v2026.3.11`（`29dc654`） |
| 最低 VM 前置条件 | 推荐 Ubuntu 24.04、4 vCPU、8 GB RAM、`40GB+` 磁盘、Docker、Node.js `22.16+` |
| 沙箱基础镜像 | `~3.8 GB` |
| 构建后的沙箱镜像 | `~3.8 GB` |
| OpenShell Gateway（k3s） | `~850 MB` |
| k3s 解压层与最低合计 | 解压层 `~2-3 GB`；最低合计 `~12-15 GB` |

完成初始化并进入沙箱后记录的代理响应（见 [`docs/GUIDE_CN.md`](docs/GUIDE_CN.md#预期输出)）：

```text
OpenClaw 2026.3.11 (29dc654)

Hello! I'm your AI assistant running inside a secure NemoClaw sandbox.
```

局限：2026 年 4 月仅记录了单台 Ubuntu 24.04 VM 的部署结果，未记录具体 Azure 区域及各步骤安装耗时。

### 结果 2：端口 9100 上的本地代理将 NemoClaw 接入 Azure OpenAI GPT-5.4

NemoClaw 文档列出 8 个推理提供者（NVIDIA Endpoints、OpenAI、Other OpenAI-compatible、Anthropic、Google Gemini、Local Ollama、Local vLLM、Local NVIDIA NIM），不原生包含 Azure OpenAI（见 [`docs/GUIDE_CN.md`](docs/GUIDE_CN.md#支持的推理提供者)）。在宿主机 VM 上运行 [`scripts/aoai-proxy.js`](scripts/aoai-proxy.js) 后，可通过 NemoClaw 的「Other OpenAI-compatible endpoint」接入经由 APIM 的 Azure OpenAI GPT-5.4，无需改动 NemoClaw 本身。

| 路由字段或路径 | NemoClaw 发出的 OpenAI 兼容请求 | `scripts/aoai-proxy.js` 输出的 Azure OpenAI 格式 |
|---|---|---|
| 认证请求头 | `Authorization: Bearer <key>` | `api-key: <key>`（删除 `authorization` 与 `connection` 头） |
| Chat Completions 路径 | `/v1/chat/completions` 或 `/chat/completions` | `/openai/deployments/{AOAI_MODEL}/chat/completions?api-version=2025-04-01-preview` |
| Responses 路径 | `/v1/responses` 或 `/responses` | `/openai/responses?api-version=2025-04-01-preview` |
| Models 路径 | `/v1/models` 或 `/models` | `/openai/models?api-version=2025-04-01-preview` |
| 默认监听地址与环境变量 | `http://127.0.0.1:9100` 或 `http://localhost:9100/v1` | 监听 `0.0.0.0:9100`；支持 `AOAI_BASE`、`AOAI_PATH_PREFIX=/openai`、`AOAI_API_VERSION=2025-04-01-preview`、`AOAI_MODEL=gpt-5.4`、`PROXY_PORT=9100` |

局限：[`scripts/aoai-proxy.js`](scripts/aoai-proxy.js) 改写对话路径时读取环境变量 `AOAI_MODEL`（默认 `gpt-5.4`），不解析请求 JSON 体中的 `model` 字段；监听地址为 `0.0.0.0:9100` 而非仅本机回环；若未覆盖 `AOAI_BASE` 的默认占位符 `https://<your-aoai-resource>.openai.azure.com`，代理会返回 HTTP `502`（`Proxy error: ...`）。

### 结果 3：NemoClaw 提供 4 层安全隔离，但仍为单用户 Alpha 软件

OpenClaw 可以不借助 NemoClaw 直接安装在任意机器上。NemoClaw 在外层增加了 4 层隔离防护，并从运行时镜像中移除了编译工具链（`gcc`、`g++`、`make`）与 `netcat`（见 [`docs/GUIDE_CN.md`](docs/GUIDE_CN.md#安全特性)）：

| 安全隔离层 | 强制执行机制 | 运行时能否热更新 |
|---|---|---|
| 网络 | 默认拒绝全部出站连接，使用 YAML 策略；未列出主机需操作者审批 | 是 |
| 文件系统 | Landlock LSM；`/sandbox` 与代理主目录只读，仅声明路径可写 | 否（创建时锁定） |
| 进程 | seccomp 系统调用过滤、`ulimit 512` 进程上限、禁止提权 | 否（创建时锁定） |
| 推理 | 全部推理调用经 OpenShell Gateway（`inference.local`）转发，API Key 留在宿主机 | 是 |

2026 年 4 月记录的多用户与运维边界（见 [`docs/GUIDE_CN.md`](docs/GUIDE_CN.md#多用户能力) 与 [`docs/GUIDE_CN.md`](docs/GUIDE_CN.md#已知限制)）：NemoClaw 自 2026 年 3 月起为单用户单沙箱 Alpha 软件。多个用户只能通过 Telegram、Discord、Slack 等 Bot 渠道共享同一个 Agent 上下文，用户间无隔离；按用户独立沙箱、跨虚机管理、中央管理面板与 RBAC 均不原生支持。Kubernetes 多 Pod 为实验特性且需要特权 DinD Pod。与原生 OpenClaw 的完整 7 维对比表及全部 7 项已知限制见 [`docs/GUIDE_CN.md`](docs/GUIDE_CN.md#nemoclaw-vs-原生-openclaw)。

### 结果 4：Pi Agent 与 OpenClaw 章节验证 23 个提供商、833 个模型与 GPT-5.4 编码任务

并入的 [`Pi-Agent-OpenClaw-Architecture/`](Pi-Agent-OpenClaw-Architecture/README-CN.md) 章节拆解了 OpenClaw 底层 7 个包组成的 `pi-mono` 仓库，并在 2026 年 4 月实测核验了核心声明与 Azure OpenAI 部署：

| Pi 或 OpenClaw 验证维度 | 原声明或范围 | 2026 年 4 月实测或源码结果 |
|---|---|---|
| CLI 安装 | `npm install -g @mariozechner/pi-coding-agent` | 在 Node `22` 上安装 `257` 个包，耗时 `13` 秒 |
| 工具集规模 | 4 个默认工具、7 个可用工具 | `pi --help` 确认默认 `read,bash,edit,write` 加可选 `grep,find,ls`，合计 7 个 |
| 模型提供商与模型库 | `pi-ai` 支持 `22+` 提供商（`10` 种 API 适配器） | `getProviders()` 返回 `23` 个提供商；`getModels()` 返回 `833` 个预配置模型（`OpenRouter: 253`、`Bedrock: 87`） |
| 系统提示词长度 | 不足 `50` 行 | `buildSystemPrompt()` 实际输出 `24` 行（含工具列表） |
| 源码级工程价值 | 超越基础工具循环的 7 项能力 | 上下文压缩（约 `300` 行，`200K` token 压至约 `22K`，`keepRecentTokens: 20000`、`reserveTokens: 16384`，对应 GPT-5.4 的 `272K` 窗口）与两级模糊编辑匹配（约 `336` 行） |
| Azure OpenAI GPT-5.4 实测 | `@mariozechner/pi-ai` 经 APIM 调用（`openai-completions`） | 对话测试返回 `Paris`；自主编码代理创建 `/tmp/pi-test/fib.py` 并运行验证 `fibonacci(10) = 55` |
| OpenClaw 多渠道与 Azure 排障 | 在 Pi 之上扩展 `20+` 渠道（微信插件 `@tencent-weixin/openclaw-weixin`，需 OpenClaw `>= 2026.3.22`） | Azure OpenAI 需显式配置 `openai-completions` 避免 `openai-responses` 触发 `400 Bad Request`；Windows Service Session `0` 无法直接运行非无头 Playwright |

局限：该章节的实测对应 2026 年 4 月的包版本（`@mariozechner/pi-coding-agent`、`@mariozechner/pi-ai` 与 OpenClaw `>= 2026.3.22`），本地离线测试不会重新执行在线调用。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 安装 Docker 与 NemoClaw（第 2 步） | Azure Linux VM：Ubuntu 24.04、4 vCPU、8 GB RAM、1 TB 数据盘；VM 规格和区域未记录 | 未记录 | 未计算：VM 规格未记录 |
| 启动 [`scripts/aoai-proxy.js`](scripts/aoai-proxy.js) 并验证 `/v1/chat/completions`（第 3 步） | 同一台 VM，在沙箱外的宿主机上；经 APIM 调用 Azure OpenAI GPT-5.4 | 未记录 | 未计算：VM 规格和 Azure OpenAI token 用量未记录 |
| 初始化 NemoClaw、连接沙箱并发送测试消息（第 4 步） | 同一台 VM 的 OpenShell 沙箱内；经 APIM 调用 Azure OpenAI GPT-5.4 | 未记录 | 未计算：VM 规格和 Azure OpenAI token 用量未记录 |
| 安装 `@mariozechner/pi-coding-agent`（Pi 章节） | Node 22；机器未记录 | 13 秒（257 个包） | 未计算：机器未记录 |
| 用 `pi --help`、`getProviders()`、`getModels()` 和 `buildSystemPrompt()` 核验 Pi 的声明（Pi 章节） | 机器未记录 | 未记录 | 未计算：机器未记录 |
| 通过 Pi 调用 GPT-5.4：返回 `Paris` 的对话测试，以及验证 `fibonacci(10) = 55` 的编码任务（Pi 章节） | 机器未记录；经 APIM 调用 Azure OpenAI GPT-5.4 | 未记录 | 未计算：机器和 Azure OpenAI token 用量未记录 |
| 部署 OpenClaw：前置 Caddy 或 Tailscale 反向代理，经 APIM 调用 GPT-5.4（Pi 章节） | Azure；主机规格和区域未记录 | 未记录 | 未计算：主机规格和 Azure OpenAI token 用量未记录 |
| 运行离线测试（第 1 步） | 本机：Python 3 标准库，Node.js 可选 | 20 项测试不足 1 秒（2026 年 12 月 8 日） | 不产生 Azure 费用 |

数据来源：NemoClaw 各行来自 [`docs/GUIDE_CN.md`](docs/GUIDE_CN.md)，Pi 各行来自 Pi 章节第 [8](Pi-Agent-OpenClaw-Architecture/README-CN.md#8-在-azure-上部署) 节和第 [10](Pi-Agent-OpenClaw-Architecture/README-CN.md#10-实测验证) 节，都写于 2026 年 4 月。其中唯一记录的耗时是安装命令下的 `# 257 个包，13 秒完成`；两处都没有记录 VM 规格和区域。离线测试耗时是 2026 年 12 月 8 日按第 1 步实测的，环境是 Python 3.13，`PATH` 上有 Node.js：unittest 报告 20 项测试用时 0.177 秒，整条命令连同解释器启动用时 0.36 秒。表中没有一行算出费用，因为按目录价计算需要记录下来的 VM 规格和运行时长。价格来源是 Azure Retail Prices API（Linux 按需付费，2026 年 12 月 8 日读取）；这次读取只包含 GPU VM 规格，没有第 2 步建议的 `Standard_D4s_v3` 的价格，创建 VM 前先查它在你所在区域的价格。这些数字不含存储（1 TB 数据盘）、网络、空闲时间和 Azure OpenAI GPT-5.4 token 费用，2026 年 4 月的记录里没有这些数据。

## 操作步骤

以下步骤先在本地运行离线单元测试，再在 Azure Linux VM 上复现 NemoClaw 与 Azure OpenAI GPT-5.4 集成。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本机 | 拉取本目录并运行离线测试 | `git sparse-checkout set Agents/NemoClaw-on-Azure`、`python -m unittest discover -s tests -v` | 测试耗时不足 1 秒 |
| 2 | Azure Linux VM | 安装 Docker 与 NemoClaw（30 GB 系统盘先迁 Docker 目录） | `sudo apt-get install -y docker.io`、`curl -fsSL https://www.nvidia.com/nemoclaw.sh \| bash` | 未记录 |
| 3 | Azure Linux VM（宿主机） | 启动 [`scripts/aoai-proxy.js`](scripts/aoai-proxy.js) 并验证 `/v1/chat/completions` | `export AOAI_BASE=...`、`node scripts/aoai-proxy.js &`、`curl -s http://127.0.0.1:9100/v1/chat/completions ...` | 未记录 |
| 4 | Azure Linux VM | 初始化 NemoClaw 指向本地代理，连接沙箱并发送测试消息 | `nemoclaw onboard --non-interactive`、`nemoclaw my-assistant connect`、`openclaw agent ...` | 未记录 |

前置条件：

- **仅离线测试（第 1 步）。** Python 3 标准库（若已安装 Node.js 会自动附带运行 `node --check scripts/aoai-proxy.js`），无需 Azure 订阅、API Key 或网络访问。
- **Azure Linux VM（第 2 至第 4 步）。** 推荐 Ubuntu 24.04，最低 4 vCPU、8 GB RAM、`40GB+` 磁盘（若 OS 盘为 30 GB，需挂载数据盘，如 2026 年 4 月实测使用的 1 TB 数据盘）。
- **VM 软件。** 已启动的 Docker（`docker.io`）与 Node.js `22.16+`（官方安装脚本会通过 `nvm` 自动安装）。
- **Azure OpenAI 端点。** Azure OpenAI 或 Azure API Management 端点 URL（`AOAI_BASE`）、模型部署名（`AOAI_MODEL`，默认 `gpt-5.4`）及对应密钥。

### 1. 获取代码并运行离线测试

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/NemoClaw-on-Azure
cd Agents/NemoClaw-on-Azure

python -m unittest discover -s tests -v
```

预期末尾输出（不访问网络与 Azure）：

```text
Ran 20 tests in <n>s

OK
```

### 2. 在 Azure Linux VM 上安装 Docker 与 NemoClaw

在 Azure Linux VM（Ubuntu 24.04，`Standard_D4s_v3` 或同类机型）上安装 Docker，并仅使用 NVIDIA 官方安装脚本：

```bash
# 安装并启动 Docker
sudo apt-get update && sudo apt-get install -y docker.io
sudo systemctl enable --now docker

# 可选：若系统盘仅 30 GB，安装 NemoClaw 前先将 Docker 数据迁移到数据盘
# sudo systemctl stop docker docker.socket
# sudo mkdir -p /data/docker && sudo rsync -aP /var/lib/docker/ /data/docker/
# sudo rm -rf /var/lib/docker && sudo ln -s /data/docker /var/lib/docker
# sudo systemctl start docker

# 通过官方脚本安装 NemoClaw（不要运行 npm install -g nemoclaw）
curl -fsSL https://www.nvidia.com/nemoclaw.sh | bash
source ~/.bashrc
```

### 3. 启动本地 Azure OpenAI 代理

在宿主机 VM（沙箱外部）配置真实的 `AOAI_BASE` 与 `AOAI_MODEL` 后启动代理：

```bash
export AOAI_BASE="https://<your-aoai-resource>.openai.azure.com"
export AOAI_MODEL="gpt-5.4"
node scripts/aoai-proxy.js &

# 验证面向 Azure OpenAI 的 Header 与路径转换
curl -s http://127.0.0.1:9100/v1/chat/completions \
  -H "Authorization: Bearer <your-apim-key>" \
  -H "Content-Type: application/json" \
  -d '{"model":"gpt-5.4","messages":[{"role":"user","content":"hello"}],"max_completion_tokens":10}'
```

预期代理启动日志（来自 [`scripts/aoai-proxy.js`](scripts/aoai-proxy.js)）：

```text
AOAI proxy on http://0.0.0.0:9100
Target: https://<your-aoai-resource>.openai.azure.com/openai (model: gpt-5.4)
Authorization: Bearer → api-key | OpenAI paths → AOAI paths
```

### 4. 完成 NemoClaw 初始化并在沙箱内验证对话

将 NemoClaw 配置指向本地代理，进入沙箱并发送一条验证消息：

```bash
NEMOCLAW_PROVIDER=custom \
NEMOCLAW_ENDPOINT_URL="http://localhost:9100/v1" \
NEMOCLAW_MODEL="gpt-5.4" \
COMPATIBLE_API_KEY="<your-key>" \
nemoclaw onboard --non-interactive

nemoclaw my-assistant connect
openclaw agent --agent main -m "Hello!" --session-id test
```

沙箱内预期输出（见 [`docs/GUIDE_CN.md`](docs/GUIDE_CN.md#预期输出)）：

```text
OpenClaw 2026.3.11 (29dc654)

Hello! I'm your AI assistant running inside a secure NemoClaw sandbox.
```

### 某一步停下来时

| 看到的现象 | 处理方法 |
|---|---|
| `scripts/aoai-proxy.js` 返回 `Proxy error: <message>`（HTTP `502`） | 导出真实的 `AOAI_BASE` 环境变量（不要保留 `https://<your-aoai-resource>.openai.azure.com` 占位符），并确认宿主机 VM 到上游的 HTTPS 连通性 |
| `nemoclaw onboard` 里找不到 Azure OpenAI 选项 | 在宿主机运行 `scripts/aoai-proxy.js`，初始化时选择 `"Other OpenAI-compatible endpoint"`（或 `NEMOCLAW_PROVIDER=custom`）并填入 `http://127.0.0.1:9100` 或 `http://localhost:9100/v1` |
| `npm install -g nemoclaw` 装出了假空包 | 卸载该包，只使用官方安装脚本 `curl -fsSL https://www.nvidia.com/nemoclaw.sh \| bash` |
| 30 GB 系统盘在构建镜像或启动 k3s 时空间不足 | 挂载数据盘（推荐 40 GB+，最低实占 12 至 15 GB），将 `/var/lib/docker` 迁移至 `/data/docker` 并建软链后重启 Docker |
| SSH 隧道下 Web Dashboard 设备配对失败 | 改用沙箱内 CLI（`openclaw agent`）或交互式 TUI（`openclaw tui`） |
| Pi 或 OpenClaw 调 Azure OpenAI 报带 reasoning token 的 `400 Bad Request` | 在 Provider 配置中显式指定 `openai-completions` 模式，并通过 APIM Inbound Policy 或 fetch 拦截器补齐 `?api-version=` |
| Playwright 浏览器自动化在 Windows Service 下失败 | Windows Session `0` 无法交互桌面；改在前台用户会话、WSL 或容器内以 `--headless` 运行 OpenClaw |
