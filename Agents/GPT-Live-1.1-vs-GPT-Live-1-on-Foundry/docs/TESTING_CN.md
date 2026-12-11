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
| [`scripts/interruption.py`](../scripts/interruption.py) | 结果 7 的打断测试：每个声音配每种指令，成对地打电话（每个模型一通，同时进行），来电者请模型讲故事，然后发生一次打断；把每通电话的事件和双方音频写进 `$GPTLIVE_OUT/interruption/` | 是 |
| [`scripts/interruption_words.py`](../scripts/interruption_words.py) | 把每通插话提问电话里模型的声音交给 Azure Speech 快速转写，把每个词的时间写在那通电话的目录里 | 是 |
| [`scripts/interruption_analyze.py`](../scripts/interruption_analyze.py) | 读每通打断电话的录音和事件，按结果 7 的规则算出 `interruption.json` | 否 |
| [`scripts/evidence.py`](../scripts/evidence.py) | 读 `report_figures.json`、`languages.json` 和 `interruption.json`，对两个模型的每一项差别做检验（Fisher 精确检验、符号检验、Wilcoxon 符号秩检验、Mann-Whitney U 检验），按 p 和 Holm 校正分级，生成 `evidence.json`；没有记录的阶段跳过 | 否 |

所有脚本都从环境变量读配置（README 第 2 步），结果写进 `$GPTLIVE_OUT`，并且不会覆盖已有的阶段记录：要重跑某个阶段，换一个输出目录。`interruption.py` 可以在同一个目录里再次运行，已经打完的电话会跳过。

## 离线测试

[`tests/test_offline.py`](../tests/test_offline.py) 只依赖 Python 标准库和 `requirements.txt` 里的两个包，不需要登录，也不访问网络：

```powershell
python -m pip install -r requirements.txt
python -m unittest discover -s tests
```

| 测试 | 检查什么 |
|---|---|
| `RebuildFromRecords.test_scripts_exit_zero` | 在已发布记录的副本上运行 `ab_run.py summary`、`analyze_languages.py`、`report_figures.py` 和 `evidence.py`，退出码都是 0 |
| `RebuildFromRecords.test_summary` | 重建的 `summary.json` 与已发布的一致（运行目录和资源名除外） |
| `RebuildFromRecords.test_language_table` | 重建的 `languages_table.json` 与已发布的一致 |
| `RebuildFromRecords.test_report_figures` | 重建的 `report_figures.json`（README 数字的来源）与已发布的一致 |
| `RebuildFromRecords.test_evidence` | 重建的 `evidence.json`（每个差别有多可靠）与已发布的一致；项数和做了检验的项数与各行对得上 |
| `Evidence.test_audio_clips_match_their_hashes` | `media/clips.json` 列出的每段录音都存在，大小和 SHA-256 一致，`media/` 下没有清单外的 MP3 |
| `Evidence.test_judgement_quotes_are_in_the_records` | `duplex_judgement.json` 的每段引文都能在它指明的 `duplex.json` 字段里找到，6 通电话逐一检查 |
| `Evidence.test_billed_seconds_add_up` | 各阶段计费秒数之和等于合计，费用等于秒数 ÷ 60 × 单价 |
| `Evidence.test_rehearsal_ran_these_scripts` | `results/rehearsal.json` 在演练结束时记录的每个脚本，在 `scripts/` 里的 SHA-256 与记录一致；演练之后才写的脚本只有打断测试的三个和 `evidence.py`；演练每一步最后一次运行的退出码都是 0 |
| `Interruption.test_tables_follow_from_the_calls` | `results/interruption.json` 里的每张汇总表（按打断方式、按指令、按声音、按组合，排除和不排除两种算法），以及电话开头那句请求的开口时间汇总，都等于 `interruption_analyze.py` 从同一文件里的逐通记录算出来的结果 |
| `Interruption.test_run_used_these_scripts` | 打电话的脚本和分析脚本的 SHA-256，与 `results/interruption.json` 里记录的一致 |
| `Interruption.test_instructions_are_the_ones_of_the_script` | 记录里的三种会话指令、应用发送的指令和声音，就是 `interruption.py` 里的常量 |
| `Interruption.test_other_calls_add_up` | `results/interruption_other_calls.json`（没有计入任何数字的电话）里，各部分相加等于合计，费用等于秒数 ÷ 60 × 正式运行用的单价 |
| `Interruption.test_stop_rule` | 结果 7 的“停下”规则：停下后说一声 “Okay.” 仍算停下，停顿一下又接着讲故事不算，5 秒以后才停的看不到 |
| `Rules.test_character_error_rate` | 字错率忽略大小写、空格和标点，中文逐字计算：巴黎写成巴里时为 0.5 |
| `Rules.test_voiced_windows` | 静音里没有有声窗口；振幅 1000 的 1 kHz 正弦波每个窗口都算有声 |
| `Rules.test_backend_answer_check` | 391 的检查接受 “391” 和 “three hundred ninety-one”，不接受 “three hundred and nineteen” |
| `Rules.test_tool_outcome` | 会话被拒、工具条目完成、没调用工具、Decisions 没委派这几种情况，得到 README 用的结论 |
| `Rules.test_closed_usage` | 通话的计费秒数取自 `session.closed`，不取 `session.usage.updated` |
| `Rules.test_stage_refuses_to_overwrite` | 阶段记录已存在时，该阶段停止运行 |
| `EvidenceRules.test_fisher` | Fisher 精确检验给出手算的值：品茶实验的 2×2 表为 34/70，10 通里 2 通对 10 通里 9 通为 920/167960 |
| `EvidenceRules.test_sign` | 符号检验：10 比 0 为 2/1024，6 比 2 为 74/256 |
| `EvidenceRules.test_wilcoxon` | Wilcoxon 符号秩检验：五对同向为 2/32，最小的一对反向为 4/32；大小相同的差共用秩，差为 0 的不计；对数多时用正态近似 |
| `EvidenceRules.test_mann_whitney` | Mann-Whitney U 检验：3 通对 3 通完全分开为 2/20，两组相同为 1；分法太多时用正态近似 |
| `EvidenceRules.test_levels` | 分级规则：Holm 校正后仍成立的是“可靠”，只是单项 p 小于 0.05 的是“大概率成立”，小于 0.2 的是“只是迹象”，每个模型只有 1 个会话的不检验；p 小于 0.001 时写成 0.001 并加标记 |
| `Guards.test_evidence_needs_the_figures_and_skips_a_missing_record` | 没有 `report_figures.json` 时 `evidence.py` 停止并给出提示；没有 `interruption.json` 时照常运行，列出缺少的记录，不输出结果 7 的各行 |
| `Guards.test_scripts_stop_without_their_variables` | 缺少环境变量时，`ab_run.py` 和 `foundry.py` 给出 README 里写的提示并停止 |
| `Guards.test_interruption_scripts_stop_with_a_message` | 没有 `GPTLIVE_ACCOUNT` 时 `interruption.py` 停止；没有电话时另外两个打断脚本停止；都给出 README 里写的提示 |
| `Guards.test_figures_skip_a_stage_that_did_not_run` | 没有 `delegation.json` 时，`report_figures.py` 照常运行，列出缺少的阶段，计费秒数里不含该阶段 |
| `Guards.test_no_local_paths_or_secrets` | 任何文本文件里都没有本机用户路径、订阅资源 ID、存储密钥或 API 密钥 |

## 测试不覆盖的内容

这些测试检查的是脚本的规则和已发布的记录，不是 GPT-Live 本身：模型是否仍像记录里那样表现，只有重跑各阶段才能知道。测试不创建 Azure 资源，不靠耳朵评价音频，也不核对录音片段与其来源会话是否一致（来源会话未发布）。打断测试也一样：`results/interruption.json` 里每通电话的测量值来自没有发布的录音，测试检查的是汇总表能从这些测量值算出来，不检查测量值本身。2026 年 12 月 10 日按步骤演练的记录见 [`docs/RESULTS_CN.md`](RESULTS_CN.md#按步骤演练)。
