# 脚本与离线测试

[返回 README](../README_CN.md) · [English](TESTING.md)

## 脚本

| 脚本 | 作用 | 是否调用 Azure |
|---|---|---|
| [`scripts/foundry.py`](../scripts/foundry.py) | `preflight` 读取登录信息、该区域的模型版本和你的配额；`up` 创建资源组、Foundry 资源（关闭密钥登录）和 `gpt-live-1`、`gpt-live-1.1`、`gpt-5.4` 三个部署，如果你在该资源上没有可调用它的角色，再给你分配 Foundry User 角色；`check` 回读这些资源；`down` 删除资源组并彻底清除（purge）该资源 | 是，通过 Azure CLI |
| [`scripts/ab_run.py`](../scripts/ab_run.py) | 运行一个阶段（`canary`、`voices`、`languages`、`stt`、`delegation`、`delegation_template`、`tools`、`billing`、`duplex`），把 `<阶段>.json` 以及每个会话的服务端事件和音频写进 `$GPTLIVE_OUT`；`summary` 不登录也能运行，从各阶段记录重建 `summary.json` | 是，`summary` 除外 |
| [`scripts/gptlive.py`](../scripts/gptlive.py) | GPT-Live 客户端：从 Azure CLI 取 Microsoft Entra 令牌，用 Azure 语音合成生成来电者的语音，开一个 WebSocket 会话按实时速度推送音频并记录全部服务端事件；测试用的句子、声音名称和工具用例也在这里 | 是 |
| [`scripts/duplex.py`](../scripts/duplex.py) | 剧本化通话：来电者的“麦克风”、按客户端时钟播放模型音频、保存时间轴 | 是 |
| [`scripts/duplex_analyze.py`](../scripts/duplex_analyze.py) | 把一通电话的时间轴和音频算成结果 6 的各项指标 | 否 |
| [`scripts/analyze_languages.py`](../scripts/analyze_languages.py) | 结果 2 的逐语言表和成对比较，生成 `languages_table.json` | 否 |
| [`scripts/report_figures.py`](../scripts/report_figures.py) | 从各阶段记录、`summary.json` 和 `languages_table.json` 算出 README 引用的全部数字，生成 `report_figures.json`；没有记录的阶段跳过，并列在 `stages_missing` 里 | 否 |

所有脚本都从环境变量读配置（README 第 2 步），结果写进 `$GPTLIVE_OUT`，并且不会覆盖已有的阶段记录：要重跑某个阶段，换一个输出目录。

## 离线测试

[`tests/test_offline.py`](../tests/test_offline.py) 只依赖 Python 标准库和 `requirements.txt` 里的两个包，不需要登录，也不访问网络：

```powershell
python -m pip install -r requirements.txt
python -m unittest discover -s tests
```

| 测试 | 检查什么 |
|---|---|
| `RebuildFromRecords.test_scripts_exit_zero` | 在已发布记录的副本上运行 `ab_run.py summary`、`analyze_languages.py` 和 `report_figures.py`，退出码都是 0 |
| `RebuildFromRecords.test_summary` | 重建的 `summary.json` 与已发布的一致（运行目录和资源名除外） |
| `RebuildFromRecords.test_language_table` | 重建的 `languages_table.json` 与已发布的一致 |
| `RebuildFromRecords.test_report_figures` | 重建的 `report_figures.json`（README 数字的来源）与已发布的一致 |
| `Evidence.test_audio_clips_match_their_hashes` | `media/clips.json` 列出的每段录音都存在，大小和 SHA-256 一致，`media/` 下没有清单外的 MP3 |
| `Evidence.test_judgement_quotes_are_in_the_records` | `duplex_judgement.json` 的每段引文都能在它指明的 `duplex.json` 字段里找到，6 通电话逐一检查 |
| `Evidence.test_billed_seconds_add_up` | 各阶段计费秒数之和等于合计，费用等于秒数 ÷ 60 × 单价 |
| `Evidence.test_rehearsal_ran_these_scripts` | `scripts/` 下每个脚本的 SHA-256 与 `results/rehearsal.json` 在演练结束时记录的一致，并且演练每一步最后一次运行的退出码都是 0 |
| `Rules.test_character_error_rate` | 字错率忽略大小写、空格和标点，中文逐字计算：巴黎写成巴里时为 0.5 |
| `Rules.test_voiced_windows` | 静音里没有有声窗口；振幅 1000 的 1 kHz 正弦波每个窗口都算有声 |
| `Rules.test_backend_answer_check` | 391 的检查接受 “391” 和 “three hundred ninety-one”，不接受 “three hundred and nineteen” |
| `Rules.test_tool_outcome` | 会话被拒、工具条目完成、没调用工具、Decisions 没委派这几种情况，得到 README 用的结论 |
| `Rules.test_closed_usage` | 通话的计费秒数取自 `session.closed`，不取 `session.usage.updated` |
| `Rules.test_stage_refuses_to_overwrite` | 阶段记录已存在时，该阶段停止运行 |
| `Guards.test_scripts_stop_without_their_variables` | 缺少环境变量时，`ab_run.py` 和 `foundry.py` 给出 README 里写的提示并停止 |
| `Guards.test_figures_skip_a_stage_that_did_not_run` | 没有 `delegation.json` 时，`report_figures.py` 照常运行，列出缺少的阶段，计费秒数里不含该阶段 |
| `Guards.test_no_local_paths_or_secrets` | 任何文本文件里都没有本机用户路径、订阅资源 ID、存储密钥或 API 密钥 |

## 测试不覆盖的内容

这些测试检查的是脚本的规则和已发布的记录，不是 GPT-Live 本身：模型是否仍像记录里那样表现，只有重跑各阶段才能知道。测试不创建 Azure 资源，不靠耳朵评价音频，也不核对录音片段与其来源会话是否一致（来源会话未发布）。2026 年 12 月 10 日按步骤演练的记录见 [`docs/RESULTS_CN.md`](RESULTS_CN.md#按步骤演练)。
