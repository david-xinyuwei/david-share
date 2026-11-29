# 测试说明：每个脚本做什么，离线测试查什么

[README](../README_CN.md) · [测试细节](RESULTS_CN.md) · [English](TESTING.md)

## 脚本

| 脚本 | 做什么 | 是否调用 Azure |
|---|---|---|
| [`get_brk240.ps1`](../scripts/get_brk240.ps1) | 按 commit `6e62b97` 检出微软 BRK240 仓库，把 Deal Economics 智能体复制到 `agents/deal_economics/`，并加两行包版本 | 否（只访问 GitHub） |
| [`deploy_agents.py`](../scripts/deploy_agents.py) | 把 [`config/hosted_agents.json`](../config/hosted_agents.json) 里每个智能体目录打包（遵守 `.agentignore`），从代码创建 hosted agent 版本并等到 `active`；写出 `deploy.json` | 是 |
| [`show_versions.py`](../scripts/show_versions.py) | 打印每个智能体最新版本的设置：内存快照、CPU、内存、空闲超时，或 harness、skills 和工具 | 是，只读 |
| [`ha_call.py`](../scripts/ha_call.py) | 向 hosted agent 发一个流式请求并在客户端计时：响应头、第一个事件、第一段文字、最后一个事件；可选记录延迟响应头 | 供下面的脚本使用 |
| [`measure_cold.py`](../scripts/measure_cold.py) | 按轮对每个智能体开一个新会话再发热请求，智能体交替 | 是 |
| [`measure_latency_headers.py`](../scripts/measure_latency_headers.py) | 同上，但带 `x-ms-debug-latency-enabled: true`；`resume` 模式测空闲会话；`stored` 模式读回每个响应的存储值 | 是 |
| [`resume_test.py`](../scripts/resume_test.py) | 把令牌写进 `$HOME` 和内存，等待，读会话状态，恢复后再读令牌 | 是 |
| [`connection_probe.py`](../scripts/connection_probe.py) | 测新套接字的 DNS、TCP 和 TLS 耗时，新连接上的 GET 与已建连接上的 GET 对比，以及客户端停顿多久后连接会被关掉 | 是，只读（列出智能体） |
| [`harness_connection.py`](../scripts/harness_connection.py) | 创建 OpenAPI 项目连接（`ProjectManagedIdentity`），并给项目标识分配 Foundry Agent Consumer 角色 | 是，会写入 |
| [`harness_setup.py`](../scripts/harness_setup.py) | 上传两个 BRK240 skills，创建 Copilot harness 智能体 | 是，会写入 |
| [`harness_measure.py`](../scripts/harness_measure.py) | harness 的各组轮次：`coldwarm`、`scenario`、`resume`、`persist`、`procs`、`procs_check`、`isolate` | 是 |
| [`record_environment.py`](../scripts/record_environment.py) | 写 `environment.json`：日期、区域、客户端、版本、智能体规格 | 否 |
| [`analyze.py`](../scripts/analyze.py) | 把一个目录的逐请求记录汇总成 `summary.json`；客户端新建连接时发出的请求不计入统计、单独列出；缺记录文件或同一轮出现两个首请求时停止 | 否 |
| [`publish_rows.py`](../scripts/publish_rows.py) | 复制逐请求记录，去掉会话、对话、响应、调用和请求 ID，主机名和订阅路径 | 否 |
| [`remove_test_resources.py`](../scripts/remove_test_resources.py) | 列出，加 `--delete` 时删除，智能体、skills、连接和角色分配 | 是 |

所有脚本都从 `FOUNDRY_PROJECT_ENDPOINT` 读取项目，从 Azure CLI 取令牌（`AzureCliCredential`），不读取任何密钥。

## 离线测试

```powershell
python -m unittest discover -s tests
```

[`tests/test_offline.py`](../tests/test_offline.py) 不联网、不登录，共 20 个测试：

| 测试 | 检查什么 |
|---|---|
| `ColdStartMath`（4 个） | 冷启动 = 第一个事件减去热请求第一个事件的平均值；失败的首请求被列出而不参与平均；同一轮出现两个首请求时分析停止；P90 插值 |
| `ResumeAndHeaders`（5 个） | hosted 恢复后保留了什么（文件、内存、进程、启动值）；延迟响应头按启动类型分组；harness 的 uptime 是走了还是归零；`persist` 对话的沙箱已运行时长和令牌；空闲区间，以及 `ps` 检查被标为 `check_failed` |
| `NewConnection`（3 个） | 一轮的第一个请求和客户端停顿后的第一个请求被标为新建连接，中间的会话状态读取不计时，新对话的第一轮不被标；被标的首请求单独列出、不计入冷启动统计；连接探测的汇总 |
| `Publish`（1 个） | 记录里的 ID 被去掉，测量字段保留 |
| `CodePackage`（2 个） | 每次打出的代码包字节相同，且不含 `.agentignore` 列出的内容；探针智能体代码包的 SHA-256 与部署时一致 |
| `PublishedResults`（3 个） | `results/summary.json` 与 `analyze.py` 用 `results/rows/` 算出的结果完全一致；缺记录文件时失败；公开数据里没有订阅路径、租户域名或请求 ID |
| `Pages`（2 个） | 中英文页面的图片相同、表格数量相同；所有本地链接都能打开 |

`CodePackage` 需要安装 `azure-ai-projects`，没有安装时跳过。

Deal Economics 的代码包不与部署时的比对：它的字节取决于 Git 检出 BRK240 时写入的换行符（测试电脑上 `core.autocrlf=true`，写的是 Windows 换行符），新增的包版本行又是测试时手工加入的，所以重新运行 `get_brk240.ps1` 得到的文件和包版本相同，`code_sha256` 却与 [`results/rows/deploy.json`](../results/rows/deploy.json) 里的不同。

测量之后改过 4 个脚本。`deploy_agents.py` 和 `harness_setup.py` 现在还会写出 `analyze.py` 要读的 `deploy.json` 和 `harness_agent.json`；这两个脚本和 `harness_connection.py` 改为从第 2 步的变量读取项目和资源组，不再写死测试项目的名称；`remove_test_resources.py` 是测量之后新写的。它们没有再对服务运行过，而是离线运行了一遍：SDK 客户端和 Azure 资源管理器的调用换成替身，按本次运行保存下来的响应作答。结果是：写出的文件与发布的记录相同，构造出的智能体定义和连接定义与实测时一致，`--delete` 恰好指向 6 个智能体、2 个 skills、项目连接和角色分配。`--delete` 本身还没有对服务运行过。

离线测试证明不了服务端的任何行为。它们只检查计算、脱敏和页面；服务端行为的证据是 `results/` 里的测量，只适用于[测试细节](RESULTS_CN.md#测试环境)里的日期、区域和规格。

## 重做测量

命令在 README 的[操作步骤](../README_CN.md#操作步骤)。你自己的运行把记录写到 `out/rows`；`analyze.py out/rows out/summary.json` 得到的汇总与 [`results/summary.json`](../results/summary.json) 键相同。不会回退到已发布的数据：缺少文件时分析会报出文件名并停止。
