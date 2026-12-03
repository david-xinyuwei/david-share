# 测试：每个脚本做什么，离线测试检查什么

[README](../README_CN.md) · [结果](RESULTS_CN.md) · [English](TESTING.md)

## 脚本

阶段脚本是 PowerShell 7 脚本，使用 Azure CLI 的登录状态；Python 脚本只用标准库。名称、区域和目录来自 README 第 2 步的环境变量：缺少某个变量时，`common.ps1` 在发出任何调用之前就停下，并在报错里给出变量名。每个阶段脚本把控制台日志写到 `out/console/`、把要保留的响应写到 `out/raw/`（设置了 `ROUTER_OUT` 时写到它下面），最后一行是 `STAGE<n>=PASS` 或 `STAGE<n>=DONE`。最后一列里，“运行”指我们 2026 年 11 月 30 日的那次运行，“重放”指 README 执行边界里说的、2026 年 12 月 3 日用发布的脚本跑的那一遍。

| 脚本 | 步骤 | 做什么 | 跑过 |
|---|---|---|---|
| [`common.ps1`](../scripts/common.ps1) | 全部 | 共用的设置和函数：变量、控制台日志、原始文件、Foundry 资源 ID | 运行、重放 |
| [`azh.py`](../scripts/azh.py) | 2、5 | Python 脚本用的 Azure CLI 辅助函数 | 运行、重放 |
| [`preflight.py`](../scripts/preflight.py) | 2 | 只读：账号、资源提供程序、配额、该区域提供的模型、资源组 | 重放 |
| [`s00_foundry.ps1`](../scripts/s00_foundry.ps1) | 3 | 资源组、Foundry 资源、两个部署、给你的 Foundry User 角色 | 重放 |
| [`s04_router_setup.ps1`](../scripts/s04_router_setup.ps1) | 4 | 用 REST API 建 model router 部署 `router-practice`；带 `-Claude` 时再建两个 Claude 部署 | 运行、重放 |
| [`s04_router_calls.ps1`](../scripts/s04_router_calls.ps1) | 4 | 窗口 A：Responses API、两轮对话、一个工具、Chat Completions、Auto、lab 28 的提示词 | 运行、重放 |
| [`s04c_reuse.ps1`](../scripts/s04c_reuse.ps1) | 5 | 部署 `gpt-5.4-nano`，等 120 s，窗口 B | 运行、重放 |
| [`s04e_reuse_window_c.ps1`](../scripts/s04e_reuse_window_c.ps1) | 5 | 窗口 C | 运行、重放 |
| [`s04d_metrics.py`](../scripts/s04d_metrics.py) | 5 | Azure Monitor 的 `ModelRequests`，按分钟、按部署和按模型 | 运行、重放 |
| [`s04f_messages.ps1`](../scripts/s04f_messages.ps1) | 6 | 在另一个 Foundry 资源上用 Messages API 调 Claude | 运行 |
| [`build_results.py`](../scripts/build_results.py) | 7 | 把 `console/` 和 `raw/` 汇总成 `summary.json`，第 6 步没跑时跳过它；`--check` 做比对 | 运行、重放 |
| [`remove.ps1`](../scripts/remove.ps1) | 8 | 列出资源组里的资源；带 `-Delete` 时删除资源组并清除 Foundry 资源 | 重放中运行了列出模式；删除模式没有运行 |

lab 的文件没有复制到本仓库；阶段脚本从你克隆的 `Azure/aigateway` 里读取 lab 28 的提示词（README 第 1 步）。

## 离线测试

```powershell
python -m unittest discover -s tests -v
```

这些测试不需要登录，也不需要联网。其中两项在路径里找得到 `pwsh` 时会用 PowerShell 7，找不到时跳过那一部分。[`tests/test_offline.py`](../tests/test_offline.py) 检查：

| 测试 | 检查什么 |
|---|---|
| `test_summary_is_current` | `build_results.py --check`：`results/summary.json` 和日志、原始文件算出的结果一致 |
| `test_builder_stops_on_a_missing_log` | 缺少窗口 C 的日志时，生成脚本以 `BUILD_RESULTS=FAIL` 停下，并指明是哪个阶段 |
| `test_builder_stops_on_a_missing_raw_file` | 缺少一个原始响应时，生成脚本停下，并指明是哪个文件 |
| `test_builder_runs_without_the_optional_step_6` | 去掉第 6 步的日志和原始文件后，生成脚本仍写出汇总，`messages_api_claude` 为 `null` |
| `test_replay_summary_is_current` | `results/replay/summary.json` 和重放的日志、原始文件算出的结果一致 |
| `test_builder_does_not_depend_on_names` | 把所有占位符换成别的名称后，生成脚本给出同样的汇总，只是名称也被同样替换 |
| `test_a_newer_unfinished_log_is_ignored` | 某个阶段较新的日志如果没有走到 DONE 行，不会取代已完成的那份 |
| `test_pages_quote_the_summary` | 中英文 README 引用的关键结果数值和汇总一致 |
| `test_languages_have_the_same_structure` | 每个英文页面和对应的中文页面，各级标题一一对应，表格及其列数、行数相同，图片、代码块和链接也相同 |
| `test_links_and_anchors_resolve` | 七个页面里每个相对链接和图片都存在，每个 `#锚点` 都是目标页面的标题 |
| `test_images_are_listed_in_sources` | `images/` 里的每张图片都在 `images/SOURCES.json` 中，尺寸和 SHA-256 一致 |
| `test_no_private_value` | 所有文件里都没有订阅路径、租户 ID、账号邮箱、令牌、密钥或本机用户路径 |
| `test_scripts_read_their_settings_from_the_environment` | 阶段脚本从第 2 步的变量读取名称；缺少变量时，`common.ps1` 会停下并在报错里给出变量名 |
| `test_scripts_need_no_gateway` | 没有脚本调用 `az aigateway` 或读取网关变量 |
| `test_scripts_parse` | 每个 Python 脚本都能编译，每个 PowerShell 脚本都能解析 |

## 这些测试不能证明什么

它们检查的是：发布的数字确实来自发布的日志和原始文件，页面引用了这些数字，脚本能解析并从环境变量读取设置。它们不调用 Azure。model router 在你的订阅里是否还会有同样的表现，只有[操作步骤](../README_CN.md#操作步骤)能说明；哪些发布的脚本又对 Azure 跑过一遍、哪些没有，见 README 的执行边界。
