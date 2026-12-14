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
| [`scripts/evidence.py`](../scripts/evidence.py) | 读 `report_figures.json`、`languages.json` 和 `interruption.json`，对两个模型的每一项差别做检验（Fisher 精确检验、符号检验、Wilcoxon 符号秩检验、Mann-Whitney U 检验），按 p 和 Holm 校正分级，生成 `evidence.json`；没有记录的阶段跳过。有 `retest/retest.json` 时，对计划里写下的各项做同样的检验，这些项单独放在一起校正，写在 `retest` 下；有 `retest2/plan.json` 和 `retest2/interruption.json` 时，用结果 7 的同一段代码算出第二次补测的 3 项，单独校正，写在 `retest2` 下；有 `claims/claims.json` 时，算出官方说法实测计划里的 7 项，单独校正，给每一项定下“成立、相反、没看出差别”，写在 `claims` 下 | 否 |
| [`scripts/retest.py`](../scripts/retest.py) | 12 月 12 日的四项补测：`plan` 在第一通电话之前写出 `retest/plan.json`（每项补测打多少通、要检验哪几项、哪些电话算数，以及各脚本的 SHA-256），没有它任何阶段都不启动；`delegation`、`app_stop`、`second_sentence`、`first_speech` 各跑一项补测，把电话写进 `$GPTLIVE_OUT/retest/`；`--canary` 试跑一轮，不计入 | 是，`plan` 除外 |
| [`scripts/retest_analyze.py`](../scripts/retest_analyze.py) | 读补测的电话，在 `retest/` 下生成 `retest.json`（每项补测的数字）、`second_sentence.json` 和 `first_speech.json`（每通电话一行）以及 `interruption.json`（应用发停止指令的电话，按 `interruption_analyze.py` 的规则读） | 否 |
| [`scripts/retest2.py`](../scripts/retest2.py) | 12 月 13 日的第二次补测：首轮里单项 p 小于 0.05、校正后不成立的 3 项各重做一遍。`plan` 在第一通电话之前写出 `retest2/plan.json`，没有它任何阶段都不启动；`question_stop`（插话提问和 “Stop.”）和 `backchannel`（“Mm-hmm.”）原样调用 `interruption.py`，把电话写进 `$GPTLIVE_OUT/retest2/`；`--canary` 每种打断试拨一对，不计入。读这些电话用的是 `interruption_words.py` 和 `interruption_analyze.py`，`GPTLIVE_OUT` 设为 `$GPTLIVE_OUT/retest2` | 是，`plan` 除外 |
| [`scripts/claims.py`](../scripts/claims.py) | 12 月 13 日的官方说法实测：`plan` 在第一通电话之前写出 `claims/plan.json`（OpenAI 的原话、每个环节打多少通、检验哪 7 项、各脚本的 SHA-256），没有它任何环节都不启动；`fetch` 从 Hugging Face 下载 FLEURS 测试集，按计划的规则选出真人朗读的片段；`transcription`、`codes`、`switch`、`instructions`、`delegation`、`standby` 各跑一个环节，把电话写进 `$GPTLIVE_OUT/claims/`；`--canary` 试拨几通，不计入 | 是，`plan` 和 `fetch` 除外 |
| [`scripts/claims_score.py`](../scripts/claims_score.py) | 给官方说法实测的电话打分：换语言环节里模型回答的语言（Azure Speech 快速转写）、发音（Azure Speech 发音评估）和英语回答与第二种语言回答的说话人向量相似度（WeSpeaker 模型，经 sherpa-onnx），“只用法语回答”那条指令的回答语言，以及订单号录音的快速转写；分数写在每通电话的目录里 | 是 |
| [`scripts/claims_analyze.py`](../scripts/claims_analyze.py) | 读官方说法实测的电话和分数，按计划的规则算出每通电话一行和各环节的数字，生成 `claims/claims.json` | 否 |
| [`scripts/claims2.py`](../scripts/claims2.py) | 12 月 13 日的第二轮官方说法实测：`fetch` 从 FLEURS 每种语言再选一批片段，排在第一轮选走的之后；带 `--prerun` 的环节只打几通，不计入，`--variant` 指定订单号、预约任务或委派用哪种做法；`plan` 读预跑的汇总，这三个环节各取两个模型合起来通过率最接近目标的做法，给每个环节定一个计费秒数的额度，写出 `claims2/plan.json`（检验哪 8 项、各脚本的 SHA-256）。此后 `--prerun` 会被拒绝，`transcription`、`codes`、`task`、`switch3`、`instructions`、`delegation` 各跑一个环节，只用计划里记着的脚本，把电话写进 `$GPTLIVE_OUT/claims2/`；`amend --why` 记下写计划之后脚本的改动 | 是，`plan`、`fetch` 和 `amend` 除外 |
| [`scripts/claims2_score.py`](../scripts/claims2_score.py) | 用 `claims_score.py` 的函数给第二轮的电话打分：`switch3` 电话的三段回答，第二、第三段的语言（Azure Speech 快速转写）、每段的发音（Azure Speech 发音评估）和说话人向量之间的相似度；`instructions` 环节里，四条“只用一种语言”的指令看回答的语言，其余指令记下 Azure Speech 从回答的音频里听到的话；以及订单号录音的快速转写。服务回答“定不下一种语言”也算一个答案，照样记下；`--prerun` 给预跑的电话打分 | 是 |
| [`scripts/claims2_analyze.py`](../scripts/claims2_analyze.py) | 读第二轮的电话和分数，按计划的规则算出每通电话一行和各环节的数字，生成 `claims2/claims2.json`；`--prerun` 写出 `claims2/prerun/prerun.json`：每通电话的计费秒数，和每种做法下两个模型合起来的通过率，里面没有分模型的数字 | 否 |
| [`scripts/claims2_evidence.py`](../scripts/claims2_evidence.py) | 用 `evidence.py` 里的检验检验第二轮计划里的 8 项，8 项放在一起校正，按计划的规则给每项下结论，写出 `claims2/evidence.json`；完成任务一项按分析脚本第一版的判法另外单独检验，不下结论 | 否 |
| [`scripts/claims3.py`](../scripts/claims3.py) | 12 月 14 日的第三轮官方说法实测：带 `--prerun` 的环节只打几通，不计入，`--variant` 指定预约任务用哪种做法；`plan` 读预跑的汇总，预约任务取两个模型合起来通过率最接近 70% 的做法，预约任务或委派的这个通过率到 95% 时不跑这个环节，给其余环节各定一个计费秒数的额度，写出 `claims3/plan.json`（检验哪几项、各脚本的 SHA-256）。此后 `--prerun` 会被拒绝，`langfix`、`codes3`、`task3`、`deleg3`、`bleed` 各跑一个环节，只用计划里记着的脚本，把电话写进 `$GPTLIVE_OUT/claims3/`；`amend --why` 记下写计划之后脚本的改动 | 是，`plan` 和 `amend` 除外 |
| [`scripts/claims3_score.py`](../scripts/claims3_score.py) | 用 `claims_score.py` 的函数给第三轮的电话打分：`langfix` 环节看回答是哪种语言（Azure Speech 快速转写，候选是指令所指的语言和另一种）；`bleed` 环节把回答切成英语和另一种语言两段，看后一段是哪种语言，两段各做 Azure Speech 发音评估、算说话人向量 | 是 |
| [`scripts/claims3_analyze.py`](../scripts/claims3_analyze.py) | 读第三轮的电话和分数，按计划的规则算出每通电话一行和各环节的数字，生成 `claims3/claims3.json`；`--prerun` 写出 `claims3/prerun/prerun.json`：每通电话的计费秒数，和订单号、预约任务各种做法、委派两个模型合起来的通过率，里面没有分模型的数字 | 否 |
| [`scripts/claims3_evidence.py`](../scripts/claims3_evidence.py) | 用 `evidence.py` 里的检验检验第三轮计划里的各项，这几项放在一起校正（不和前两轮的放在一起），按计划的规则给每项下结论，写出 `claims3/evidence.json` | 否 |

所有脚本都从环境变量读配置（README 第 2 步），结果写进 `$GPTLIVE_OUT`，并且不会覆盖已有的阶段记录：要重跑某个阶段，换一个输出目录。`interruption.py`、`retest.py`、`retest2.py`、`claims.py`、`claims2.py` 和 `claims3.py` 的各阶段可以在同一个目录里再次运行，已经打完的电话会跳过。

## 离线测试

[`tests/test_offline.py`](../tests/test_offline.py) 只依赖 Python 标准库和 `requirements.txt` 里的包，不需要登录，也不访问网络：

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
| `RebuildFromRecords.test_evidence` | 重建的 `evidence.json`（每个差别有多可靠）与已发布的一致；首轮、两次补测和官方说法实测各部分的项数、做了检验的项数都与各行对得上；官方说法每一项的结论，等于按级别和哪个模型数字更好定出的结论 |
| `Evidence.test_audio_clips_match_their_hashes` | `media/clips.json` 列出的每段录音都存在，大小和 SHA-256 一致，`media/` 下没有清单外的 MP3 |
| `Evidence.test_judgement_quotes_are_in_the_records` | `duplex_judgement.json` 的每段引文都能在它指明的 `duplex.json` 字段里找到，6 通电话逐一检查 |
| `Evidence.test_billed_seconds_add_up` | 各阶段计费秒数之和等于合计，费用等于秒数 ÷ 60 × 单价 |
| `Evidence.test_rehearsal_ran_these_scripts` | `results/rehearsal.json` 在演练结束时记录的每个脚本，在 `scripts/` 里的 SHA-256 与记录一致；演练之后才写的脚本只有打断测试的三个、`evidence.py`、补测的三个、官方说法实测的三个，以及它第二轮和第三轮各四个；演练每一步最后一次运行的退出码都是 0 |
| `Interruption.test_tables_follow_from_the_calls` | `results/interruption.json` 里的每张汇总表（按打断方式、按指令、按声音、按组合，排除和不排除两种算法），以及电话开头那句请求的开口时间汇总，都等于 `interruption_analyze.py` 从同一文件里的逐通记录算出来的结果 |
| `Interruption.test_run_used_these_scripts` | 打电话的脚本和分析脚本的 SHA-256，与 `results/interruption.json` 里记录的一致 |
| `Interruption.test_instructions_are_the_ones_of_the_script` | 记录里的三种会话指令、应用发送的指令和声音，就是 `interruption.py` 里的常量 |
| `Interruption.test_other_calls_add_up` | `results/interruption_other_calls.json`（没有计入任何数字的电话）里，各部分相加等于合计，费用等于秒数 ÷ 60 × 正式运行用的单价 |
| `Interruption.test_stop_rule` | 结果 7 的“停下”规则：停下后说一声 “Okay.” 仍算停下，停顿一下又接着讲故事不算，5 秒以后才停的看不到 |
| `Retest.test_plan_came_first_and_its_rows_are_the_tested_ones` | `results/retest/plan.json` 就是 `retest.py` 里的计划，写在补测第一通电话之前；`evidence.json` 里补测的各行就是计划里的各行，用的是计划写明的检验；每项补测每个模型的会话数等于计划定下的数 |
| `Retest.test_run_used_these_scripts` | 打补测电话的脚本，SHA-256 与计划里和各次运行记录里写的一致 |
| `Retest.test_numbers_follow_from_the_calls` | `results/retest/retest.json` 里的数字，等于 `retest_analyze.py` 和 `interruption_analyze.py` 从 `second_sentence.json`、`first_speech.json`、`delegation.json`、`interruption.json` 的逐通记录算出来的结果 |
| `Retest.test_what_was_sent_is_what_the_scripts_hold` | 补测记录里的指令、请求和声音就是脚本里的常量；开口时间补测的八种组合都在；每个委派会话用的都是原样的一句话指令 |
| `Retest.test_quotes_on_the_pages_are_in_the_records` | 页面从补测里引用的模型原话，都能在委派会话和短通话的记录里找到 |
| `Retest.test_billed_seconds_add_up` | 四项补测的会话数和计费秒数相加等于合计，费用等于秒数 ÷ 60 × 单价；没有计入的试拨电话也一样 |
| `Retest2.test_plan_came_first_and_its_rows_are_the_tested_ones` | `results/retest2/plan.json` 就是 `retest2.py` 里的计划，写在第二次补测第一通电话之前；`evidence.json` 里 `retest2` 的各行就是计划里的各行，用的是计划写明的检验 |
| `Retest2.test_calls_are_the_planned_ones` | 每种打断、每个模型的通数等于计划定下的数，用的指令和声音就是计划里写的，没有其他打断 |
| `Retest2.test_run_used_these_scripts` | 打第二次补测电话的脚本和分析脚本，SHA-256 与计划里和各次运行记录里写的一致 |
| `Retest2.test_trial_calls_add_up` | 第二次补测没有计入的试拨电话，费用等于秒数 ÷ 60 × 正式运行用的单价 |
| `Claims.test_plan_came_first_and_its_rows_are_the_tested_ones` | `results/claims/plan.json` 就是 `claims.py` 里的计划，写在官方说法实测第一通电话之前；`evidence.json` 里 `claims` 的各行就是计划里的各行，用的是计划写明的检验 |
| `Claims.test_calls_are_the_planned_ones` | 每个环节、每个模型的通数等于计划定下的数；转写环节用的就是 FLEURS 选段里的片段，都符合选段规则；订单号就是计划的种子抽出的那些 |
| `Claims.test_run_used_these_scripts` | 打官方说法实测电话的脚本，SHA-256 与计划里和各次运行记录里写的一致 |
| `Claims.test_numbers_follow_from_the_words` | 每通转写的字错率由原句和转写算得出；页面上的每个平均字错率（合计和分语言）都是逐通数据的精确平均值只取整一次、保留一位小数；每种语言的例子就是两个模型差得最多的那段录音，文字取自它的两通电话；订单号、指令和委派的每个“是或否”都能用 `claims_analyze.py` 的规则从记录里的原话重新得到（“只用法语回答”需要音频，除外） |
| `Claims.test_rules` | 订单号和指令的判断规则：“four-one-six J Y Q” 里有 416JYQ，把 U R 听成 “you are” 不算；“Yes, it is.” 不算只答 yes；10 个词不算少于 10 个词；读完声明又说一句不算照读 |
| `Claims.test_trial_calls_add_up` | 官方说法实测的费用和没有计入的试拨电话，费用都等于秒数 ÷ 60 × 单价 |
| `Claims2.test_plan_came_after_the_prerun_and_before_the_counted_calls` | 预跑的每次启动都在 `results/claims2/prerun.json` 写出之前结束；计划写在它之后、第一次计入结果的启动之前，里面记着的就是这次预跑；计划定下的内容就是 `claims2.py` 里写的；`results/claims2/evidence.json` 的各行就是计划里的各行，用的是计划写明的检验，一行不缺 |
| `Claims2.test_counted_calls_ran_these_scripts` | `scripts/` 里的脚本，SHA-256 与计划里写的一致，每次计入结果的启动用的都是它们；预跑的各次启动标明用的是别的版本 |
| `Claims2.test_calls_are_the_planned_ones` | 每个环节、每个模型（委派按组）的通数等于计划定下的数，用的是计划取的那种做法，没有哪个环节用完计费秒数的额度；转写环节用的就是选段里的片段，都符合选段规则，没有一段是第一轮用过的；订单号和预约场景就是种子抽出的那些，指令就是脚本里的那些 |
| `Claims2.test_numbers_follow_from_the_words` | 每通转写的字错率由原句和转写算得出；页面上的每个平均字错率（合计、分语言、分文字）都是逐通数据的精确平均值只取整一次、保留一位小数；每种语言的例子就是两个模型差得最多的那段录音；按转写所用文字的拆分由转写算得出；订单号、预约任务（按计划的时间规则，和按分析脚本第一版的判法）、指令（看字幕，和看 Azure Speech 听到的话）和委派的每个“是或否”，都能用 `claims2_analyze.py` 的规则从记录里的原话重新得到（四条“只用一种语言”的指令需要音频，除外） |
| `Claims2.test_evidence_follows_from_the_calls` | 对已发布的 `claims2.json` 和计划重新运行 `claims2_evidence.py`，写出的就是已发布的 `evidence.json`；每项的结论就是它的可靠程度和数字更好的模型所决定的那一个；没有哪一项的对数超过计划；完成任务一项按第一版判法的那一行在里面，单独检验、不下结论 |
| `Claims2.test_rules` | 第二轮的判断规则：“fourteen fifteen” 算说出了 14:15，按第一版的判法不算；“at 30” 不算说出了 16:30；19:45 不是 9:45；放在 `<say>` 标签里的回答算照读了声明，Azure Speech 在音频里听到 “say” 时不算；8 个词不算少于 8 个词；一段转写用的文字，按它的多数字母算；服务回答“定不下语言”不算请求失败 |
| `Claims2.test_cost_adds_up_and_stays_under_the_plan` | `results/claims2/runs.json` 里，预跑和计入结果的电话各自的合计等于各次启动之和，费用等于秒数 ÷ 60 × 单价，计入部分的合计就是 `claims2.json` 里的那个，预跑加计入的电话没有超过计划的金额 |
| `Claims2.test_incident_names_the_calls_that_do_not_count` | `results/claims2/incident.json` 列出的电话就是 `switch3` 里不计入的那几通，每通都是被记录里写的那个错误拒收的，两个模型一样多；空白开始的时刻在备份扩展写日志的那段时间里，并且早于第一次拒收；这个环节启动了两次，第二次没有出错 |
| `Claims3.test_plan_came_after_the_prerun_and_before_the_counted_calls` | 预跑的每次启动都在 `results/claims3/prerun.json` 写出之前结束；计划写在它之后、第一次计入结果的启动之前，里面记着的就是这次预跑；计划定下的内容就是 `claims3.py` 里写的；没跑的环节只能是预约任务或委派、预跑里到了上限，而且没有电话、没有检验项；`results/claims3/evidence.json` 的各行就是计划里的各行，一行不缺 |
| `Claims3.test_counted_calls_ran_these_scripts` | `scripts/` 里的脚本，SHA-256 与计划里写的一致，每次计入结果的启动用的都是它们；预跑的每次启动都如实记着它用的是不是这些脚本 |
| `Claims3.test_calls_are_the_planned_ones` | 跑了的每个环节，每个模型（委派按组）的通数等于计划定下的数，没有哪个环节用完计费秒数的额度；预约任务用的是计划取的做法和种子抽出的场景；订单号和它们的声音就是种子抽出的那些，没有一个是第二轮用过的；固定回复语言覆盖两种形式和八种语言 |
| `Claims3.test_numbers_follow_from_the_words` | 固定回复语言、订单号、预约任务（预约台最后的状态，和改时间后是否用数字说出了新时间）和委派的每个“是或否”，都能用 `claims3_analyze.py` 的规则从记录重新得到；口音一项每组的变化值就是两段回答准确度分之差，检验用的差值就是这些数 |
| `Claims3.test_evidence_follows_from_the_calls` | 对已发布的 `claims3.json` 和计划重新运行 `claims3_evidence.py`，写出的就是已发布的 `evidence.json`；每项的结论就是它的可靠程度和数字更好的模型所决定的那一个；没有哪一项的对数超过计划 |
| `Claims3.test_rules` | 第三轮的判断规则：14:15、16 h 45、16時45分、16点45分、16시 45분、4:45 PM 都算用数字说出了时间，“4点半”算 16:30，19:45 不是 9:45；固定用英语那条指令的原文；后端指令要求用英语的星期名；预约台认西班牙语的星期名 |
| `Claims3.test_cost_adds_up_and_stays_under_the_plan` | `results/claims3/runs.json` 里，预跑和计入结果的电话各自的合计等于各次启动之和，费用等于秒数 ÷ 60 × 单价，计入部分的合计就是 `claims3.json` 里的那个，预跑加计入的电话没有超过计划的金额 |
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
| `EvidenceRules.test_levels` | 分级规则：Holm 校正后仍成立的是“可靠”，只是单项 p 小于 0.05 的是“单项 p < 0.05”，小于 0.2 的是“只是迹象”，每个模型只有 1 个会话的不检验；p 小于 0.001 时写成 0.001 并加标记，按两位有效数字会写成 0.05 或 0.2 的 p 多写几位 |
| `Guards.test_evidence_needs_the_figures_and_skips_a_missing_record` | 没有 `report_figures.json` 时 `evidence.py` 停止并给出提示；没有 `interruption.json` 时照常运行，列出缺少的记录，不输出结果 7 的各行；没有 `retest/`、`retest2/` 和 `claims/` 目录时不输出补测和官方说法实测的各行 |
| `Guards.test_scripts_stop_without_their_variables` | 缺少环境变量时，`ab_run.py` 和 `foundry.py` 给出 README 里写的提示并停止 |
| `Guards.test_interruption_scripts_stop_with_a_message` | 没有 `GPTLIVE_ACCOUNT` 时 `interruption.py` 停止；没有电话时另外两个打断脚本停止；都给出 README 里写的提示 |
| `Guards.test_retest_needs_its_plan_before_a_stage` | 没有 `retest/plan.json` 时 `retest.py` 的任何阶段都不启动；`plan` 把脚本里的计划写出一次，再写就拒绝；有了计划但没有 `GPTLIVE_ACCOUNT` 时阶段停止；没有计划或没有电话时 `retest_analyze.py` 停止并给出提示 |
| `Guards.test_retest2_needs_its_plan_before_a_stage` | 没有 `retest2/plan.json` 时 `retest2.py` 的任何阶段都不启动；`plan` 把脚本里的计划写出一次，再写就拒绝；有了计划但没有 `GPTLIVE_ACCOUNT` 时阶段停止 |
| `Guards.test_claims_need_their_plan_before_a_stage` | 没有 `claims/plan.json` 时 `claims.py` 的任何环节都不启动；`plan` 把脚本里的计划写出一次，再写就拒绝；有了计划但没有 `GPTLIVE_ACCOUNT` 时环节停止；没有计划或没有电话时 `claims_analyze.py` 停止并给出提示 |
| `Guards.test_claims2_need_the_prerun_then_the_plan` | 没有 `claims2/plan.json` 时 `claims2.py` 不启动任何计入结果的环节，没有预跑的汇总时 `plan` 不写计划；用已发布的 `prerun.json`，`plan` 写出的就是已发布的计划（时间除外）；再写就拒绝；有了计划之后 `--prerun` 被拒绝，没有 `GPTLIVE_ACCOUNT` 时环节停止；没有电话或没有 `claims2.json` 时，`claims2_analyze.py` 和 `claims2_evidence.py` 停止并给出提示 |
| `Guards.test_claims3_need_the_prerun_then_the_plan` | 没有 `claims3/plan.json` 时 `claims3.py` 不启动任何计入结果的环节，没有预跑的汇总时 `plan` 不写计划；用已发布的 `prerun.json`，`plan` 写出的就是已发布的计划（时间除外）；再写就拒绝；有了计划之后 `--prerun` 被拒绝，没有 `GPTLIVE_ACCOUNT` 时环节停止；没有电话或没有 `claims3.json` 时，`claims3_analyze.py` 和 `claims3_evidence.py` 停止并给出提示 |
| `Guards.test_figures_skip_a_stage_that_did_not_run` | 没有 `delegation.json` 时，`report_figures.py` 照常运行，列出缺少的阶段，计费秒数里不含该阶段 |
| `Guards.test_no_local_paths_or_secrets` | 任何文本文件里都没有本机用户路径、订阅资源 ID、存储密钥或 API 密钥 |

## 测试不覆盖的内容

这些测试检查的是脚本的规则和已发布的记录，不是 GPT-Live 本身：模型是否仍像记录里那样表现，只有重跑各阶段才能知道。测试不创建 Azure 资源，不靠耳朵评价音频，也不核对录音片段与其来源会话是否一致（来源会话未发布）。打断测试也一样：`results/interruption.json` 里每通电话的测量值来自没有发布的录音，测试检查的是汇总表能从这些测量值算出来，不检查测量值本身。两次补测、两轮官方说法实测和 `results/retest/`、`results/retest2/`、`results/claims/`、`results/claims2/` 下的文件也一样：发音分和声音相似度来自没有发布的录音，FLEURS 的录音也没有放进仓库（`claims.py fetch` 和 `claims2.py fetch` 从源头下载）。`results/claims2/incident.json` 里的时间，取自各通电话的事件日志和测试电脑上的日志文件，两者都没有发布；测试检查的是这份记录列出了哪几通电话，不检查这些时间。2026 年 12 月 10 日按步骤演练的记录见 [`docs/RESULTS_CN.md`](RESULTS_CN.md#按步骤演练)。
