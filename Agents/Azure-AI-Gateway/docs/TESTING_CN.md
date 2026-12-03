# 测试：每个脚本做什么，离线测试检查什么

[README](../README_CN.md) · [结果](RESULTS_CN.md) · [English](TESTING.md)

## 脚本

阶段脚本是 PowerShell 7 脚本，使用 Azure CLI 的登录状态；Python 脚本只用标准库。名称、区域和目录来自 README 第 2 步的环境变量：缺少某个变量时，`common.ps1` 在发出任何调用之前就停下，并在报错里给出变量名。每个阶段脚本把控制台日志写到 `out/console/`、把要保留的响应写到 `out/raw/`（设置了 `AIGW_OUT` 时写到它下面），最后一行是 `STAGE<n>=PASS` 或 `STAGE<n>=DONE`。最后一列里，“运行”指我们 2026 年 11 月 30 日的那次运行，“重放”指 README 执行边界里说的、用发布的脚本又跑的一遍。

| 脚本 | 步骤 | 做什么 | 调用的 lab 辅助脚本 | 跑过 |
|---|---|---|---|---|
| [`common.ps1`](../scripts/common.ps1) | 全部 | 共用的设置和函数：变量、控制台日志、原始文件、网关地址、密钥、一次聊天调用 | 无 | 运行、重放 |
| [`azh.py`](../scripts/azh.py) | 2、6 | Python 脚本用的 Azure CLI 辅助函数 | 无 | 运行、重放 |
| [`preflight.py`](../scripts/preflight.py) | 2 | 只读：账号、扩展、资源提供程序、AI Gateway 区域、配额、资源组 | 无 | 运行、重放 |
| [`s01_provision.ps1`](../scripts/s01_provision.ps1) | 3 | 资源组、网关、关闭本地密钥的 Foundry 资源、两个部署、给网关的 Foundry User 角色、提供方、模型、别名、密钥、一次调用 | 无 | 运行，因网络超时停在设置别名那一步 |
| [`s01b_first_call.ps1`](../scripts/s01b_first_call.ps1) | 3 | 重新设置别名，密钥不存在时创建，发出结果 1 的四个调用 | 无 | 运行、重放 |
| [`s02_weights.ps1`](../scripts/s02_weights.ps1) | 4 | 别名 `chat` 先设权重 80 和 20，再设优先级 0 和 1 | `22-model-routing/count-models.ps1` | 运行、重放 |
| [`s03_auto.ps1`](../scripts/s03_auto.ps1) | 5 | 带模型选择的别名 `auto`；Balanced、Cost 和调用方指定的 Quality；被拒的改目标请求（request override） | `28-auto-model-selection/route-prompts.ps1` | 运行 |
| [`s03b_single_calls.ps1`](../scripts/s03b_single_calls.ps1) | 5 | 一道简单题和一道难题，保留所有响应头 | 无 | 运行 |
| [`s03c_retry_simple.ps1`](../scripts/s03c_retry_simple.ps1) | 5 | 简单题再发三次 | 无 | 运行 |
| [`s04d_metrics.py`](../scripts/s04d_metrics.py) | 6 | Azure Monitor 的 `ModelRequests`，按分钟、按部署和按模型 | 无 | 运行、重放 |
| [`s05_limits.ps1`](../scripts/s05_limits.ps1) | 6 | 密钥 `app-dev` 和 `support-bot`、token 限额、费用预算及其单独额度（override） | `06-token-limits/trigger-token-limit.ps1`、`07-cost-budgets/trigger-cost-limit.ps1` | 运行 |
| [`s06_failover.ps1`](../scripts/s06_failover.ps1) | 7 | 容量为 1 的 `gpt-5.4-mini-tiny`、别名 `chat-failover`、不带和带失败规则的连发 | `29-model-failover/burst.ps1` | 运行 |
| [`s07_content_safety.ps1`](../scripts/s07_content_safety.ps1) | 8 | 模型上的内容安全策略，lab 08 的提示词 | `08-content-safety/test-content-safety.ps1` | 运行 |
| [`s07b_content_safety_block.ps1`](../scripts/s07b_content_safety_block.ps1) | 8 | 通过 lab 脚本的 `-Prompt` 发历史题 | `08-content-safety/test-content-safety.ps1` | 运行 |
| [`s07c_content_safety_probe.ps1`](../scripts/s07c_content_safety_probe.ps1) | 8 | 拳击和新闻提示词 | 无 | 运行 |
| [`s07d_content_safety_alias.ps1`](../scripts/s07d_content_safety_alias.ps1) | 8 | 再发新闻提示词，策略先放在模型上，再放在新别名 `chat-safe` 上 | 无 | 运行 |
| [`s08_mcp.ps1`](../scripts/s08_mcp.ps1) | 9 | MCP 服务器 `learn`、第二个后端、协议版本、允许和屏蔽列表、访问状态、速率限额 | `04-federate-mcp-tools/list-tools.ps1`、`05-mcp-tool-controls/list-tools.ps1`、`05-mcp-tool-controls/trigger-request-rate.ps1` | 运行 |
| [`s09_entra.ps1`](../scripts/s09_entra.ps1) | 10 | Microsoft Entra 令牌，先在一个别名上、再在工作区上授予 AI Gateway Models User | `11-entra-rbac/assign-roles.ps1` | 运行 |
| [`s10_monitoring.ps1`](../scripts/s10_monitoring.ps1) | 11 | Log Analytics、开启 OTLP 接入的 Application Insights、角色、导出器、流量、span 查询 | `13-monitoring/generate-traffic.ps1` | 运行（用的是 lab 的双引号）、重放 |
| [`s10b_kql.ps1`](../scripts/s10b_kql.ps1) | 11 | 只读：每张表的行数、span 名称、属性名、一个 span、按模型统计的调用 | 无 | 运行（三条查询失败）、重放 |
| [`s10c_kql.ps1`](../scripts/s10c_kql.ps1) | 11 | 只读：lab 13 的入门查询 | 无 | 运行（一条查询失败）、重放 |
| [`s11_foundry_connection.ps1`](../scripts/s11_foundry_connection.ps1) | 12 | 应用团队的 Foundry 资源和项目、连接、角色、调用、token 限额 300 | 无 | 运行 |
| [`build_results.py`](../scripts/build_results.py) | 13 | 把 `console/` 和 `raw/` 汇总成 `summary.json`；`--check` 做比对 | 无 | 运行、重放 |
| [`remove.ps1`](../scripts/remove.ps1) | 14 | 列出资源组里的资源；带 `-Delete` 时删除资源组并清除两个 Foundry 资源 | 无 | 重放中运行了列出模式；删除模式没有运行 |

lab 的辅助脚本没有复制到本仓库；阶段脚本从你克隆的 `Azure/aigateway` 里调用它们（README 第 1 步）。

## 离线测试

```powershell
python -m unittest discover -s tests -v
```

这些测试不需要登录，也不需要联网。其中两项在路径里找得到 `pwsh` 时会用 PowerShell 7，找不到时跳过那一部分。[`tests/test_offline.py`](../tests/test_offline.py) 检查：

| 测试 | 检查什么 |
|---|---|
| `test_summary_is_current` | `build_results.py --check`：`results/summary.json` 和日志、原始文件算出的结果一致 |
| `test_builder_stops_on_a_missing_log` | 缺少故障转移阶段的日志时，生成脚本以 `BUILD_RESULTS=FAIL` 停下，并指明是哪个阶段 |
| `test_builder_stops_on_a_missing_raw_file` | 缺少一个原始响应时，生成脚本停下，并指明是哪个文件 |
| `test_builder_does_not_depend_on_names` | 把所有占位符换成别的名称后，生成脚本给出同样的汇总，只是名称也被同样替换 |
| `test_a_newer_unfinished_log_is_ignored` | 某个阶段较新的日志如果没有走到 PASS 行，不会取代已完成的那份 |
| `test_pages_quote_the_summary` | 中英文 README 引用的关键结果数值和汇总一致 |
| `test_languages_have_the_same_structure` | 每个英文页面和对应的中文页面，各级标题一一对应，表格及其列数、行数相同，图片、代码块和链接也相同 |
| `test_links_and_anchors_resolve` | 七个页面里每个相对链接和图片都存在，每个 `#锚点` 都是目标页面的标题 |
| `test_images_are_listed_in_sources` | `images/` 里的每张图片都在 `images/SOURCES.json` 中，尺寸和 SHA-256 一致 |
| `test_no_private_value` | 所有文件里都没有订阅路径、租户 ID、账号邮箱、令牌、密钥或本机用户路径 |
| `test_scripts_read_their_settings_from_the_environment` | 阶段脚本从第 2 步的变量读取名称；缺少变量时，`common.ps1` 会停下并在报错里给出变量名 |
| `test_scripts_parse` | 每个 Python 脚本都能编译，每个 PowerShell 脚本都能解析，脚本里的 KQL 字符串内部没有双引号 |

## 这些测试不能证明什么

它们检查的是：发布的数字确实来自发布的日志和原始文件，页面引用了这些数字，脚本能解析并从环境变量读取设置。它们不调用 Azure。网关在你的订阅里是否还会有同样的表现，只有[操作步骤](../README_CN.md#操作步骤)能说明；哪些发布的脚本又对 Azure 跑过一遍、哪些没有，见 README 的执行边界。
