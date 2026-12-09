# 测试：每个脚本做什么，离线测试查什么

[English](TESTING.md) · 返回 [README](../README_CN.md)

## 脚本

所有脚本只用 Python 标准库，令牌来自已登录的 Azure CLI（`az account get-access-token`）。设置来自 README 第 2 步的环境变量；缺哪个，脚本在发出任何调用之前就报出它的名字并停止。

| 脚本 | 调用什么 | 写什么 | 本测试里是否运行过 |
|---|---|---|---|
| [`setup_alert_path.py`](../scripts/setup_alert_path.py) | ARM：资源组、Log Analytics、Application Insights、Event Grid 主题和事件订阅、Service Bus 命名空间和队列、两个角色分配；带 `--check` 时再向主题发一条事件并读队列 | `out/setup_alert_path.json` | 是，11 月 29 日在新资源组里从零创建，检查 PASS |
| [`cost_control.py`](../scripts/cost_control.py) | 对 `Microsoft.CognitiveServices/accounts/costControls` 的 ARM `GET` 和 `PATCH`，API 版本 `2026-11-15-preview` | `out/cost_control_<action>_<time>.json` | `list`、`show` 和 `set-amount 0.07` |
| [`burn_budget.py`](../scripts/burn_budget.py) | `/openai/v1` 上的 chat completions，一次一个，不重试；然后调用 `read_alerts.py` | `out/<label>_requests.jsonl`、`_alerts.jsonl`、`_console.log` | 第 3、3b 轮；第 1、2 轮用的是它的第一版 |
| [`read_alerts.py`](../scripts/read_alerts.py) | Service Bus REST，接收并删除 | `out/<label>_alerts.jsonl` | 每一轮里都运行 |
| [`usage_vs_bill.py`](../scripts/usage_vs_bill.py) | Azure Monitor 指标、Azure Cost Management 查询、Retail Prices API | `out/usage_vs_bill_<deployment>_<day>.json` | 3 个部署日 |
| [`build_results.py`](../scripts/build_results.py) | 无 | `results/summary.json` 和 `docs/RESULTS(_CN).md` 里的表，或 `--out` | 是，也在第 3、3b 轮的输出文件上运行过 |
| [`remove_test_resources.py`](../scripts/remove_test_resources.py) | ARM `GET`，带 `--delete` 时还有 `DELETE` | 无 | 只运行过列出模式；删除模式没有运行 |

## 离线测试

```powershell
python -m unittest discover -s tests -v
```

测试不需要登录，也不联网。2026-12-09 在运行这些测试的 Windows 虚拟机上实测：`git --version` 跑 3 次，都报告 `git version 2.56.0.windows.4`。[`tests/test_offline.py`](../tests/test_offline.py) 检查：

| 测试 | 检查什么 |
|---|---|
| `test_summary_and_tables_are_current` | `build_results.py --check`：`results/summary.json` 和两个结果页里的表都与记录一致 |
| `test_output_files_give_the_same_runs` | 把第 3、3b 轮的记录写回 `burn_budget.py` 的输出格式，经 `--rows` 汇总后得到相同的各轮结果 |
| `test_every_run_was_blocked` | 每一轮都以 HTTP 429 和 `budget_exceeded` 结束，拦截之后的请求也被拒 |
| `test_overshoot_is_at_most_two_requests` | 超出预算的用量不超过一个花钱请求费用的两倍 |
| `test_one_alert_per_request_past_threshold` | 每一轮的告警事件数等于达到或越过 80% 的放行请求数 |
| `test_uncovered_deployment_is_not_affected` | 第 1、3、3b 轮拦截后发给 `gpt-4.1-mini` 的 3 个对照请求返回 HTTP 200，不带预算响应头 |
| `test_bill_tokens_match_metrics` | 未缓存加缓存的输入计费项等于输入指标，输出计费项等于输出指标 |
| `test_estimate_is_tokens_times_price` | THR979 的估算等于输入 token × 输入单价 + 输出 token × 输出单价 |
| `test_pages_quote_the_summary` | 两个 README 引用的每轮被拦请求、已计用量和超出百分比与汇总一致 |
| `test_languages_have_the_same_structure` | 每个英文页与对应中文页的表格、图片、代码块和文件链接一致 |
| `test_links_and_anchors_resolve` | 六个页面里每个相对链接和图片都存在，每个 `#锚点` 都是该页的标题 |
| `test_images_are_listed_in_sources` | `images/` 里每张图都在 `images/SOURCES.json` 里，SHA-256 一致 |
| `test_no_private_identifier` | 任何文件里都没有本测试的订阅、租户、资源、项目或用户标识 |
| `test_scripts_start_without_azure` | 每个脚本都能编译、能回答 `--help`，缺变量时 `cost_control.py` 报出变量名并停止 |

## 这些测试证明不了什么

它们检查发布的数字是否由发布的记录算出、页面是否如实引用、脚本能否启动。它们不调用 Azure：cost control 现在是否仍这样工作、你的订阅策略是否允许这条告警链路，只有 README 的第 3 到 7 步能说明。
