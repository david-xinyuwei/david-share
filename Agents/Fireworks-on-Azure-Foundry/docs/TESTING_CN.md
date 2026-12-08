# 测试说明

[English](TESTING.md) · 返回 [README](../README-CN.md) · [English README](../README.md)

本页说明本目录每项检查证明了什么、离线测试套断言了哪些逻辑、README 里的数字如何测得，以及哪些内容尚未测试。

## 四种检查

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线测试 | `python -m unittest discover -s tests -v` | 仅需 Python 标准库 | 根目录与并入章节的目录完整性、全部 8 个 Python 脚本语法、根目录脚本固定 `api-version=2024-10-21`、IQR 去噪与百分位插值数学逻辑、章节请求构造器的布局与缺参报错、`data/` 下 JSON 或 Git LFS 指针格式合法、以及 README 数字与证据页一致 | Azure 服务端是否接受实时请求，或 LFS 原始文件已在本地拉取 |
| Fireworks 与 Azure 原生 Serverless 基准测试 | `python scripts/fw_vs_native_benchmark_v2.py --endpoint <url> --api-key <key> --iterations 10 --deployments fw-kimi-k25 kimi-k25-native --output data/my_benchmark.json` | 已注册 `Fireworks.EnableDeploy` 的 Azure 订阅、已部署 Serverless 模型、`openai` 包 | 经过 2 次预热和 IQR 异常值过滤后的实时 TTFT、总耗时、全量 token TPS（含 `reasoning_content`）和仅 content TPS | PTU 部署性能、生产 SLA 或回答准确率 |
| BYOW 上传与部署检查 | `azd ai models custom create ...` 后执行 `az cognitiveservices account deployment create ...` | Azure 订阅、`azd` v1.23.13+、`az` CLI、清理后的全量 safetensors 权重目录、Fireworks PTU 配额 | 自定义全量权重上传、注册校验，以及 `GlobalProvisionedManaged` PTU 配额是否允许创建部署 | PTU 配额为 0 时的自定义模型推理吞吐 |
| `FW-GLM-5.1` Prompt Cache 检查 | 在 [Fireworks-GLM51-Prompt-Cache-on-Azure/](../Fireworks-GLM51-Prompt-Cache-on-Azure/) 内运行 `python scripts/cache_probe.py`、`scripts/verify_glm51_request_parameters.py` 与 `scripts/companion_multiturn_loadtest.py` | Azure AI Foundry `FW-GLM-5.1` 部署、Microsoft Entra 令牌或 API key、`aiohttp`、`datasets`、`huggingface_hub` | 精确前缀缓存复用、请求头与请求体参数支持（`x-session-affinity`、`prompt_cache_key`、`prompt_cache_isolation_key`），以及多轮或多样提示词下的流式服务端 TTFT | 自定义全量权重 PTU 的缓存命中率，或客户真实生产流量回放 |

## 离线测试

```powershell
python -m unittest discover -s tests -v
```

预期结尾输出：

```text
Ran 23 tests in <n>s

OK
```

这 23 项测试不调用 Azure 或公网，也不安装第三方依赖包，直接检查本仓库的真实脚本、数据文件、图片和证据文档。

| 测试类 | 数量 | 断言的内容 |
|---|---|---|
| `ProjectStructureTests` | 5 | 根目录保留确切文件名 `README.md` 与 `README-CN.md` 且互相链接；`docs/RESULTS.md`、`docs/RESULTS_CN.md`、`docs/TESTING.md` 与 `docs/TESTING_CN.md` 存在并链回根目录 README；并入章节 `Fireworks-GLM51-Prompt-Cache-on-Azure/` 完整保留双语 README、6 个脚本和 7 个数据文件；全部 5 张 PNG 图片具备合法 PNG 文件头；`requirements.txt` 列出预期依赖 |
| `ScriptSyntaxAndContractTests` | 5 | 全部 8 个 Python 脚本（根目录 2 个 + 章节 6 个）可通过 `ast.parse` 语法解析；根目录两版基准脚本在 `AzureOpenAI` 调用中固定 `api_version="2024-10-21"`；`TEST_PROMPTS` 定义 5 条 user 提示词且 `DEPLOYMENTS` 列出 5 个 `fw-*` 与 3 个 `*-native` 部署；`fw_vs_native_benchmark_v2.py` 定义 `benchmark_single`、`remove_outliers_iqr`、`warmup`、`run_benchmark` 与 `main` 且捕获 `reasoning_content`；`tests/test_offline.py` 仅导入 Python 标准库 |
| `PureLogicExecutionTests` | 6 | 从 `scripts/fw_vs_native_benchmark_v2.py` 提取的 `remove_outliers_iqr` 对长度小于 4 的列表保持不变、移除极端毛刺并保留正常值、保留全等列表；从 `Fireworks-GLM51-Prompt-Cache-on-Azure/scripts/loadtest_fireworks.py` 提取的 `percentile` 符合线性插值；`cache_friendly_request_example.py` 构造预期 URL、`x-session-affinity` 请求头、`prompt_cache_key`、稳定 system 前缀与可变 user 尾部，并在缺少端点或凭据时退出；`cache_probe.py` 与 `verify_glm51_request_parameters.py` 校验鉴权头并生成稳定前缀用例 |
| `DataAndLfsGracefulTests` | 3 | `data/` 下 6 个 JSON 与 `Fireworks-GLM51-Prompt-Cache-on-Azure/data/` 下 7 个 JSON 全部存在，且为合法 Git LFS 指针（`version`、64 位十六进制 `oid sha256`、正整数 `size`）或符合顶层结构的合法 JSON；每个 LFS 指针声明的载荷大小大于 100 字节 |
| `EvidenceParityTests` | 4 | `README.md` 与 `README-CN.md` 中的全部关键基准、BYOW、定价和 PTU 数字均逐字见于 `docs/RESULTS.md` 与 `docs/RESULTS_CN.md`；根目录 README 引用的全部 `FW-GLM-5.1` Prompt Cache 指标均逐字见于 `Fireworks-GLM51-Prompt-Cache-on-Azure/README.md` 与 `README-CN.md`；搬移后的 `docs/RESULTS*.md` 完整保留原有主章节与图片；各文档声明的离线测试数与 `unittest` 实际发现的 23 项一致 |

## README 中的数字如何测得

- **Serverless Fireworks 对比 Azure 原生基准（2026-04-03，East US 2）。** 使用 `scripts/fw_vs_native_benchmark_v2.py` 在 `DataZoneStandard`（Fireworks）与 `GlobalStandard`（Azure 原生）部署上实测，固定 `api-version=2024-10-21`、`max_tokens=512`、`stream=True`，5 条提示词各跑 10 轮（每部署 50 次请求），先发 2 次预热请求，捕获 `reasoning_content` 并按 IQR（`factor=1.5`）去噪，最终每个部署保留 N = 39 至 50 条有效样本。完整表格与边界见 [docs/RESULTS_CN.md](RESULTS_CN.md#7-fw-vs-azure-native-推理性能对比实测)。
- **BYOW 上传与注册（2026-04-01，East US 2）。** 使用 `azd` v1.23.13（`azd ai models custom create`）上传清理后的 27.5 GB `Qwen/Qwen3-14B` safetensors（8 个权重分片）。随后通过 `az cognitiveservices account deployment create` 以 `FireworksCustom` 与 `GlobalProvisionedManaged` 容量 80 创建部署时，因可用配额为 0 返回 `InsufficientQuota`。完整操作记录见 [docs/RESULTS_CN.md](RESULTS_CN.md#4-byow-实战验证完整操作记录)。
- **`FW-GLM-5.1` Prompt Cache 基准（2026-06-23）。** 在目录模型 `FW-GLM-5.1`（`DataZoneStandard` PAYGO，400k TPM / 400 RPM）上运行 6 组 × 8 会话 × 8 轮 = 384 次流式请求（1 轮完整 repeat）、64 条 Hugging Face UltraChat 流式提示词、64 并发非流式冒烟测试，以及 8 组精确前缀探针。完整方法与数据表见 [Fireworks-GLM51-Prompt-Cache-on-Azure/README-CN.md](../Fireworks-GLM51-Prompt-Cache-on-Azure/README-CN.md)。

## 未测试的范围

- **离线环境下的 Git LFS JSON 原始内容。** 在稀疏检出或仅含指针的本地工作区中，`data/` 与 `Fireworks-GLM51-Prompt-Cache-on-Azure/data/` 下的 13 个 JSON 文件均为 Git LFS 指针。`tests/test_offline.py` 在指针状态下校验 LFS 指针语法与非零体积，拉取 LFS 对象后则校验完整 JSON 结构。
- **实时 Fireworks PTU 推理与 BYOW 部署服务。** 2026-04-01 实测时 Fireworks PTU 可用配额为 0，因此未测 BYOW 部署后的推理延迟及目录模型 PTU 吞吐。
- **首发之后新增的目录模型。** `FW-Kimi-K2.6`、`FW-Qwen3.5-122B-A10B`、`FW-Qwen3.5-397B-A17B`、`FW-GLM-4.7`、`FW-Kimi-K2-Instruct-0905`、`FW-Kimi-K2-Thinking` 与 `FW-DeepSeek-v3.1` 尚未实测基准。
- **回答质量与生产 SLA。** 根目录基准脚本与 GLM-5.1 陪伴场景测试均衡量延迟、吞吐和缓存命中机制，不评测输出准确率。
