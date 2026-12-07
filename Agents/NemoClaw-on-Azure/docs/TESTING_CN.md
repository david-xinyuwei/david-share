# 测试说明

[English](TESTING.md) · 返回 [README](../README-CN.md) · [English README](../README.md)

本页说明离线检查证明了什么、每个测试类断言的内容、README 里的数字如何追溯回本目录源文件，以及哪些内容未在本地测试。

## 检查项

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线单元测试 | `python -m unittest discover -s tests -v` | 仅 Python 3 标准库（若已安装 `node` 则附带运行 `node --check`） | 目录与双语文件结构、`scripts/aoai-proxy.js` 语法/默认值/占位符安全与 Header/路径改写规则、README 与源文件的数字一致性、双语结构一致性，以及根目录与 `docs/` 页面的相对链接和页内锚点解析 | 真实 Azure Linux VM 部署、Docker/k3s 沙箱启动或真实 Azure OpenAI 在线响应 |
| 代理 JavaScript 语法检查 | `node --check scripts/aoai-proxy.js` | Node.js | `scripts/aoai-proxy.js` 语法解析通过、无语法错误 | 上游 Azure OpenAI 鉴权或 APIM 策略行为 |
| 在线 Azure VM 与 AOAI 验证 | [README](../README-CN.md#操作步骤) 第 2 至第 4 步 | Azure Linux VM（Ubuntu 24.04、4 vCPU、8 GB RAM、40 GB+ 磁盘）、Docker、Node.js 22.16+、Azure OpenAI 端点和密钥 | NemoClaw 安装、OpenShell 沙箱启动、`scripts/aoai-proxy.js` 转发以及通过 Azure OpenAI GPT-5.4 收到 OpenClaw 代理回复 | 企业多用户隔离或生产可用性（NemoClaw 为 Alpha 软件） |

## 离线测试

```bash
python -m unittest discover -s tests -v
```

20 项测试只使用 Python 标准库（`unittest`、`pathlib`、`re`、`shutil`、`subprocess`、`urllib.parse`），不访问网络，不需要 Azure 凭据，也不会修改仓库中的任何文件。

| 测试类 | 数量 | 断言的内容 |
|---|---|---|
| `RepositoryStructureTests` | 4 | 根目录同时存在 `README.md` 和 `README-CN.md`（不存在冲突的 `README_CN.md`）；`docs/GUIDE.md`、`docs/GUIDE_CN.md`、`docs/TESTING.md` 和 `docs/TESTING_CN.md` 均存在且中文文档同时回链 `../README-CN.md` 和 `../README.md`；并入章节 `Pi-Agent-OpenClaw-Architecture/` 完整保留三个文件（`README.md`、`README-CN.md`、`EXTERNAL-SOURCES.md`）；`scripts/aoai-proxy.js` 存在且为合法 UTF-8 文本 |
| `ProxyScriptStaticTests` | 5 | 核实 `scripts/aoai-proxy.js` 以 JSDoc 注释开头（无 shebang，需通过 `node scripts/aoai-proxy.js` 运行）；检查默认常量（`AOAI_BASE` 占位符 `https://<your-aoai-resource>.openai.azure.com`、`AOAI_PATH_PREFIX=/openai`、`AOAI_API_VERSION=2025-04-01-preview`、`AOAI_MODEL=gpt-5.4`、`PROXY_PORT=9100`）并确认无真实密钥硬编码；确认仅依赖 Node.js 内置模块（`http`、`https`、`url`）；检查 Bearer 转 `api-key`、`authorization`/`connection` 剥离与 HTTP 502 错误处理；当 `PATH` 中存在 `node` 时执行 `node --check scripts/aoai-proxy.js`（否则回退为括号平衡检查） |
| `ProxyRoutingSimulationTests` | 5 | 按 `scripts/aoai-proxy.js` 中的路由分支验证路径与请求头改写规则：`/v1/chat/completions` 与 `/chat/completions` 映射到 `/openai/deployments/{AOAI_MODEL}/chat/completions?api-version=...`，`/v1/responses` 与 `/responses` 映射到 `/openai/responses?api-version=...`，`/v1/models` 与 `/models` 映射到 `/openai/models?api-version=...`，回退分支去掉前缀 `/v1` 并按 `?` 或 `&` 附加 `api-version`，以及 `Authorization: Bearer <token>` 改写为 `api-key: <token>` |
| `EvidenceNumberParityTests` | 4 | `README.md` 和 `README-CN.md` 的结果汇总列表中每一个多位数或小数都能回到本目录源文件（`docs/GUIDE.md`、`docs/GUIDE_CN.md`、`scripts/aoai-proxy.js`、`Pi-Agent-OpenClaw-Architecture/README.md`、`Pi-Agent-OpenClaw-Architecture/README-CN.md`）；`docs/GUIDE.md` 保留全部 NemoClaw VM/磁盘/版本数字；`Pi-Agent-OpenClaw-Architecture/README.md` 保留全部 Pi/OpenClaw 实测数字；`README.md` 与 `README-CN.md` 的标题层级、表格列数与代码块完全对齐 |
| `DocsBacklinkAndAnchorTests` | 2 | `README.md` 与 `README-CN.md` 中的全部相对路径链接和 `#anchor` 页内锚点均指向存在的文件、目录或标题；`docs/GUIDE.md`、`docs/GUIDE_CN.md`、`docs/TESTING.md` 与 `docs/TESTING_CN.md` 中的全部相对路径均有效且回链根目录 README |

## 离线测试未覆盖的范围

- **真实 NemoClaw 与 OpenShell 运行时。** 安装 Docker、执行 `https://www.nvidia.com/nemoclaw.sh`、构建约 3.8 GB 沙箱镜像、启动 k3s OpenShell Gateway 以及执行 Landlock/seccomp/netns 隔离策略，需要在具备 root 权限与 Docker 的 Linux VM 上运行。
- **真实 Azure OpenAI 与 APIM 转发。** `ProxyRoutingSimulationTests` 只对照 `scripts/aoai-proxy.js` 源码验证路由与 Header 转换逻辑，不发起外部 HTTPS 请求。
- **真实 Pi 与 OpenClaw 运行。** [`../Pi-Agent-OpenClaw-Architecture/README-CN.md`](../Pi-Agent-OpenClaw-Architecture/README-CN.md) 中的实测记录（`257` 个 npm 包、`23` 个提供商、`833` 个模型、GPT-5.4 APIM 对话与 `fibonacci(10) = 55`）是 2026 年 4 月记录的实测证据，离线测试不会重新执行。
